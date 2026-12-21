# -*- coding: utf-8 -*-
"""合并 IP 方案与类型方案 -> data/final_plan.json

冲突处理：同名收藏集合并成员（去重），不删除任何条目。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steamlib as S


def main():
    ip_path = os.path.join(S.DATA_DIR, "category_plan.json")
    genre_path = os.path.join(S.DATA_DIR, "genre_plan.json")
    ip = json.load(open(ip_path, encoding="utf-8"))
    genre = json.load(open(genre_path, encoding="utf-8"))

    merged = {}
    for item in ip + genre:
        name = item["name"]
        appids = set(int(x) for x in item["appids"])
        if name in merged:
            merged[name]["appids"] |= appids
        else:
            merged[name] = {"name": name, "appids": appids, "code": item.get("code", name),
                            "source": "ip" if item in ip else "genre"}

    plan = []
    for name, data in merged.items():
        source = data["source"]
        if any(x["name"] == name for x in genre):
            source = "ip+genre" if any(x["name"] == name for x in ip) else "genre"
        plan.append({"name": name, "appids": sorted(data["appids"]),
                     "code": data["code"], "source": source})

    out = os.path.join(S.DATA_DIR, "final_plan.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)

    print("IP 方案 %d 组 + 类型方案 %d 组 -> 合并后 %d 组" % (len(ip), len(genre), len(plan)))
    print("覆盖 appid 总数（含跨组重复）: %d" % sum(len(p["appids"]) for p in plan))
    for p in plan:
        if p["source"] == "ip+genre":
            print("  合并同名:", p["name"], len(p["appids"]))
    print("方案:", out)


if __name__ == "__main__":
    main()
