# -*- coding: utf-8 -*-
"""生成分类方案草案 -> data/category_plan.json

输入：
  data/steam_library.csv          全库游戏列表
  data/collections_snapshot.json  现有收藏集快照（read_collections.py --json 生成）
  data/series_aliases.json        系列名 -> 关键词映射（可编辑）

输出：
  data/category_plan.json         只含「追加提案」的方案，交给 merge_write.py
  data/unmatched.txt              未命中任何系列的游戏，逐款复核

原则：只提议追加，不提议删除或移出任何现有收藏集。
"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steamlib as S


def load_csv(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    lib_path = os.path.join(S.DATA_DIR, "steam_library.csv")
    snap_path = os.path.join(S.DATA_DIR, "collections_snapshot.json")
    alias_path = os.path.join(S.DATA_DIR, "series_aliases.json")

    for p in (lib_path, snap_path, alias_path):
        if not os.path.exists(p):
            raise SystemExit("缺少输入文件: %s" % p)

    library = load_csv(lib_path)
    snapshot = json.load(open(snap_path, encoding="utf-8"))
    aliases = json.load(open(alias_path, encoding="utf-8"))
    aliases.pop("_说明", None)
    exclude = {int(x) for x in aliases.pop("_排除", [])}

    existing = {c["name"]: set(int(x) for x in c["appids"]) for c in snapshot}
    owned = {}
    for row in library:
        appid = int(row["appid"])
        if appid in exclude:
            continue
        owned[appid] = row.get("name", "")

    proposals = {}
    matched = set()
    for name, keywords in aliases.items():
        hit = set()
        for appid, title in owned.items():
            upper = title.upper()
            if any(k.upper() in upper for k in keywords):
                hit.add(appid)
        if hit:
            proposals[name] = hit
            matched |= hit

    # 含现有同名收藏集的全部成员，merge 时自动去重，确保不丢
    plan = []
    for name, hit in proposals.items():
        appids = sorted(hit | existing.get(name, set()))
        plan.append({"name": name, "appids": appids, "code": name})

    plan_path = os.path.join(S.DATA_DIR, "category_plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)

    unmatched_path = os.path.join(S.DATA_DIR, "unmatched.txt")
    with open(unmatched_path, "w", encoding="utf-8") as f:
        for appid in sorted(set(owned) - matched):
            f.write("%d\t%s\n" % (appid, owned[appid]))

    print("全库 %d 款 | 提案 %d 个系列 | 命中 %d 款 | 未命中 %d 款"
          % (len(owned), len(plan), len(matched), len(set(owned) - matched)))
    for item in plan:
        old = existing.get(item["name"], set())
        print("  %-24s 现有 %2d -> 提案 %2d (+%d)"
              % (item["name"], len(old), len(item["appids"]), len(set(item["appids"]) - old)))
    print("方案:", plan_path)
    print("未命中清单:", unmatched_path)


if __name__ == "__main__":
    main()
