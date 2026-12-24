# PLAN-007 · 文件管理器接入 AutoGet 下载 · 交付报告

## 1. 交付范围与提交追溯

- **Plan**：PLAN-007（`plan_revision: 1`），[浏览器优化路线](../ROADMAP.md) 单独跟踪的下载集成项。归档 [007-downloads-featurepack.md](../plans/archive/007-downloads-featurepack.md)，正式[独立复审](../reviews/plan-007.md)（第 1 轮 `needs_fix`，第 2 轮 `pass`）。
- **交付内容**：从文件管理器工具栏提交 HTTP(S) 下载到当前授权目录，使用 AutoGet 的 FeaturePack 紧凑列表；受管代理只可访问本主体任务。产品实现为 `422a53e`、`e58488d`，F-01 修复 `47d26b4` 由 PLAN-1324 合入。本次收尾只新增验收用例，产品代码零改动，无规范增量。
- **提交追溯**（均在 `D:/autostack/auto-explorer` 的 `main`，未变基，未推送）：
  - 基线 `483b0083a2f6060bf710438ac3e5e68ecc29bce0`（开工前，工作区干净）。
  - `4d6372dfd0442b5daa0e8d48407a5540e18b68ef`（工作完成：下载门控用例与工作记录）；`7c36e64612d83aeaa68a28070d44fa420ec7b3e3`（第 1 轮复审文档，仅 docs）；`2c79c75d6bde3ff093b356cc538aa7c2464ec4f4`（F-1 整改与记录更正，**`reviewed_commit`**）；`1311cbbcd2b1a826ce6ecead5526c46ff4481c2c`（第 2 轮复审文档，仅 docs）。
  - 归档、报告与路线链接所在的合并提交是 `reviewed_commit` 的 docs-only 后继；`git diff 483b008..2c79c75 -- src/ pac.at vendor/` 为空。

## 2. 验证范围、实际检查与结果

本轮没有连接真实下载服务。提交、下载中心同 ID、定位与哈希、越权拒绝沿用 2026-11-30 的 AutoOS 联合验收，证据在 [OS-082 归档](https://github.com/auto-stack/auto-os/blob/main/docs/plans/archive/082-auto-get-explorer-desktop-integration.md)（任务号以该回执为准）。本轮验证的是现行 `main` 在 ACE 轨上的下载入口与门控。

工具与依赖：`auto-ui-tool.exe` 两份，均只读使用并重算 SHA-256——12-12 钉定版 `d207573581e5a15a6bf58710e4475a8dd95be113dd5f88f17beb679d345960a5`（plan-1324 install v12），auto-ui 主检出 2026-12-24 10:10 构建 `cb40a6d4b6237c8efd2f090a2db2421ff1c53ed021be2c9ef2cec8a95c559f18`（非可复现构建）。FeaturePack 取自相邻 `auto-get` 检出 `0b49579`。环境一律清除 `AUTO_GET_DAEMON`，除非用例显式设置。

| 检查 | 实际命令或来源 | 实际结果与计时 |
|---|---|---|
| 冷启动 + `ToggleDownloads`（main，新版工具） | 导出 `HEAD` 到组合布局后 `auto-ui-tool --internal-vm-exec-ace`，脚本末尾发 `ToggleDownloads` | rc=0，`errors=[]`，`downloads_open=True`，`downloads_error='未配置下载服务地址'`，`downloads_loading=False`。机器繁忙时 158 s |
| 反控：回环空端口 / 非回环地址 | 同上，设 `AUTO_GET_DAEMON=http://127.0.0.1:9` 类空端口、`http://192.0.2.1:9` | 分别为 `无法连接到下载服务`、`下载服务地址须为本机回环地址`；116 s、114 s |
| 下载门控用例 | `test_05`、`test_06`、`test_07`，各一次冷启动 | 实施 3 跑均通过，6.6～9.2 s；复审 3 跑均通过，6.5～8.8 s |
| 整套 `tests/ace_acceptance.py`（新版工具） | `AUTO_UI_TOOL_BIN=<新版> python -B tests/ace_acceptance.py` | 7 条中 6 条通过，`test_02` 失败；复审 52.8 s |
| 整套（12-12 钉定版工具） | 同上，换钉定版路径 | 5 条中 4 条 180 s 超时，仅 VM 拒绝通过；720 s |
| 钉定版工具能否启动旧提交 | 同条件下冷启动 `47d26b4` | 通过（26～86 s），与 main 的无结果形成对照 |
| 二分 | `47d26b4..HEAD` 间 21 个改 `pac.at`/`src`/`vendor` 的提交，逐个冷启动，170 s 为界 | 末好 `41550b7`，首坏 `e0a4c2b`（PLAN-013）；换新版工具后 `e0a4c2b` 56 s 通过 |
| 安全不变式 | 复审逐条复读 `src/back/downloads.at` | 回环限定、每请求健康与接口版本检查、文件名拒绝 `.`/`..`/`\`/`:`、`open_dir` 仅对已完成且文件存在的任务、凭据只发回环，全部成立 |

## 3. 复审结论

第 1 轮（`4d6372d`）`needs_fix`：F-01 入口重放与两项反控经复审自行复跑通过；钉定版工具无法启动 main 经两端独立证实，归因为工具陈旧；安全不变式成立。唯一阻断 F-1 是新用例三次冷启动 21.5 s，超 10 s 新用例上限。非阻断 N-1（11-30 段任务号在 OS-082 归档查无）、N-2（漏记一次 `test_01` 引导超时）、N-3（二分超时边界敏感，不影响归因）。

整改（`2c79c75`）未申请豁免，把用例拆成三条各一次冷启动，断言不减。第 2 轮 `pass`：复审自测三条用例均低于 10 s，判定拆分满足门禁而非规避；N-1、N-2 落实。余量只有 0.8～1.4 s，日常运行越线须重开该发现。

## 4. 未验、限制与交接

以下均不计通过，不在本计划范围，未在本计划内修复。

- **EXPLORER-007-WIN-TOOL（交接 AutoOS 组合与工具负责人）**：12-12 钉定的 `auto-ui-tool` 启动不了现行 `main`，出不了证据；首个带不动它的提交是 `e0a4c2b`（PLAN-013 双面板）。Windows 上验证须用 2026-12-24 之后的构建。`tests/ace_acceptance.py` 的 `DEFAULT_TOOL` 仍指向已不存在的 `plan-064` 路径，需经 `AUTO_UI_TOOL_BIN` 指定。现行可用的那份工具取自开发检出的 `target/debug`，不是可复现构建，需要重新钉定身份。
- **EXPLORER-007-WIN-TEST02（交接文件操作负责人）**：`test_02` 在 Windows 上以新版工具 10 跑 10 败（含改动前基线与两轮复审）。新建文件夹后导航到源目录，`ItemCtx:0` 加 `CtxCopy` 粘进目标目录的是刚建的 `created_dir`，不是 `note.txt`，其后的重命名因此没有对象；移动步骤正常。看起来是导航后右键菜单作用的选中对象不对，属产品行为，需单独复现与修复。
- **ACE Windows 轨引导波动**：机器繁忙时单次冷启动可超过 150 s，`test_01` 有一次 `verification deadline reached` 实录；空闲时整套约 53 s。本轮早期在负载下得到的耗时只作对照，不作为门禁依据。
- **Linux 未测**：本轮全部在 Windows 上进行，12-25 的 `main` 没有在 Linux 上重跑本套件。
- **真实下载服务**：本轮未连接，提交与定位链路没有在现行 ACE 轨上重新走通，依据仍是 11-30 的 Vue/VM 轨联合验收。

## 5. 材料与清理

独占目录 `D:/autostack/plan-artifacts/plan-007/auto-explorer/r2/`（约 1.8 MB：逐次日志、证据 JSON、二分与探针脚本）保留，未登记保留策略。无独立工作树与分支，未启动常驻进程，未触碰其他仓。
