# -*- coding: utf-8 -*-
"""合并写入：把分类方案并入现有收藏集。只新增/追加，绝不删除任何现有条目。

用法：
  python merge_write.py --plan data/category_plan.json --dry-run
  python merge_write.py --plan data/category_plan.json

方案 JSON 格式（数组）：
  [
    {"name": "刺客信条系列", "appids": [123, 456], "code": "B01"},
    {"name": "新系列",       "appids": [789],      "code": "B02"}
  ]
同名收藏集 -> 追加 appid 并去重；新名字 -> 新建条目。
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steamlib as S


def load_plan(path):
    if not os.path.exists(path):
        raise SystemExit("找不到方案文件: " + path)
    with open(path, encoding="utf-8-sig") as f:
        plan = json.load(f)
    if isinstance(plan, dict):
        plan = plan.get("collections", [])
    if not isinstance(plan, list):
        raise SystemExit("方案顶层必须是数组或含 collections 数组的对象")
    for i, item in enumerate(plan):
        if not isinstance(item, dict) or not item.get("name") or not isinstance(item.get("appids"), list):
            raise SystemExit("方案第 %d 项格式错误（需 name 与 appids 数组）" % (i + 1))
        item["appids"] = sorted({int(x) for x in item["appids"]})
    return plan


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    force = "--force" in args
    pos, opt = S.parse_args([a for a in args if a not in ("--dry-run", "--force")])
    plan_path = opt.get("plan", os.path.join(S.DATA_DIR, "category_plan.json"))
    plan = load_plan(plan_path)

    cfg = S.load_config()
    if not cfg.get("collection_id_salt"):
        raise SystemExit("config 缺少 collection_id_salt，先填 local_config.json")
    if not dry:
        S.require_steam_closed(force)

    path = S.collection_path(cfg)
    entries = S.load_entries(path)
    by_name = {}
    for e in entries:
        if S.is_collection(e) and not S.is_deleted(e) and e[0] not in S.SYSTEM_KEYS:
            name = S.name_of(e)
            if name:
                by_name[name] = e

    new_version = S.current_version(entries, cfg) + 1
    stamp = int(time.time())
    created, extended, skipped = [], [], []
    touched = set()

    for item in plan:
        name = item["name"]
        appids = item["appids"]
        if not appids:
            skipped.append((name, "无 appid"))
            continue
        code = item.get("code") or name

        if name in by_name:
            entry = by_name[name]
            old = set(S.added_of(entry))
            merged = sorted(old | set(appids))
            added_count = len(merged) - len(old)
            if added_count == 0:
                skipped.append((name, "成员已齐全"))
                continue
            value = S.value_of(entry)
            value["added"] = merged
            entry[1]["value"] = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
            entry[1]["version"] = str(new_version)
            entry[1]["timestamp"] = stamp
            extended.append((name, added_count))
            touched.add(name)
        else:
            cid = S.make_id(code, cfg["collection_id_salt"])
            key = S.KEY_PREFIX + cid
            value = {"id": cid, "name": name, "added": appids, "removed": []}
            entry = [key, {
                "key": key,
                "timestamp": stamp,
                "value": json.dumps(value, ensure_ascii=False, separators=(",", ":")),
                "version": str(new_version),
                "conflictResolutionMethod": "custom",
                "strMethodId": "union-collections",
            }]
            entries.append(entry)
            by_name[name] = entry
            created.append((name, len(appids)))
            touched.add(name)

    keys = [e[0] for e in entries if isinstance(e, list) and e]
    if len(keys) != len(set(keys)):
        raise SystemExit("ABORT: 出现重复 key，未写入")

    print("方案项: %d | 新建: %d | 追加: %d | 跳过: %d"
          % (len(plan), len(created), len(extended), len(skipped)))
    print("写入版本: %d (当前 %d)" % (new_version, new_version - 1))
    for name, n in created:
        print("  + 新建  %-22s %d 款" % (name, n))
    for name, n in extended:
        print("  ~ 追加  %-22s +%d 款" % (name, n))
    for name, why in skipped:
        print("  - 跳过  %-22s %s" % (name, why))
    print("删除条目: 0 | 系统收藏集: 未触碰 | 非收藏集条目: 原样保留")

    if dry:
        print("DRY-RUN: 未写入任何文件")
        return

    backups = S.backup_and_atomic_write(path, entries, cfg, "merge")
    S.write_namespace_version(cfg, new_version)
    for b in backups:
        print("备份:", b)
    print("已合并写入:", path)
    print("启动 Steam 后在库的筛选器查看；回滚见 rollback.py")


if __name__ == "__main__":
    main()
