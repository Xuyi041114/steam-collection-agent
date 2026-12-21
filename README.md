# Steam 库 Agent 分类工具包

本地脚本工具集，管理 Steam 游戏库收藏集。**写入只追加，不删除任何现有分类。**

## 目录

```
config/local_config.json      账号与路径配置
scripts/steamlib.py           公共库（路径/解析/版本/守卫/备份）
scripts/read_collections.py   只读查看当前收藏集
scripts/fetch_library.py      抓全库游戏列表
scripts/propose_categories.py 生成按系列的追加方案
scripts/merge_write.py        保留式合并写入
scripts/rollback.py           回滚
data/                         方案、快照、游戏列表
backup/                       写入前双备份
```

## 快速开始

1. 只读盘点：`python scripts/read_collections.py --json`
2. 抓全库：`python scripts/fetch_library.py --method api`（需 API key + 游戏详情公开）
3. 改 `data/series_aliases.json`，生成方案：`python scripts/propose_categories.py`
4. 预览：`python scripts/merge_write.py --dry-run`
5. 完全退出 Steam 后写入：`python scripts/merge_write.py`

## 安全边界

- 改的是 Steam 客户端本地 UI 配置（`cloud-storage-namespace-1.json`），不碰游戏进程、内存、库存。
- VAC 针对游戏内作弊，改收藏集不在其判定范围。本机未查到因此封号的案例。
- 真实风险是云同步覆盖或客户端改版导致分类丢失。每次写入双备份，可一键回滚。
- Steam 运行中脚本拒绝写入。不要 `--force` 绕过。

## 配置

`config/local_config.json`：

| 字段 | 说明 |
|---|---|
| steamid32 | 你的 SteamID32（userdata 目录名， Steam 安装目录下 `userdata\` 里的数字文件夹） |
| steamid64 | 你的 SteamID64（API 用） |
| steam_root | Steam 安装路径 |
| collection_id_salt | 生成稳定收藏集 ID 的盐，填你自己的随机串，改了会重建新 ID，定下后别动 |
| steam_api_key | Steam Web API Key，可选，去 steamcommunity.com/dev/apikey 自行申请 |
| proxy | 可选代理地址 |

首次使用：把 `config/local_config.json` 里的占位符换成你自己的值。填好后别把这份配置提交到任何公开仓库。
