# -*- coding: utf-8 -*-
"""用 Steam 元数据 + 名称规则，给孤品生成按类型的追加方案。只读。

输入：
  data/metadata.json       fetch_metadata.py 产出
  data/genre_rules.json    类型规则（可编辑）
  data/collections_snapshot.json
输出：
  data/genre_plan.json     只含追加提案
  data/genre_report.txt    每款的归类依据，供复核
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steamlib as S

META = os.path.join(S.DATA_DIR, "metadata.json")
RULES = os.path.join(S.DATA_DIR, "genre_rules.json")
SNAP = os.path.join(S.DATA_DIR, "collections_snapshot.json")


def hit_any(items, keywords):
    return any(k.lower() in str(i).lower() for k in keywords for i in items)


def match(info, name, rule):
    """名称精确匹配优先，genres/categories 只作兜底。避免'模拟'这类泛标签吸走整库。"""
    genres = info.get("genres", [])
    cats = info.get("categories", [])
    na = rule.get("name_any", [])
    if na and hit_any([name], na):
        return "name"
    ga = rule.get("genres_any", [])
    ca = rule.get("categories_any", [])
    if ca and hit_any(cats, ca):
        return "category"
    if ga and hit_any(genres, ga):
        return "genre"
    return None


def main():
    for p in (META, RULES, SNAP):
        if not os.path.exists(p):
            raise SystemExit("缺少输入: " + p)
    meta = json.load(open(META, encoding="utf-8"))
    cfg = json.load(open(RULES, encoding="utf-8"))
    snap = json.load(open(SNAP, encoding="utf-8"))
    order = cfg["_优先级"]
    rules = {k: v for k, v in cfg.items() if not k.startswith("_")}

    existing = {c["name"]: set(int(x) for x in c["appids"]) for c in snap}
    groups = {k: [] for k in order}
    report = []

    lib_names = {}
    lib_path = os.path.join(S.DATA_DIR, "steam_library.csv")
    if os.path.exists(lib_path):
        import csv
        for row in csv.DictReader(open(lib_path, encoding="utf-8-sig")):
            lib_names[int(row["appid"])] = row["name"]

    # 已被 IP 系列覆盖的游戏不再分类型
    ip_covered = set()
    ip_plan_path = os.path.join(S.DATA_DIR, "category_plan.json")
    if os.path.exists(ip_plan_path):
        for item in json.load(open(ip_plan_path, encoding="utf-8")):
            ip_covered |= set(int(x) for x in item.get("appids", []))

    # 只处理 steam_library.csv 里的真实游戏，metadata 缓存里还有已过滤的 DLC/工具
    for appid in sorted(set(lib_names) - ip_covered):
        info = meta.get(str(appid)) or {"ok": False}
        name = info.get("name") or lib_names.get(appid) or "?"
        if not info.get("ok"):
            # 元数据失败仍尝试名称规则兜底
            assigned = None
            for group in order:
                r = rules.get(group, {})
                if r.get("name_any") and hit_any([name], r["name_any"]):
                    assigned = group
                    break
            if assigned:
                groups[assigned].append((appid, name))
                report.append("%d\t%s\t%s\t名称兜底(元数据失败)" % (appid, name, assigned))
                continue
            groups["其他"].append((appid, name))
            report.append("%d\t%s\t其他\t元数据抓取失败" % (appid, name))
            continue
        assigned = None
        why = ""
        for group in order:
            r = rules.get(group, {})
            if r.get("exclude_categories") and hit_any(info.get("categories", []), r["exclude_categories"]):
                continue
            m = match(info, name, r)
            if m:
                assigned, why = group, m
                break
        if not assigned:
            # genres 兜底：按真实类型映射，最后才进其他
            fallback = cfg.get("_genres兜底", {})
            for g in info.get("genres", []):
                if g in fallback:
                    assigned, why = fallback[g], "genres兜底:" + g
                    break
        if not assigned:
            assigned, why = "其他", "无规则命中"
        groups[assigned].append((appid, name))
        report.append("%d\t%s\t%s\t%s\t%s" % (appid, name, assigned, why, "/".join(info.get("genres", []))))

    plan = []
    for group in order:
        appids = sorted(a for a, _ in groups[group])
        if appids:
            plan.append({"name": group, "appids": appids, "code": group})

    plan_path = os.path.join(S.DATA_DIR, "genre_plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    rep_path = os.path.join(S.DATA_DIR, "genre_report.txt")
    with open(rep_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report))

    print("类型组 %d 个 | 覆盖 %d 款" % (len(plan), sum(len(p["appids"]) for p in plan)))
    for p in plan:
        old = existing.get(p["name"], set())
        print("  %-14s %3d 款 (现有 %2d, 追加 %2d)" %
              (p["name"], len(p["appids"]), len(old), len(set(p["appids"]) - old)))
    print("方案:", plan_path)
    print("依据报告:", rep_path)


if __name__ == "__main__":
    main()
