# PLAN-013 · 双文件面板与跨面板操作交付报告

[归档计划与完整记录](../plans/archive/013-dual-pane.md) · [独立复审](../reviews/plan-013.md) · [现行规范](../../SPEC.md) · [文件操作规范](../specs/spark-file-operations.md) · [路线](../ROADMAP.md)

## 1. 交付范围、提交与复审追溯

PLAN-013 r2（浏览器优化路线 C）交付左右双文件面板与跨面板安全操作：
- **双槽位模型与身份**：默认单面板（`dual_on=false`），左右槽位镜像 `l_*`/`r_*` 与活动工作字段纯赋值同步（各 handler 尾部及 `Init` 共 49 份同构内联块，文本完全一致）；稳定面板身份 `l_panel_id`/`r_panel_id`（初值 `P-L`/`P-R`）与屏幕位置分离，窗口持 `active_side`/`active_pane_id`。首次展开另一侧从当前目录初始化且无选中（`dual_initialized` 只置一次），收起保留活动侧现场、同会话重开恢复两侧路径/筛选/排序/视图/选择/`scroll_anchor_path`。独立导航、历史、排序、筛选（含 `Aa`、隐藏项）、视图与选择互不清除。
- **比例可调与窄窗收纳**：`left_pct`（30–70）经 `fs_util.split_ratio_pct` 映射；包面实测 `w-[N%]` 不产生比例变化，故宽屏（初始 `win_w_logical >= 1024`）用左栏像素宽 `w-[<left_px>px]` + 右栏 `w-full`（Fill 剩余），窄屏（`<1024`）自动收纳为活动侧 `w-full` 单显、非活动侧 `hidden`，切活动侧翻转单显。`win_w_logical` 在 `Init` 从 `AUTO_VM_WINDOW` 解析（异常回退 1200）。窗口后续手动缩放按初始 `win_w_logical` 分档（已在 SPEC 披露）。
- **防串写与路由**：`NavTo` 在 `fs_list(target_path).wait` 前捕获 `nav_tok`/`nav_pid`（`req_seq`/`panel_id`），回包匹配才落模型，否则只增 `stale_dropped_total`（过期回包保护经代码静态核对与快速连续导航不串写实测覆盖，未做并发乱序注入模拟）。共享侧栏/下载定位按触发侧路由（`LocateDownloadedFile` 切到 `locate_side` 工作上下文后定位聚焦，测试已验证跨侧落点与 `active_pane_id`），单一预览跟随活动侧焦点并显示来源徽标（`预览 · 左/右侧面板`）。
- **键位与输入/弹层守卫**：`bind` 原始键 `Tab`/`Shift+Tab` → `PaneTabKey`，`Ctrl+U` → `SwapPanesKey`，`Ctrl+J` → `SwitchPaneKey`，`Ctrl+D` → `CopyOtherKey`，`Ctrl+M` → `MoveOtherKey`。五个快捷键统一守卫 `input_focused`/`addr_editing`/模态/`more_open`/`ctx_id`；搜索框 `onfocus` 绑 `PaneSearchFocus(side)`、`onblur` 绑 `InputBlur`；`CopyToOtherPane`/`MoveToOtherPane`/`PaneCross*`/`PaneStartDrag` 也带模态/输入守卫；`DeleteSel` 守卫 `input_focused`/`more_open`。`alert-dialog` 模态由宿主 popover 接管物理 Esc，退出走「取消」钮。
- **跨面板传输与失败保护**：提交时固定 `job_queue`、`xfer_target_dir` 与 `job_from_clipboard=false`（专用跨栏命令不改用户剪贴板）。选中上限 5000、批量上限 500（501 整批显式拒绝 `rejected_over_500` 且 toast 含 500/当前数、零落盘截断），无选中只取明确焦点行，虚拟搜索/错误目标拒绝。非 VM `StartJob` 按 ≤80 项分块、`json.stringify` 原生序列化调 `fs_transfer_batch` 并聚合逐项 `ok:`/`fail:` 结果与 `paste_done`/`paste_failed`/`job_last_status`。后端 `impl_copy`/`impl_move` 在同名判断与删除前拦截同路径与自嵌（`same_path`/`inside_source`），`impl_move` 跨卷显式拒绝（`volume_root_of`）保源，权限/拒写经 `try/catch` 保源与旧目标。完成后 `Tick` 的 `refresh_pending_task` 块只刷新仍显示受影响目录的可见槽各一次（经 `ReloadActiveKeep`），保留筛选/排序/`render_cap`/滚动锚点，恢复原活动侧现场。A2R/VM 分支 `PasteLoop`/`PasteOne` 走生产纯函数 `conflict_decision` 与 `keepboth_candidate`（含候选 2..99 全占用时补计 `paste_failed` 与 `fail:` 行）。
- **P1 增强与手势适配**：`SwapPanes`（`Ctrl+U`/更多按钮）换位保持面板身份与数据归属；`SyncOtherPath` 单次同步另一侧路径后恢复活动槽、后续各自导航不联动；跨面板拖放采用「源侧底部『拖放』发起 → 两侧顶部方向与意图提示条（可切复制/移动）→ 点目标提示条落盘 → Esc/取消零写盘」（因包面 `mouse-area` 无 `onmouseup`/`on_release`、笔区出界收笔且无全局鼠标键状态原生函数），分隔条为「点击抓取 → 移动预览 → 再点/Esc/移出结束」。落盘均走同一保护。

**接口与规范交付**：`src/back/api.ts` 补 `FsOpResult`/`TransferBatchResult` 接口与 `fs_transfer_batch` 客户端（`POST /api/fs/transfer-batch`）；给 PLAN-014/015/016 的稳定接口记录于 `docs/DESIGN.md` §3 与 SPEC §1.5/§4（`l_d_*`/`r_d_*`/`l_view_indices`/`render_cap`、`active_side`/`active_pane_id`/`selected_id`/`scroll_anchor_path`/`preview_source_label`、`job_queue`/`xfer_target_dir`/`job_from_clipboard`/`job_op_kind`/`xfer_item_results`/`job_last_status`）。`SPEC.md`（SD-01/SD-02）、`docs/DESIGN.md`、`docs/specs/spark-file-operations.md`、`README.md` 同步更新。

**提交与评审链（post-rebase 主线 `main`）**：
- 基线与上游：项目起点 `c99c246`，work 启动基线 `f01a231`，上游基点 `33bdf18296315be3d0d2a1b2cd06fae21ba5a5a9`（`origin/main`；21:47 外部 `git pull --rebase --autostash` 将本地提交重放至此之上，PLAN-013 代码/测试/规范内容未变，`range-diff` 树内容核对由 Round 3 复审记录）。已审提交链经 `git push origin main` 从 `33bdf18` 快进至 Review 文档提交 `e3be99fb3b3f129e589368d98c40e0b8f02a70fb`（远端 `git ls-remote origin refs/heads/main` 实测一致）。
- 首轮被审（pre-rebase）`9b76bcf`：Round 1 `needs_fix`（F-01 `w-[N%]` 比例宽不变）→ 修复 C3 `3433861`（重写后等价 `01a2cae`）→ Round 2 被审 `9370a8b`（重写后等价 `0be00ba`）：Round 2 `needs_fix`（F-02 `Init` 解析因生成器渲染后死赋值未落盘、窄屏挤压、`chrome_assign` 文档符号失实）→ F-02 修复 C5 `a4eef469f185bfff6128a5a87c5e125fef4d7366`（修复预算 2/3 内）→ **Round 3 `pass`**，绑定 **`reviewed_commit: 7df0f69929df8c46096d8f7f296ff5310ff7d038`**。正式 Review 文档单独 docs-only 提交于 `7df0f69` 之后（合并归档文档提交为 `e3be99f` 及其归档后序，代码/测试/规范相对 `7df0f69` 差异为 0）。

## 2. 验证范围、测试纪律与实测结果

- **验证范围（Plan r2 §6 与 ROADMAP 约定）**：只执行新增专项 `tests/test_dual_pane.py`（命令 `python -B tests/test_dual_pane.py --prepare` 与 `python -B tests/test_dual_pane.py -v`）；未重跑其他计划套件。**全套 Explorer 回归按 ROADMAP 留待 PLAN-011 至 PLAN-017 全部归档后统一执行一次，不作为本项合并前置，本次未运行。**
- **环境与工具**：Windows x64，Python 3.14；debug `auto-ui-tool.exe`（`D:\autostack\auto-ui\target\debug\auto-ui-tool.exe`）SHA-256 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`，`auto-ui` `9263a5d1f`、`auto-lang` `9f8ae2feb`。评测期间屏幕 DPI 出现过 200%→125%（锁屏解锁/显示切换），Round 3 评审实测 DPI 1.25x，几何占比均按实际 PNG 像素尺寸计算。
- **体外预热与缓存预算**：三缓存目录（主、纯探针、批量探针）均源绑定（manifest `watched_files` 逐文件 SHA-256 匹配）。主缓存早期因跨多轮源码重编累积旧块触达命名空间 256MiB 上限出现 `cache save warning` 致重编循环，已将旧目录改名备份并在干净命名空间全量重编收敛，且把「无 `cache save warning`」加入收敛判据；rebase 行尾变化后再跑一次 `--prepare` 收敛：最终回执 `prepare_wall_s=938.308`（含全量重编），`warmed_unique_messages=93`（含 `SplitMove` 懒单元预热），主/纯/批量 `cache_ready` 与 lazy-zero 标志全为 `true`。测试体内零外部构建（无 Cargo/rustc/构建脚本），`setUp` 强制校验 `cache_ready`；`_budget_gate` 在会话关闭缓存日志后、目录删除前注册序的最后执行（LIFO 保证 `rmtree` 前先关进程缓存日志，实测 `log_text` 非空断言通过）。
- **机器占用**：work 与 reviewer 运行前均用 PowerShell CIM 快照记录负载与 python/auto-ui 进程；多轮机器高负载来自其他会话任务（`edit-034`/`os-108`/`dsh` 等），套件均单进程串行运行。Round 3 复审记录运行前后 cargo/rustc/nextest/linker 均为 0。

### 2.1 模块/套件耗时表（test-discipline 格式）

| 阶段 / 模块 | 结果与计数 | 准备(s) | 发现(s) | 测试(s) | 清理(s) | 总墙钟(s) |
|---|---|---|---|---|---|---|
| 体外 `--prepare`（work 最终回执，3 缓存冷全量预热多趟收敛至零懒编译） | 准备回执成功，`cache_ready` 全 true | 主缓存趟次内多轮懒编译（总计含于右侧总墙钟，未单独拆时） | 含于总墙钟（未单独拆时） | 含于预热轮（非正式测试） | 各趟 `mc.close()` 干净退出 | 938.308 |
| Round 3 独立终审正式套件：`python -B tests/test_dual_pane.py -v`（评审员亲跑，1 次串行） | 24 例：23 pass + 1 skip + 0 fail，`OK (skipped=1)` | 复用既有体外预热（`cache_ready` 前置检查含于 setUp，未单独拆时） | unittest 未单独拆时（含于测试墙钟） | 127.838（unittest `Ran 24 tests in 127.838s`） | 各例 `close()` 与清理含于逐例 `wall_s`（未单独拆出） | 127.972（外层实测） |
| work 最终 `-v` 运行（`formal-run-f02e.log`，评审后计时 JSON 备份对照） | 24 例：`OK (skipped=1)`（23 pass + 1 skip） | 同上复用预热 | 未单独拆时 | 127.279 | 含于逐例墙钟 | 128.782（外层实测） |

跳过说明：唯一 `skipped` 为 `test_ac01_ac02_real_tab_click_sendinput_physical`（默认 `PLAN013_RUN_PHYSICAL_SENDINPUT` 未设为 `1` 而显式 `skipTest`；记录 `skipped=True` 与 `skip_reason`，**不计入通过数**）。Round 3 评审实测 23 个执行例墙钟范围 **1.372598s–7.203977s**（含 setUp、子进程、断言、清理至预算门），全部 ≤10.000s，全部 24 例 `lazy_compiles=0`。

### 2.2 Round 3 评审实测全部 24 例逐例计时

| 用例方法名（模块类名见 Review/日志） | 实测墙钟(s) | `lazy_compiles` | 结果 | ≤10s 门 |
|---|---|---|---|---|
| `test_ac01_rapid_nav_and_cross_pane_no_stale_writes` | 5.967917 | 0 | 通过 | 通过（≤10s） |
| `test_ac05_drag_cancel_no_write_and_move_drop_direction_protected` | 6.106047 | 0 | 通过 | 通过（≤10s） |
| `test_ac05_swap_preserves_identity_and_single_sync_not_linked` | 6.039735 | 0 | 通过 | 通过（≤10s） |
| `test_pure_path_guard_and_conflict_routing_functions` | 1.372598 | 0 | 通过 | 通过（≤10s） |
| `test_ac01_ac02_real_tab_click_sendinput_physical` | 0.003270 | 0 | 跳过（opt-in 关闭，未计通过） | N/A（跳过 0.003s 级） |
| `test_ac01_ac02_real_window_keyboard_click_input_and_modal_lane` | 6.116283 | 0 | 通过 | 通过（≤10s） |
| `test_ac01_collapse_reopen_scene_identity_and_scroll_anchor` | 5.715382 | 0 | 通过 | 通过（≤10s） |
| `test_ac01_independent_nav_sort_filter_view_selection_history` | 6.850876 | 0 | 通过 | 通过（≤10s） |
| `test_ac01_split_ratio_rendered_width_oracle` | 7.203977 | 0 | 通过 | 通过（≤10s） |
| `test_ac02_download_locate_targets_trigger_side` | 5.503392 | 0 | 通过 | 通过（≤10s） |
| `test_ac02_input_modal_and_multimodal_shortcut_guards` | 7.117959 | 0 | 通过 | 通过（≤10s） |
| `test_ac02_preview_and_favorite_follow_active_pane` | 5.776938 | 0 | 通过 | 通过（≤10s） |
| `test_ac03_cross_copy_l_to_r_and_clipboard_isolation` | 6.231169 | 0 | 通过 | 通过（≤10s） |
| `test_ac03_cross_copy_r_to_l_direction` | 5.396999 | 0 | 通过 | 通过（≤10s） |
| `test_ac03_cross_move_l_to_r_lands` | 5.035348 | 0 | 通过 | 通过（≤10s） |
| `test_ac03_cross_move_r_to_l_lands` | 4.693354 | 0 | 通过 | 通过（≤10s） |
| `test_ac03_fixed_target_survives_focus_nav_and_collapse_x_untouched` | 5.960568 | 0 | 通过 | 通过（≤10s） |
| `test_ac03_same_dir_refresh_once_and_filters_kept` | 6.626018 | 0 | 通过 | 通过（≤10s） |
| `test_ac04_ace_conflict_refuse_partial_item_evidence` | 5.205633 | 0 | 通过 | 通过（≤10s） |
| `test_ac04_acl_write_denied_preserves_source_and_old_target` | 5.422046 | 0 | 通过 | 通过（≤10s） |
| `test_ac04_batch_500_real_chunked_transfer_all_land` | 2.832013 | 0 | 通过 | 通过（≤10s） |
| `test_ac04_batch_501_refused_and_500_boundary_allowed` | 5.020653 | 0 | 通过 | 通过（≤10s） |
| `test_ac04_cross_volume_move_refused_keeps_source` | 5.254646 | 0 | 通过 | 通过（≤10s） |
| `test_ac04_same_path_and_inside_source_before_conflict` | 6.380945 | 0 | 通过 | 通过（≤10s） |

### 2.3 比例几何与复审定向证据（Round 3 收敛截图，相邻两帧 SHA-256 相等后测量）

| 场景 | `win_w_logical` | `l_frame_style` 宽度类 | 收敛 `lw/rw` 物理 px（占比） | 纯内容列占比 | 结果 |
|---|---|---|---|---|---|
| 1600×900 `left_pct=30` | 1600（`Init` 实测解析值） | `w-[407px]`（公式 407） | 546 / 1200（0.3127） | 0.2978 | 通过（±0.06 内） |
| 1600×900 `left_pct=50` | 1600 | `w-[679px]`（公式 679） | 886 / 860（0.5074） | 0.4968 | 通过 |
| 1600×900 `left_pct=65` | 1600 | `w-[882px]`（公式 882） | 1140 / 606（0.6529） | 0.6454 | 通过 |
| 1200×800 回归 30 / 50 / 65 | 1200 | 301 / 503 / 653px（精确公式值） | 占比 0.3020 / 0.4992 / 0.6463 | 0.2971 / 0.4957 / 0.6438 | 通过 |
| 窄窗 800×700 活动 L / 活动 R | 800 | 活动侧 `w-full ... flex`、非活动侧 `... hidden` | 活动侧连续面板段宽均 789 物理 px（约 631 逻辑 px）直达右缘，非活动侧完全隐藏 | — | 目视+几何通过（无窄条挤压） |

## 3. AC 与 SD 核对摘要（终审结论）

- **AC-01 通过**：独立导航/排序/筛选/视图/选择、比例 30–70 渲染宽实测可调、收起/重开恢复现场与稳定身份、窄屏单显收纳；代码层 `req_seq`/`panel_id` 过期回包守卫静态核对成立（测试实测范围为串行快速连续导航不串写，见边界）。SD-01 与 SPEC/DESIGN/README 一致。
- **AC-02 通过（含已披露物理输入待测项）**：产品真窗宿主输入车道（`autoui_keyboard` Tab 走真实 `key_bindings` → `ActionTarget::Event`；`autoui_action` `press` 走 VNode `on_click` 派发）实测 Tab 与点击切换活动侧、预览/收藏跟随、下载定位按 `locate_side` 落侧、输入/新建/删除确认多重弹层快捷键不触发跨栏传输或误删、模态 Tab 不串改活动侧。物理 Win32 `SendInput` 产品用例**未执行（默认 opt-in 跳过，未计通过）**，留待解锁空闲会话由操作员运行。SD-01 已同步。
- **AC-03 通过**：L→R / R→L 复制与移动落盘及源/目标核对、专用命令不改剪贴板、目标固定 R 时 X 未收到文件、双槽同目录完成各刷新一次（`dir_load_seq` 各 +1）且保留筛选与排序（SD-02 已同步）。
- **AC-04 在 ACE 实测与 A2R 纯函数边界内通过（平台缺口如实记录）**：ACE 同名拒绝部分失败逐项证据（`ok:`/`fail:`、`paste_done`/`paste_failed` 与哈希）、同路径/自嵌先于冲突拦截、icacls ACL 拒写保源与旧目标、C:/D: 跨卷移动拒绝保源；`sel_count` 标量分支验证 501 拒绝/500 放行，后端批量探针 80 项分块 500 文件 `done=500 failed=0` 全落盘。A2R 跳过/保留两者/覆盖由生产纯函数 `conflict_decision`/`keepboth_candidate` 覆盖；**A2R 真窗三选落盘未测，不计通过**。SD-02 已同步。
- **AC-05 通过**：交换保持面板身份与数据归属、单次路径同步不联动后续导航、拖放取消零写盘且移动落点方向明确沿用同一保护。
- **AC-06 通过**：独立复审员（区别于实施会话的子代理，Round 3 亲跑套件与收敛几何探针）绑定 `7df0f69` 给出 `pass`，复审报告 `docs/reviews/plan-013.md` 完整保留三轮记录。
- **AC-07 属 merge 阶段**：归档与报告、ROADMAP 链接、远端 app 提交与 AutoOS gitlink pin 核对见 Plan §9 merge 回执（本文档随归档提交发布，远端与 pin 的最终 SHA 在提交后的合并回执/核对中确认）。

## 4. 剩余边界、未测项与移交台账（不冒称通过）

1. **产品物理 Win32 `SendInput` 车道未执行（待补测）**：默认关闭（需设 `PLAN013_RUN_PHYSICAL_SENDINPUT=1`）并在锁屏时跳过。原因：ROADMAP 规定抢占前台/注入输入用例只在不影响用户的空闲时段运行；本项期间会话曾长时间 `LockApp` 锁屏，解锁后用户即在前台使用编辑器（`ZCode`/`Antigravity`/`Kimi Code`），且解锁瞬间 DPI 由 200% 变 125% 出现过一次非代表性物理 Tab 未命中与负载尖峰。已在解锁空闲环境补测时用 `PLAN013_RUN_PHYSICAL_SENDINPUT=1` 运行并先核对 `phys_click_logical` 固定坐标在当前 DPI 下的命中。锁屏前 `probe/real_ev.json`、`real4_ev.json`（`errors=[]`）仅为 `probe/pane_probe.at` 的宿主能力探针证据，不是产品 `app.at` 物理键鼠实测。
2. **Linux ARM64 A2R 真窗三选未测**：本机无 Linux A2R 工具/就绪包（Windows legacy A2R 退役见 `docs/specs/spark-file-operations.md` §6）；A2R 覆盖限于生产纯函数 `conflict_decision`/`keepboth_candidate` 探针实测与 `PasteLoop`/`PasteOne`/`PasteConflictResolve` 静态代码核对（含 `keepboth` 全占用计数修复，VM 分支未真窗运行）。按 AC-06 记录证据与缺口，不写成 A2R 落盘通过；若交付负责人将 AC-04 的 A2R 真窗落盘视为不可豁免硬门，须在具备 Linux A2R 环境处补测或走正式范围修订决策。VM 分支计数修复与测试随源码在库，未改共享 `auto-lang` 编译器步数预算。
3. **500/501 直接/间接证据边界**：前端 `sel_count` 标量 fixture 注入直接证明 `CopyToOtherPane` 的 `>500` 拒绝与 500 放行守卫（500 时转移 1 个明确焦点项）；500 个真实文件落盘由 `plan013_batch_probe.at` 按 80 项分块调 `fs_transfer_batch` 证明。未直接跑「UI 全选真实 500 条 `sel_paths` 经产品 `StartJob` 全循环端到端」（解释器 `SelectAll` 500 项实测约 5.7s、启动列举 500 项约 3.8s，叠加后超过单例 10s 门）。
4. **在途/同步执行边界**：ACE 非 VM `StartJob` 在单次 handler 内同步循环执行全部 ≤80 项分块，故「提交后切到 X/收起」用例中的干扰动作在本车道实际于批次完成后注入；固定 `fixed_target` 跨 `.wait` 捕获与 `job_queue` 快照由代码静态保证，中途异步竞态留 PLAN-016 后台任务范围。`rapid_nav` 为串行逐次落定导航隔离测试（宿主 fixture 在 handler/worker `InFlight` 时可能合并触发），Plan §6 原文「A→B→A 乱序回包」不按已动态模拟宣称；`req_seq`/`nav_tok`/`panel_id` 过期丢弃逻辑已静态核对并保护侧切换。
5. **宿主与窗口行为边界**：窗口手动缩放跨 1024 或调整尺寸时按初始 `win_w_logical` 分档与计算像素宽（SPEC 已披露）；分隔条/拖放采用显式点击抓取/落点手势（非按住拖动释放）；滚动像素偏移包面不可读，模型以 `scroll_anchor_path`/`anchor_id` 与槽位独立树位置保存；`alert-dialog` 物理 Esc 由 popover 捕获走「取消」钮；`alert-dialog` 模态外 Esc 优先关弹层其次取消拖放/分隔条。
6. **Vue 与既有宿主债**：Vue 生成受既有 `fpack` 模块解析阻断（AutoOS 债 `EXPLORER-010-VUE`）未实测通过；宿主 `script_settled` 既有不收敛债 `EXPLORER-012-ACE` 通过 MCP fixture 车道规避（本轮正式套件零该债触发）；Vue `gen-vue` 本轮未重跑（`EXPLORER-010-VUE` 导入未变）。
7. **全套 Explorer 回归**：PLAN-011–017 七项尚未全部归档（当前 014–017 未归档），按 ROADMAP 移交全部归档后的统一一次回归（含 `EXPLORER-011/012` 台账与后续交付合并核对）。

## 5. 证据索引与留存

- 正式 Review：`docs/reviews/plan-013.md`（三轮完整记录与逐例表）；归档 Plan：`docs/plans/archive/013-dual-pane.md`（§9 含各轮 receipt 与 merge checkpoint 回执）。
- 评审员可复现脚本与结果在评审时位于 `D:/autostack/plan-artifacts/plan-013/review-evidence/round3/`（`replay_ratio_r3.py`、`r3-converged-results.json`、各收敛 PNG、`review-suite-run.log`、`timings-review-run.json`）。按 AutoOS/仓库 artifact 留存政策，大型编译缓存与临时探针目录在 merge 后清理，Review/Plan/本报告引用的小型复现证据子集登记具名持有于 `D:/autostack/plan-artifacts/.retention/policy.json`（条目 `explorer-plan-013`），关闭条件写明。核心数值与逐例墙钟已完整折入本报告与 Review，不依赖外部目录才能核对验收结论。
