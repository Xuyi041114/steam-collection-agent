# -*- coding: utf-8 -*-
"""只读：列出当前 Steam 收藏集、成员数与 appid 明细。"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steamlib as S


def main():
    cfg = S.load_config()
    path = S.collection_path(cfg)
    entries = S.load_entries(path)
    live = [e for e in entries if S.is_collection(e) and not S.is_deleted(e)]
    deleted = [e for e in entries if S.is_deleted(e)]
    installed = S.installed_appids(cfg)

    print("目标文件:", path)
    print("命名空间版本:", S.current_version(entries, cfg))
    print("条目总数: %d | 活动收藏集: %d | 已删除记录: %d | 已安装游戏: %d"
          % (len(entries), len(live), len(deleted), len(installed)))
    print("=" * 72)

    for e in sorted(live, key=lambda x: S.name_of(x)):
        members = S.added_of(e)
        hit = len(set(members) & installed)
        print("%-24s %3d 款 (已装 %2d)  %s" % (S.name_of(e), len(members), hit, e[0]))

    if "--json" in sys.argv:
        out = []
        for e in live:
            out.append({
                "key": e[0], "name": S.name_of(e), "appids": S.added_of(e),
                "version": e[1].get("version"), "timestamp": e[1].get("timestamp"),
            })
        dump = os.path.join(S.DATA_DIR, "collections_snapshot.json")
        os.makedirs(S.DATA_DIR, exist_ok=True)
        with open(dump, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        print("已导出快照:", dump)


if __name__ == "__main__":
    main()
