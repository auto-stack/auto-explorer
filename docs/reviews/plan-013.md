# PLAN-013 r2 · 双文件面板与跨面板操作终审

- Plan / revision：`PLAN-013` / r2（`docs/plans/013-dual-pane.md`，`plan_revision: 2`）
- review_scope: final
- outcome: **pass（Round 3）**（第 2 轮阻断项 F-02 与非默认窗宽/窄窗收纳已闭环；正式套件 23 pass + 1 默认 opt-in 关闭跳过、全部执行例 ≤10s、全部 `lazy_compiles=0`。第 1、2 轮 `needs_fix` 记录分别完整保留于第 1–7 节与 §8）
- reviewer: 独立终审子代理（三轮均未参与本计划设计与实现；评审全程未修改任何实现、测试、fixture、SPEC、README、DESIGN 或 Plan 文件，未执行任何改变工作树的 git 命令，未触碰外部进程；仓库内唯一写入文件为本文档；Round 3 仓库外证据写入 `D:/autostack/plan-artifacts/plan-013/review-evidence/round3/`）
- reviewed_commit: `7df0f69929df8c46096d8f7f296ff5310ff7d038`（Round 3 绑定被审候选，post-rebase；F-02 修复实现提交 C5 `a4eef469f185bfff6128a5a87c5e125fef4d7366`。历史 `reviewed_commit`：Round 2 `9370a8bc4ac62b398d999fad4d4eb995b25a762d`（pre-rebase，终审 `needs_fix`）、Round 1 `9b76bcf4758ac8494de93038854a63d6b3f675d0`（pre-rebase，终审 `needs_fix`）；post-rebase 等价候选分别为 `0be00ba` 与 `96b5c43`，详见 §9 rebase 核对）
- plan_revision: r2（主检出 `D:/autostack/auto-explorer/docs/plans/013-dual-pane.md`）
- base / rebase 基线：rebase 前项目起点 `c99c24677e06e34b899113e3564ba85c832dabf6`、work 初始基线 `f01a2310`；21:47 外部 `git pull --rebase --autostash` 后当前上游基点 `33bdf18296315be3d0d2a1b2cd06fae21ba5a5a9`（本地 `origin/main` 同为该提交，PLAN-018 计划文档），`33bdf18..HEAD` 8 个提交全部为 PLAN-013；Round 3 经核 `a4eef46..7df0f69` 仅改 `docs/plans/013-dual-pane.md`
- worktree / branch：`D:/autostack/auto-explorer`，分支 `main`；Round 3 进入、测试前后与收尾均实测 HEAD=`7df0f69929df8c46096d8f7f296ff5310ff7d038`、`git status --short` 干净（写入本文档前为空，写入后仅本文档 modified）
- [计划文件](../plans/archive/013-dual-pane.md)（合并归档后由 merge 负责将归档内链接与路线链接同步至 `archive/` 路径）

> 阅读指引：第 1–7 节为第 1 轮（pre-rebase 候选 `9b76bcf4758ac8494de93038854a63d6b3f675d0`，outcome `needs_fix`）的原始独立终审记录；§8 为第 2 轮（pre-rebase 候选 `9370a8bc4ac62b398d999fad4d4eb995b25a762d`，outcome `needs_fix`）的原始独立复验记录；两者正文均原样保留供追溯。当前有效结论与 Round 3 closure 证据见文末 **§9 第 3 轮修复后聚焦复验（Round 3）**。下表为 Round 3（rebase 后）最新实测指纹；Round 1/2 各文件哈希见对应轮次顶部记录与 git 历史。

| 文件 / 工具（Round 3 实测） | SHA-256 |
|---|---|
| `src/front/app.at` | `309f12ae7e423b5ad3b63930884fcf0f7bf9be8ce15f99b0dde43ddeef7abef2` |
| `src/back/api.at` | `d985c400daabbc20c4c20874e411cb9d95adadde47887f917aa2dd8247de164d` |
| `src/front/components/fs_util.at` | `a07e004e592aed2b498641e5e6cd7891a61fc24217a67b5c42c329b84027a0c7` |
| `tests/test_dual_pane.py` | `18f74a8d68a89a26b1746eee4b6db36f0fafc923dd5fcf2e921b9a6a590ba6f7` |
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

## 8. 第 2 轮修复后聚焦复验（Round 2）

- **复验身份与范围**：与第 1 轮同一独立终审子代理（两轮均未参与本计划设计/实现，修复代码由父代理安排的 work 方实施）；遵循 `auto-plan-review` 与 `plan-012.md` 多轮惯例，§1–§7 首轮原文原样保留，本节给出 Round 2 有效结论。
- **冻结基线与提交链**：`HEAD=9370a8bc4ac62b398d999fad4d4eb995b25a762d`（`9370a8b`），分支 `main`，worktree `D:/autostack/auto-explorer`。链路为 `9b76bcf`（首轮被审）→ `f459b2b`（首轮 Review 文档提交）→ `34338617997ce0410c2431370193e406418e77c5`（C3 修复实现）→ `9370a8b`（C3 之上的计划文档提交）。实测 `git diff --name-only 3433861..9370a8b` 仅 `docs/plans/013-dual-pane.md`；C3 提交本身仅改 5 个文件（`README.md`、`SPEC.md`、`docs/DESIGN.md`、`src/front/app.at`、`tests/test_dual_pane.py`）。开始与结束 `git status --short` 均空（写入本文档前/仅本文档更新后无其他改动），四个源文件与工具 SHA-256 复测与顶部 Round 2 指纹表完全一致，未改任何代码/测试/规范/Plan 文件，未做任何 git 变更命令。
- **工具身份**：`D:\autostack\auto-ui\target\debug\auto-ui-tool.exe`（debug）SHA-256 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`，与 Round 1 完全相同。
- **Plan 当前状态（评审员未触碰）**：`docs/plans/013-dual-pane.md` frontmatter 实测为 `status: execution_done`、`plan_revision: 2`、`current_step: 5`、`total_steps: 5`，T-01–T-05 勾选，T-06/T-07 未勾；§9 已含首轮 `needs_fix` 回执与 work 修复完成回执（自记修复预算累计 1/3）。

### 8.1 机器占用、`cache_ready` 与预热/懒编译证据

- **机器占用（本次优于首轮）**：跑前（`2026-12-22 21:06:55`）与跑后（`21:08:52`）PowerShell CIM 快照（`review-evidence/round2/run-r2-pre-occupancy.json`、`run-r2-post-summary.json`、`occupancy-before-r2.json`）显示：
  - **cargo/rustc/nextest/link 编译进程为 0**（首轮存在的外部 `rustc` A2R 编译已不在）。本次无需长等编译结束，只做了占用快照记录，未等待外部任务完成或终止任何进程。
  - 仍存在的外部任务：PID `22048`（`m5_document_safety.py`）、PID `26184`（`python -B -m unittest tests/test_dsh_087_mcp_resources.py`）两个其他仓库 Python 测试进程，以及另一 worktree（`edit-034`）的 `auto-ui-tool --internal-vm-exec` 实例（跑前 PID `42424`/`42036`，跑后其所属方自行重启为 PID `25800`/`29360`——本评审未触碰其进程生命周期）。与本套件缓存目录、临时目录及动态 loopback 端口隔离；本套件由评审员单进程、单实例串行运行。
- **`cache_ready` 实测（未重跑 `--prepare`）**：跑前 `python -B` 调用 `test_dual_pane.cache_ready` 三项均 `True`（三函数合计内部计时 `elapsed_s=0.1048s`），跑后复查三项仍全部 `True`。
- **work 既有预热回执（区分既有证据与本次实测）**：`prepare_receipt.json`（已备份至 `review-evidence/round2/prepare_receipt.from-work-r2.json`）记录 `prepare_wall_s=612.435`、三缓存 `cache_ready` 全 true、三项 lazy zero 全 true、`warmed_unique_messages=93`、工具哈希一致；首轮 N-5 的 `SPEC` 计数与回执不一致现已一致（`SPEC.md:475` 与回执均为 `93`）。跑前已把 work 当时的 `test_dual_pane_timings.json` 备份至 `review-evidence/round2/timings-from-work-before-r2.json`。
- **`SplitMove` 预热与缓存落盘核实**：`warm_defs` 新增 `("SplitMove unit warm", "SplitMove", ("w", 0), ...)`（`tests/test_dual_pane.py:427-428`），利用 admission 前完成懒单元编译的机制。既有预热日志直接证实：`warm-pass-1-log.txt:99` 在显式 `--prepare` 内出现一次 `[ace-lazy] COMPILE ... msg=SplitMove`（体外准备阶段允许），`warm-pass-2-log.txt:47` 已为 `[ace-lazy] CACHE-HIT ... msg=SplitMove units=5 ms=10`（同一行后的 admission 拒绝不影响懒单元缓存命中）。work 最新正式日志 `formal-run-r1fix4.log`（`Ran 24 tests in 115.345s`、`OK (skipped=1)`）与本次评审自跑正式日志中均无 `SplitMove` 或其他 handler 懒编译。work 该组数据仅作既有证据引用，下面以本次评审自跑结果为准。

### 8.2 本次评审实际运行的命令与模块耗时表

1. 基线/哈希/差异核验（只读 git 与 `sha256sum`）：结果见 §8 开头，全部符合预期。
2. `cache_ready` 只读核验与机器占用 CIM 快照：三项 `True`，编译进程 0。
3. 正式套件一次：`python -B tests/test_dual_pane.py -v`（cwd=`D:\autostack\auto-explorer`，冻结 `9370a8b`），stdout/stderr 合并写 `review-evidence/round2/review-suite-run-r2.log`，外层 `time.perf_counter()` 计时，结果另存 `run-r2-post-summary.json` 与 `timings-review-run-r2.json`。
   - 结果：`rc=0`，`Ran 24 tests in 116.806s`，`OK (skipped=1)`；外层墙钟 **116.997s**。
   - 计数：**23 例通过、1 例显式跳过（不计通过）、0 失败**。跳过例仍为 `test_ac01_ac02_real_tab_click_sendinput_physical`，`skipped=True`，原因 `'Windows session locked (LockApp/LogonUI owns foreground); physical Win32 SendInput lane not executed'`；本次核查前台进程仍为 `LockApp`。
   - 23 个执行例墙钟 **1.365126s–7.558729s**，全部 `<=10.000s`；全部 24 例 `lazy_compiles=0`。
   - 新用例 `test_ac01_split_ratio_rendered_width_oracle` 本次实测 **7.558729s**（Pass，`lazy_compiles=0`），stdout `RATIO_GEOM` 打印：30% `L_w=618 R_w=1428`（style `w-[301px]`），50% `L_w=1022 R_w=1024`（style `w-[503px]`），65% `L_w=1322 R_w=724`（style `w-[653px]`）。
4. Round 2 收敛帧独立几何探针：`python -B D:/autostack/plan-artifacts/plan-013/review-evidence/round2/replay_ratio_r2.py`（只写 `review-evidence/round2/`，自动把工具截图移出仓库 `tmp/` 并清理空目录）。单脚本顺序跑 3 个独立会话（1200×800、1600×900、800×700），外层总墙钟 **27.880s**（多会话多截图脚本整体耗时，非单一正式测试用例；各会话内每档收敛到相邻两帧 SHA-256 相等）。结果 JSON `r2-converged-ratio-results.json` 与各帧 PNG 均在 `round2/`；三个会话 `lazy_compiles` 均为 **0**。其中非默认窗宽与窄窗两组属于为验证 SPEC 明文声明（`AUTO_VM_WINDOW` 初始宽）与窄栏适配而做的定向扩展核对，不是事后增设的无关要求。

| 测试模块 / 实际范围 | 结果与执行/排除计数 | 准备/构建(s) | 发现(s) | 测试(s) | 清理(s) | 总墙钟(s) |
|---|---|---|---|---|---|---|
| `tests/test_dual_pane.py` 全量 24 例：`python -B tests/test_dual_pane.py -v`（cwd=`D:\autostack\auto-explorer`，`9370a8b`，debug 工具 `3b63eeac…`） | 23 通过 / 1 跳过（物理 `SendInput` 锁屏未执行，不计通过）/ 0 失败；无筛选排除 | 复用体外预热（本次未跑 `--prepare`）；`cache_ready` 三函数内部 0.1048s | 未单独拆时（启动/导入/发现/teardown/退出合计残余 0.191s） | 116.806（unittest `Ran 24 tests in 116.806s`） | 未单独拆时（会话关闭与临时目录删除含于各例 `wall_s`；`tearDownModule` 写 JSON 在残余内） | 116.997（外层实测；与 unittest 差 0.191s） |

### 8.3 全部 24 例逐例实测表（本次评审自跑，含 setUp 至清理到预算门）

| 用例方法名（本次按执行顺序） | 行为与判定器摘要 | 实测墙钟(s) | lazy_compiles | 结果 / ≤10s 门 |
|---|---|---|---|---|
| `test_ac01_rapid_nav_and_cross_pane_no_stale_writes` | 逐次等待落定的快速跨侧导航无串写（已收窄命名） | 5.684706 | 0 | Pass（≤10s） |
| `test_ac05_drag_cancel_no_write_and_move_drop_direction_protected` | 拖放方向/意图标签、取消零写盘、移动落盘保护 | 5.463423 | 0 | Pass（≤10s） |
| `test_ac05_swap_preserves_identity_and_single_sync_not_linked` | 交换保持身份/选择随槽、单次路径同步不联动 | 5.418343 | 0 | Pass（≤10s） |
| `test_pure_path_guard_and_conflict_routing_functions` | 纯路径/冲突决策/保留两者/比例纯函数值 | 1.365126 | 0 | Pass（≤10s） |
| `test_ac01_ac02_real_tab_click_sendinput_physical` | 物理 Win32 SendInput 车道（锁屏跳过未执行） | 0.004209 | 0 | **跳过（不计通过）**，`skipped=True` |
| `test_ac01_ac02_real_window_keyboard_click_input_and_modal_lane` | 宿主 `autoui_keyboard` Tab、VNode `press`、模态 Tab | 5.224027 | 0 | Pass（≤10s） |
| `test_ac01_collapse_reopen_scene_identity_and_scroll_anchor` | 收起保留活动侧身份、再展开恢复两侧现场/锚点 | 5.106480 | 0 | Pass（≤10s） |
| `test_ac01_independent_nav_sort_filter_view_selection_history` | 路径/历史/排序/筛选/视图/选择独立与分隔布尔 | 5.519986 | 0 | Pass（≤10s） |
| `test_ac01_split_ratio_rendered_width_oracle`（本轮新增） | `left_pct` 30/50/65 经 `FocusPaneLeft` 像素样式重算后截图像素宽单调与比例近似 | 7.558729 | 0 | Pass（≤10s） |
| `test_ac02_download_locate_targets_trigger_side` | 下载定位落到触发侧 `locate_side` 并聚焦 | 4.812039 | 0 | Pass（≤10s） |
| `test_ac02_preview_and_favorite_follow_active_pane` | 预览来源/路径随活动侧、收藏切换 | 5.126986 | 0 | Pass（≤10s） |
| `test_ac02_input_modal_and_multimodal_shortcut_guards` | 搜索输入/模态下跨栏与切栏快捷键守卫 | 6.419508 | 0 | Pass（≤10s） |
| `test_ac03_cross_copy_l_to_r_and_clipboard_isolation` | L→R 复制落盘且剪贴板字段不变 | 5.158011 | 0 | Pass（≤10s） |
| `test_ac03_cross_copy_r_to_l_direction` | R→L 反向复制落盘 | 4.778404 | 0 | Pass（≤10s） |
| `test_ac03_cross_move_l_to_r_lands` | L→R 移动落盘且源移除 | 5.138141 | 0 | Pass（≤10s） |
| `test_ac03_cross_move_r_to_l_lands` | R→L 反向移动落盘且源移除 | 4.291706 | 0 | Pass（≤10s） |
| `test_ac03_fixed_target_survives_focus_nav_and_collapse_x_untouched` | 目标固定落 R、后续焦点/导航/收起后 X 无文件 | 5.373737 | 0 | Pass（≤10s） |
| `test_ac03_same_dir_refresh_once_and_filters_kept` | 两侧同目录 `dir_load_seq` 各 +1 且筛选/排序保留 | 6.218941 | 0 | Pass（≤10s） |
| `test_ac04_ace_conflict_refuse_partial_item_evidence` | ACE 同名拒绝、部分失败 `ok:`/`fail:` 与哈希保源 | 5.897579 | 0 | Pass（≤10s） |
| `test_ac04_acl_write_denied_preserves_source_and_old_target` | ACL 拒写移动失败、源与旧目标哈希不变 | 4.934132 | 0 | Pass（≤10s） |
| `test_ac04_batch_500_real_chunked_transfer_all_land` | 批量探针分块 500 项全落盘、done/failed 对账 | 2.777255 | 0 | Pass（≤10s） |
| `test_ac04_batch_501_refused_and_500_boundary_allowed` | 标量 `sel_count` 501 拒绝/500 放行分支 | 4.531944 | 0 | Pass（≤10s） |
| `test_ac04_cross_volume_move_refused_keeps_source` | C:→D: 跨卷移动拒绝保源 | 4.540485 | 0 | Pass（≤10s） |
| `test_ac04_same_path_and_inside_source_before_conflict` | 同路径/自嵌先于同名冲突拦截、源哈希不变 | 5.458583 | 0 | Pass（≤10s） |

### 8.4 F-01（原 1200 比例宽度缺陷）独立 closure 验证

- **原判据在 1200×800 测试车道已闭环**：
  - 模型/代码改动核实：`app.at` 中 48 处 `left_px` 计算块经脚本比对 **48 份文本完全一致（distinct=1）**，双栏分支均为左栏 `w-[<left_px>px]` + 右栏 `w-full`，单栏分支均为左栏 `w-full`；全文件 `l_frame_style =`/`r_frame_style =` 赋值共 192 行（48×4），已用正则扫描确认**无任何残留 `%]` 或 `hidden` 的帧样式赋值**，原 `hidden md:flex` 导致的宽度覆盖已消除。`l_vis`/`r_vis` 均为纯 `flex`。
  - 本次收敛帧复验（`replay_ratio_r2.py`，每档连续截图至相邻两帧 SHA-256 相等，均第 2 张即收敛）：

| 场景（窗 1200×800） | 模型 `left_pct` / `win_w_logical` | 模型 `l_frame_style` 宽度类 | 收敛帧左段宽 `lw`（含 16px 分隔条，同正式测试口径）/ 右段宽 `rw`（物理 px） | `lw/(lw+rw)` 与期望偏差 | 收敛帧 SHA-256（与相邻帧完全相同） |
|---|---|---|---|---|---|
| `dual_left_pct_30` | 30 / 1200 | `w-[301px]` | 618 / 1428（边界 `l_left=354, r_left=972`） | 0.3021（+0.0021） | `4d94d04e910a2bde21cc284bd0c03f19005e49823f5ec67bda4c1296b7ad6724` |
| `dual_left_pct_50` | 50 / 1200 | `w-[503px]` | 1022 / 1024（`l_left=354, r_left=1376`） | 0.4995（−0.0005） | `e3e28ca285544895426a960370a82b495b868b9184075dfd7df14a35aac17631` |
| `dual_left_pct_65` | 65 / 1200 | `w-[653px]` | 1322 / 724（`l_left=354, r_left=1676`） | 0.6461（−0.0039） | `37c7facdfed76f51d18896ef0352ae9bc0505e1e1480b04b13cf8f3b21ec0e43` |
| 几何正控（单栏） | `dual_on=false` / `w-full` | `w-full` | 单一面板段 `354..2399` 宽 **2046px**（无双栏分界） | 单栏满宽 | `048c2eb9199cf23ed79c5ee5422a6cc4847495cb51c0daae47fe4be99fedbde5` |

  - 三档双栏收敛帧 SHA-256 **互不相同**，左栏像素宽严格单调递增 `618 < 1022 < 1322`（差值 704px 以上，`w65-w30=704 > 300`），且像素宽度类本身精确生效（模型 `301/503/653` 逻辑像素 → 左栏内容列实测 `602/1006/1306` 物理像素，恰为 2x DPI 一一对应）。因此首轮 F-01「比例宽完全不随 `left_pct` 改变」在正式测试目标窗口 1200×800 下确认 **Closed**；`SplitMove` 懒单元也已在体外预热缓存（第 2 趟 `CACHE-HIT`），正式运行懒编译为 0。
- **正式新用例 oracle 质量核对**：`test_ac01_split_ratio_rendered_width_oracle` 的像素段算法（过滤 ≥40px 色段，取 `runs[0]` 右边 +2 为左栏起点、`runs[-1]` 起点为右栏起点）在实测三段色带（侧栏、左栏内容列、右栏内容列，16px 分隔条因 <40 被正确滤掉）下计算自洽，断言 `w30<w50<w65`、`w65-w30>300` 及 `approx` 比例偏差 `delta=0.06` 均能捕获原 `w-[N%]` 等宽故障（原故障三档 `lw` 全为 1015 左右，会在 `assertLess(w30, w50)` 直接失败——具红控区分力）。非阻断小注：其 `settled_runs` 用固定 `sleep(0.35)` 后单张截图而非哈希收敛循环，本次实测三张均捕获正确帧且耗时 7.559s 留有余量；后续若再动该测试可顺手补精确 `w-[{left_px}px]` 字符串断言以进一步防瞬时帧波动。

### 8.5 本轮新增/残余阻断 Finding（F-02）

首轮 F-01 在 1200 目标窗闭环后，本轮对修复代码与 SPEC 声明的交叉核对发现：**SPEC 写入的 `win_w_logical` 初始窗口宽解析并未实现，且非默认初始窗口比例严重失真、窄窗右栏被挤压；同时 SPEC/DESIGN/Plan 回执反复引用的单点函数 `chrome_assign` 在代码中不存在。** 这属于 C3 修复本身引入的实现/规范不一致与非默认窗口功能缺陷，不属于已披露边界（SPEC 恰恰宣称这些行为已实现），故 Round 2 结论不能给 `pass`。

#### F-02（阻断，第 2 轮）

- **ID / 严重度**：F-02 / major（AC-01 / SD-01：非默认 `AUTO_VM_WINDOW` 初始宽下比例偏离目标且 SPEC 明文实现声明失实；窄窗右栏被挤压至远低于布局稿下限；无数据破坏）
- **违反的判据/合同**：
  - `SPEC.md:162-165`（SD-01 本轮新增段）原文：「因此 `chrome_assign` 在双栏开启时统一计算…`win_w_logical` 在 `Init` 从 `AUTO_VM_WINDOW` 解析初始窗口逻辑宽，缺省回退 1200」；`SPEC.md:481`「由真实 `FocusPaneLeft` handler 尾部 `chrome_assign` 重算」；`docs/DESIGN.md:370-371`「栏宽样式统一由 `chrome_assign` 生成」；work §9 回执与测试注释（`tests/test_dual_pane.py:808`）同称 `chrome_assign` 单点/尾部生成。
  - `SPEC.md:184-186` 本轮把窄窗 `<md` 原「非活动侧经 `hidden md:flex` 收纳、槽位状态保留，可切换当前单显侧」改为「两侧槽位容器均用纯 `flex` 并列…窄屏下右栏以 `w-full` 自适应吸收剩余宽度」，与布局稿 `docs/design/explorer-layout.md` 窄屏单活动侧/最小面板宽约定（PLAN-012 评审确认的 L2 单侧面板 ≥380px、`<760` 单活动侧）及实际可用性冲突。
  - AC-01「比例可调」与 Plan §5.1 面板宽度比例语义：在非默认初始窗口宽（如 `AUTO_VM_WINDOW=1600x900`）下，`left_pct=65` 不应渲染成约 49% 左占比。
- **代码事实与精确路径（只读核实）**：
  - `src/front/app.at:523`：`var win_w_logical int = 1200`。全文 `win_w_logical` 共 **193** 次出现 = 1 次声明 + 48 个内联块 × 4 次只读引用（`>=1280`、`>=1024`、`>=768`、`avail_w` 各一次）；正则 `win_w_logical\s*=[^=]` 匹配 **0 次**赋值，`AUTO_VM_WINDOW` 在 `app.at` 中出现 **0 次**。`Init` 中没有任何解析 `AUTO_VM_WINDOW` 的代码（work 回执与 SPEC 所称的 `Init` 解析 + try/catch 回退实际未落入 C3 代码）。
  - `chrome_assign` 在 `src/front/app.at` 中出现 **0 次**（无该函数、方法或消息符号）；实际为散布在各 handler 尾部的 **48 份同构内联块**（当前 48 份文本经脚本逐字比对完全一致，暂未产生内容分叉，但无单点抽象且文档把其写成单一函数名）。
  - 各内联块公式（以 3555-3574 为代表）：按 `.win_w_logical`（恒 1200）取 `sb_w`（1200 时 `>=1024` 分支得 `sb_w=176`），`side_w = sb_w+2`（`sidebar_open` 时），`avail_w = win_w_logical - side_w - 16 = 1006`，`left_px = avail_w * left_pct / 100`（30/50/65 → `301/503/653px`）。该 `left_px` 不随真实初始窗口宽变化。
- **可复现输入、命令与实测（全部在 `9370a8b`、锁屏无关、会话内 `lazy_compiles=0` 下实测）**：
  - 复跑命令：`python -B D:/autostack/plan-artifacts/plan-013/review-evidence/round2/replay_ratio_r2.py`（结果 `round2/r2-converged-ratio-results.json`）。
  - 输入方式与 1200 正控完全相同（`fixture_state({"left_pct": pct}, event="FocusPaneLeft")` 驱动真实 handler 尾部重算样式，截屏取相邻两帧 SHA-256 收敛帧；`McpAce` 把 `window` 参数经 `AUTO_VM_WINDOW` 环境变量传给宿主，`tests/test_dual_pane.py:182`）：

| 子场景（`AUTO_VM_WINDOW` 设置） | `left_pct` | 模型实测 `win_w_logical` 与 `l_frame_style` 宽度类 | 收敛帧像素几何（2400/3200/1600 物理宽） | `lw/(lw+rw)` 实测占比 vs 目标比例 | 目视核对 |
|---|---|---|---|---|---|
| `1600x900`（非默认初始窗宽，`l_left=405, r_left=1068`） | 30 | **`win_w_logical=1200`**，`w-[301px]`（与 1200 窗完全相同） | `lw=663`、`rw=2132`（左内容列实测仍约 602 物理 px） | **0.2372 vs 0.30**（偏差 −0.0628） | 左栏明显偏窄于 30% 应有宽 |
| `1600x900`（同上） | 65 | **`win_w_logical=1200`**，`w-[653px]`（与 1200 窗完全相同） | `lw=1367`、`rw=1428`（`l_left=405, r_left=1772`） | **0.4891 vs 0.65**（偏差 −0.1609，远超测试 0.06 容差） | 已目视 `r2_wide1600_65_frame_1.png`：左右栏近似等宽，未见 65:35 差距 |
| `800x700`（窄窗，`left_pct=50`） | 50 | `win_w_logical=1200`，`w-[503px]` | 竖向边框实测在物理 `x=320–321` 与 `x=1328–1343`；左栏逻辑宽约 **503px**、右栏逻辑宽仅 `(1600-1328)/2 ≈` **136px** | 右栏被挤成窄条 | 已目视 `r2_narrow800_50_frame_1.png`：右侧「面板 R P-R」被压成窄条，`此目录为空` 逐两字折行，「复制到左」按钮裁切重叠，方向行与列头挤压溢出 |

- **关联公式细节**：窄窗 800 下实际侧栏右边框在物理 `x=320–321`（即侧栏实际逻辑宽约 **160px**），而内联块因 `win_w_logical` 恒为 1200 错按 `sb_w=176` 扣侧栏——即使只看侧栏扣减也已和真实侧栏宽度不一致。根因除 `win_w_logical` 未初始化外，还包括去掉窄屏收纳后把左栏固定像素宽直接套用到所有窗宽。
- **最小修复方向与 closing oracle**（有界修复，无需改 Plan r2 的 AC 文本；当前 work 自记修复预算 1/3 后本轮再修属预算内）：
  1. **落实 `win_w_logical` 真实初始化**：在 `Init` 按 SPEC 已写的方式从 `Env.get("AUTO_VM_WINDOW")` 截取 `"x"` 前的整数解析赋给 `.win_w_logical`（`try/catch` 失败回退 1200），或改用宿主实测可用的初始窗口逻辑宽来源并同步 SPEC。确保非 1200 初始窗（如 1600×900、1280×800）下 `win_w_logical` 等于真实初始逻辑宽，且 65% 时 `left_px` 按新 `avail_w` 重算。窗口后续手动缩放时右栏 `w-full` 吸收剩余空间的现行策略已在 SPEC 披露，保持该句与实测一致即可。
  2. **修复窄窗挤压并与布局稿/SPEC 对齐**：对窄窗恢复可用的单活动侧模式（采用经本车道实测不会被 `hidden` 宽度优先级干扰的等价收纳样式，例如窄屏分支不给被收纳侧像素宽度或用 `w-0`/布局宽度收起等实测有效方式）或对 `left_px` 做保证右栏最小可用宽的上限夹取（参照布局稿 ≥380 逻辑像素下限，并结合侧栏实际宽度计算 `side_w`）；收敛截图目视确认窄窗下活动面板控件可用、无当前 136px 右栏逐字折行，并把 SPEC:184-186 与 DESIGN 窄窗文字写成实测一致的行为。若 work 决定不在本轮支持窄屏双栏并列，也必须让窄屏回到已验证的单侧显示而非挤压并列。
  3. **校准 `chrome_assign` 文档/代码命名**：要么抽取真实可调用的共享方法（如 `.ChromeAssign()`，抽取后须实测正式用例 `lazy_compiles=0` 与墙钟 ≤10s 不回归），要么把 `SPEC.md:162,481`、`DESIGN.md:370`、测试注释与回执中的「单点 `chrome_assign` 生成」改为准确描述（如「各 handler 尾部同构内联的比例样式块」），不得指向不存在的函数符号。若保留 48 份内联块，后续修复 1、2 时须保证全部 48 份同步更新（可用脚本逐字比对一致作为辅助检查）。
  4. **预算内加强测试而不破 10s 门**：当前 `test_ac01_split_ratio_rendered_width_oracle` 在 1200×800 下耗时 **7.558729s**，余量约 2.44s，**不建议**在该用例尾部直接追加第二个完整窗口会话（易超 10s）。建议改为预算安全的方式验证非默认 `win_w_logical`：例如把该用例窗口设为 `1280x800`（非默认 1200）并在现有会话里断言 `win_w_logical==1280`、精确 `l_frame_style` 像素宽与像素几何，或将 `win_w_logical` 标量断言放进已存在的其他尺寸会话中（仅增加一次 `state` 读取，微秒级），确保所有正式用例含清理仍 `<=10.000s`、`lazy_compiles=0`。
  5. **修复后 closing oracle**：在新冻结候选提交上，(a) 复跑 `python -B D:/autostack/plan-artifacts/plan-013/review-evidence/round2/replay_ratio_r2.py`（或 work 适配新参数的等价收敛脚本），要求 1200 与 1600 两组 30/65 收敛占比均在目标 ±0.06 内、SHA 互异，窄窗 800 目视与像素测量均无挤压窄条；(b) 独立重跑 `python -B tests/test_dual_pane.py -v` 全量套件绿、物理跳过如实记录（若届时仍锁屏）、全部执行例 `<=10s` 且 `lazy_compiles=0`，并复测三缓存 `cache_ready`。

### 8.6 N-1–N-5 与首轮非阻断项处置核对

| 项 | Round 2 状态 | 独立核对依据 |
|---|---|---|
| N-1（跳过物理例 `@rect`/`root_w` 缺陷） | **代码层缺陷 Closed；物理运行本身仍因锁屏待测** | `tests/test_dual_pane.py:1781-1803` 已改用 `GetDpiForWindow` 缩放与 `ClientToScreen` 的 `phys_click_logical`，不再引用 `@rect` 或 `root_w`（原 `StopIteration` 路径消除）。本轮正式运行仍因 `LockApp` 跳过（0.004209s，lazy=0，不计通过）。新写的固定逻辑坐标 `(860,240)`/`(320,240)`/`(235,142)` 静态看落在 1200 窗双栏列表区与搜索区附近，但锁屏下未实际注入验证点击命中点；解锁运行前须实测命中，merge 台账继续记为物理未测。 |
| N-2（ABA/乱序弱断言与命名过强） | **按诚实收窄方式 Closed** | 测试改名为 `test_ac01_rapid_nav_and_cross_pane_no_stale_writes`（`tests/test_dual_pane.py:1397`），每次 `NavTo` 后用 `wait_state` 等路径落定（`:1408-1415`），不再宣称乱序并发回包；work §9 也如实记录 fixture `InFlight` 在途合并边界。本次该例 5.685s 通过。小注：Plan §6 正文仍有「模拟…A→B→A 乱序回包」字样（Plan §6 为冻结计划文本未改），merge 归档台账或报告里引用实际测试名 `rapid_nav` 即可，不把它写成乱序注入证据。 |
| N-3（ACE 同步 `StartJob` 提交后干扰窗口窄） | **维持已披露非阻断边界** | `StartJob` 同步分块执行机制未变（也不需在本计划改成后台异步，PLAN-016 负责后台任务）。固定 `fixed_target` 与落盘对账仍有效，首轮对「干扰在提交返回后注入」的披露继续有效。 |
| N-4（500/501 直接/间接证据与 `keepboth` 全占用边缘） | **披露闭环 + `keepboth` 代码边缘已补** | README:63 已改为「后端 500 项真实分块批量传输探针与前端 `sel_count` 501/500 分支边界」，与 SPEC:479 标量注入披露一致。`PasteOne` 的 2..100 全占用分支（`app.at` 5698-5703 一带）已补 `.paste_failed = .paste_failed + 1` 和 `fail:` 项推送（VM-only 分支，未在 Linux VM 真窗实跑，并入既有 A2R/VM 边界）。500 项产品 `StartJob` 全队列端到端未直接跑仍按首轮精度披露，不作夸大。 |
| N-5（首轮文档精度项） | **原 6 项大部分 Closed（`explorer-layout` 链接按约定留 merge）；C3 新引入的 `chrome_assign`/`win_w_logical`/窄窗文档失实并入 F-02** | 已实测核对：`SPEC` 与回执均为 `93` handler；`SPEC` 改用 `CopyToOtherPane`/`PaneCrossCopy`/`MoveToOtherPane`/`PaneCrossMove` 真名；分块标题改为「按 80 项分块、每块单次往返」；`DeleteSel` 守卫措辞与代码一致（`input_focused`/`more_open`）；测试 docstring 已如实列出三类标量 fixture 注入（`locate_download_*`、`sel_count`、`left_pct`）；README Esc 已注明非模态优先与 `alert-dialog` 走取消钮。`explorer-layout.md:3` 互链仍按安排留 merge 处理。新增的 `chrome_assign`/`win_w_logical` Init 解析失实及窄窗措辞失实见 F-02。 |

### 8.7 AC/SD 结论更新与已披露边界再确认（绑定 `9370a8b`）

- **AC-01**：暂**未通过**（1200 比例闭环已证实，但 F-02 在非默认初始窗比例和窄窗可用性/SD-01 描述上仍有阻断缺口）。其余子项（独立导航/排序/筛选/视图/选择/历史、收起再展开恢复现场与身份、跨侧无串写）在 Round 2 全量套件与代码核对中继续保持通过。N-2 收窄后不再把「乱序在途回包模拟」当作已测项，首轮代码层 `nav_tok`/`nav_pid` 守卫静态核对结论不变。
- **AC-02 / AC-03 / AC-05**：维持首轮结论（在已披露边界内通过）。Round 2 正式重跑相关全部用例均绿、≤10s、零懒编译。
- **AC-04**：ACE 部分维持通过；`keepboth` 全占用计数边缘代码已补；A2R 真窗三选未测与 500/501 直接/间接边界维持首轮精度。
- **AC-06（review）**：本轮已独立在同一候选 `9370a8b` 上复核反向传输（正式四向用例全过）、目标变更、失败保源、比例渲染几何并记录 F-02 新缺口，严格分清 ACE 实测与 A2R 纯函数/未真窗边界。
- **AC-07（merge）**：仍归 merge 负责，不在本轮提前执行或要求 review 代办。
- **已声明边界维持原裁定（不重复阻断、也未被冒称通过）**：
  - 物理 Win32 `SendInput` 因 `LockApp` 锁屏跳过：符合 `docs/ROADMAP.md:31` 与 Plan/SPEC/README 的显式跳过披露，本次结果 `skipped=1` 不计通过。锁屏前 `probe/real_ev.json`、`real4_ev.json` 仍属 `pane_probe.at` 宿主能力探针证据而非产品 `app.at` 端到端实测；产品真窗输入由通过的宿主 `autoui_keyboard`/VNode `press` 用例承担。
  - Linux ARM64 A2R 真窗三选落盘未执行（纯函数 `conflict_decision`/`keepboth_candidate` 已由纯探针直接测过，`PasteLoop`/`PasteOne` 静态核对；本机无 Linux A2R 工具/就绪包）：维持首轮裁定——作为已披露平台缺口留台账并在具备环境处补测，merge 不得写成 A2R 真窗已通过；若交付负责人认定 AC-04 的 A2R 真窗落盘为不可豁免硬门，则需另行走范围/环境决策而非标 pass。
  - 500/501 标量 `sel_count` 注入 + 后端批量探针的直接/间接分工、Vue `fpack` 既有阻断（`EXPLORER-010-VUE`，README/SPEC 已披露未冒称通过）、显式抓取/落点拖放手势适配、以及 PLAN-011..017 七项全部归档后统一一次 Explorer 全套回归，均维持首轮与 ROADMAP 合同下的非阻断边界裁定。

### 8.8 Round 2 结论与 merge 前剩余 gates

- **Round 2 verdict：`outcome: needs_fix`**，`reviewed_commit = 9370a8bc4ac62b398d999fad4d4eb995b25a762d`（绑定 C3 `3433861` 与计划文档 `9370a8b`）。Round 1 的 F-01 在 1200 测试窗已闭环、正式套件 23 pass + 1 skip 全绿且 23 个执行例均 `1.365–7.559s` ≤10s、全部 `lazy_compiles=0`；但 C3 的 `win_w_logical` Init 解析未实现且 SPEC 明文声称已实现、非默认初始窗 `left_pct=65` 实测仅约 49% 左占比、800 窄窗右栏挤压至约 136 逻辑像素（F-02），须再有界修复一轮后再做一次聚焦复验。
- **建议父代理应用的 Plan 变更（评审员不改 Plan）**：frontmatter `status: executing`，保持 `plan_revision: 2`、`current_step: 5`、`total_steps: 5`，T-06/T-07 保持未勾（T-01–T-05 勾选不变）；§9 追加短回执（ready-to-paste 文本见本次交接回复或下方，与第 7 节格式一致）。
- **Merge-owned pending gates（本轮修复与复审通过后才进入；本次不执行）**：同首轮所列 merge 项（归档到 `archive/` 并修正 `explorer-layout.md:3` 等互链、路线链接、远端提交与 AutoOS 组合指针核对），以及台账如实登记：锁屏物理 `SendInput` 产品用例未执行（及解锁前验证 `phys_click_logical` 固定坐标命中）、锁屏前 `pane_probe.at` 仅为宿主能力探针、Linux A2R 真窗三选未测、`rapid_nav` 覆盖范围不含并发乱序注入、500/501 直接/间接证据边界、Vue `fpack` 阻断与七项后全套回归。

## 9. 第 3 轮修复后聚焦复验（Round 3）

- **复验角色与边界**：同一独立终审子代理（三轮均未参与设计或实现，Round 2 的 F-02 finding 由本人独立提出；本轮只按该 finding 与既有合同复验，不复述 work 自述）。全程未改实现/测试/规范/Plan 文件，未运行改变工作树的 git 命令，未触碰外部进程，仓库内只写本文档。额外证据全部位于 `D:/autostack/plan-artifacts/plan-013/review-evidence/round3/`。

### 9.1 冻结基线、rebase 历史核对与源码/工具哈希

- **绑定冻结提交**：`HEAD=7df0f69929df8c46096d8f7f296ff5310ff7d038`（`7df0f69`），分支 `main`，worktree `D:/autostack/auto-explorer`。进入时、正式套件运行前（`22:08:10` 写入 `run-pre-summary.json`）、套件后（`22:10:07` 写入 `run-post-summary.json`）以及探针后均实测 `HEAD` 不变、`git status --short` 为空（本文档写入前；本文档更新后仅本文档 `M`）。
- **rebase 历史核对（如实入账）**：21:47 外部执行 `git pull --rebase --autostash`，把此前本地 PLAN-013 提交重定基到较新的 `origin/main` = `33bdf18296315be3d0d2a1b2cd06fae21ba5a5a9`（提交信息 `docs(plan-018): plan Spark Explorer open and RQ file operations`；本次经本地 `git rev-parse origin/main` 核实本地远端跟踪引用同为 `33bdf18`，本人未运行 fetch/pull）。`git log --oneline 33bdf18..HEAD` 共 **8** 个提交，全部属于 PLAN-013 且顺序为：
  1. `e0a4c2b` `feat(explorer): dual-pane browsing and safe cross-pane transfers (PLAN-013)`（pre-rebase C1 `03a42ad` 的重写等价提交）；
  2. `96b5c43` `docs(plan-013): record work completion and candidate verification`（pre-rebase `9b76bcf` 等价）；
  3. `8eb19d2` `docs(review): record PLAN-013 round-1 final review needs_fix`（第 1 轮 Review 文档提交）；
  4. `01a2cae` `fix(explorer): render split ratio via pixel widths and harden guards (PLAN-013)`（pre-rebase C3 `3433861` 等价）；
  5. `0be00ba` `docs(plan-013): record F-01 bounded repair and re-review candidate`（pre-rebase Round-2 候选 `9370a8b` 等价）；
  6. `64b17dc` `docs(review): record PLAN-013 round-2 needs_fix and root-cause diagnosis`（第 2 轮 Review 文档提交）；
  7. `a4eef469f185bfff6128a5a87c5e125fef4d7366`（**C5**：本轮 F-02 修复实现提交，自身只改 `README.md`、`SPEC.md`、`docs/DESIGN.md`、`src/front/app.at`、`tests/test_dual_pane.py` 5 个文件）；
  8. `7df0f69929df8c46096d8f7f296ff5310ff7d038`（**Round 3 绑定被审候选**，C5 之上的计划文档提交；`a4eef46..7df0f69` 实测仅改 `docs/plans/013-dual-pane.md`）。
  - 历史提交可达性与内容等价验证：pre-rebase `9b76bcf`、`9370a8b`、`03a42ad`、`3433861` 经 `git cat-file -t` 均为 `commit`（对象仍在，refs 未动）；`git diff --stat 9370a8b 0be00ba` 仅差上游 PLAN-018 的 3 个文件（`docs/plans/.next-id`、`docs/plans/018-m35-spark-window-file-operations.md`、`docs/plans/archive/009-m3-explorer-a2r-file-flows.md`），`git diff --stat 3433861 01a2cae -- src tests SPEC.md README.md docs/DESIGN.md` 为空——即 rebase 未改写 PLAN-013 实现/测试/规范内容，前两轮 `needs_fix` 的历史语义有效，但最终绑定结论统一记到 post-rebase `7df0f69929df8c46096d8f7f296ff5310ff7d038`。
- **Round 3 源码与工具 SHA-256**（进入与测试/探针后复测一致）：

| 文件 / 工具 | SHA-256 |
|---|---|
| `src/front/app.at` | `309f12ae7e423b5ad3b63930884fcf0f7bf9be8ce15f99b0dde43ddeef7abef2` |
| `src/back/api.at` | `d985c400daabbc20c4c20874e411cb9d95adadde47887f917aa2dd8247de164d`（与 Round 1/2 未变） |
| `src/front/components/fs_util.at` | `a07e004e592aed2b498641e5e6cd7891a61fc24217a67b5c42c329b84027a0c7`（未变） |
| `tests/test_dual_pane.py` | `18f74a8d68a89a26b1746eee4b6db36f0fafc923dd5fcf2e921b9a6a590ba6f7` |
| 工具 `D:\autostack\auto-ui\target\debug\auto-ui-tool.exe`（debug） | `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`（未变） |

- **Plan 当前状态（评审员未触碰）**：`status: execution_done`（work 交接态）、`plan_revision: 2`、`current_step: 5`、`total_steps: 5`，T-01–T-05 勾选、T-06/T-07 未勾。

### 9.2 机器占用、桌面会话/DPI 与缓存核验

- **桌面会话事实（与第 1、2 轮锁屏期不同）**：本轮用户已在桌面活动。进入快照 `machine-occupancy-entry.txt`（`2026-12-22 22:07:32`）记录前台进程为 **`Antigravity`（PID 46148）**；探针后复核前台为 **`Kimi Code`（PID 4652）**。会话处于解锁且用户活跃状态——依据 `docs/ROADMAP.md:31`（前台抢占/输入注入用例只在不影响用户的空闲时段运行），本次**严格不设置** `PLAN013_RUN_PHYSICAL_SENDINPUT`（实测进程环境变量不存在），物理 `SendInput` 用例在第一个环境门控检查即干净跳过，未起子进程、未抢用户前台、未注入任何键鼠。
- **物理车道默认 opt-in 与此前解锁/DPI 背景说明**：C5 把物理用例改为双重门控（`tests/test_dual_pane.py:1773-1775`：先查 `os.environ.get("PLAN013_RUN_PHYSICAL_SENDINPUT") != "1"` → `skipTest` 并注明不计通过，再查 `lock_screen_active()` 锁屏跳过）。此前 work 窗口期会话从锁屏短暂解锁过渡时伴随显示器 DPI 从 200% 变为 125% 及一次物理车道抖动；改为默认 opt-in 门控可避免日常 `-v` 在用户活跃桌面抢焦点或触发系统输入。本次正式运行的跳过原因原文为默认关闭原因（因环境门控在锁屏检查之前）：`'physical Win32 SendInput opt-in lane disabled by default (set PLAN013_RUN_PHYSICAL_SENDINPUT=1 in an unlocked idle session); not counted as pass'`，JSON `skipped=True`，**本文不计入通过**。
- **DPI 变化与实测依据**：本轮不再假设固定 2x DPI，一律从截图 PNG 实际尺寸计算比例：`1400x900` 逻辑窗对应 PNG **1750×1125**、`1600x900` 对应 **2000×1125**、`1200x800` 对应 **1500×1000**、`800x700` 对应 **1000×875**——当前显示器均为 **1.25x（125%）DPI**。像素物理宽与模型逻辑像素宽的换算均按此实际比例核对（例如正式新用例 `RATIO_GEOM` 左栏内容列 434/724/940 物理 px 除以 1.25 = 347.2/579.2/752 逻辑 px，与模型 `w-[347px]`/`w-[579px]`/`w-[752px]` 精确吻合）。物理跳过用例内部点击坐标用 `GetDpiForWindow(hwnd)/96.0` 计算缩放（`tests/test_dual_pane.py:1802`），逻辑上对 125%/200% DPI 均自适应，但物理实测本身未在本轮运行。
- **机器占用快照**：`machine-occupancy-entry.txt` 与 `machine-occupancy-run.txt`（含跑前/跑后 CIM 进程列表）显示全程 **cargo/rustc/nextest/link 编译进程为 0**。存在的外部进程：PID `25964`（`m5_document_safety.py`，属其他仓库任务）和 `edit-034` worktree 的 `auto-ui-tool --internal-vm-exec` 实例（进入时 PID `7228`/`17276`，跑后由其属主自行更换为 `43584`/`49664`——非本评审动作）。本套件用独立缓存、独立临时目录和动态 loopback 端口，单进程串行执行，不干扰用户前台。
- **缓存与体外预热（本次未跑 `--prepare`）**：评审员自测 `cache_ready(APP_ENTRY, CACHE_DIR)`、`cache_ready(PURE_ENTRY, PURE_CACHE_DIR)`、`cache_ready(BATCH_ENTRY, BATCH_CACHE_DIR)` 在跑前（内部合计 0.1073s）与跑后（0.1086s）均全部 **`True`**。work rebase 后重跑的 `prepare_receipt.json`（已备份 `round3/prepare_receipt.from-work-r3.json`）记录 `prepare_wall_s=938.308`、三缓存 ready、三探针 lazy zero 全 true、`warmed_unique_messages=93`、工具 SHA 一致；跑前已把当前 `test_dual_pane_timings.json` 备份到 `round3/timings-from-work-before-r3.json`。测试纪律静态核查保持有效：`setUp` 把 `_sessions=[]`/`_self_skipped=None` 提前到注册 cleanup 与 `cache_ready` 断言之前（缓存缺失报错时清理也不会因未初始化属性出错），LIFO 下 `_budget_gate` 仍最后运行并读取 `close()` 缓存的真实非空日志。

### 9.3 正式套件自跑结果、模块表与全部 24 例逐例计时

正式命令：`python -B tests/test_dual_pane.py -v`（cwd=`D:\autostack\auto-explorer`，`HEAD=7df0f699...`，默认环境未设 `PLAN013_RUN_PHYSICAL_SENDINPUT`）。
- 退出码 `rc=0`：`Ran 24 tests in 127.838s`，`OK (skipped=1)`；外层 `time.perf_counter()` 墙钟 **127.972s**。完整日志 `review-evidence/round3/review-suite-run.log`；逐例计时副本 `timings-review-run.json`。
- 结果：**23 通过 + 1 跳过（默认物理 opt-in 门控未开，未计通过）+ 0 失败**；无筛选排除（排除了物理注入，但那是套件内用例自身显式 skip 而非命令行过滤）。
- 23 个执行例墙钟 **1.372598s–7.203977s**（含 setUp、子进程/会话、断言与清理到预算门），全部 `<=10.000s`；全部 **24 例 `lazy_compiles=0`**。新比例用例 `test_ac01_split_ratio_rendered_width_oracle`（`1400x900` 非默认窗宽）本次实测 **7.203977s** 通过，`win_w_logical==1400` 断言通过。`Ran` 总时长较 Round 2（116.8s）增加约 11s，反映用户活跃桌面与外部后台负载，但单例最高仅 7.204s，10s 余量充足。

| 测试模块 / 实际范围 | 结果与执行/排除计数 | 准备/构建(s) | 发现(s) | 测试(s) | 清理(s) | 总墙钟(s) |
|---|---|---|---|---|---|---|
| `tests/test_dual_pane.py` 全量 24 例：`python -B tests/test_dual_pane.py -v`（cwd=`D:\autostack\auto-explorer`，`7df0f69`，debug 工具 `3b63eeac…`） | 23 通过 / 1 跳过（物理 SendInput 默认 opt-in 关闭，未计通过）/ 0 失败；命令行未过滤排除 | 复用体外预热（本次未跑 `--prepare`）；三缓存 `cache_ready` 内部 0.1073s | 未单独拆时（启动/导入/发现/teardown/退出合计残余 0.134s） | 127.838（unittest `Ran 24 tests in 127.838s`） | 未单独拆时（会话关闭与临时目录清理含于各例 `wall_s`；模块 `tearDownModule` 写 JSON 在残余内） | 127.972（外层实测；与 unittest 差 0.134s） |

全部 24 例逐例表（数值直接取自 `round3/timings-review-run.json`，按日志执行顺序）：

| 用例方法名 | 测试的行为与判定器摘要 | 实测墙钟(s) | lazy_compiles | 结果 / ≤10s 门 |
|---|---|---|---|---|
| `test_ac01_rapid_nav_and_cross_pane_no_stale_writes` | 逐次落定快速跨侧导航无串写（命名已收窄） | 5.967917 | 0 | Pass（≤10s） |
| `test_ac05_drag_cancel_no_write_and_move_drop_direction_protected` | 拖放方向/意图、取消零写盘、移动落盘保护 | 6.106047 | 0 | Pass（≤10s） |
| `test_ac05_swap_preserves_identity_and_single_sync_not_linked` | 交换保持身份/选择随槽、单次同步不联动 | 6.039735 | 0 | Pass（≤10s） |
| `test_pure_path_guard_and_conflict_routing_functions` | 纯路径/冲突决策/保留两者/比例纯函数 | 1.372598 | 0 | Pass（≤10s） |
| `test_ac01_ac02_real_tab_click_sendinput_physical` | 物理 Win32 SendInput（默认 opt-in 关闭，未执行） | 0.003270 | 0 | **跳过（不计通过）**，`skipped=True` 与 opt-in 原因已记录 |
| `test_ac01_ac02_real_window_keyboard_click_input_and_modal_lane` | 宿主 `autoui_keyboard` Tab、VNode `press`、模态 Tab | 6.116283 | 0 | Pass（≤10s） |
| `test_ac01_collapse_reopen_scene_identity_and_scroll_anchor` | 收起保留活动身份、再展开恢复两侧现场/锚点 | 5.715382 | 0 | Pass（≤10s） |
| `test_ac01_independent_nav_sort_filter_view_selection_history` | 独立导航/排序/筛选/视图/选择 + 尾部 `<1024` 窄窗样式断言 | 6.850876 | 0 | Pass（≤10s） |
| `test_ac01_split_ratio_rendered_width_oracle` | 1400×900 非默认窗宽：`win_w_logical==1400`、30/50/65 像素宽几何 | 7.203977 | 0 | Pass（≤10s） |
| `test_ac02_download_locate_targets_trigger_side` | 下载定位落到触发侧 `locate_side` | 5.503392 | 0 | Pass（≤10s） |
| `test_ac02_preview_and_favorite_follow_active_pane` | 预览来源/路径随活动侧、收藏切换 | 5.776938 | 0 | Pass（≤10s） |
| `test_ac02_input_modal_and_multimodal_shortcut_guards` | 搜索输入/模态下跨栏与切栏快捷键守卫 | 7.117959 | 0 | Pass（≤10s） |
| `test_ac03_cross_copy_l_to_r_and_clipboard_isolation` | L→R 复制落盘且剪贴板不变 | 6.231169 | 0 | Pass（≤10s） |
| `test_ac03_cross_copy_r_to_l_direction` | R→L 反向复制落盘 | 5.396999 | 0 | Pass（≤10s） |
| `test_ac03_cross_move_l_to_r_lands` | L→R 移动落盘且源移除 | 5.035348 | 0 | Pass（≤10s） |
| `test_ac03_cross_move_r_to_l_lands` | R→L 反向移动落盘且源移除 | 4.693354 | 0 | Pass（≤10s） |
| `test_ac03_fixed_target_survives_focus_nav_and_collapse_x_untouched` | 固定目标落 R、焦点/导航/收起后 X 无文件 | 5.960568 | 0 | Pass（≤10s） |
| `test_ac03_same_dir_refresh_once_and_filters_kept` | 两侧同目录 `dir_load_seq` 各 +1 且筛选排序保留 | 6.626018 | 0 | Pass（≤10s） |
| `test_ac04_ace_conflict_refuse_partial_item_evidence` | ACE 同名拒绝、逐项 `ok:`/`fail:` 与哈希保源 | 5.205633 | 0 | Pass（≤10s） |
| `test_ac04_acl_write_denied_preserves_source_and_old_target` | ACL 拒写移动失败保源与旧目标哈希 | 5.422046 | 0 | Pass（≤10s） |
| `test_ac04_batch_500_real_chunked_transfer_all_land` | 批量探针 80 项分块 500 项全落盘 | 2.832013 | 0 | Pass（≤10s） |
| `test_ac04_batch_501_refused_and_500_boundary_allowed` | 标量 `sel_count` 501 拒绝/500 放行分支 | 5.020653 | 0 | Pass（≤10s） |
| `test_ac04_cross_volume_move_refused_keeps_source` | C:→D: 跨卷移动拒绝保源 | 5.254646 | 0 | Pass（≤10s） |
| `test_ac04_same_path_and_inside_source_before_conflict` | 同路径/自嵌先于同名冲突拦截且源不变 | 6.380945 | 0 | Pass（≤10s） |

### 9.4 F-02 静态实现与文档一致性核实

1. **`win_w_logical` 的 `Init` 解析已真实落地并在启动时执行**：
   - `src/front/app.at:2775-2788`（`.Init ->` 体内首段）：读取 `Env.get("AUTO_VM_WINDOW")`，含 `"x"` 时 `try` 内 `split("x")` 后取 `parts_ws[0].to_int()`，在 `400..8000` 有效区间内执行 `.win_w_logical = wv`；`catch` 臂执行 `.win_w_logical = 1200`（若值超范围且无异常则保留声明默认值 1200）。全文 `.win_w_logical =` 赋值仅这 2 处（另有声明行 `var win_w_logical int = 1200`）。
   - 不是死代码：生成顺序在 `on_blocks` 渲染前写进了 `Init` 的 handler body。本次 3 个独立真窗会话实测启动后 `autoui_state` 的 `win_w_logical` 分别精确等于传入的 `1600`、`1200`、`800`（等于各自 `AUTO_VM_WINDOW` 宽），直接证明启动解析生效。
2. **内联样式块计数与一致性（自行核实）**：以精确 16 空格缩进的 `if .win_w_logical < 1024 {` 到同级 `}` 提取完整块，共 **N = 49 个块，每块 30 行，`distinct = 1`**（与 work 报告的 49 一致；包含 `.Init` 块——已程序确认 `.Init` handler 切片内同时含 `.win_w_logical < 1024 {` 与 `left_px` 计算段）。
   - 窄窗分支（`win_w_logical < 1024`）：`active_side == "L"` 时 L 为 `w-full ... flex ...`（无 `hidden` 无像素宽）、R 为 `w-full ... hidden ...`；`active_side == "R"` 时镜像翻转。无任何像素宽度类与 `hidden` 冲突。
   - 宽屏分支（`>=1024`）：`sb_w` 默认 176，`win_w_logical >= 1280` 取 224；`side_w = sb_w + 2`（`sidebar_open` 为假时 0）；`avail_w = win_w_logical - side_w - 16`（`<400` 夹为 400）；`left_px = (avail_w * left_pct) / 100`；L `w-[<left_px>px] ... flex ...`、R `w-full ... flex ...`（两侧均无 `hidden`）。
   - 全部 `l_frame_style =`/`r_frame_style =` 赋值行扫描：无 `%]` 残留，宽屏无 `hidden` 覆盖像素宽（`md:flex` 残留为 0）。窄窗 `w-full ... hidden` 的 inactive 侧虽带 `w-full` 但 `hidden` 生效（下节实窗像素与截图验证非活动侧确实完全隐藏）。
3. **文档一致性（无残留虚假声明）**：`chrome_assign` 在 `SPEC.md`、`README.md`、`docs/DESIGN.md`、`tests/test_dual_pane.py` 和 `src/front/app.at` 中均为 **0** 处；文档改为如实描述「各 handler 尾部与 `Init` 的同构内联样式块（生成器模板统一展开为纯赋值，`.at` 内无同名函数符号）」。`SPEC.md:162-174`、`:190-192`、`README.md:53`、`docs/DESIGN.md:370-375` 对 `Init` 解析（含 400..8000 有效范围与异常回退 1200）、宽屏 `>=1024` 像素宽公式（`sb_w` 176/224）、窄窗 `<1024` 活动侧 `w-full` 单显/非活动侧 `hidden`、以及「窗口后续手动缩放按初始 `win_w_logical` 分档与计算像素宽」的描述均与代码逐句一致（手动跨 1024 缩放不自动重分档属已明示披露的边界）。物理 `SendInput` 默认 opt-in 门控及 `PLAN013_RUN_PHYSICAL_SENDINPUT=1` 开启条件在测试 docstring、README:63、SPEC §6 三处措辞一致。
4. **正式测试覆盖与纪律**：
   - `test_ac01_split_ratio_rendered_width_oracle`（`tests/test_dual_pane.py:817-891`）改为在 `1400x900` 会话运行并首先断言 `win_w_logical == 1400`（直接防住 Round-2 的恒 1200 未初始化回归），随后用 `left_pct` fixture + 真实 `FocusPaneLeft` handler 尾部内联块重算样式并做像素几何断言（单调、`w65-w30>300`、比例偏差 `delta=0.06`）。本次实测 7.204s（余量约 2.8s）、零懒编译。
   - 窄窗样式断言放入 `test_ac01_independent_nav_sort_filter_view_selection_history` 尾部（`:795-808`），两次 `fixture_state({"win_w_logical": 800}, ...)` 只花少量消息时间，验证左右切换时活动侧 `w-full` 无 `hidden`、非活动侧含 `hidden`；该例总耗时 6.851s，未破 10s。
   - 非阻断小观察（不阻断）：正式比例用例截图前仍用固定 `sleep(0.35)` 单张截图而非连续 SHA 收敛；本次正式与本人收敛探针结果完全一致（见下节），且 `l_frame_style` 字符串精确含像素宽，建议后续若再触碰该用例可顺手收敛为相邻两帧哈希相等或补精确 `w-[{left_px}px]` 断言。

### 9.5 F-02 收敛几何 closure（评审员独立实测，DPI=1.25x，零懒编译）

复跑脚本：`python -B D:/autostack/plan-artifacts/plan-013/review-evidence/round3/replay_ratio_r3.py`（结果 JSON `round3/r3-converged-results.json` 与全部逐帧 PNG 均在 `round3/`）。脚本内嵌硬断言：`Init` 解析出的 `win_w_logical` 等于目标逻辑宽、每档 `l_frame_style` 精确包含公式计算出的 `w-[<left_px>px]`（任一不符脚本即失败退出，实际运行成功退出）。脚本三个会话（1600、1200、800）全程 MCP 驱动与内部渲染截图，不做 `SetForegroundWindow`/`SendInput`，会话 `lazy_compiles` 均为 **0**。

像素测量公式（与正式用例口径一致并同时给出纯内容列口径）：
- `lw = r_left - l_left`，其中 `l_left = runs[0][0] + runs[0][1] + 2`（侧栏色段右端 +2 得左栏左缘）、`r_left = runs[-1][0]`（最右侧色段即右栏起点，中间 16px 左右的分隔条色段宽度小于 40px 已被滤除）；`rw = W - r_left`；表列 `share = lw/(lw+rw)`（含左段内分隔条的保守口径），另列纯面板内容列宽与 `content_share`（不含分隔条）供对照。逻辑像素宽 = 物理像素宽 ÷ 1.25。

**(a) 非默认宽屏 `AUTO_VM_WINDOW=1600x900`（PNG 2000×1125，`win_w_logical=1600`）**：

| `left_pct` | 模型 `win_w_logical` / `l_frame_style` 宽度类 | 公式期望 `left_px`（avail_w=1600−226−16=1358） | 收敛截图 `lw` / `rw`（物理 px） | `lw/(lw+rw)`（目标 ±0.06） | 纯内容列 `content_l/content_r`（`content_share`） | 收敛帧 SHA-256 |
|---|---|---|---|---|---|---|
| 30 | 1600 / `w-[407px]` | 407（精确命中） | 546 / 1200 | **0.3127**（目标 0.30，偏差 +0.0127，合格） | 509 / 1200（0.2978） | `d345b87b55785e2e26a1f43bf97d08778ec781a3a4c743b4901b5e7c4bc2173a` |
| 50 | 1600 / `w-[679px]` | 679（精确命中） | 886 / 860 | **0.5074**（目标 0.50，偏差 +0.0074，合格） | 849 / 860（0.4968） | `cf381b705e535dfab5deecb675bbf39b6016eb8c35c08b8d457e02e81066731b` |
| 65 | 1600 / `w-[882px]` | 882（精确命中） | 1140 / 606 | **0.6529**（目标 0.65，偏差 +0.0029，合格） | 1103 / 606（0.6454） | `954b81a6ec8e98810761fef4ce32d2c6401b56949959489a0f188678fe3885da` |

- 三档均为第 2 张截图即相邻两帧 SHA-256 相等收敛（`converged_at_index=1`），三个 SHA-256 **互不相同**，左栏物理宽严格单调 `546 < 886 < 1140`；单栏 `w-full` 正控帧 SHA-256 亦不同（`0efd7339dc50dd79740176cb6900eae2deff27bc306e19a5e215269ea810f8f2`）。对比 Round-2 同尺寸 1600 下 65% 仅得 0.4891 的失真，**F-02 的非默认初始窗解析与比例失真部分完全闭合**。
- 复核 Round-2 像素类精确性：逻辑 `left_px=407/679/882` 乘以 1.25 后对应 509/849/1103 物理内容列宽（407×1.25=508.75≈509，679×1.25=848.75≈849，882×1.25=1102.5≈1103），像素类精确生效。

**(b) 宽屏回归 `AUTO_VM_WINDOW=1200x800`（PNG 1500×1000，`win_w_logical=1200`）**：

| `left_pct` | `l_frame_style` 宽度类（期望公式精确一致） | 收敛 `lw/rw`（物理 px） | `lw/(lw+rw)` | 纯内容列宽与 `content_share` | 收敛 SHA-256 前 16 位（完整值见 JSON） |
|---|---|---|---|---|---|
| 30 | `w-[301px]` | 386 / 892 | 0.3020 | 377 / 892（0.2971） | `3e543ec1c51c8bf3` |
| 50 | `w-[503px]` | 638 / 640 | 0.4992 | 629 / 640（0.4957） | `0e0c49484ef59ed8` |
| 65 | `w-[653px]` | 826 / 452 | 0.6463 | 817 / 452（0.6438） | `b225ff86b56138da` |

1200 回归亦三档 SHA 互异且比例在 ±0.06 内（含分隔条口径偏差 ≤0.004），无回归。

**(c) 窄窗 `AUTO_VM_WINDOW=800x700`（PNG 1000×875，`win_w_logical=800` 由 `Init` 真实解析）**：

- 模型样式：`active_side=L` 时 `l_frame_style` 为 `w-full min-w-0 bg-background flex ...`（无 `hidden`、无像素宽），`r_frame_style` 含 `w-full ... hidden`；经真实 `FocusPaneRight` 切到 `active_side=R` 后 L 含 `hidden`、R 为 `w-full ... flex`（无 `hidden`）。
- 干净背景行 `y=0.8H`（`y=700` 物理像素）像素跨度：
  - 活动 L：侧栏色段 `x=0..199`（宽 200 物理 = 160 逻辑 px），**活动面板连续色段 `x=201..989`、宽 789 物理 px（≈631.2 逻辑 px）**，直达窗口右缘（PNG 宽 1000），无右栏窄条。
  - 活动 R：侧栏色段 `x=0..199`（宽 200），**活动面板连续色段 `x=211..999`、宽 789 物理 px（≈631.2 逻辑 px）**，直达窗口右缘，无左栏窄条。
  - 两张收敛 PNG SHA-256 分别为 `0c9e341eb4863d8b73bd65b9b93d42409c21bdae03e00d1862c25884a84df133` 与 `cd722ee2e1b722d1c398ee40d265b711d17239b6a9aa57e8bd8a1408f8d3055d`（互不相同；文件分别为 `r3_narrow800_activeL_frame_1.png` 与 `r3_narrow800_activeR_frame_1.png`）。会话 `lazy_compiles=0`。
- **目视核查（本人用图像工具查看两张原图）**：两张图中活动面板均占满侧栏右侧全部可用宽度，面板徽标（`当前面板 P-L` / `当前面板 P-R`）、地址栏、搜索框、`方向：左 → 右（目标：ratio-work）` / `方向：右 → 左（目标：ratio-work）` 提示条以及「拖放」「复制到右侧/左侧」「移动到右侧/左侧」按钮全部完整清晰、无逐字折行或裁切；非活动面板完全不可见（不再出现 Round-2 约 136 逻辑像素宽的挤压窄条）。切换活动侧后单显内容随之翻转，槽位状态独立。窄窗挤压与收纳缺陷 **Closed**。

### 9.6 N 项与已披露边界最终确认、merge 移交事项

- **N-1..N-5 最终处置汇总**：N-1 代码坐标缺陷已消除（物理坐标注入本身仍未在活跃桌面执行）；N-2 按 `rapid_nav` 收窄命名与逐次落定断言闭环；N-3 为 ACE 同步 `StartJob` 的已声明执行模型边界；N-4 标量 `sel_count` 注入与后端批量探针分工披露一致，VM `keepboth` 全占用计数漏项已补；N-5 首轮与 Round-2 的全部文档不一致项均已闭合（含本轮 `chrome_assign` 与 `win_w_logical` Init 解析声明均与代码/实测一致，`SPEC`/`README`/`DESIGN`/docstring 物理 opt-in 措辞一致；`explorer-layout.md:3` 互链留 merge 归档时处理）。
- **物理 `SendInput` 待测裁定（非阻断、未计通过）**：本轮物理车道默认 opt-in 关闭且用户正在活跃桌面，符合 ROADMAP「真实前台/系统注入用例仅在不影响用户的空闲时段运行」的要求。本次跳过不计通过，产品物理键鼠端到端验证仍是一项明确的**后续空闲窗口待测项**：由操作员在解锁且空闲会话显式设 `PLAN013_RUN_PHYSICAL_SENDINPUT=1` 运行该用例（锁屏时即使设 1 也会跳过），运行后确认 `phys_click_logical` 固定坐标在当期 DPI/布局下命中目标行与搜索框。宿主非物理车道（`autoui_keyboard` Tab + `autoui_action` VNode press）与产品 handler 守卫测试在本次已全过；锁屏前 `pane_probe.at` 的 `real_ev.json`/`real4_ev.json` 仅作宿主物理能力探针证据，不当产品 `app.at` 实测引用。
- **其余已声明边界维持第 1、2 轮裁定（不冒称通过、不额外阻断）**：
  - Linux ARM64 A2R 真窗三选落盘未执行：已由生产纯函数 `conflict_decision`/`keepboth_candidate` 探针直接验证 + `PasteLoop`/`PasteOne` 静态核对覆盖路由与保护逻辑；真窗内联 `fs.copy_recursive`/`fs.rename` 三选落盘与跳过保源哈希仍属环境受限平台缺口，merge 必须在台账如实登记并在具备 Linux A2R 环境处补测，不得写成 A2R 真窗通过。
  - 500/501 直接 vs 间接精度（标量 `sel_count` 分支测试 + 后端 `fs_transfer_batch` 批量探针 500 全落盘；非 UI 500 条 `sel_paths` 经产品 `StartJob` 全队列端到端）与 N-3 ACE 同步 `StartJob` 提交后干扰窗口窄，均已在 SPEC/README/评审记录中如实披露。
  - Plan §6 正文仍留有「模拟…A→B→A 乱序回包」旧表述，而实际用例已收窄并改名为 `test_ac01_rapid_nav_and_cross_pane_no_stale_writes`（Plan §6 为冻结文本未改）——merge/报告引用验证范围时按实际 `rapid_nav` 口径写，不宣称并发乱序注入已测。
  - 窗口手动缩放后按初始 `win_w_logical` 分档和计算 `left_px`（跨 1024 不自动切窄窗档）已在 SPEC 明示，属披露行为。
  - Vue `fpack` 既有生成阻断（`EXPLORER-010-VUE`）未冒称 Vue 实测通过；拖放/分隔条显式手势适配已披露；PLAN-011..017 七项全部归档后统一一次 Explorer 全功能回归按 ROADMAP 合同未到触发时点。
- **merge-owned closeout gates（留归 T-07 / merge 负责人，review 不提前完成）**：
  1. 归档 `docs/plans/013-dual-pane.md` 到 `docs/plans/archive/`，修正归档后 Plan/Review 互链（归档后 Review 链接改为 `../../reviews/plan-013.md` 等正确相对层级），处理 `docs/design/explorer-layout.md:3` 中 `../plans/012-explorer-layout.md` 等旧链接并更新 `docs/ROADMAP.md` C 项链接（AC-07）。
  2. 核对远端提交与 AutoOS 组合指针（含 rebase 后新提交 SHA，不能引用 pre-rebase 旧 SHA 作交付指针）。
  3. 在 AutoOS 台账如实登记上述未闭环/边界项：产品物理 `SendInput` 默认 opt-in 待空闲会话补测（当前未测）、锁屏前探针为 `pane_probe.at` 宿主能力证据、Linux ARM64 A2R 真窗三选未测、`rapid_nav` 非并发乱序注入、500/501 直接/间接分工与 N-3 同步执行边界、窗口手动跨 1024 缩放按初始 `win_w_logical` 分档、Vue `fpack` 阻断，以及七项后全套 Explorer 回归。

### 9.7 Round 3 最终结论与建议的 Plan 迁移

- **最终 verdict：`outcome: pass`（review_scope: final）**，绑定 `reviewed_commit = 7df0f69929df8c46096d8f7f296ff5310ff7d038`（修复实现 C5 `a4eef469f185bfff6128a5a87c5e125fef4d7366`）。理由：第 2 轮唯一阻断项 F-02 的三个子问题（`Init` `AUTO_VM_WINDOW` 解析未实现与非默认窗比例失真、窄窗右栏挤压、`chrome_assign` 文档命名失实）均经代码静态与多尺寸真窗收敛帧/目视证据闭合；正式套件在本次评审员自跑下 23 pass + 1 默认 opt-in 跳过（未计通过）、23 个执行例墙钟 `1.372598–7.203977s` 全部 ≤10.000s、全部 24 例 `lazy_compiles=0`、三缓存 `cache_ready` 源绑定有效；AC-01–AC-05 与 SD-01/SD-02 在已如实披露的宿主/平台边界内满足验收合同。T-06（review）可判完成，Plan 可进入 `reviewed`，T-07（merge）仍待 merge 负责人执行。
- **建议 Plan frontmatter 迁移（由父代理/共享账本负责人应用，评审员未改 Plan）**：
  - `status: reviewed`
  - `plan_revision: 2` 不变
  - `current_step: 6`，`total_steps: 7`：PLAN-013 §8 实际列有 T-01–T-07 共 7 个唯一任务；同仓 `014`/`016`/`012` 均以 §8 唯一 T-任务数作 `total_steps`，PLAN-012 review 通过回执亦写 `status: reviewed · current_step: 4/5`（T-04 review 勾选后计数 +1）。当前文件的 `total_steps: 5` 是 work 只数了 T-01–T-05 work 任务的少计；按 verification-contract「All unique tasks count toward total_steps; current_step counts actually completed tasks」在 T-06 通过后应为已完成 6 / 总数 7（若 merge 账本工具另有保持 `total_steps` 的固定约定，由该工具统一规范化，但绝不应把 `current_step` 停在 5 假装 review 未完成）。
  - §8 任务清单把 `- [ ] T-06` 改为 `- [x] T-06`，T-07 保持 `- [ ]`。
  - §9 追加 `stage: review` 的 `outcome: pass` 回执（链接在归档前为 `../reviews/plan-013.md`），Review 文档本身作为独立文档提交落在 `7df0f69` 之后，`reviewed_commit` 固定为 `7df0f69929df8c46096d8f7f296ff5310ff7d038` 不变（与 PLAN-012 做法一致）。
