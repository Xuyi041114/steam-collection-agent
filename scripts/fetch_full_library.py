# -*- coding: utf-8 -*-
"""补全库存：合并 Web API 列表 + 本地 userdata librarycache 中的真实游戏。

API GetOwnedGames 不返回未玩过的免费游戏和家庭共享游戏，但 Steam 客户端本地
librarycache 有完整列表。本脚本按 appdetails type=game 过滤 DLC/工具/原声带。

用法：
  python fetch_full_library.py            # 补全并重写 steam_library.csv
  python fetch_full_library.py --dry-run  # 只报告差集，不写
"""
import csv
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steamlib as S

LIB = os.path.join(S.DATA_DIR, "steam_library.csv")
CACHE = os.path.join(S.DATA_DIR, "metadata.json")


def librarycache_ids(cfg):
    p = os.path.join(cfg["steam_root"], "userdata", str(cfg["steamid32"]), "config", "librarycache")
    if not os.path.isdir(p):
        return set()
    return {int(n[:-5]) for n in os.listdir(p) if n.endswith(".json") and n[:-5].isdigit()}


def appdetails(cfg, appid):
    url = "https://store.steampowered.com/api/appdetails?appids=%d&l=schinese&cc=cn" % appid
    handlers = []
    if cfg.get("proxy"):
        handlers.append(urllib.request.ProxyHandler({"http": cfg["proxy"], "https": cfg["proxy"]}))
    op = urllib.request.build_opener(*handlers)
    with op.open(url, timeout=20) as r:
        data = json.load(r)
    v = data.get(str(appid), {})
    if not v.get("success"):
        return None
    d = v.get("data", {})
    if d.get("type") != "game":
        return None
    return {
        "ok": True, "name": d.get("name", ""),
        "genres": [g.get("description", "") for g in d.get("genres", [])],
        "categories": [c.get("description", "") for c in d.get("categories", [])],
        "developers": d.get("developers", []), "publishers": d.get("publishers", []),
        "release_year": (d.get("release_date") or {}).get("date", "")[-4:],
    }


def main():
    dry = "--dry-run" in sys.argv
    cfg = S.load_config()
    rows = list(csv.DictReader(open(LIB, encoding="utf-8-sig")))
    known = {int(r["appid"]): r for r in rows}
    cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    installed = S.installed_appids(cfg)

    local = librarycache_ids(cfg)
    missing = sorted(local - set(known))
    print("API 已有 %d 款 | librarycache %d 款 | 待验证差集 %d 款" % (len(known), len(local), len(missing)), flush=True)
    if dry:
        print("DRY-RUN: 未写入")
        return

    added = 0
    for i, appid in enumerate(missing, 1):
        info = cache.get(str(appid))
        if info is None:
            try:
                info = appdetails(cfg, appid)
            except Exception:
                info = None
            cache[str(appid)] = info if info else {"ok": False, "type": "not_game_or_missing"}
            time.sleep(0.2)
        if not info or not info.get("ok"):
            continue
        known[appid] = {
            "appid": str(appid), "name": info["name"],
            "store_url": "https://store.steampowered.com/app/%d/" % appid,
            "installed": "true" if appid in installed else "false",
            "source": "librarycache",
        }
        added += 1
        if i % 25 == 0:
            print("进度 %d/%d (新增 %d)" % (i, len(missing), added), flush=True)

    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    with open(LIB, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["appid", "name", "store_url", "installed", "source"])
        w.writeheader()
        for appid in sorted(known):
            w.writerow(known[appid])
    print("完成: 新增 %d 款, 库合计 %d 款 -> %s" % (added, len(known), LIB))


if __name__ == "__main__":
    main()
