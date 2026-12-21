# -*- coding: utf-8 -*-
"""批量抓 Steam 商店元数据（genres/categories/开发商）-> data/metadata.json

只读网络请求，不碰 Steam 客户端文件。带缓存与断点续跑。
用法：
  python fetch_metadata.py                 # 抓 steam_library.csv 里全部游戏
  python fetch_metadata.py --only-unmatched  # 只抓未归入 IP 系列的孤品
"""
import csv
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steamlib as S

CACHE = os.path.join(S.DATA_DIR, "metadata.json")
LIB = os.path.join(S.DATA_DIR, "steam_library.csv")
UNMATCHED = os.path.join(S.DATA_DIR, "unmatched.txt")


def fetch_one(cfg, appid):
    url = "https://store.steampowered.com/api/appdetails?appids=%d&l=schinese&cc=cn" % appid
    handlers = []
    if cfg.get("proxy"):
        handlers.append(urllib.request.ProxyHandler({"http": cfg["proxy"], "https": cfg["proxy"]}))
    op = urllib.request.build_opener(*handlers)
    with op.open(url, timeout=25) as r:
        data = json.load(r)
    entry = data.get(str(appid), {})
    if not entry.get("success"):
        return {"ok": False}
    d = entry.get("data", {})
    return {
        "ok": True,
        "name": d.get("name", ""),
        "genres": [g.get("description", "") for g in d.get("genres", [])],
        "categories": [c.get("description", "") for c in d.get("categories", [])],
        "developers": d.get("developers", []),
        "publishers": d.get("publishers", []),
        "release_year": (d.get("release_date") or {}).get("date", "")[-4:],
    }


def main():
    args = sys.argv[1:]
    cfg = S.load_config()
    rows = list(csv.DictReader(open(LIB, encoding="utf-8-sig")))
    ids = [int(r["appid"]) for r in rows]
    if "--only-unmatched" in args and os.path.exists(UNMATCHED):
        keep = {int(line.split("\t")[0]) for line in open(UNMATCHED, encoding="utf-8") if line.strip()}
        ids = [a for a in ids if a in keep]

    cache = {}
    if os.path.exists(CACHE):
        try:
            cache = json.load(open(CACHE, encoding="utf-8"))
        except (ValueError, OSError):
            cache = {}

    retry = "--retry-failed" in args
    todo = [a for a in ids if str(a) not in cache or (retry and not (cache.get(str(a)) or {}).get("ok"))]
    print("总计 %d 款 | 已缓存 %d | 待抓 %d" % (len(ids), len(ids) - len(todo), len(todo)), flush=True)
    for i, appid in enumerate(todo, 1):
        try:
            cache[str(appid)] = fetch_one(cfg, appid)
        except Exception as e:
            cache[str(appid)] = {"ok": False, "error": type(e).__name__}
        if i % 25 == 0 or i == len(todo):
            json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            print("进度 %d/%d" % (i, len(todo)), flush=True)
        time.sleep(0.25)
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    ok = sum(1 for a in ids if cache.get(str(a), {}).get("ok"))
    print("完成: %d/%d 款有元数据 -> %s" % (ok, len(ids), CACHE))


if __name__ == "__main__":
    main()
