# -*- coding: utf-8 -*-
"""Steam 收藏集公共库：路径、解析、版本、守卫、备份、原子写入。"""
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE, "config", "local_config.json")
DATA_DIR = os.path.join(BASE, "data")
BACKUP_DIR = os.path.join(BASE, "backup")
KEY_PREFIX = "user-collections."
SYSTEM_KEYS = {"user-collections.favorite", "user-collections.hidden"}


def load_config():
    cfg = {
        "steamid32": "",
        "steamid64": "",
        "steam_root": "C:\\Program Files (x86)\\Steam",
        "collection_id_salt": "change-me-to-your-own-salt",
        "steam_api_key": "",
        "proxy": "",
    }
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8-sig") as f:
            user = json.load(f)
        cfg.update({k: v for k, v in user.items() if k in cfg})
    return cfg


def collection_path(cfg):
    """userdata 目录名是 SteamID32，不是 SteamID64。"""
    return os.path.join(
        cfg["steam_root"], "userdata", str(cfg["steamid32"]),
        "config", "cloudstorage", "cloud-storage-namespace-1.json",
    )


def namespace_path(cfg):
    return os.path.join(os.path.dirname(collection_path(cfg)), "cloud-storage-namespaces.json")


def load_entries(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("目标文件顶层必须是数组: " + path)
    return data


def dump_entries(path, entries):
    blob = json.dumps(entries, ensure_ascii=False, separators=(",", ":"))
    json.loads(blob)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(blob)


def is_collection(entry):
    return isinstance(entry, list) and len(entry) >= 2 and str(entry[0]).startswith(KEY_PREFIX)


def is_deleted(entry):
    return isinstance(entry, list) and len(entry) >= 2 and bool(entry[1].get("is_deleted"))


def value_of(entry):
    """把 value 字符串解析成 dict。"""
    if not is_collection(entry) or is_deleted(entry):
        return {}
    raw = entry[1].get("value")
    if not isinstance(raw, str):
        return {}
    try:
        obj = json.loads(raw)
    except (ValueError, TypeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def name_of(entry):
    return value_of(entry).get("name", "")


def added_of(entry):
    v = value_of(entry).get("added", [])
    return v if isinstance(v, list) else []


def make_id(code, salt):
    """稳定 ID：同一 salt + code 永远得到同一个 key，重复写入不产生重复收藏集。"""
    digest = hashlib.sha1(("%s:%s" % (salt, code)).encode("utf-8")).digest()[:9]
    return "uc-" + base64.b64encode(digest).decode("ascii")


def current_version(entries, cfg):
    """取命名空间版本与所有条目版本的最大值。"""
    mx = 0
    for entry in entries:
        if isinstance(entry, list) and len(entry) >= 2:
            try:
                mx = max(mx, int(entry[1].get("version", 0)))
            except (ValueError, TypeError):
                pass
    ns_path = namespace_path(cfg)
    if os.path.exists(ns_path):
        try:
            with open(ns_path, encoding="utf-8") as f:
                ns = json.load(f)
            for row in ns:
                if isinstance(row, list) and len(row) >= 2 and row[0] == 1:
                    mx = max(mx, int(row[1]))
        except (ValueError, TypeError, OSError):
            pass
    return mx


def steam_running():
    """True=运行中 False=未运行 None=无法判定。"""
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-Process -Name steam,steamwebhelper,steamservice -ErrorAction SilentlyContinue | Measure-Object).Count"],
            capture_output=True, text=True, timeout=25,
        )
        out = (r.stdout or "").strip().splitlines()
        if out and out[-1].strip().isdigit():
            return int(out[-1].strip()) > 0
    except Exception:
        pass
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-ItemProperty -Path 'HKCU:\\Software\\Valve\\Steam\\ActiveProcess' -ErrorAction SilentlyContinue).ActiveUser"],
            capture_output=True, text=True, timeout=25,
        )
        text = (r.stdout or "").strip()
        if text:
            return text not in ("0", "")
    except Exception:
        pass
    try:
        out = subprocess.check_output(["tasklist"], text=True, errors="ignore")
        return "steam.exe" in out.lower()
    except Exception:
        pass
    return None


def require_steam_closed(force=False):
    state = steam_running()
    if state is not False and not force:
        reason = "Steam 正在运行" if state else "无法判定 Steam 是否已退出"
        raise SystemExit("REFUSE: %s。请完全退出 Steam（含托盘 steamwebhelper/steamservice）后重试；确认已退出可加 --force。" % reason)


def backup_and_atomic_write(path, entries, cfg, tag="merge"):
    """双备份 + 原子替换。返回备份路径列表。"""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    b1 = os.path.join(BACKUP_DIR, "cloud-storage-namespace-1_%s_%s.json" % (tag, stamp))
    b2 = path.replace(".json", "_backup_%s_%s.json" % (tag, stamp))
    shutil.copy2(path, b1)
    shutil.copy2(path, b2)
    ns_path = namespace_path(cfg)
    if os.path.exists(ns_path):
        shutil.copy2(ns_path, b1.replace("cloud-storage-namespace-1", "cloud-storage-namespaces"))
    tmp = path + ".tmp"
    dump_entries(tmp, entries)
    os.replace(tmp, path)
    return [b1, b2]


def write_namespace_version(cfg, version):
    """把命名空间 1 的版本同步到新值，让客户端认本地为最新。"""
    ns_path = namespace_path(cfg)
    if not os.path.exists(ns_path):
        return
    with open(ns_path, encoding="utf-8") as f:
        ns = json.load(f)
    for row in ns:
        if isinstance(row, list) and len(row) >= 2 and row[0] == 1:
            row[1] = str(version)
    dump_entries(ns_path, ns)


def installed_appids(cfg):
    """扫描三处库的 appmanifest_*.acf，得到已安装 appid 集合。"""
    ids = set()
    roots = [cfg["steam_root"]]
    lf = os.path.join(cfg["steam_root"], "steamapps", "libraryfolders.vdf")
    if os.path.exists(lf):
        try:
            text = open(lf, encoding="utf-8", errors="replace").read()
            roots += re.findall(r'"path"\s+"([^"]+)"', text)
        except OSError:
            pass
    for root in roots:
        folder = os.path.join(root, "steamapps")
        if not os.path.isdir(folder):
            continue
        for name in os.listdir(folder):
            m = re.fullmatch(r"appmanifest_(\d+)\.acf", name)
            if m:
                ids.add(int(m.group(1)))
    return ids


def parse_args(argv):
    """返回 (位置参数列表, 选项字典)，支持 --key value 与 --flag。"""
    pos, opt = [], {}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--"):
            key = a[2:]
            if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
                opt[key] = argv[i + 1]
                i += 2
            else:
                opt[key] = True
                i += 1
        else:
            pos.append(a)
            i += 1
    return pos, opt
