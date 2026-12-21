# -*- coding: utf-8 -*-
"""回滚：把备份文件覆盖回 Steam 收藏集文件。默认列出备份，不改动。

用法：
  python rollback.py --list
  python rollback.py --restore <备份文件绝对路径> [--force]
"""
import glob
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import steamlib as S


def main():
    args = sys.argv[1:]
    pos, opt = S.parse_args(args)
    cfg = S.load_config()
    target = S.collection_path(cfg)

    candidates = sorted(
        glob.glob(os.path.join(S.BACKUP_DIR, "cloud-storage-namespace-1_*.json"))
        + glob.glob(os.path.join(os.path.dirname(target), "cloud-storage-namespace-1_backup_*.json"))
    )

    if "--restore" not in opt:
        print("目标文件:", target)
        print("可用备份 (%d):" % len(candidates))
        for p in candidates:
            mt = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(os.path.getmtime(p)))
            print(" ", mt, os.path.getsize(p), p)
        print("\n恢复: python rollback.py --restore <备份路径>")
        return

    src = opt["--restore"]
    if src is True or not os.path.exists(src):
        raise SystemExit("备份不存在或未指定路径: %s" % src)
    if not any(os.path.abspath(src) == os.path.abspath(c) for c in candidates):
        raise SystemExit("REFUSE: 该路径不在已知备份列表中")

    S.require_steam_closed("--force" in args)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    pre = os.path.join(S.BACKUP_DIR, "pre_rollback_%s.json" % stamp)
    shutil.copy2(target, pre)
    shutil.copy2(src, target)
    print("回滚前快照:", pre)
    print("已从备份恢复:", src)
    print("目标:", target)

    # 同步恢复命名空间版本备份（若存在配对文件）
    ns_src = src.replace("cloud-storage-namespace-1", "cloud-storage-namespaces")
    if os.path.exists(ns_src):
        shutil.copy2(ns_src, S.namespace_path(cfg))
        print("命名空间版本一并恢复:", ns_src)


if __name__ == "__main__":
    main()
