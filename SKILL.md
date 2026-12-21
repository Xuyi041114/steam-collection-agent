---
name: steam-collection-agent
description: 管理本机 Steam 游戏库收藏集：只读查看、抓取全库、生成按 IP/系列的追加分类方案、保留式合并写入、回滚。当用户要求整理 Steam 分类、建收藏集、按系列/IP 分组、更新库存分类时使用。
---

# Steam 收藏集 Agent

## 铁律

1. 写入只在 Steam 完全退出后进行。脚本有三重守卫，不要加 `--force` 绕过。
2. 只用 `merge_write.py`。它只新增/追加，删除条目数恒为 0。禁止直接改 `cloud-storage-namespace-1.json`。
3. 每次写入前自动双备份。出问题用 `rollback.py` 恢复。
4. 抓取全库优先 `api`；`offline` 不含未安装游戏，不能当完整库存。

## 关键路径

- Steam 根目录：读注册表 `HKCU\Software\Valve\Steam\SteamPath`，或在 `config/local_config.json` 的 `steam_root` 里填
- 账号目录：`userdata\<你的SteamID32>\`（SteamID32，不是 SteamID64）
- 分类文件：`<steam_root>\userdata\<你的SteamID32>\config\cloudstorage\cloud-storage-namespace-1.json`
- 当前命名空间版本：以本机 `cloud-storage-namespaces.json` 为准（不要照搬他人的版本号）
- 活动收藏集：以本机实际为准

## 工作流

### 1. 只读查看

```bash
python scripts/read_collections.py --json
```

输出收藏集清单与成员数，并导出 `data/collections_snapshot.json`。

### 2. 抓取全库

```bash
python scripts/fetch_library.py --method api
python scripts/fetch_library.py --method web --cookie <steamLoginSecure>
python scripts/fetch_library.py --method offline      # 仅对账，不完整
python scripts/fetch_library.py --method csv <路径>   # 导入已有列表
```

api 需要在 `config/local_config.json` 填 `steam_api_key`，且 Steam 「游戏详情」设为公开。
web 需要浏览器登录 steamcommunity.com 后取 `steamLoginSecure` cookie。

产出 `data/steam_library.csv`（appid,name,store_url,installed,source）。
每一步核对总款数、已安装数，确认后再往下走。

### 3. 生成 IP 分类方案

先编辑 `data/series_aliases.json` 补充系列关键词，再：

```bash
python scripts/propose_categories.py
```

产出：
- `data/category_plan.json` — 只含追加提案
- `data/unmatched.txt` — 未命中系列的游戏，逐款复核

读 `unmatched.txt`，把明显属于某 IP 的游戏补进 `category_plan.json`。
分类体系自己定：按 IP、按类型、混合都行。方案确认后再写入。

### 4. 写入（必须确认）

```bash
python scripts/merge_write.py --plan data/category_plan.json --dry-run
python scripts/merge_write.py --plan data/category_plan.json
```

dry-run 先看差异。正式写入前再次确认 Steam 已退出。留意新建数、追加数、删除数（恒 0）、备份路径。

### 5. 回滚

```bash
python scripts/rollback.py --list
python scripts/rollback.py --restore <备份路径>
```

## 版本与云同步

`build_collections.py`（外部项目）硬编码 `version=2658`，低于本机当前 3096，会被云端当旧版覆盖。
本工具包的 `merge_write.py` 用 `current_version()+1` 并同步更新 `cloud-storage-namespaces.json`，避免该问题。

## Python

用你本机的 Python 3（脚本仅依赖标准库）。例如：

```
python scripts/read_collections.py --json
```
