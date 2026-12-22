# PLAN-013 r2 · 双文件面板与跨面板操作终审（第 1 轮）

- Plan / revision：`PLAN-013` / r2（`docs/plans/013-dual-pane.md`，`plan_revision: 2`）
- review_scope: final
- outcome: **needs_fix**（1 项阻断 finding F-01：AC-01「比例可调」在本车道真窗未生效；另有非阻断观察项 N-1–N-6 与已披露平台/宿主边界）
- reviewer: 独立终审子代理（未参与本计划设计与实现；评审全程未修改任何实现、测试、fixture、SPEC、README、DESIGN 或 Plan 文件，未执行任何 `git commit`/`push`/`reset`/`checkout`；唯一在仓库内写入的文件为本文档 `docs/reviews/plan-013.md`；仓库外证据写入 `D:/autostack/plan-artifacts/plan-013/review-evidence/`）
- reviewed_commit: `9b76bcf4758ac8494de93038854a63d6b3f675d0`（代码实现提交 C1：`03a42ade6166398be947af67e71ab5b34c60ff6d`）
- plan 起点 / work 基线：项目起点 `c99c24677e06e34b899113e3564ba85c832dabf6`；work 启动基线 `f01a2310`；`03a42ad..9b76bcf` diff 经核仅含 `docs/plans/013-dual-pane.md`
- worktree / branch：`D:/autostack/auto-explorer`，分支 `main`；评审开始与全部测试/探针结束后均实测 `git status --short` 为空（仅写入本文档前）、`HEAD=9b76bcf4758ac8494de93038854a63d6b3f675d0`
- [计划文件](../plans/013-dual-pane.md)（合并归档后由 merge 负责将归档内链接与路线链接同步至 `archive/` 路径）
- 源码与工具 SHA-256（评审开始与结束两次实测一致）：

| 文件 / 工具 | SHA-256 |
|---|---|
| `src/front/app.at` | `28dde8269523c8de2e74d93a9c9191476968ecab4379daf6176bd9b3171f1a61` |
| `src/back/api.at` | `d985c400daabbc20c4c20874e411cb9d95adadde47887f917aa2dd8247de164d` |
| `src/front/components/fs_util.at` | `a07e004e592aed2b498641e5e6cd7891a61fc24217a67b5c42c329b84027a0c7` |
| `tests/test_dual_pane.py` | `33d4e08841faf622665488c893e7be738e00704d8f240df94b8b9acec5a2efb0` |
| 工具 `D:\autostack\auto-ui\target\debug\auto-ui-tool.exe`（debug profile） | `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b` |

## 1. 环境、机器占用与缓存/准备核验

### 1.1 会话与工具环境

- 会话：Windows x64，Python 3.14；评审开始、测试前及测试后 `GetForegroundWindow()` 所属进程均为 **`LockApp`**（会话自 18:18 起锁屏，评审结束时 20:17:30 仍为 `LockApp` 持有前台）。因此物理 Win32 `SendInput` 用例按纪律跳过，本文严格把跳过记为未执行项，不并入通过数。
- 工具解析：`tests/test_dual_pane.py:59-66` 默认取 `D:\autostack\auto-ui\target\debug\auto-ui-tool.exe`（debug，未触发 `--release`），实测 SHA-256 与 work 回执一致（`3b63eeac…7df4b`）。注意该哈希与 PLAN-012 历史评审记录的 `13E77F3A…` 不同，系 auto-ui 工具在两次计划之间已重编译所致，以本次实测哈希为准。

### 1.2 机器占用检查与有界等待（test-discipline 规则 70–91 行）

- 首次检查（约 20:05）：全机存在其他代理的活跃测试/编译任务，均与本仓双面板无关：
  - PID `21800`：`python -B -m unittest tests/test_dsh_087_mcp_resources.py`（创建于 19:44:56）；
  - PID `36764`：`python ... specs/auto-edit/tests/m5_document_safety.py ... --only V-14,F-05`（19:53:17）；
  - PID `46916` / 子进程 `43916`：`auto-ui-tool.exe --internal-vm-exec D:\autostack\.wt\edit-034\...`（19:56:54）；
  - PID `21884` / 子进程 `7764`：`rustc ... a2r_mod_app_app_pkg_widget1_... --crate-type cdylib`（20:04:18），输出至 `auto-ui\target\ace-node-desktop\a2rmod\.staging-43916-...`。45 秒 CPU 差值采样中 PID `7764` 消耗 `43.859s` CPU，确认为活跃编译而非僵尸进程；同期另有其他仓库 `cargo test` 启停。
- 等待与通知边界：子代理无向终端用户交互通知的通道（已如实记录该限制），在只读代码审查之间执行了 45s 差值观察与 50s 有界等待（合计显式等待 95s，每次 ≤60s），占用快照分别留存于 `review-evidence/occupancy-initial.json`、`occupancy-delta-45s.json`、`occupancy-after-50s-wait.json`。由于共享多代理机器上其他任务持续存在且到测试前仍未退出，按调用方明确指令继续执行一次正式套件，未终止或干预任何外部进程。
- 隔离性核对：外部进程工作于其他仓库/worktree（`D:\github\deepseek-harness`、`edit-034`、`auto-scape-perf-tick` 等），不写本套件缓存（`formal-main-cache`/`formal-probe-cache`/`formal-batch-cache`）与临时目录；其 `rustc` 只写独立 `.staging-43916-*` a2rmod 目录，不重链接本套件使用的 `auto-ui-tool.exe`。本套件每次运行用 `free_port()` 动态分配空闲 loopback 端口、独立 `tempfile.mkdtemp(prefix="dp-")` 目录和独立日志。
- 正式套件运行前（`20:08:32`）与结束后（`20:10:34`）复查快照（`review-evidence/run1-pre-occupancy.json`、`run1-post-summary.json`）显示上述外部任务仍在；本套件由评审员单进程、单实例串行执行。外部 CPU 负载使本次总测试耗时高于 work 的 105.319s（本次 121.978s），但 22 个执行例逐例墙钟仍全部远低于 10.000s（最大 7.831180s）。

### 1.3 缓存准备与源绑定核验（区分 work 既有证据与本次实测）

- work 既有回执（未覆盖原件，已复制到 `review-evidence/prepare_receipt.from-work.json`）：`prepare_receipt.json` 记录 `prepare_wall_s=155.945`、`cache_ready=true`、`pure_cache_ready=true`、`batch_cache_ready=true`、`batch_lazy_zero=true`、`converged_lazy_zero=true`、`pure_lazy_zero=true`、`warmed_unique_messages=92`、工具哈希与当前工具一致。work 正式日志副本存于 `review-evidence/formal-run-final.from-work.log`，work 计时副本存于 `review-evidence/timings-from-work.json`。
- **本次评审未重跑 `--prepare`**。用 `python -B` 导入 `tests/test_dual_pane.py` 实测 `cache_ready()`（该函数逐文件核对 manifest 中全部 `watched_files` 的存在与 SHA-256，`tests/test_dual_pane.py:111-123`）：
  - 跑前：主缓存 `True`、纯探针缓存 `True`、批量探针缓存 `True`（含解释器启动的整条 Python 命令墙钟 0.201s）；
  - 跑后：三项仍全部 `True`。
- 正式运行前把 work 的 `test_dual_pane_timings.json` 备份为 `review-evidence/timings-from-work.json`；本次运行后套件自身 `tearDownModule` 正常更新了 `test_dual_pane_timings.json`，并已另存为 `review-evidence/timings-review-run1.json`。

### 1.4 测试纪律静态核查（无测试体内外部构建、预算门与 LIFO 清理）

- 测试体内 `subprocess.Popen` 仅出现在 `McpAce.start`（`tests/test_dual_pane.py:190-194`），启动 `[debug auto-ui-tool, "--internal-vm-exec-ace", entry]`；`subprocess.run` 仅用于关闭兜底 `taskkill`（`:319`）与 Windows ACL `icacls` 授权/还原（`:1213,1215,1236`）。无 Cargo/rustc/cl/link/cmake 或项目构建调用，无 `--release` 路径。
- 缓存缺失失败而非编译：`setUp`（`:650-660`）先断言 `cache_ready(APP_ENTRY, CACHE_DIR)`（具名提示先跑 `--prepare`）；纯探针与批量探针用例也各自断言 `cache_ready(PURE_ENTRY, PURE_CACHE_DIR)` / `cache_ready(BATCH_ENTRY, BATCH_CACHE_DIR)`（`:721`、`:1266`），失败时直接报错，不进入预热。
- `setUp`/`tearDown` 与预算门真实性：
  - `addCleanup` 顺序为 `_budget_gate`（`:652`）→ `_cleanup_tmp`（`:657`）→ `_close_all_sessions`（`:660`）；unittest 按 LIFO 执行，故 `_close_all_sessions` 与 `_cleanup_tmp` 先跑，`_budget_gate` 最后跑（ACL 额外清理注册更晚，亦先执行）。
  - `McpAce.close()`（`:308-336`）关闭子进程与日志句柄后缓存 `self._closed_log_text = self.log_text()`；此后 `log_text()`（`:298-300`）直接返回缓存文本。因此 `_cleanup_tmp` 删除临时目录后，`_budget_gate` 的 `all(len(t) > 50 for t in logs)`（`:693`）读到的仍是真实完整日志，不会因空目录产生“假空日志”。
  - `_budget_gate`（`:683-697`）汇总所有会话日志中的 `[ace-lazy] COMPILE` 次数，>0 即抛错；含 setUp/子进程/断言/会话关闭/临时目录清理的墙钟 `dt > 10.0` 亦抛错。跳过例 `_sessions` 为空（`all()` 空集为真），其 `lazy_compiles=0`、`skipped=True`、`skip_reason` 明确写入 JSON，未计入通过。

## 2. 本次评审实际运行的命令、结果与耗时

### 2.1 实际命令清单（与 work 证据分开）

1. 基线与哈希核验：`git status --short`、`git rev-parse HEAD`、`git branch --show-current`、`git diff --name-only 03a42ad..HEAD`、`sha256sum ...`（只读，全部符合预期）。
2. 缓存核验（只读，不跑 `--prepare`）：`python -B -c "import ... test_dual_pane as t; t.cache_ready(t.APP_ENTRY,t.CACHE_DIR) ..."` → 三项 `True`。
3. 正式套件（评审员亲自在 `9b76bcf` 上执行一次，cwd=`D:\autostack\auto-explorer`，外层用 Python `time.perf_counter()` 计时并以 `sys.executable -B tests/test_dual_pane.py -v` 子进程合并 stdout/stderr 写入日志）：
   - 命令：`python -B tests/test_dual_pane.py -v`
   - 结果：`Ran 23 tests in 121.978s`，`OK (skipped=1)`，子进程退出码 `rc=0`；外层总墙钟 **122.136s**。
   - 计数：**22 例通过、1 例显式跳过、0 失败**；跳过例为 `test_ac01_ac02_real_tab_click_sendinput_physical`，理由原文 `'Windows session locked (LockApp/LogonUI owns foreground); physical Win32 SendInput lane not executed'`，`timings` JSON 中 `skipped: true`、`ok_before_budget: true`。**跳过不计入通过**。
   - 22 个执行例墙钟范围 **2.358877s–7.831180s**，全部 `<=10.000s`；全部 23 例 `lazy_compiles=0`。完整日志：`D:/autostack/plan-artifacts/plan-013/review-evidence/review-suite-run1.log`；逐例 JSON：`review-evidence/timings-review-run1.json`。
   - 排除项：无额外排除（未筛选用例）；未重跑其他计划套件（符合 Plan §6 r2 与 ROADMAP 验证安排）；物理 `SendInput` 产品用例因锁屏未执行（见上）。
4. 评审员补充探针（脚本均在仓库外 `review-evidence/`，不改产品/测试；详细结果与证据边界见 §4 与各 AC 行）：
   - 焦点切换后反向移动传输（AC-06 定向）：独立 MCP 会话，实测墙钟 **4.759s**，`lazy_compiles=0`，通过（详见 AC-06）。
   - `SplitMove` 与比例渲染核查：发现 `SplitMove(float,float)` 无法经 `autoui_fixture` 注入浮点参数（宿主 admission 拒绝 i32/str 参数槽 3，日志见 `review-evidence/diag-split2.log`），且首次触发在探针会话发生一次 `[ace-lazy] COMPILE`（3.049s，属评审探针会话、**不在正式套件内**，正式 23 例从未调用 `SplitMove`）；随后用模型 `left_pct` + 真实 handler 尾部样式重算与**连续两帧哈希收敛截图**验证渲染几何，复跑脚本 `review-evidence/replay_ratio_f01.py`（脚本单会话整体外层墙钟 12.987s，非正式测试用例、不受单例 10s 门约束；单个会话内部测量步骤约数秒，各会话独立预算未作正式计时门）。
   - 补充脚本撰写过程中的两次脚本自身失误（首次展开右栏目录误假设为 `R2` 而非当前目录 `L2`；误调用不存在的模块函数 `t.wait_until`）及早期单次截图未排空交换链导致的非收敛读数，均如实保留在 `review-evidence/`（如 `diag-*.log`、早期非收敛 PNG），**不作为通过或失败证据**；本文结论只引用收敛后的 `f01-converged-results.json` 及正式套件结果。

### 2.2 模块/套件耗时表（test-discipline 格式）

| 测试模块 / 实际范围 | 结果与执行/排除计数 | 准备/构建(s) | 发现(s) | 测试(s) | 清理(s) | 总墙钟(s) |
|---|---|---|---|---|---|---|
| `tests/test_dual_pane.py` 全部 23 例：`python -B tests/test_dual_pane.py -v`（cwd=`D:\autostack\auto-explorer`，冻结 `9b76bcf`，debug 工具 `3b63eeac…`） | 22 通过 / 1 跳过（物理 `SendInput` 因 LockApp 锁屏未执行）/ 0 失败；无过滤排除 | 复用 work 已完成体外预热（本次未跑 `--prepare`）；三缓存 `cache_ready` 核验命令墙钟 0.201s（函数自身未单独拆时） | 未单独拆时（与启动/teardown 合计在残余 0.158s 内） | 121.978（unittest `Ran 23 tests in 121.978s`） | 未单独拆时（每例会话关闭与临时目录清理已含在各例 `wall_s` 内；模块 `tearDownModule` 写 JSON 含于残余） | 122.136（外层墙钟；与 unittest 差 0.158s 为解释器启动/导入/发现/teardown/退出合计） |

### 2.3 全部 23 例逐例实测计时（含 setUp、子进程、断言与清理到预算门，门 ≤10.000s）

下表按本次 `review-suite-run1.log` 实际执行顺序列出，数值取自 `review-evidence/timings-review-run1.json`（与日志 `CASE_WALL` 行一致）：

| 新用例 ID（模块内类名见日志；此处列方法名） | 实测墙钟(s) | lazy_compiles | 结果 / ≤10s 门 |
|---|---|---|---|
| `test_ac01_out_of_order_aba_and_cross_pane_no_stale_writes` | 6.812081 | 0 | Pass（≤10s） |
| `test_ac05_drag_cancel_no_write_and_move_drop_direction_protected` | 5.616428 | 0 | Pass（≤10s） |
| `test_ac05_swap_preserves_identity_and_single_sync_not_linked` | 5.983855 | 0 | Pass（≤10s） |
| `test_pure_path_guard_and_conflict_routing_functions` | 2.358877 | 0 | Pass（≤10s） |
| `test_ac01_ac02_real_tab_click_sendinput_physical` | 0.003537 | 0 | **跳过（未执行，不计通过）**，`skipped=True` 已记录 |
| `test_ac01_ac02_real_window_keyboard_click_input_and_modal_lane` | 7.602687 | 0 | Pass（≤10s） |
| `test_ac01_collapse_reopen_scene_identity_and_scroll_anchor` | 7.783647 | 0 | Pass（≤10s） |
| `test_ac01_independent_nav_sort_filter_view_selection_history` | 7.831180 | 0 | Pass（≤10s） |
| `test_ac02_download_locate_targets_trigger_side` | 6.099535 | 0 | Pass（≤10s） |
| `test_ac02_input_modal_and_multimodal_shortcut_guards` | 7.341176 | 0 | Pass（≤10s） |
| `test_ac02_preview_and_favorite_follow_active_pane` | 5.568467 | 0 | Pass（≤10s） |
| `test_ac03_cross_copy_l_to_r_and_clipboard_isolation` | 5.835610 | 0 | Pass（≤10s） |
| `test_ac03_cross_copy_r_to_l_direction` | 5.098185 | 0 | Pass（≤10s） |
| `test_ac03_cross_move_l_to_r_lands` | 4.355756 | 0 | Pass（≤10s） |
| `test_ac03_cross_move_r_to_l_lands` | 4.340359 | 0 | Pass（≤10s） |
| `test_ac03_fixed_target_survives_focus_nav_and_collapse_x_untouched` | 5.246101 | 0 | Pass（≤10s） |
| `test_ac03_same_dir_refresh_once_and_filters_kept` | 5.788470 | 0 | Pass（≤10s） |
| `test_ac04_ace_conflict_refuse_partial_item_evidence` | 4.576702 | 0 | Pass（≤10s） |
| `test_ac04_acl_write_denied_preserves_source_and_old_target` | 4.521494 | 0 | Pass（≤10s） |
| `test_ac04_batch_500_real_chunked_transfer_all_land` | 2.872226 | 0 | Pass（≤10s） |
| `test_ac04_batch_501_refused_and_500_boundary_allowed` | 5.113678 | 0 | Pass（≤10s） |
| `test_ac04_cross_volume_move_refused_keeps_source` | 5.067472 | 0 | Pass（≤10s） |
| `test_ac04_same_path_and_inside_source_before_conflict` | 6.156950 | 0 | Pass（≤10s） |

## 3. AC / SD 与规范一致性核对总表

| 项 | 结论 | 独立核对依据（代码 + 本次实跑 + 边界） |
|---|---|---|
| AC-01（work） | **不通过（因 F-01）** | 独立导航/排序/筛选/视图/选择/历史隔离（`l_*`/`r_*` 槽镜像 + 工作字段切换，`test_ac01_independent_nav_sort_filter_view_selection_history` 实测通过，R 选中 2 项与 `sort=name`/`view=list`/`search_q=""` 在 L 操作后保持）；收起再展开恢复现场与身份（`test_ac01_collapse_reopen_scene_identity_and_scroll_anchor` 通过：`active_side=R` 收起交换后 `l_panel_id=P-R`、`active_pane_id=P-R`、两侧搜索 `.md`/`.txt`、选择与 `scroll_anchor_path` 对调恢复，`dual_initialized` 在 `app.at:8560-8563` 首次初始化后不再重置）；滚动像素偏移受宿主无 `scroll` 绑定限制、模型以 `scroll_anchor_path`/`anchor_id` 为事实源并在 SPEC:157-161 如实披露。**但「比例可调」不成立**：`l_frame_style`/`r_frame_style` 用 `w-[N%]`（`Percent`→`FillPortion`），在 50/65/30 三档持久模型状态下收敛帧左右栏像素宽完全不变（详见 F-01），正式用例只断言了调整前 `left_pct==50`（`tests/test_dual_pane.py:789-793`）。过期回包防串写在 `NavTo` 非 VM 分支有 `req_seq`/`nav_tok`/`nav_pid` 与 `stale_dropped_total` 守卫（`app.at:4110-4112,4274,4414`），跨侧不写串有实测支持，但乱序在途注入断言偏弱（见 N-2）。 |
| AC-02（work） | 通过（在已披露的宿主输入通道与锁屏待测边界内；物理 SendInput 产品用例未执行） | 真窗用例 `test_ac01_ac02_real_window_keyboard_click_input_and_modal_lane` 本次实测通过（7.603s）：`autoui_keyboard` Tab 在宿主 `mcp_server.rs:3928-3938` 查 `key_bindings["Tab"]` → `PaneTabKey` 并以 `ActionTarget::Event` 派发，两次 Tab 切 R→L；`autoui_action` `press` 作用于 AURA 行容器 VNode（`row_container` 向上找 `container` 祖先）触发真实 `on_click`/`PaneSelectItem` 切到 R 行再切回 L 行；模态开时 `autoui_keyboard` Tab 走 `mcp_server.rs:3849-3884` 模态分支发 `__focus_next_input` 不切换侧（另 `PaneTabKey` 自身模态/输入守卫由 `test_ac02_input_modal_and_multimodal_shortcut_guards` 直接消息级覆盖）。下载定位 `LocateDownloadedFile`（`app.at:3688-3691` 起）先切到 `locate_side` 再定位聚焦，`test_ac02_download_locate_targets_trigger_side` 验证触发侧为 L 时定位回 L 且 R 路径不变。预览徽标/路径随活动侧（含 `PaneTabKey` 切回 L）与 `FavToggleCurrent` 在 `test_ac02_preview_and_favorite_follow_active_pane` 通过。`PaneSearchFocus(side)` 尾部置 `input_focused=true`（`app.at:23256`），`CopyOtherKey`/`MoveOtherKey`/`PaneTabKey`/`SwitchPaneKey`/`SwapPanesKey` 均含完整 `input_focused`/`addr_editing`/各模态/`more_open`/`ctx_id` 守卫（如 `app.at:11391,11966,10814,12503,12558`），`CopyToOtherPane`/`MoveToOtherPane` 亦含全部模态守卫（`12395,12449`）。键位表与 `bind`（`app.at:168-175`：Tab/Shift+Tab→PaneTabKey、Ctrl+U→SwapPanesKey、Ctrl+J→SwitchPaneKey、Ctrl+D→CopyOtherKey、Ctrl+M→MoveOtherKey）及 SPEC:162-175、README:42-51 一致，F5/F6/F7 不可达披露属实。**物理锁屏跳过与探针边界见 §5(a)，跳过例坐标提取潜在缺陷见 N-1**。 |
| AC-03（work） | 通过（附 ACE 同步执行窗口边界 N-3） | 双向复制与移动四例（L→R / R→L copy 与 move）本次全部实测落盘通过并核对内容、源删除/保留；专用命令设 `job_from_clipboard=false`（`app.at:12438,12492`），剪贴板隔离例实测 `clipboard_op/label/name/path` 四字段不变。`StartJob` 捕获局部 `fixed_target = .xfer_target_dir` 跨分块 `.wait` 持有（`app.at:8122,8137`）并设 `refresh_pending_task=true`（`:8181`）；Tick 刷新块（`app.at:3045-3210` 起）按 `xfer_affect_dirs` 仅刷新显示受影响目录的槽，暂存并恢复 `orig_side_t` 与 `sync_busy`；`ReloadActiveKeep`（`:8059-8067`）保留 `render_cap` 与 `scroll_anchor_path` 并调一次 `NavTo`（同路径保筛选排序）。`test_ac03_same_dir_refresh_once_and_filters_kept` 实测两侧 `dir_load_seq` 各 +1 且 `.txt`/`.md` 筛选与 size/name 排序保持。`test_ac03_fixed_target...` 通过（文件落 R、X 仅原有 `x_keep.txt`），但干扰在提交返回后注入，窗口边界如实见 N-3。 |
| AC-04（work） | ACE 部分通过；A2R 三选真窗落盘属已披露未测边界（不计 A2R 真窗通过，见 §5(b) 与 N-4） | ACE 实测：同名冲突拒绝且部分成功逐项证据（`ok: new_item.txt`/`fail: same.txt`/`已存在同名项目`，`paste_done=1 paste_failed=1`，源与旧目标哈希不变）通过；同路径/自嵌先于冲突（`api.at:338-343,371-381` 先 `same_path` 再 `inside_source` 再跨卷再 `File.exists`；自嵌测试预置 `box/box` 目录使先查 `File.exists` 的错误实现必报“同名”而非“自身内部”，断言具区分力）通过；ACL `icacls *S-1-1-0:(WD,AD)` 拒写移动失败保源、旧目标哈希不变通过；C:→D: 跨卷移动显式拒绝保源通过。500/501 直接/间接证明范围见 N-4（SPEC:467 已如实披露标量 fixture 注入与批量探针分工）。A2R/VM 分支 `PasteLoop` 用 `conflict_decision`（`app.at:5567-5603`）在弹窗前拦截 `reject_same`/`reject_inside`，`PasteOne`（`:5606-5780`）`skip` 不写盘、`keepboth` 取未占用名、`overwrite` 走原生拷贝/重命名并保失败计数；纯路由与 `keepboth_candidate` 由 `plan013_pure_probe.at` 直接调用产品函数在本次通过；Linux ARM64 A2R 真窗三选落盘未在本机运行（环境无工具/就绪包，见 §5(b)）。 |
| AC-05（work） | 通过 | `SwapPanes` 交换槽数据含 `panel_id` 并翻转 `active_side` 保持 `active_pane_id` 不变；测试实测 `l_panel_id=P-R`、`r_panel_id=P-L`、`active_pane_id=P-L`、`active_side=R` 且路径/选择随身份移动。`SyncOtherPath` 暂存并恢复 `prev_side_s`（`app.at:12612-12618` 起），单次同步后活动侧再导航 `L2` 另一侧保持 `L`（测试通过）。拖放采用显式抓取→方向/意图提示条→点目标落点→Esc/取消等价手势；`ClearSelFilter` Esc 链在模态/菜单/地址编辑之后、`ResetFilters` 之前处理 `drag_active`（`app.at:5136-5155`），`CancelDrag` 清 `drag_src_paths` 并 toast 未写盘；`DropOnLeft`/`DropOnRight` 拒绝空路径/`search_mode`/`load_error`（`:13576-13628`）并走同一 `StartJob`→`impl_copy`/`impl_move` 保护。`test_ac05_drag_cancel_no_write_and_move_drop_direction_protected` 实测复制/移动标签方向、Esc（程序化 `ClearSelFilter`）取消零写盘、随后移动落盘与哈希一致。测试通过 `mc.msg` 直接调 handler 而非真点提示条按钮，但按钮 `onclick: .DropOnLeft/.DropOnRight` 绑定静态核对存在（`app.at:1001,2000` 等）。 |
| AC-06（review） | 已由本独立评审执行并记录（含 F-01 阻断结论） | 在精确 `9b76bcf` 上亲自重跑正式套件并做定向代码/探针核对：反向传输（正式 R→L copy/move + 补充「L→R→L 焦点切换后 R→L 移动」4.759s 探针）、目标变更（`xfer_target_dir` 固定、`fixed_target` 局部捕获、X 未收到文件及 N-3 同步边界）、失败保源（同名部分失败、ACL 拒写、跨卷拒绝、同路径/自嵌哈希实测），分清 ACE 实测与 A2R 纯函数/未真窗边界。发现 AC-01 比例调整真窗未生效的阻断缺陷 F-01。 |
| AC-07（merge） | 留归 merge（本次 review 不提前执行、不作为 review 阻断） | T-07 归档到 `docs/plans/archive/`、修正计划/布局稿互链（`explorer-layout.md:3` 现有 `../plans/012-explorer-layout.md` 归档前链接已指向非 archive 路径，需一并核对）、路线 C 链接更新、远端提交与 AutoOS 组合指针核对及 AutoOS 台账登记。frontmatter 与归档追溯见 §6。 |

## 4. 阻断 Finding（F-01）

### F-01（阻断）AC-01「比例可调」未生效：`w-[N%]` 动态样式在 ACE 包面双栏行容器中不改变左右渲染宽度，正式测试未覆盖比例变化断言

- **ID / 严重度**：F-01 / major（AC-01 明文子项「比例可调」与 README 使用承诺未兑现；非数据破坏，但属本版必交布局能力在实测车道失效，且正式测试以纯函数和布尔开关代理了真实比例变化）
- **违反的判据/合同**：
  - `docs/plans/013-dual-pane.md` §5.1「拖动分隔条调整宽度」、§7 **AC-01**「比例可调」、§8 T-01；
  - `README.md:53` 承诺「移动鼠标实时按比例调整（30%–70%）」。
- **受影响代码路径（本仓）**：
  - `src/front/app.at:13294-13296`：`SplitMove(x, y)` 仅在 `split_dragging` 时计算 `.left_pct = split_ratio_pct(x)`；随后 `src/front/app.at:13345-13346`（及 `FocusPaneRight`/`Pane*` 等众多 handler 尾部，如 `10799-10800`）写 `.l_frame_style = "w-[" + .left_pct.str() + "%] ..."`、`.r_frame_style = "w-[" + (100-left_pct) + "%] ..."`。
  - 视图绑定：`src/front/app.at:1486` `mouse-area (coords: "1000x600", onmousemove: .SplitMove, onmouseleave: .SplitLeave ...)` 包住左右两栏行；`l_frame_style` 用于左栏 `col`（如 `:1490`）、`r_frame_style` 用于右栏 `col`（`:1988`）。
  - 测试缺口：`tests/test_dual_pane.py:789-793` 只断言初始 `left_pct == 50` 及 `SplitToggle`/`SplitLeave` 切换 `split_dragging` 布尔位，从未断言 `left_pct` 改变或左右栏宽度改变；纯探针 `plan013_pure_probe.at:59-61` 只测了纯函数 `split_ratio_pct(10/650/950)` 返回 30/65/70（该纯函数本身正确）。
- **宿主侧机制事实（只读定位，未改框架）**：
  - `auto-ui-compiler/src/style/class.rs:1401-1405` 把 `w-[30%]` 解析为 `StyleClass::WidthPercent(30.0)`；`auto-ui-runtime/src/ui/style_iced_adapter.rs:809-811` 映射为 `IcedSize::Percent`；`style_widgets.rs:2110-2112` / `iced/renderer/devtools.rs:628` 转成 `Length::FillPortion(percent_fill_units(v))`（`percent_fill_units` 定义于 `devtools.rs:613`，注释明确其「浮层三段装配」前提）。
  - 实测在本包面双栏行布局中，该百分比路径未产生比例宽度；而像素宽 `w-[900px]` 帧与 `w-full`（`Length::Fill`）均能产生明确不同的像素宽度（正控见下）。
- **可复现命令与输入**（评审员已实际执行并落盘；脚本只写 `review-evidence/`，截图自动移出仓库 `tmp/` 并清理空目录）：
  - 环境：cwd=`D:/autostack/auto-explorer`，`HEAD=9b76bcf`，debug 工具 SHA-256 `3b63eeac…7df4b`，主缓存 `formal-main-cache` `cache_ready=True`。
  - 命令：`python -B D:/autostack/plan-artifacts/plan-013/review-evidence/replay_ratio_f01.py`
  - 结果 JSON：`D:/autostack/plan-artifacts/plan-013/review-evidence/f01-converged-results.json`；各场景收敛 PNG 与逐帧 PNG（`*_frame_N.png`）同目录保存。
  - 协议：启动真窗（逻辑 1200×800，物理 PNG 2400×1600，2x DPI）→ `ToggleDualPane` 打开双栏 → 每档用 `fixture_state({"left_pct": pct}, event="FocusPaneRight")` 让真实 `FocusPaneRight` handler 尾部按 `.left_pct` 重算 `l_frame_style`/`r_frame_style` → `autoui_state` 确认模型 `left_pct==pct` 且 `l_frame_style` 含 `w-[{pct}%]` → **连续截图直到相邻两张 PNG 的 SHA-256 完全相同**（排除交换链在途帧滞后），取该收敛帧在垂直中部 `y=0.45H` 处扫描颜色段测宽。
- **期望 vs 实际（本次收敛帧实测值）**：

| 场景 | 实测模型状态（截图前与过程中一致） | 期望左右栏宽比例 | 收敛帧实测水平几何（物理 px，宽 2400） | 判定 |
|---|---|---|---|---|
| `dual_left_pct_50` | `left_pct=50`，`l_frame_style` 含 `w-[50%]` | 约 50 : 50 | 侧栏 `0..351`；左栏 `354..1368`（**1015px**）；分隔条 `1369..1384`（16px）；右栏 `1385..2399`（**1015px**） | 50% 基线成立 |
| `dual_left_pct_65` | `left_pct=65`，`l_frame_style` 含 `w-[65%]` | 左栏约扩至双栏区的 65% | 左栏 `354..1368`（**1015px**）；分隔条仍在 `1369..1384`；右栏 `1385..2399`（**1015px**） | **不符合期望：分隔条位置与宽度完全未变** |
| `dual_left_pct_30` | `left_pct=30`，`l_frame_style` 含 `w-[30%]` | 左栏约缩至双栏区的 30% | 左栏 `354..1368`（**1015px**）；分隔条仍在 `1369..1384`；右栏 `1385..2399`（**1015px**） | **不符合期望：分隔条位置与宽度完全未变** |
| 几何正控 `single_panel_positive_control` | 真实 `ToggleDualPane` 收起为单栏 `dual_on=false`，`l_frame_style="w-full..."` | 面板横向占满双栏可用宽 | 单栏 `354..2399`（**2046px**），左右分界消失（同样连续两帧哈希收敛） | 证明截图测量与动态宽度布局本身敏感有效 |

  补充正控旁证：在探针中捕获到 `w-[900px]` 的渲染帧（`review-evidence/ratio_px_900_300.png` 与 `drain_px900_0.png`）左栏水平段宽为 **1800 物理 px**（=900 逻辑 px），进一步证明像素宽度类与像素测量方法均能区分宽度变化；唯独 `w-[N%]` 比例宽度在本双栏行容器中不产生比例变化。
- **关联测试/缓存边界（供修复时一并处理）**：
  - `SplitMove` 未包含在体外预热集合内（`prepare_caches` 只从测试源码正则提取 `mc.msg("...")` 名，`tests/test_dual_pane.py:347-348`；正式测试从未调用 `SplitMove`）。评审探针首次触发时在 `diag-split2.log` 观察到 `[ace-lazy] COMPILE ... msg=SplitMove`（3049ms）及随后的参数拒绝：
    `entry argument #0 has kind i32, param slot type 3 — admission violation`（整数参数）和 `kind str`（`650.0` 浮点经 `autoui_fixture` 字符串解析成 Str）。
  - 根因是 `auto-ui-runtime/src/ui/ace_node_desktop.rs:8836-8853`（`apply_mcp_fixture`）解析事件括号参数仅识别 bool、`i32` 和字符串字面量，不构造 float；因此 `SplitMove(float,float)` 不能靠现有 `mc.msg_args` 驱动。产品真窗下 `mouse-area onmousemove` 由 `widgets/pointer.rs:57-65` 传原生 `(x, y)` float 坐标，静态链路可通；但本轮会话锁屏（`LockApp` 全屏持有前台）无法对遮挡窗口做真实光标拖动实测。修复后若要补 `SplitMove` 动态用例，需确保该 handler 体外预热（避免首次真实拖动懒编译）并使用宿主可达的坐标输入通道或像素宽度级断言（且每次新增/修改用例含清理 ≤10s、零懒编译）。
- **最小修复方向与 closing oracle**（有界 work 修复，不需改 AC 文本）：
  1. 将左右栏比例宽度改为在本车道实测能改变渲染宽度的机制：例如按双栏容器实际像素宽计算像素类 `w-[Npx]`（若宿主提供容器宽度或窗口宽推导，注意扣除侧栏/预览宽并处理窗口缩放），或采用经本车道实测验证生效的宽度份额/分数类机制；同步更新所有生成 `l_frame_style`/`r_frame_style` 的位置（当前散布于 `SplitMove`、`RefreshView`、`FocusPane*`、`Pane*` 等众多尾部，建议收敛为单一 helper 或统一函数生成，避免漏改某一处仍写 `w-[N%]`）。保持 `left_pct`（或比例事实源）30–70 边界与收起单栏 `w-full` 不变。
  2. 将 `SplitMove` 纳入体外 `--prepare` 预热清单，并验证预热后冷会话不触发 `[ace-lazy] COMPILE`。
  3. 强化正式测试 `test_ac01_independent_nav_sort_filter_view_selection_history`（或同套件内 ≤10s 用例）的比例断言：不仅断言 `left_pct` 从 50 变化（如变为 65/30），还须用宿主可观测的渲染几何证据（或经核实的 VNode 宽度/收敛截图像素宽差）证明左栏像素宽随比例实际变化、两侧比例大致符合；不能只用 `split_ratio_pct` 纯函数或 `split_dragging` 布尔位。若 `SplitMove(float,float)` 仍无法经 fixture 驱动，须明确测试的是 handler 样式链路还是真实指针路径，不得把只改 `left_pct` 标为拖动手势已测。
  4. 修复提交 C2 后，由独立复审在新冻结提交上重跑 `review_ratio_f01.py`（或等价收敛几何 oracle，确认 30/50/65 三档左栏像素宽单调且差异显著）+ 受影响专项用例，并重跑正式套件 `python -B tests/test_dual_pane.py -v` 验证 22 pass + 1 skip（或解锁后物理例真实结果）、全部执行例 ≤10s、`lazy_compiles=0`、`cache_ready` 源绑定有效，再复审关闭 F-01。

## 5. 非阻断观察项与已声明边界裁定

### N-1（非阻断，但须在解锁后物理车道运行前修复）跳过的物理 SendInput 用例存在确定性坐标提取缺陷

- 位置：`tests/test_dual_pane.py:1697-1706`（`root_w = next(n["rect"][2] for n in by_vid.values() if n["rect"] and n["rect"][2] > 100)` 及 `click_vid` 正则解析 `@rect(x,y,w,h)`）。
- 证据：`aura_model`（`:1575-1596`）的正则仅把 `@rect(...)` 填入 `rect`，而在本包面车道的 `autoui_snapshot`（`include_bounds: True`）实测 662 行输出中**没有任何 `@rect`**（`mcp_server.rs:5406-5416` 只在 `ComputedNodeLite.bounds` 非空时输出，包面该字段为 None）。评审员实测对本会话 `autoui_select_rect` 传全窗 `{x:0,y:0,w:1200,h:800}` 返回 `{"rect":[0,0,1200,800],"nodes":[]}`，`layout_bounds` 也为空。
- 影响推断：一旦会话解锁，`test_ac01_ac02_real_tab_click_sendinput_physical` 在物理 Tab（`:1693-1695`）通过后执行到 `:1698` 的 `next(...)` 将直接抛 `StopIteration`（即使越过该行，`click_vid` 的 `@rect` 正则也找不到匹配）。当前锁屏下该路径在 `:1673-1674` 提前 `skipTest`，所以正式套件未暴露它。
- 裁定：**不单独作为本次额外阻断**（物理车道本身按 ROADMAP 锁屏规则记为待测，且 AC-02 主真窗输入通道已另例通过）；但修复轮若只改 F-01 也建议顺手把坐标来源改为本车道实测非空的接口/几何来源（或在无 `@rect` 时具名失败并写明宿主不支持，而不是通用正则），否则解锁后待测项仍不可执行。

### N-2（非阻断）「ABA/乱序过期回包」用例实际是串行导航，未观测 `stale_dropped_total` 或乱序注入

- 位置：`tests/test_dual_pane.py:1316-1345`；Plan §6 写「模拟提交后 R→X、A→B→A 乱序回包」。
- 实际：用例对 L 依次同步调用 `mc.msg("NavTo", B)`、`A`、`C`（也不是 A→B→A，而是 B→A→C），再对 R 调 `NavTo(B)`；每次 `autoui_fixture` 走 `apply_package_fixture`（`ace_node_desktop.rs:6344-6365`），串行返回后才发下一次，未构造并发在途请求，也未读取或断言 `stale_dropped_total > 0`。
- 静态核对：`NavTo` 在 `fs_list(target_path).wait` 前后确有 `req_seq` 递增、局部 `nav_tok`/`nav_pid` 捕获与 `panel_id == nav_pid && req_seq == nav_tok` 条件及 `stale_dropped_total` 递增（`app.at:4110-4112,4273-4274,4413-4415`），且尾部只按当前 `active_side` 写回镜像，跨槽串写防护逻辑合理。AC-01 其余状态隔离实测充分，故列为非阻断 oracle 强度观察：建议 work 在修复 F-01 时要么补真正延迟/并发回包并断言 `stale_dropped_total` 或错误实现红控，要么把测试名与 Plan §6/报告措辞收窄为实际覆盖的「快速连续跨侧导航无串写」，不宣称模拟了乱序 ABA。

### N-3（非阻断，已声明窗口特性）ACE 非 VM `StartJob` 同步完成全部批次，提交后干扰测试实际在任务完成后注入

- 代码事实：`StartJob` 非 VM 分支（`app.at:8115-8181`）在单次 handler 内同步循环执行所有 ≤80 项分块 `fs_transfer_batch(...).wait`，完成全部批次并置 `job_last_status`/`cross_busy=false` 后才返回；`autoui_fixture` 的 `applied` 又在 handler/worker 完成后才回 ACK（异步 `InFlight` 分支除外）。因此 `test_ac03_fixed_target_survives_focus_nav_and_collapse_x_untouched`（`tests/test_dual_pane.py:1080-1094`）中的 `FocusPaneRight`/`NavTo X`/收起展开都发生在 `CopyToOtherPane` 已落盘完成之后（测试先等文件出现在 R 才发后续动作的顺序虽允许交错，但 MCP 调用本身在 `CopyToOtherPane` 返回后才发出）。
- 裁定：跨 `.wait` 的局部 `fixed_target` 捕获与 `job_queue` 快照在代码上确实固定了目标，同步模型下也不存在任务中途被其他 UI handler 改写 `xfer_target_dir` 再用于本批次的窗口，AC-03 核心「发往 R、X 不得收到文件」由代码与落盘结果支持，判为通过；但「在任务执行中途切换焦点/导航/收起面板」未在本车道动态竞态验证，记为直接证据边界（测试名与 SPEC 文字略强，建议后续顺手在注释/规范注明 ACE 批执行同步完成）。PM 若要求异步可中断后台任务，属于 PLAN-016 后台任务范围而非本计划。

### N-4（非阻断，直接 vs 间接证据划分）500/501 与 VM/A2R 纯函数探针

- 500/501：
  - **直接证明**：`test_ac04_batch_501_refused_and_500_boundary_allowed` 用 `fixture_state` 注入标量 `sel_count=501/500`（`l_sel_count` 同步改 501/500，但 `sel_paths` 未真放 501 项）触发 `CopyToOtherPane` 真实 `if .sel_count > 500` 分支（`app.at:12409-12412`）：501 实测 `job_last_status="rejected_over_500"`、toast 含 `500` 与 `501`、目标目录 0 文件、源文件保留；500 通过 guard 并传输当前焦点项 1 个。`test_ac04_batch_500_real_chunked_transfer_all_land` 用 `src/front/plan013_batch_probe.at` 对后端 `fs_transfer_batch` 按 ≤80 项分块真实传输 500 个文件并核对 `done=500 failed=0`、磁盘 500 文件与抽样内容。
  - **未直接证明**：产品 `CopyToOtherPane`→`StartJob` 用真实 500 条 `sel_paths` 构建 500 项 `job_queue` 并在产品 handler 内跑完 80 项分块循环（`plan013_batch_probe.at:40-56` 复刻了同样的分块循环而非调用产品 `StartJob`；`StartJob` 自身 `job_queue.len()>500` 分支 `:8080` 也未被直接触发）。考虑真实 500 项 UI 选择与队列构建在 AutoVM 解释器下的步数/时间预算和单例 10s 硬门，SPEC:467 已明确披露「标量 fixture 注入 + 批量探针」分工，裁定接受该边界、不阻断；merge 与报告中须按此精度表述，不能把 500 例写成「UI 全选 500 项端到端通过」。
  - 另注：README:63 的「前端 500/501 分界」措辞比 SPEC:467 略简，建议 merge 顺手对齐为「前端 `sel_count` 501/500 分支边界」。
- VM/A2R 冲突路由：
  - `plan013_pure_probe.at` 直接 import 产品 `components.fs_util` 的 `conflict_decision` 与 `keepboth_candidate` 验证 7 类路由与 `a (2).txt`/`a (12).txt`/`.env (2)` 候选名，本次实测通过（2.359s，lazy=0）。
  - `PasteLoop`/`PasteOne`/`PasteConflictResolve`（`app.at:5566-5795`）静态核对：路由 `reject_same`/`reject_inside` 先于 `ask` 弹窗；`skip` 只增 `paste_skipped` 和 `skip:` 结果项、不动磁盘；`keepboth` 循环找未占用 `cand`；`overwrite` 对 copy 调 `fs.copy_recursive`、对 cut 调 `fs.rename` 并做 `try/catch` 与 `file.exists` 核对计 `paste_failed`。
  - 极边缘小缺口（非阻断）：`PasteOne` 在 `keepboth` 2..100 候选全部被占时（`:5629-5633`）只 toast 并 `return`，未递增 `paste_failed` 也未追加 `fail:` 结果行，随后 `PasteLoop` 仍会推进 `paste_i`（`PasteConflictResolve` 也会推进），汇总计数会少计这一项。仅作代码观察记录。
  - Linux ARM64 A2R 真窗跳过/保留两者/覆盖落盘与跳过保源哈希**未实测**，不计为 A2R 通过（见 §5(b)）。

### N-5（非阻断文档精度问题，建议修复/merge 顺手处理）

1. `SPEC.md:463` 写「预热 **93** 个 handler」，但 `prepare_receipt.json` 与 Plan §9 均为 **`warmed_unique_messages: 92`**（92 个）。
2. `SPEC.md:368` 写 `CopyToOther`/`MoveToOther`（代码 `msg` 中无此二名，实际为 `CopyToOtherPane`/`MoveToOtherPane` 及带侧参数的 `PaneCrossCopy`/`PaneCrossMove`）；`SPEC.md:378-381` 标题「ACE 单次往返批执行」易误解为整批一次 HTTP 往返，后文 `:398-405` 才说明按 80 项分多次 `.wait`——建议标题改为「ACE 后端批量端点执行（前端按 80 项分块、每块单次往返）」。
3. `SPEC.md:115-116` 写「`input_focused` 或菜单/弹层打开时快捷键与 `DeleteSel` 守卫直接返回」：`DeleteSel`（`app.at:5858-5861`）自身仅守卫 `input_focused` 与 `more_open`（较基线仅 `more_open` 已有增强）；模态键盘由框架 popover 捕获、地址文本输入由控件消费按键。五个跨栏/切栏快捷键 handler（`PaneTabKey`/`SwitchPaneKey`/`SwapPanesKey`/`CopyOtherKey`/`MoveOtherKey`）确有完整守卫，建议把 SPEC 句中的 `DeleteSel` 守卫条件单列写准。
4. `tests/test_dual_pane.py` 顶部 docstring `:10` 写「scenario state is never injected」，与用例实际用 `fixture_state` 注入 `locate_download_*`（`:865-871`）和 `sel_count`（`:1300,1309`）不符（SPEC §6 已诚实披露注入，docstring 过时）。
5. `README.md:49` 写 Esc「优先关弹层」：对 `alert-dialog` 模态，物理 Esc 被框架 popover 捕获而不关闭（PLAN-012 F-01 已证，SPEC:320/§3 与 `explorer-layout.md:176` 已披露走「取消」钮）。`ClearSelFilter` 程序化调用确实先关模态分支（`app.at:5137-5145`），建议 README 该行注明「非模态弹层物理 Esc 优先关闭；模态用取消钮」，避免用户按物理 Esc 关模态时预期落空。
6. `docs/design/explorer-layout.md:3` 关联链接仍写 `../plans/012-explorer-layout.md`（该文件已在 `archive/` 下，基线 `f01a231` 时即如此），merge 归档 PLAN-013 时须按归档后相对路径一并核对计划互链。

### 已声明宿主/平台/范围边界的裁定（为何不作额外 contract blocker）

**(a) 物理 Win32 `SendInput` 锁屏跳过**：
- 本次独立核实前台进程为 `LockApp`（PID 7796），未尝试绕过锁屏、未注入系统输入；正式结果记 `skipped=1` 且本文不计入通过。
- `docs/ROADMAP.md:31`（用户 2026-12-22 验证范围裁定）明确写：「会占用前台、抢焦点或注入系统输入的用例，仅在不影响用户的空闲时段运行。没有合适环境时写明待测项，不把未测项记为通过。」Plan §6 r2 与 SPEC §6（`:471-473`）、README:63 均按此合同写明锁屏跳过规则。因此锁屏导致的未执行属于**有明确合同依据的待测项边界**，不构成本次 `needs_fix` 的理由；真正阻断本次结论的是独立发现的 F-01。
- 锁屏前探针证据定性：`probe/real_ev.json` 与 `probe/real4_ev.json` 均 `errors=[]`、`source_path="app::app"`（ACE 包组件通用标记），其非 Tick 消息与内部 log 串（`TabS`、`RowLeft`、`FocusSearch`/`FocusS`、`CtrlMBind`、`CtrlDBind`、`CtrlU`、`SetQ`、`BlurSearch`）核对自 `probe/pane_probe.at`（该文件第 6、17、21–22、52–68、119 行定义了同名 handler 与 `input` 焦点绑定），脚本 `run_real.py`/`run_real4.py` 也确实用 `SetCursorPos` + Win32 `SendInput`（`run_real.py:38-43,89`）对真实 HWND 注入。故它们是**宿主物理输入能力证据**（证明 `bind` 原始键名 Tab/Ctrl+M/Ctrl+D/Ctrl+U、输入 focus/blur、`SetQ` 在该宿主物理事件下可达），**不是产品 `app.at` 双栏切换落盘的端到端实测**。产品窗口上的输入覆盖由本次通过的 `test_ac01_ac02_real_window_keyboard_click_input_and_modal_lane`（宿主 `key_bindings` Tab 通道 + VNode `on_click` press + 模态 Tab）承担。两者相加，在 ROADMAP 允许锁屏待测的前提下足以支撑 AC-02 判定（附带 N-1 待修项与 merge 台账如实登记物理产品用例未执行）。

**(b) Linux ARM64 A2R 真窗三选未执行**：
- AC-04 文本含「A2R 分测跳过、保留两者与明确覆盖…跳过…保留源和旧目标」，而本机无 Linux A2R 发射工具与就绪包；`docs/specs/spark-file-operations.md:83-90` 如实记录 WSL 无 Linux `auto-ui-tool`/A2R 就绪包、Windows `AUTO_UI_ENGINE=a2r` 已被工具退役（PLAN §9/工作记录另记 Windows A2R 尝试超时），并列出后续具备环境后按 `tests/a2r_window_flow.py` 私有 Xvfb 补测的清单。
- 本复审**不把 A2R 真窗标为通过**：已直接证明的是生产纯函数 `conflict_decision`/`keepboth_candidate` 路由值，已静态核对的是 `PasteLoop`/`PasteOne` 分支结构，未实测的是 A2R 真窗内联 `fs.copy_recursive`/`fs.rename` 三选落盘与哈希。AC-06 原文要求「分清 ACE 与 A2R 结果，记录复核证据与缺口」，且 `docs/reviews/plan-012.md` §5(c) 已就同机 Linux A2R 未执行形成「已披露平台覆盖边界、merge 台账登记而非阻断」的仓库先例。
- 据此裁定：将 A2R 真窗三选列为**环境受限的明确未闭环平台边界**（记录缺口、merge 必须在 AutoOS 台账登记且不得冒称通过，后续在具备 Linux A2R 环境处补测），不作为本轮 F-01 之外的独立阻断项。**但若交付负责人解释 AC-04 的 A2R 落盘为本版不可豁免硬门，则应改判走 `needs_replan`/`blocked` 待有 Linux A2R 环境的机器执行或正式调整 AC-04 措辞，不能靠纯函数探针直接标 AC-04 A2R 全项通过。** 本文选择按 AC-06「记录证据与缺口」与仓库既有先例处理。

**(c) Vue `fpack` 生成阻断**：为既有 `EXPLORER-010-VUE`（`source.module-missing: module fpack::fp_download_list: unknown module back.api`，见 `docs/reports/plan-011.md` 与 `plan-012.md` 已独立复现）。Plan §6 未把 Vue 运行列入本轮测试命令，§7 AC-01..06 未将 Vue 实测列为硬门；Plan §3/§5 的「Vue 保持等价交互并暴露能力边界」已在 `README.md:54` 与 `docs/DESIGN.md:518-522` 如实披露该阻断、未冒称通过。接受为既有基线阻断披露，不阻断本次 review 结论；merge 台账须继续登记。

**(d) 拖放与分隔条手势适配**：宿主包面 `mouse-area` 不支持 `onmouseup`/`on_release`、滚动组件无像素滚动绑定等事实已在 Plan §9 work 回执、SPEC:157-161、README:53 如实披露；AC-05 关心的是拖放可取消、方向明确与同一组保护，这些功能合同在等价手势 handler 下已验证（F-01 是比例宽度未生效的产品实现缺陷，不属于「宿主缺事件所以换手势」的合理适配范围）。

**(e) 全套 Explorer 回归移交**：`docs/ROADMAP.md:21-38` 与 Plan §6 r2 明确规定单项复审/合并不重跑其他计划套件，七项（PLAN-011..017）全部归档后再执行一次全功能回归，不作为本计划复审/合并前置。本次遵守该范围，未跑旧套件，不将未跑项计为通过。

## 6. 冻结文档增量、frontmatter 与交付文件一致性

- C1 `03a42ad` 相对 `f01a231` 共改 11 个文件：`README.md`、`SPEC.md`、`docs/DESIGN.md`、`docs/specs/spark-file-operations.md`、`src/back/api.at`、`src/back/api.ts`、`src/front/app.at`、`src/front/components/fs_util.at`、新增 `src/front/plan013_batch_probe.at` 与 `src/front/plan013_pure_probe.at`、新增 `tests/test_dual_pane.py`。`03a42ad..9b76bcf` 仅改 `docs/plans/013-dual-pane.md`。未触碰 `vendor/` 或其他计划测试。
- 探针夹具位置：`plan013_pure_probe.at` 与 `plan013_batch_probe.at` 放在 `src/front/` 同级以便 `use components.fs_util` / `use back.api` 解析；纯探针零 I/O，批量探针只调产品 `fs_transfer_batch`；两者通过各自独立缓存（`formal-probe-cache`、`formal-batch-cache`）预热，缓存 `cache_ready` 本次实测为真。正式套件测试体未改动或调用 `--prepare`。
- `src/back/api.ts` 新增 `FsOpResult`、`TransferBatchResult` 接口与 `fs_transfer_batch(dst_dir, items_json)`（POST `/api/fs/transfer-batch`，JSON body `{dst_dir, items_json}`），与 `src/back/api.at:492-518` 的 `TransferBatchResult { done, failed, results: []FsOpResult }` 和参数名/路径一致。`api.at` 的 `impl_copy`/`impl_move`/`impl_transfer_batch` 为 thin `#[api]` 委托，守卫顺序符合 SD-02（见 AC-04）。
- 设计/接口回写：`docs/DESIGN.md` §3.1（`:111-162`）对 `active_side` 工作字段、`l_*`/`r_*` 镜像、`panel_id`/`active_pane_id`、收起槽交换、`nav_tok`/`nav_pid` 与 `stale_dropped_total`、`ReloadActiveKeep`、`locate_side` 的描述与代码结构一致；代码中出现的 `ToggleDualPane` 内联初始化/收起交换（未另设 `EnsureDualRightInit`/`modal_side` 等陈旧名）与 SPEC 描述相符；`refresh_pending_task` 块、`ReloadActiveKeep` 均为 v3 实际名称，未发现 SPEC/DESIGN/README 残留 `LNavTo`/`modal_side`/`EnsureDualRightInit`/`RefreshAffectedPanes` 等旧名（仅 §6 N-5 所列的少量计数/别名/守卫措辞小误差）。
- 冻结规范增量与 frontmatter：
  - Plan frontmatter `supersedes_spec_components: []`、`new_spec_components: []`、`touched_goals: []` 与已归档 `docs/plans/archive/012-explorer-layout.md` 的 `[]` 惯例一致；仓库无 `specs.json` 写入，SD-01/SD-02 以直接编辑 `SPEC.md`、`spark-file-operations.md`、`DESIGN.md`、`README.md` 的方式交付，符合本仓约定。
  - SD-01 核对的槽位/身份/定位/预览/防串写模型描述与代码一致，但 AC-01 的「比例可调」在实现与 README:53 使用承诺上不成立（F-01），修复后 SD-01/README 相关表述才与实测闭环（当前 `SPEC.md` 未直接写 `left_pct` 30–70 数值，README:53 写了 30%–70%，故 README 需随修复实测复核）。
  - SD-02（`SPEC.md` §4 与 `spark-file-operations.md` §3/§4/§6）除 N-5 所列别名/标题措辞外，目标固定、80 项分块、500 上限、同路径/自嵌先于冲突、跨卷拒绝、逐项 `ok:`/`fail:` 结果与 Tick 精确刷新均与 `app.at`/`api.at` 相符；A2R 实测边界在 `spark-file-operations.md` §6（`:77-90`）与 SPEC:391-397 有诚实区分。
- 进度/任务核对：Plan 当前 `status: execution_done`、`plan_revision: 2`、`current_step: 5`、`total_steps: 5`，T-01–T-05 已勾，T-06（review）与 T-07（merge）未勾——与「work 任务完成、review 尚未通过」一致。`current_step: 5` 在 `needs_fix` 后应保持不变（T-01–T-05 成果存在，T-06 未完成），不得提前勾 T-06 或置 `reviewed`。

## 7. 结论与交给父代理的 Plan 状态/回执建议

本次终审在精确冻结提交 `9b76bcf4758ac8494de93038854a63d6b3f675d0` 上独立完成基线/哈希核验、三缓存 `cache_ready` 核验、无外部构建与预算门静态追踪、正式套件全量重跑（22 pass + 1 锁屏跳过，执行例 2.358877–7.831180s 均 ≤10s，全部 `lazy_compiles=0`）以及定向代码审读与收敛帧几何探针。AC-02/AC-03/AC-05 与 ACE 侧 AC-04 在已披露边界内有充分代码与实测支持；但 AC-01 明文子项「比例可调」被收敛截图实证在本车道未生效（`w-[30%]`/`w-[50%]`/`w-[65%]` 渲染宽度恒等），构成阻断 finding F-01。因此最终结论为 **outcome: `needs_fix`**，Plan 不应进入 `reviewed`。

- **建议的 Plan frontmatter 迁移（由父代理/共享计划账本负责人执行，本评审员不改 Plan）**：
  - `status: executing`（回到有界修复态，与 `plan-012.md` 首轮 `needs_fix` 后迁移惯例一致）；
  - `plan_revision: 2` 保持不变（常规缺陷修复，不改 AC/范围合同）；
  - `current_step: 5` 保持不变（T-01–T-05 已完成，T-06 仍未完成）；T-01–T-05 保持勾选，T-06、T-07 保持未勾；
  - 在 §9 追加下方 review 回执行并附链接（注意 Plan 位于 `docs/plans/` 时相对链接为 `../reviews/plan-013.md`）。
- **建议追加的 Plan §9 短回执原文**（供父代理直接使用）：

```text
- 2026-12-22 · stage: review · PLAN-013 r2 · outcome: needs_fix · reviewed_commit `9b76bcf4758ac8494de93038854a63d6b3f675d0`（代码 C1 `03a42ad`；work 基线 `f01a2310`、起点 `c99c246`）· baseline 复核一致 · affected: AC-01 / SD-01（阻断 F-01：`w-[N%]` 比例宽在 ACE 包面双栏未改变渲染宽度，30/50/65 收敛帧均 1015px，AC-01「比例可调」未兑现；`tests/test_dual_pane.py:789-793` 仅测初值与布尔开关）；非阻断记录 N-1（锁屏跳过物理例 `@rect`/`root_w` 隐患）、N-2（ABA/乱序弱断言）、N-3（ACE 同步 `StartJob` 提交后干扰窗口窄）、N-4（500/501 标量注入与批量探针直接/间接边界、VM `keepboth` 99 冲突漏计边缘）、N-5（93/92 计数、`CopyToOther` 别名、`DeleteSel` 守卫措辞、docstring 与 README Esc 措辞）· AC-06 已独立复核并分清 ACE 实测 / A2R 纯函数与真窗缺口（物理 SendInput 因 LockApp 锁屏 skipped=1 未计入通过；22 pass 执行例 2.359–7.831s 均 ≤10s、全部 lazy=0；A2R 真窗三选未测列入平台缺口，Vue fpack 既有阻断与七项后全套回归按合同保留）· next: work 在 `main` 有界修复 F-01（改用实测有效的比例宽度机制、体外预热 `SplitMove`、补比例与渲染宽变化断言并顺手处理 N-1/N-5 文档精度项）后冻结新候选，交独立复审做 F-01 收敛几何复验与正式套件重验，通过后再置 `reviewed` 进入 merge · 详见 [plan-013 终审](../reviews/plan-013.md)。
```

- **Merge-owned pending closeout gates（留归后续 review 通过后的 T-07 / merge，不得提前关闭）**：
  1. 归档 `docs/plans/013-dual-pane.md` 到 `docs/plans/archive/` 并修正归档后的互链（含 `explorer-layout.md:3` 计划链接与本 Review 链接相对层级）、更新 `docs/ROADMAP.md` C 项复审/报告链接（AC-07）。
  2. 核对远端提交与 AutoOS 组合指针；在 AutoOS 台账如实登记未闭环边界：①锁屏未执行的产品物理 `SendInput` 用例（及解锁前须修 N-1 坐标来源）与锁屏前 `pane_probe.at` 仅为宿主能力探针的证据等级；②Linux ARM64 A2R 三选真窗落盘未实测（纯函数与代码分支核对范围如上）；③Vue `fpack` 既有阻断；④500/501 标量 fixture 与批量探针的直接/间接边界；⑤PLAN-011..017 七项全部归档后的单次 Explorer 全功能回归尚未到触发时点。
