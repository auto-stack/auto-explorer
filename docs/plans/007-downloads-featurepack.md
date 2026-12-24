---
plan_id: PLAN-007
status: executing
feature_name: 文件管理器接入 AutoGet 下载
created_at: 2026-11-30
updated_at: 2026-12-25
plan_revision: 1
current_step: 2
total_steps: 3
---

# PLAN-007 · 文件管理器接入 AutoGet 下载

主计划 [AutoOS PLAN-082](https://github.com/auto-stack/auto-os/blob/main/docs/plans/archive/082-auto-get-explorer-desktop-integration.md) 已归档。

D:/autostack/auto-explorer · main · 基线 8505ef2。组件固定使用 GET-004 交付提交 a37d90e145c77fe2bc85a3dc5a58a30dd63d6635。

从文件管理器工具栏提交 HTTP(S) 下载到当前授权目录，使用已交付的 FeaturePack 紧凑列表。受管代理只可访问本主体任务。验收与下载中心共用同一任务，在真实目录定位文件，并回归浏览和文件传输。

- [x] 实现并验证产品或宿主改动。
- [x] 配合 OS-082 完成真实桌面联合验收。
- [ ] 复审并交付。

2026-11-30 · AutoOS Vue 桌面联合验收。通过工具栏提交任务 tsk_37122640598f53a2d5917145，下载中心 Explorer 来源记录同一 ID。重新打开文件管理器，从主目录点击定位，成功在 Downloads 选中实际文件。校验文件哈希，确认另一主体任务和越权目标目录均返回 permission_denied。证据在 OS-082 桌面回执。

## 当前进度（2026-12-25）

**执行中，2/3。** 12 月 12 日复审提出的 F-01 修复 [47d26b4](https://github.com/auto-stack/auto-explorer/commit/47d26b49ebda806f83a6e63fabba76e8dec1f275) 已进入 `main`。[Spark V-05](../specs/spark-file-operations.md) 已记录无下载服务时的提示和本地操作验证。仍需核对 F-02 所要求的 ACE 冷启动与下载入口覆盖，再完成本计划的独立复审和交付。下方保留原复审时点的结论。

## 复审记录

- 2026-12-12 · stage: review · PLAN-007 r1 · scope: final · reviewed_commit：main `62152dea563087ea2522f3387a6751e47872bac6` · reviewer：独立会话（非实施会话）· outcome: **needs_fix**。第 3 项「复审并交付」重开。
  - **F-01（阻断）main 在现行 ACE 轨无法启动。** 本计划新增的 `src/back/downloads.at` 第 185 行用 `task` 作局部变量名，`task` 现为 ACE 关键字。以 ACE 桌面应用轨冷启动 main：`VM_SESSION_FATAL … source.syntax: module back::downloads: expected local name, found task`（span 5932–5936），rc=1，24.45 s，无证据文件。11-30 的联合验收在迁移前的 Vue/VM 轨上通过，其后应用于 12-05 整体迁到 ACE 轨（`1a7a5f9`，PLAN-064 B-A26），下载代码随之进入新轨道但未被重新验证。
  - **修复已存在但不属于本计划。** `codex/plan-1324-windows-auto-explorer` 的 `47d26b49ebda806f83a6e63fabba76e8dec1f275`（12-12 01:03，即 main 加一个提交）把该局部变量改名为 `completed_task`，并调整 `src/back/api.at` 与 `tests/ace_acceptance.py`。该分支归 PLAN-1324，尚未合入 main。
  - **在修复分支上的定向回放（通过）。** 把 `47d26b49` 的 `pac.at`、`src`、`vendor` 导出到系统临时目录，按 AutoOS 组合布局放入 `apps/auto-explorer`，并复制 auto-get `e0f88ad` 的 `src/front/components` 到 `apps/auto-get`：冷启动 rc=0，25.22 s，`downloads_open=False`、无错误；发 `ToggleDownloads` 后 `downloads_open=True`、`downloads_error='未配置下载服务地址'`（未设 `AUTO_GET_DAEMON` 时的预期拒绝）。即按钮、消息、`explorer_download_list`、后端代理与 `service_gate` 在 ACE 轨上端到端成立。该次运行因面板每 8 拍轮询、探针脚本持续未静止而以「verification deadline reached」结束，属探针脚本所致，状态已在截止前写出。未连接真实下载服务，提交、定位与哈希沿用 11-30 的 OS-082 回执。
  - **F-02（应修）现行轨道没有下载用例。** `tests/ace_acceptance.py` 四个用例覆盖启动、目录操作、冲突与权限、VM 拒绝，没有一条触及下载。建议随 F-01 的落地补一条「冷启动后 `ToggleDownloads` 得到 `service_unconfigured`」的用例。
  - **核对通过的部分。** 提交 `422a53e`、`e58488d` 的实现与计划一致：后端只把服务地址与凭据交给本机回环地址（`http://127.0.0.1:` 加至多 5 位数字），每次请求先查 `/api/health` 的接口版本，文件名拒绝 `.`、`..`、反斜杠与冒号，`open_dir` 只对已完成且文件存在的任务返回路径。ACE 迁移把 `download_cards` 内联进 `app.at` 并把导入改为 `fpack.*`，功能未丢失。主检出运行前后均无改动。
  - **工具与依赖身份。** `auto-ui-tool.exe` 取自 `D:/autostack/plan-artifacts/plan-1324/windows-1324-install-v12/install/`，SHA-256 `d207573581e5a15a6bf58710e4475a8dd95be113dd5f88f17beb679d345960a5`，只读使用。`tests/ace_acceptance.py` 的默认工具路径 `plan-artifacts/plan-064/…` 已不存在，需经 `AUTO_UI_TOOL_BIN` 指定。
  - **下一步。** 等 PLAN-1324 把 `47d26b49` 合入本仓 main 后，在 main 上重放上面的冷启动与 `ToggleDownloads`，补 F-02 用例，再复审归档。本计划不自行合入该提交。
