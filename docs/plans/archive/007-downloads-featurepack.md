---
plan_id: PLAN-007
status: archived
feature_name: 文件管理器接入 AutoGet 下载
created_at: 2026-11-30
updated_at: 2026-12-25
plan_revision: 1
current_step: 3
total_steps: 3
---

# PLAN-007 · 文件管理器接入 AutoGet 下载

主计划 [AutoOS PLAN-082](https://github.com/auto-stack/auto-os/blob/main/docs/plans/archive/082-auto-get-explorer-desktop-integration.md) 已归档。

D:/autostack/auto-explorer · main · 基线 8505ef2。组件固定使用 GET-004 交付提交 a37d90e145c77fe2bc85a3dc5a58a30dd63d6635。

从文件管理器工具栏提交 HTTP(S) 下载到当前授权目录，使用已交付的 FeaturePack 紧凑列表。受管代理只可访问本主体任务。验收与下载中心共用同一任务，在真实目录定位文件，并回归浏览和文件传输。

- [x] 实现并验证产品或宿主改动。
- [x] 配合 OS-082 完成真实桌面联合验收。
- [x] 复审并交付。

2026-11-30 · AutoOS Vue 桌面联合验收。通过工具栏提交任务，下载中心 Explorer 来源记录同一 ID（任务号以 OS-082 桌面回执为准：`tsk_18661e8f028f8ee192a636fb` 等，见复审 N-1）。重新打开文件管理器，从主目录点击定位，成功在 Downloads 选中实际文件。校验文件哈希，确认另一主体任务和越权目标目录均返回 permission_denied。证据在 OS-082 桌面回执。

## 当前进度（2026-12-25）

**已归档，3/3。** F-01 修复 `47d26b4` 在 `main` 重放通过（须用 12-24 之后的 `auto-ui-tool`）；F-02 以三条单次冷启动用例补齐；独立复审第 2 轮 `pass`。交付见 [报告](../../reports/plan-007.md)。Windows 轨的两项限制（钉定版工具无法启动现行 main、`test_02` 确定性失败）不在本计划范围，随报告交接。[Spark V-05](../../specs/spark-file-operations.md) 已记录无下载服务时的提示和本地操作验证。

## 复审记录

- 2026-12-12 · stage: review · PLAN-007 r1 · scope: final · reviewed_commit：main `62152dea563087ea2522f3387a6751e47872bac6` · reviewer：独立会话（非实施会话）· outcome: **needs_fix**。第 3 项「复审并交付」重开。
  - **F-01（阻断）main 在现行 ACE 轨无法启动。** 本计划新增的 `src/back/downloads.at` 第 185 行用 `task` 作局部变量名，`task` 现为 ACE 关键字。以 ACE 桌面应用轨冷启动 main：`VM_SESSION_FATAL … source.syntax: module back::downloads: expected local name, found task`（span 5932–5936），rc=1，24.45 s，无证据文件。11-30 的联合验收在迁移前的 Vue/VM 轨上通过，其后应用于 12-05 整体迁到 ACE 轨（`1a7a5f9`，PLAN-064 B-A26），下载代码随之进入新轨道但未被重新验证。
  - **修复已存在但不属于本计划。** `codex/plan-1324-windows-auto-explorer` 的 `47d26b49ebda806f83a6e63fabba76e8dec1f275`（12-12 01:03，即 main 加一个提交）把该局部变量改名为 `completed_task`，并调整 `src/back/api.at` 与 `tests/ace_acceptance.py`。该分支归 PLAN-1324，尚未合入 main。
  - **在修复分支上的定向回放（通过）。** 把 `47d26b49` 的 `pac.at`、`src`、`vendor` 导出到系统临时目录，按 AutoOS 组合布局放入 `apps/auto-explorer`，并复制 auto-get `e0f88ad` 的 `src/front/components` 到 `apps/auto-get`：冷启动 rc=0，25.22 s，`downloads_open=False`、无错误；发 `ToggleDownloads` 后 `downloads_open=True`、`downloads_error='未配置下载服务地址'`（未设 `AUTO_GET_DAEMON` 时的预期拒绝）。即按钮、消息、`explorer_download_list`、后端代理与 `service_gate` 在 ACE 轨上端到端成立。该次运行因面板每 8 拍轮询、探针脚本持续未静止而以「verification deadline reached」结束，属探针脚本所致，状态已在截止前写出。未连接真实下载服务，提交、定位与哈希沿用 11-30 的 OS-082 回执。
  - **F-02（应修）现行轨道没有下载用例。** `tests/ace_acceptance.py` 四个用例覆盖启动、目录操作、冲突与权限、VM 拒绝，没有一条触及下载。建议随 F-01 的落地补一条「冷启动后 `ToggleDownloads` 得到 `service_unconfigured`」的用例。
  - **核对通过的部分。** 提交 `422a53e`、`e58488d` 的实现与计划一致：后端只把服务地址与凭据交给本机回环地址（`http://127.0.0.1:` 加至多 5 位数字），每次请求先查 `/api/health` 的接口版本，文件名拒绝 `.`、`..`、反斜杠与冒号，`open_dir` 只对已完成且文件存在的任务返回路径。ACE 迁移把 `download_cards` 内联进 `app.at` 并把导入改为 `fpack.*`，功能未丢失。主检出运行前后均无改动。
  - **工具与依赖身份。** `auto-ui-tool.exe` 取自 `D:/autostack/plan-artifacts/plan-1324/windows-1324-install-v12/install/`，SHA-256 `d207573581e5a15a6bf58710e4475a8dd95be113dd5f88f17beb679d345960a5`，只读使用。`tests/ace_acceptance.py` 的默认工具路径 `plan-artifacts/plan-064/…` 已不存在，需经 `AUTO_UI_TOOL_BIN` 指定。
  - **下一步。** 等 PLAN-1324 把 `47d26b49` 合入本仓 main 后，在 main 上重放上面的冷启动与 `ToggleDownloads`，补 F-02 用例，再复审归档。本计划不自行合入该提交。

## 工作记录

2026-12-25 · stage: work · PLAN-007 r1 · outcome: execution_done（附两项 lane 限制）· next: review。单写者 ZCode，基线 `483b008`（main，干净），只改 `tests/ace_acceptance.py`；产品代码 `src/` 零改动。独占目录 `D:/autostack/plan-artifacts/plan-007/auto-explorer/r2/`（逐次日志、证据 JSON、二分与探针脚本）。

**F-01 在 main 上重放（通过，但须换工具）。** `47d26b49` 已在 main。用 12-12 复审所钉的 `auto-ui-tool`（`d2075735…`，plan-1324 install v12）冷启动 main：不出证据，150 s、433 s 及套件内 180 s × 多次均无结果；`47d26b49` 同条件下 86 s 通过。对两者之间 21 个改 `pac.at`/`src`/`vendor` 的提交顺序二分：末好 `41550b7`，首坏 `e0a4c2b`（PLAN-013 双面板）。换用 auto-ui 主检出 2026-12-24 10:10 的 `auto-ui-tool.exe`（`cb40a6d4…`，只读使用）：`e0a4c2b` 56 s、main 冷启动均 rc=0、`errors=[]`。同一时段、同一检出背靠背跑整套：钉定版 4/5 用例 180 s 超时（仅 VM 拒绝通过），新版 54.5 s 跑完。结论：钉定版工具带不动现行 main，属工具陈旧，不是本计划或产品回归；12-12 复审的工具身份已失效。

**下载入口端到端（main，新版工具）。** 冷启动后 `ToggleDownloads`：`downloads_open=True`、`downloads_error='未配置下载服务地址'`、`downloads_loading=False`、无错误。两个反控给出不同且正确的提示：回环空端口 → `无法连接到下载服务`；非回环地址 `192.0.2.1` → `下载服务地址须为本机回环地址`。未连接真实下载服务，提交、定位与哈希沿用 11-30 的 OS-082 回执。

**F-02 用例。** 新增三条用例 `test_05_downloads_panel_reports_unconfigured_service`、`test_06_downloads_panel_reports_unreachable_service`、`test_07_downloads_panel_refuses_non_loopback_service`，各一次冷启动 + `ToggleDownloads`，分别断言上述三种提示，并断言面板已开、未在加载、目录内容不变。`run_ace_explorer` 增加 `env_set` / `unset_env`（默认空，既有用例行为不变），用例显式清除 `AUTO_GET_DAEMON`，空端口由临时绑定取得。Windows 各跑 3 次均通过，用时 6.6～9.2 s（机器负载约 16%，另一会话仍有 ACE 进程），贴近 10 s 上限。

**lane 限制（不计通过，均不在本计划范围）**

- EXPLORER-007-WIN-TOOL：`tests/ace_acceptance.py` 的 `DEFAULT_TOOL` 仍指向已不存在的 `plan-064` 路径，12-12 钉定版工具也无法启动现行 main；Windows 上须经 `AUTO_UI_TOOL_BIN` 指定 12-24 之后的构建。新版工具取自 auto-ui 主检出的 `target/debug`，非可复现构建。
- EXPLORER-007-WIN-TEST02：`test_02`（新建、复制、重命名、移动）在 main 上以新版工具 7 跑 7 败（含改动前的一次基线），不是间歇。探针显示复制步骤把刚建的 `created_dir` 粘进了 `dst_dir`，而不是 `note.txt`，其后的重命名因此无对象；移动步骤正常。属导航后 `ItemCtx:0` 选中对象与预期不符，需文件操作负责人跟进。本计划未改产品代码，未修。
- 新用例在 Windows 的用时见上；Linux 未测。
- ACE Windows 轨偶发引导超时：改动前以新版工具跑基线时，`test_01` 有一次 `verification deadline reached`（`ace-baseline-main-newtool.log`），其后整套与复审复跑均通过。

2026-12-25 · stage: review · PLAN-007 r1 · outcome: `needs_fix` → 已整改，待复审 · 绑定 `reviewed_commit` `4d6372d`（基线 `483b008`）· 独立复审（separate subagent，未参与实施）· [正式复审](../../reviews/plan-007.md)。C1～C6、C8 经复审自行复跑或静态核对通过，安全不变式逐条成立；唯一阻断 F-1：新增用例三次冷启动，复审实测 21.5 s，超 10 s 新用例上限。非阻断 N-1：11-30 段引用的任务号在 OS-082 归档中查无，N-2：漏记 `test_01` 一次引导超时，N-3：二分以 170 s 为界，大树冷编译可能越界，不影响归因。

**F-1 整改**　不申请豁免，改为拆分：`test_05` 拆成三条各一次冷启动的用例（`test_05`/`06`/`07`），共用 `_downloads_panel_error`，断言不减，三种提示仍逐字区分。Windows 各 3 跑均通过，6.6～9.2 s。N-1 把任务号改为 OS-082 归档实录 ID，N-2 在 lane 限制补记。

2026-12-25 · stage: review · PLAN-007 r1 · outcome: `pass` · 绑定 `reviewed_commit` `2c79c75`（实施 `4d6372d` ＋ 文档 `7c36e64` ＋ 整改 `2c79c75`；`git diff 483b008..2c79c75 -- src/ pac.at vendor/` 为空）· 同一独立复审第 2 轮，详见 [正式复审](../../reviews/plan-007.md) 第 2 轮节。F-1 的拆分被判为满足 10 s 门禁而非规避：复审自测三条用例 6.5～8.8 s，断言未弱化；N-1、N-2 落实。余量 0.8～1.4 s，日常运行越线即重开。next: merge。

2026-12-25 · stage: merge · PLAN-007 r1 · outcome: pass · 交付提交 `4d6372d` → `7c36e64` → `2c79c75` → `1311cbb`（第 2 轮复审文档）→ 本归档提交，均在 `main`，未变基。报告 [plan-007](../../reports/plan-007.md)；计划归档；ROADMAP 与 README 链接改指归档路径。产品代码在本计划收尾阶段零改动，无规范增量。

**材料回执**　独占目录 `D:/autostack/plan-artifacts/plan-007/auto-explorer/r2/` 保留（约 1.8 MB：逐次日志、证据 JSON、二分与探针脚本），未登记保留策略。无独立工作树与分支，未启动常驻进程，未触碰其他仓；auto-ui 主检出的 `target/debug/auto-ui-tool.exe` 只读使用。本轮未推送，推送由仓库所有者决定。
