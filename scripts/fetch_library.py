# -*- coding: utf-8 -*-
"""抓取全库游戏列表 -> data/steam_library.csv (appid,name,store_url,installed,source)

用法：
  python fetch_library.py --method api                 # Web API：需 steam_api_key 且游戏详情公开
  python fetch_library.py --method web --cookie <...>  # 社区页：需 steamLoginSecure cookie
  python fetch_library.py --method offline             # 仅已安装 manifest，不完整，仅对账用
  python fetch_library.py --method csv <本地CSV路径>    # 直接导入已有列表

注意：offline 不含未安装的已购游戏，不能当作完整库存。
"""
import csv
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steamlib as S

COLUMNS = ["appid", "name", "store_url", "installed", "source"]


def opener(cfg):
    handlers = []
    if cfg.get("proxy"):
        handlers.append(urllib.request.ProxyHandler({"http": cfg["proxy"], "https": cfg["proxy"]}))
    return urllib.request.build_opener(*handlers)


def fetch_api(cfg, installed):
    key = cfg.get("steam_api_key")
    if not key:
        raise SystemExit("需要 config.local_config.json 里填 steam_api_key")
    url = ("https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/"
           "?key=%s&steamid=%s&include_appinfo=1&include_played_free_games=1&format=json"
           % (key, cfg["steamid64"]))
    with opener(cfg).open(url, timeout=60) as r:
        data = json.load(r)
    games = data.get("response", {}).get("games", [])
    if not games:
        raise SystemExit("API 返回 0 款游戏：检查 key、SteamID64，以及「游戏详情」是否公开")
    return [(g["appid"], g.get("name", ""), "own", "api") for g in games]


def fetch_web(cfg, installed, cookie):
    if not cookie:
        raise SystemExit("需要 --cookie steamLoginSecure 的值")
    url = "https://steamcommunity.com/profiles/%s/games?xml=1" % cfg["steamid64"]
    req = urllib.request.Request(url, headers={
        "Cookie": "steamLoginSecure=" + cookie,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    })
    with opener(cfg).open(req, timeout=60) as r:
        text = r.read().decode("utf-8", "replace")
    if "<sign in" in text.lower() or "Sign In" in text:
        raise SystemExit("Cookie 无效或已过期，社区页跳登录")
    rows = []
    # 新版社区页内嵌 React Query JSON：{"queryKey":["OwnedGames"...],"data":[...]}
    for m in re.finditer(r'"queryKey"\s*:\s*\[\s*"OwnedGames"[^\]]*\]\s*,\s*"data"\s*:\s*(\[.*?\])', text):
        try:
            for g in json.loads(m.group(1)):
                appid = int(g.get("appid", 0))
                if appid:
                    rows.append((appid, g.get("name", ""), g.get("source", "own"), "web"))
        except (ValueError, TypeError):
            pass
    # 旧版 XML：<game><appID>..</appID><name>..</name>
    for m in re.finditer(r"<game>\s*<appID>(\d+)</appID>\s*<name>(.*?)</name>", text, re.S):
        rows.append((int(m.group(1)), m.group(2), "own", "web"))
    if not rows:
        raise SystemExit("社区页结构未识别（2025/2026 改版），请用 --method api 或 --method csv")
    return rows


def fetch_offline(installed):
    return [(a, "(未安装名称未知)" , "installed", "offline") for a in sorted(installed)]


def fetch_csv(path):
    with open(path, encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        missing = set(COLUMNS) - set(r.fieldnames or [])
        if missing:
            raise SystemExit("CSV 缺列: " + ", ".join(sorted(missing)))
        return [(int(row["appid"]), row["name"], row.get("source", "own"), "csv") for row in r]


def main():
    args = sys.argv[1:]
    pos, opt = S.parse_args(args)
    method = opt.get("method")
    if not method:
        raise SystemExit("指定 --method api|web|offline|csv")
    cfg = S.load_config()
    installed = S.installed_appids(cfg)

    if method == "api":
        rows = fetch_api(cfg, installed)
    elif method == "web":
        rows = fetch_web(cfg, installed, opt.get("cookie"))
    elif method == "offline":
        rows = fetch_offline(installed)
        print("警告: offline 只含已安装游戏，不含未安装的已购游戏，不是完整库存")
    elif method == "csv":
        if not pos:
            raise SystemExit("--method csv 需要跟一个本地 CSV 路径")
        rows = fetch_csv(pos[0])
    else:
        raise SystemExit("未知 method: " + method)

    seen = {}
    for appid, name, source, how in rows:
        seen[appid] = (appid, name, "installed" if appid in installed else source, how)
    os.makedirs(S.DATA_DIR, exist_ok=True)
    out = os.path.join(S.DATA_DIR, "steam_library.csv")
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for appid, name, source, how in sorted(seen.values()):
            w.writerow([appid, name, "https://store.steampowered.com/app/%d/" % appid,
                        "true" if appid in installed else "false", source + ":" + how])
    print("已写入 %d 款 -> %s" % (len(seen), out))
    print("其中已安装 %d 款" % len(installed & set(seen)))
    if method == "offline":
        print("提示: 完整库存需要 --method api 或 --method web（浏览器登录取 cookie）")


if __name__ == "__main__":
    main()
