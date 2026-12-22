# PLAN-012 r1 · 文件浏览器布局与视觉层次终审

- review_scope: final
- outcome: pass（Round 2 修复后聚焦复验通过；首轮 `needs_fix` 记录完整保留于第 1–8 节）
- reviewer: 独立终审员（未参与本计划设计与实现；两轮复审期间均冻结实现，未修改任何实现、测试、SPEC 或设计文档）
- reviewed_commit: 41500b7468cd11a6dfc36e446e5ff606f88854a9（Round 2 最终候选；首轮被审候选 `c5408bb4a15d4479a22d6e1e0b16b51e39b2f7f8` 的终审为 `needs_fix`）
- plan_revision: r1（主检出 `docs/plans/012-explorer-layout.md`）
- worktree / branch: 独立 clone `D:/autostack/auto-explorer-p012`，分支 `plan-012-dev`，base `cf8fc0d`；T-01 `aa9e293`、T-02 `6d7526e`、T-03 `c5408bb`、首轮 Review 文档 `04a515c`、修复 1 `41500b7`
- [计划与验收记录](../plans/archive/012-explorer-layout.md)（合并归档前链接 `../plans/` 下本计划）
- 最终代码冻结核验（Round 2）：复验开始与实现树检查均为 HEAD `41500b7468cd11a6dfc36e446e5ff606f88854a9`、`git status --short` 为空，`src/front/app.at` SHA-256 `c531d4502ca7a7eb115e013596c9bb4e07be0689bdaf1ef5527916aabc62e0aa`；`04a515c..41500b7` diff 仅 4 个文件（`SPEC.md`、`docs/design/explorer-layout.md`、`src/front/app.at`、`tests/test_explorer_layout.py`），未改 Review 文档。最终 Round 2 Review 文档单独作为文档专用提交落在 `41500b7` 之后，`reviewed_commit` 仍固定为 `41500b7`。

> 阅读指引：下文第 1–8 节为首轮（2026-12-22，候选 `c5408bb`，outcome `needs_fix`）的原始独立终审记录，原样保留供追溯；当前有效结论与 closure 证据见文末 **§9 修复后聚焦复验（Round 2）**。

## 1. 首轮环境、依赖与机器占用（历史记录）

- 工具：`AUTO_UI_TOOL_BIN = D:/autostack/auto-ui/target/debug/auto-ui-tool.exe`（debug，实测 SHA-256 `13e77f3a210671b408ca428909fba1f975e190958431bd04fd726eaaf7bdacc6`）。
- 源码根：`AUTO_LANG_ROOT = D:/autostack/auto-lang`、`AUTO_UI_ROOT = D:/autostack/auto-ui`；Python（Windows x64，PIL 可用）。
- 预热线程绑定缓存：`AUTO_AV_CACHE_DIR = D:/autostack/plan-artifacts/explorer-plan-012/cache-final`（布局套件），跑前实测 `test_explorer_layout.cache_ready() == True`；`D:/autostack/plan-artifacts/explorer-plan-012/cache-qf2`（`test_quick_filters.py`），跑前实测其 `cache_ready() == True`。测试体通过 `setUp` 强制 `cache_ready()`，缓存失配时具名拒绝而不是在测试体内编译。本次复审不重新执行 `--prepare`（复用 work 已完成的体外显式预热）。
- 缓存未命中与编译纪律代码核查：
  - `tests/test_explorer_layout.py` 体内只调用 `run_ace_explorer` / `subprocess.Popen` 启动 `auto-ui-tool --internal-vm-exec-ace`；`run_ace_explorer`（`tests/ace_acceptance.py:55-113`）无 Cargo/编译调用。
  - 宿主 `run_ace_entry_file` → `execute_vm_entry`（`auto-ui/crates/auto-ui-tools/src/run_vm.rs:118-230`）走 ACE 包车道；ACE 包桥源码（`auto-ui-runtime/src/ui/ace_package_bridge/*.rs`）无 `Command::new` / `cargo` / `rustc` 调用，「编译」为进程内 AV/MIR 代码生成并缓存于 `app-fast-v1`（实测子进程 stderr 为 `[ace-cache] FAST-HIT` 与 `[ace-lazy] CACHE-HIT`，非外部构建）。外部后端 `prepare_external_backend_from_root` 仅在 `load_desktop_backend && !file_access_granted` 分支可达，本测试文件管理器访问路径已授予访问权且全程未观察到 Cargo/rustc 进程。故无测试体内可达外部构建。
  - 工具为 debug `auto-ui-tool.exe`，符合 debug/incremental 纪律；未运行 `--release`。
  - `SHOT_DIR` 取 env `PLAN012_EVIDENCE_DIR` 或默认输出目录，仅 `mkdir(parents=True, exist_ok=True)` 写截图与 evidence，不读取 `plan-artifacts` 中任何预置输入文件；测试目录由 `tempfile.TemporaryDirectory` 自建并清理，他人可复现。
- 机器占用检查：布局套件运行前用 PowerShell CIM 查询全机进程 `cargo|rustc|nextest|link.exe|cl.exe|cmake|--internal-vm-exec-ace` 为 0 个匹配，紧接着运行前复查 `busy build procs: 0`（占用检查本身 <1s，无排队等待）。后续各轮运行均在单进程串行下进行，未发现并发构建或测试冲突。
- 复审证据输出目录（独立于 work 原始证据，未覆盖 work 文件）：`D:/autostack/plan-artifacts/explorer-plan-012/review-shots/`。

## 2. 本次复审实际运行的测试与耗时

### 2.1 模块/套件运行表（test-discipline 格式）

| 测试模块 / 实际范围 | 结果与执行/排除计数 | 准备/构建(s) | 发现(s) | 测试(s) | 清理(s) | 总墙钟(s) |
|---|---|---|---|---|---|---|
| `test_explorer_layout.py` 全部 8 例：`python -B -m unittest discover -s tests -p test_explorer_layout.py -v --durations=12`（cwd=`D:/autostack/auto-explorer-p012`，`AUTO_AV_CACHE_DIR=.../cache-final`） | 8/8 通过，0 失败，0 跳过 | 复用既有体外预热（本次未跑 `--prepare`；`cache_ready` 核验 <0.1s） | 未单独拆时（含于 unittest 运行内） | 35.148（unittest `Ran 8 tests in 35.148s`） | 含于各例 `elapsed`（未单独拆时） | 35.405（shell 外层计时） |
| `test_quick_filters.py` 第 1 跑（同一 unittest discover 形式，`cache-qf2`） | 2/3 通过，`test_selection_over_window` 1 失败（`script_settled=false` deadline），0 跳过 | 复用既有预热（未跑 `--prepare`） | 未单独拆时 | 17.427 | 未单独拆时 | 17.651 |
| `test_quick_filters.py` 第 2 跑（同源码同条件紧接复跑） | 2/3 通过，`test_selection_over_window` 同签名失败 | 同上复用 | 未单独拆时 | 16.739 | 未单独拆时 | 16.985 |

### 2.2 新增 8 例逐例计时（本次复审实测 `elapsed`，含 setUp、子进程、断言与清理，门 ≤10.000s）

| 新用例 ID（前缀 `test_explorer_layout.ExplorerLayout.`） | 测试的行为与判定器 | Profile / 工具 | 实测耗时(s) | 结果 / ≤10s 门 |
|---|---|---|---|---|
| `test_controls_execute_core_flows` | `await-click`/`await-type` 驱动搜索、Aa、预览、选中、清筛选、更多收藏、隐藏开关、下载开合；核 `package_actions` 含 `ToggleDownloads`/`ToggleSidebar` 等及标签 | debug `auto-ui-tool`，ACE | 4.779866 | Pass / ≤10s |
| `test_empty_nomatch_loading_and_reset_button` | 真实地址跳转空目录→回原目录→无匹配→清除筛选；`AddrGo`/`SetSearch`/`ResetFilters` 状态序列与 boot `loading` | 同上 | 4.043424 | Pass / ≤10s |
| `test_error_retry_and_back_buttons` | 地址跳转不存在目录→错误态保留 `current_path`→真钮 `RetryLoad` 仍失败→真钮 `ErrorBack` 回 `ready` | 同上 | 3.309805 | Pass / ≤10s |
| `test_light_theme_real_window_selection` | `AUTO_UI_THEME=light` 1440×900 真窗选中与文本预览，PrintWindow 帧亮度均值 >230 且方差 >15 | 同上 | 2.832159 | Pass / ≤10s |
| `test_more_strip_visible_and_closes_back_to_button` | 1024×720 展开更多条标签齐全；再会话真钮 `MoreClose` 关闭且 `focus_owner=btn-more` | 同上 | 5.678097 | Pass / ≤10s |
| `test_narrow_800_controls_present_and_working` | 800×600 侧栏+预览同开、深路径展开与行选中、暗色像素与非空白方差、核心 action 齐全 | 同上 | 3.158050 | Pass / ≤10s |
| `test_overlay_close_restores_focus_model` | 新建文件夹/文件取消、地址取消、扩展条侧栏开关、右键复制后 `focus_owner` 与 `addr` 还原断言 | 同上 | 4.841621 | Pass / ≤10s |
| `test_real_keyboard_esc_closes_overlays` | Win32 `SendInput` 两次真实 Esc：`more_open` 与地址编辑各退一层，`ClearSelFilter` 恰好 2 次 | 同上 | 6.503670 | Pass / ≤10s |

8 例均内嵌 `setUp` 计时与 `assert_under_10s()`（`assertLess(dt, 10.0)`），stdout 逐例打印 `elapsed` 且 `--durations=12` 亦列出，无隐式编译、无 release 构建、不依赖暂存目录预置输入。测试纪律的 10s 门与无隐式构建门均满足。

### 2.3 基线回归 `test_quick_filters` 抖动的独立复核

- 本次 2 跑均只败 `test_selection_over_window`（固定 `hold_ms=8100`），报错均为 `VM_SESSION_FATAL: ace node desktop app lane: node desktop verification deadline reached (frames=..., min_frames=2, script_settled=false)`，stderr 显示 `FAST-HIT` 且 5 个 handler（`SetKind`/`SelectAll`/`HeaderSelToggle`/`ToggleSel`/`InvertSel`）全部 `CACHE-HIT` 并分发。逐例时间：第 1 跑 `4.476010 / 3.848505 / 9.101944s`（总 17.427s）；第 2 跑 `4.350173 / 3.390509 / 8.998193s`（总 16.739s）。这 3 例为 PLAN-010 既有用例（非本计划新增），不受新用例 10s 门约束。
- 独立基线对照（不修改主检出文件，直接以主检出未改动的基线 `app.at` 实跑）：先核 `D:/autostack/auto-explorer/src/front/app.at` SHA-256 `e23edcc772c791a3cd0b906b10125fb1ac1cd5d1e4a421d78feccd4b7898f51c` == `cf8fc0d:src/front/app.at`，且 work 的 `cache-base-qf` manifest 16 个监听文件哈希全部匹配。以 `AUTO_EXPLORER_ROOT` 指向自建 123 文件样本、同一脚本与 `hold_ms=8100` 连跑 3 次：**基线 2 败 1 过**（失败墙钟 8.938s / 8.897s，通过墙钟 7.153s），失败签名与候选完全相同；且 **3 次 evidence JSON 中 5 个 dispatch 状态快照的 5 组功能断言全部为 True**（`view_total/render_cap=123/120`、`sel_count/sel_bytes=123/246`、`0`、`1`、`122/244`），`errors=[]`、5 个 handler 全部 `Ok` 执行。
- 候选诊断回放（仅本次内存探针，不改测试文件）：放宽 `hold_ms=16000` 实跑 rc=0（墙钟 8.84s），同一 5 组断言全部通过。
- 独立判断：该 `script_settled` 不收敛属**基线同现的宿主测试结束判定抖动**，且失败时模型侧功能结果已全部正确。PLAN-012 对 `SelectResults`/`InvertSel` 仅新增 `more_open` 守卫（该回放 `more_open=false`）及 `RefreshView` 尾部标量 `SyncListPhase`，不改变该功能结果。因此**不阻断本计划 AC-01..04**；正式 `test_quick_filters.py` 的失败与基线对照记录一并保留在 `review-shots/qf_run1.log`、`qf_run2.log` 与 `review-shots/flake-baseline/*.json`，留待 merge 台账按既有基线债记录，不在本计划内篡改其 `hold_ms` 或断言。

### 2.4 Vue 生成独立核查（隔离副本，不污染实现树）

- 将候选 `src/`、`pac.at`、`vendor/` 复制到同级临时目录 `D:/autostack/tmp-p012-review-vue`（保证 `vendor/...` 与 `../auto-get` 相对路径解析一致），运行 `auto-ui-tool gen-vue .`：**rc=1，耗时 18.448s**，报 `source.module-missing: module fpack::fp_download_list: unknown module back.api`。运行后已删除整个临时目录，`D:/autostack/auto-explorer-p012` `git status` 仍为空。确认 work 关于 `EXPLORER-010-VUE` 基线同现阻断的声明属实（work 已记录基线同样 `rc=1` 报同一错误）。

## 3. AC、SD 与规范不变量核对

| 项 | 结论 | 独立核对依据 |
|---|---|---|
| AC-01（work） | 通过 | `docs/design/explorer-layout.md`（`aa9e293` 起并在 `c5408bb` 回填）含 L1/L2/L3 三幅 ASCII 尺寸图与像素预算、L1/L2/L3 宽度阈值（单面板侧栏 144–224、预览 208–256、双栏单侧面板 ≥380px、`<960` 侧栏收起、`<760` 单活动侧、L3 `<1280` 预览覆盖层 `w-80`）、语义 token 七态表、窄窗收纳顺序、PLAN-013 焦点/方向合同（`panel_id`/`active_pane_id`、跨侧命令须同时给方向与目标名、提交固定源与目标、Tab/F5–F7/Ctrl+U 等键位裁定）。T-01 验收对象完整、可追溯。 |
| AC-02（work） | 通过（在已核实的独立 ACE 宿主边界内；运行时宿主 `SetTheme` 联验列为 AutoOS 宿主残余核验） | 三档真窗双主题：亲自目视 `matrix-v3` 的 `m1440_dark/light`、`m1024_dark`、`m800_dark` 及本次自跑 `test_narrow_800_controls_present_and_working.png`、`test_light_theme_real_window_selection.png`、`test_more_strip_visible_and_closes_back_to_button.png`。1440/1024/800 均无控件覆盖或丢失；列收纳（类型 `<lg` 隐、日期 `<xl` 隐）、侧栏与预览宽度分档与 SPEC §1.5 一致。导航/筛选/收藏/预览经本次 8/8 重跑真实按钮与输入验证。「切换主题不改变选择」明确结论见 §5(a)。 |
| AC-03（work） | **不通过（因 F-01）** | 空目录/无匹配/加载/失败四态确实可区分且截图清晰（`state_empty.png`、`state_nomatch.png`、`state_error.png`、`state_loading_v2.png` 均已目视）；无匹配有「清除筛选」钮，错误态有「重试」「返回」且 `current_path` 与历史不改写、重试与返回经本次用例真钮验证通过；取消按钮与「收起」焦点归还有效；物理 Esc 在更多条、地址编辑、行右键菜单上可退出并归还焦点。**但 SPEC §3 与设计 §5 明确写入的 Esc 退出并归还焦点路径对 5 类模态在真实键盘下不生效**（F-01）。 |
| AC-04（review） | 已独立执行抽查并发现缺口 F-01（对应 AC-03 缺口，另附非阻断观察项） | 在同一 `reviewed_commit` 上对照 `docs/design/explorer-layout.md` 三档布局设计独立抽查窄窗、长路径/长文件名、焦点恢复与下载入口，详见 §4。 |
| SD-01（`SPEC.md` §1.5、§2） | 一致 | §1.5 共享工具栏与两行面板头、禁 `justify-between`、深路径坍缩 `max-w-[6rem] md:max-w-[7rem] xl:max-w-[10rem] truncate`（模板未加 `nowrap`）、窄窗收纳断点与列宽常量均与 `app.at:448-1240` 实装一致。§2 语义 token、`dark_mode` 派生 `design.mode`（`app.at:438`）、状态冗余与右对齐大小列/固定日期列均一致。未改 `vendor/`（`git diff --stat cf8fc0d..c5408bb` 确认）。 |
| SD-02（`SPEC.md` §3） | **部分不一致（F-01）** | `list_phase` 五态、失败通用原因文案、`RetryLoad`/`ErrorBack` 保留 `current_path` 与历史、`focus_owner`/`FocusReturn` 模型描述与代码及真窗测试相符；但新增「Esc 唯一入口在 `ClearSelFilter`，按层优先级一次只关一层：粘贴冲突 → 重命名 → 新建 → 删除确认 → 多选删除确认 → …」对全部 `alert-dialog` 模态的物理 Esc 不可达（`app.at:2483-2498` 中这 5 个分支仅能被脚本消息直接调用 `ClearSelFilter` 触发，真实键盘 Esc 到达不了）。 |
| SPEC §3 checkbox 计数不变量 | 保持 | 全文件 `checkbox` 仍恰好 3 处节点：行 checkbox（`app.at:929`，每行 1 个）、表头全选（`app.at:856`）、粘贴冲突模态关闭态仍在树的 checkbox（`app.at:1417`）。新增更多扩展条与状态面板均未引入 checkbox；列表模式条件由 `view_mode == "list"` 改为 `view_mode == "list" && .has_items && .load_error == ""` 只控制列表容器挂载，原代码中表头本就只在 `view_mode == "list"` 列表内，计数口径未变（测试 `test_quick_filters` 选择相关断言亦佐证）。 |
| `ToggleDownloads` / `ToggleSidebar` 消息保留 | 保持 | 均在 `msg` 声明（`app.at:151`），处理器在（`1698`、`3750`），工具栏按钮 `onclick: .ToggleDownloads`（`title: "下载任务"`、`text "下载"`，行 524-528）与 `onclick: .ToggleSidebar`（行 451-454）真实挂载；`ToggleDownloads` 亦在 `package_actions` 中可分发。 |
| 设计与路线回写（§5） | 基本到位（一处 merge 收尾） | `docs/design/explorer-layout.md` 已建并含快捷键冲突表；`docs/ROADMAP.md` B 项已链接设计稿 `[布局设计稿](../design/explorer-layout.md)`，但尚未链接实装证据（T-05 merge 任务本身含「更新路线链接」，列入 pending closeout gates，要求 merge 时补上实装/复审链接）。 |

补充代码阅读结论（用户点名核对项）：

- `ClearSelFilter` 顺序：代码为 `paste_conflict_open`（直接 `return`）→ `rename_open` → `new_modal_open` → `confirm_del_open` → `confirm_multi_open` → `more_open` → `ctx_id >= 0` → `addr_editing` → `ResetFilters`/`ClearSel`，与设计 §5 顺序字面一致。问题不在 handler 内顺序，而在物理 Esc 事件根本到不了 handler 的前 5 个模态分支（F-01）。
- `more_open` 守卫：11 处列表导航/选择守卫与 `PreviewToggle`、`StartRenameSelected`、`OpenSelected` 均已含 `more_open`；但 `GoBack`/`GoForward`/`GoUp`（`Backspace`/`Alt+Left`/`Alt+Right`，`app.at:3638-3670`）与 `DeleteSel`/`PasteInto` 未含 `more_open`（非新增守卫体系覆盖的全部键位，见 §6 观察项 N-2）。
- `RetryLoad`/`ErrorBack`：`RetryLoad` 用 `failed_path` 为空回退 `current_path`，重读失败会由 `NavTo` 重新置 `load_error` 并回 `focus_owner="btn-retry"`；`ErrorBack` 优先 `current_path`、空则 `home`，失败保留错误态。边界仅有一处极轻微瞬态：若 `RetryLoad` 时 `failed_path` 与 `current_path` 同时为空、或 `ErrorBack` 时 `current_path` 与 `home` 同时为空，handler 清了 `load_error` 但未调 `SyncListPhase()`，`list_phase` 暂留 `"error"` 至下一拍 `Tick`（正常 boot 后 `current_path` 非空，不触发实际可见缺陷）。
- `FocusReturn` / `CommitNew` / `CommitRename`：`files_view[i].id` 在 `RefreshView` 中构造为 `f2`（即数组下标，`app.at:2322`），故 `FocusReturn` 中 `SelectItem(found)` 的索引与 `SelectItem` 内 `.files_view[id]` 一致。`CommitNew`/`CommitRename` 调 `NavTo(.current_path)` 后调 `FocusReturn()`：新建来源 `btn-new-folder`/`btn-new-file` 正常归还；重命名来源 `row-menu` 按旧 `focus_row_path` 找行（改名成功旧路径不在列表则落 `main-list`，未改名/改名失败旧路径仍在则恢复该行 `selected_id`），与设计 §5 描述一致。`FocusReturn` 会覆盖 `NavTo` 错误臂刚设的 `btn-retry`，仅当模态提交后原地 `NavTo` 也失败（如当前目录恰被删）才出现，极边缘。

## 4. AC-04 独立实窗抽查记录（本次复审自跑，非引用 work 汇总）

所有截图与 evidence JSON 均在 `D:/autostack/plan-artifacts/explorer-plan-012/review-shots/`，关键截图已由本复审员用图像工具亲自目视核对。抽查脚本：`review-shots/run_spot_checks.py` 与 `review-shots/replay_f01_modal_esc.py`（均位于仓库外证据目录，不写仓库文件）。

| 抽查维度 | 场景与输入 | 实测结果 | 截图 / evidence 证据与目视结论 |
|---|---|---|---|
| 窄窗 800×600 + 长路径 + 下载面板 + 预览同开 | `spot_800_deep_downloads_dark`：自建 6 层中英文混合深目录作为根，含 67 字符英文文件名与长中文 `.md`；`await-click` `SelectItem` → `ToggleDownloads` → `PreviewToggle`（1024/1440 矩阵外独立样本） | rc=0，墙钟 2.938s，`errors=[]`，`downloads_open=True`、`preview_on=True`、`crumb_gap=True`、`selected_name` 为长英文文件、预览 `text` | `spot_800_deep_downloads_dark.png`：下载面板（链接输入、「下载到当前目录」、未配置服务提示、「重新连接」、「暂无下载任务」）完整展开在顶栏下方流式区，不悬浮遮挡文件行；下方侧栏/文件面板/预览三栏仍完整，路径胶囊 `C:\ › ... › 五级目录-eta › ...` 内折行未压铅笔钮，长文件名在行内截断不压右对齐 `14 B` 与 `···` |
| 1024 更多扩展条→「下载任务」文字项 | `spot_1024_more_to_downloads`：`MoreToggle` 后真按钮点击扩展条内 `MoreDownloads` | rc=0，墙钟 2.956s，`more_open=False`、`downloads_open=True`、`focus_owner="btn-more"` | `spot_1024_more_to_downloads.png`：更多条执行后自动收起，下载面板展开，「更多」按钮带主色焦点边框，文件区与侧栏无重叠；长中英文文件名完整可读 |
| 行右键菜单物理 Esc 焦点归还（新路径） | 真实 Win32 `SendInput` Esc（脚本只发 `SelectItem:0` 与 `ItemCtx:0` 打开菜单，不发 `ClearSelFilter`；脚本尾部 `150:send:0:Tick` 保活防脚本结算即退出） | rc=0，墙钟 5.625s，`errors=[]`；非 `Tick` 分发序列严格为 `SelectItem` → `ItemCtx`（`ctx_id=0, focus_owner=menu-ctx`）→ `ClearSelFilter`（`ctx_id=-1, focus_owner="main-list"`，`selected_id=0` 与原行 `selected_name` 保持） | `spot_real_esc_ctx_final_before_esc.png` 与 `spot_real_esc_ctx_final_after_esc.png`：Esc 前菜单打开，Esc 后菜单关闭、原行仍选中 |
| 下载入口按钮与消息 | `test_controls_execute_core_flows`（重跑）+ 上述两个自开下载面板场景 + 代码核对 | 工具栏常驻「下载」图标+文字钮（`title: "下载任务"`，`ToggleDownloads`），扩展条另有「下载任务」文字项；`ToggleDownloads` 在 `package_actions` 中 `disabled: false` 且可开关面板 | 上述两张下载面板截图 + `test_controls_execute_core_flows.evidence.json`；下载面板内部提示「未配置下载服务地址」为独立环境未配置服务地址的正常业务提示，入口本身完全可用 |
| 模态弹层物理 Esc 焦点归还（F-01 反例与正控） | 同一 `replay_f01_modal_esc.py` 下：物理 Esc 分别作用于 `NewFolderOpen`、`StartRename:0`、`DeleteSel`（及同场对照 `MoreToggle`），并用程序化 `send:ClearSelFilter` 作用于同一 `DeleteSel` 弹层做正控 | 见 §6 F-01 精确数据表：三个模态物理 Esc 均 0 次 `ClearSelFilter`、弹层保持 `true`；对照 `MoreToggle` 物理 Esc 1 次 `ClearSelFilter`、关闭且 `focus_owner="btn-more"`；正控脚本消息 1 次即关闭并置 `main-list` | `f01_phys_esc_new_after_esc.png`、`f01_phys_esc_rename_after_esc.png`、`f01_phys_esc_confirm_del_after_esc.png` 经目视确认弹层仍在屏幕中央；`spot_real_esc_ctx_final_after_esc.png` 显示非模态菜单正常关闭 |

注：抽查过程中本复审员曾出现两轮临时脚本时序失误（`tick=15` 在 boot 完成前触发、`tick=135` 在 4.0s 物理 Esc 之后才触发，导致 Esc 落在弹层打开之前）。这些无效时序产物（`spot_real_esc_ctx_close*.png/json` 非 `final` 版本等）如实保留在 `review-shots/` 供追溯，**不作为通过或失败证据**；有效证据仅为上表与 F-01 统一重跑结果。

## 5. Work 已声明限制的独立裁定

**(a) 运行时主题切换与「切换主题不改变选择」判定**：

- 已核实宿主事实：ACE 脚本动作集合（`ace_node_desktop.rs:9345-9435` 的 `parse_env_script`）只有 `await-page/click/clickmsg/type/await-click/await-type/send/close/late/reopen`，没有运行时宿主 `SetTheme` 推送动词；`NativeThemeCarrier` 位于 AutoOS 桌面协议宿主层（`desktop_protocol/native_theme_carrier.rs`）。在独立 `--internal-vm-exec-ace` 车道内无法经脚本触发宿主运行时 `SetTheme`，因此 work 不交付「点了只翻转 `dark_mode` 而不重染原生 token」的自换肤按钮是合理且符合 `theme-adoption.md` 宿主跟随原则的。
- 「切换主题不改变选择」的明确结论：在**本计划独立 ACE 车道可验证范围内判为成立**，理由：(1) 代码上 `dark_mode` 仅用于 `design.mode`（`app.at:182,438`），全工程无任何消息 handler 修改 `dark_mode` 或在主题相关逻辑中触碰 `sel_paths`/`selected_id`/`search_q`/`preview_*`；宿主 `SetTheme` 对该变量的回写不会触发选择重置；(2) `AUTO_UI_THEME=dark` 与 `light` 两条宿主启动轨真窗均验证选中行（`bg-accent`+左竖条）、文本预览与筛选各自完整（本次重跑浅色测试及双主题截图目视均通过）。(3) 残余未覆盖点仅为 AutoOS 桌面宿主内由 `NativeThemeCarrier` 推送 `SetTheme` 瞬间的实机联验，列入 merge/AutoOS 台账联验项而非本计划阻断项。

**(b) Vue `gen-vue` 阻断**：确认与基线同为 `EXPLORER-010-VUE`（本次隔离复现 `rc=1` / 18.448s，错误串一字不差）。PLAN-012 AC-01..03 未把 Vue 生成运行列为通过硬门，且计划 §6 明言「生成阻断单列」，work 亦未标通过。**接受该单列阻断，不阻断本次 final pass 判定（本次 needs_fix 与 Vue 无关）**。

**(c) Linux A2R 实窗未执行**：核对 Plan §7 AC-01..AC-04 文本，均未列 Linux A2R 硬门（§3 技术栈虽提及「Windows 桌面与 Linux A2R 实窗、Vue 窗口分别核验」，但 §6/§7 具体验收未把 A2R 实窗纳入 AC，且 PLAN-010 终审同样未将 A2R 列入 Windows ACE 交付门）。裁定：属已披露的平台覆盖边界，不阻断本计划；merge 时须在 AutoOS 台账如实登记 A2R 未在本计划实测。

**(d) `test_selection_over_window` `script_settled` 抖动**：本次亲自在未改动基线 `app.at` 上复现（3 跑 2 败同签名），并证明失败运行中全部功能断言在 evidence 内为真。**接受其为基线同现宿主抖动，不阻断本计划 AC**；正式套件 2 跑失败记录已保留，merge 台账应如实记录而不能把该套件写成候选 3/3 正式通过。

## 6. Findings 与非阻断观察项

### F-01（阻断 finding）物理键盘 Esc 无法退出任何 `alert-dialog` 模态，SPEC §3 / 设计 §5 的 Esc 分层归还焦点契约对模态不可达

- **ID**：F-01
- **严重度**：major（不造成数据破坏，但属本计划 SD-02 规范交付与 AC-03 弹层退出/焦点合同在真实键盘路径上的功能缺失与规范失实；5 个新增 handler 分支对物理键盘为死分支）
- **违反的判据/不变量**：AC-03（弹层退出与焦点归还）、SD-02 的 `SPEC.md` §3 新增条款「Esc 唯一入口在 `ClearSelFilter`，按层优先级一次只关一层：粘贴冲突 → 重命名 → 新建 → 删除确认 → 多选删除确认 → …」以及 `docs/design/explorer-layout.md` §5 表格中新建/重命名/删除确认模态的「Esc (`ClearSelFilter`) / Esc」退出方式与焦点归还承诺。
- **代码路径**：
  - 本仓：`src/front/app.at:1314-1425`（5 个 `alert-dialog`：`new_modal_open`、`rename_open`、`confirm_del_open`、`confirm_multi_open`、`paste_conflict_open`）；`src/front/app.at:2483-2498`（`ClearSelFilter` 前 5 个分支）。
  - 框架根因（只读定位，未改框架）：
    1. `D:/autostack/auto-ui/crates/auto-ui-runtime/src/ui/ace_node_desktop/widgets/composite.rs:201`：`alert-dialog` 生成 `View::Popover` 时显式写 `on_dismiss: (kind != "alert-dialog").then(|| self.action(close_action))`，即模态框的 `on_dismiss = None`。
    2. `D:/autostack/auto-ui/crates/auto-ui-runtime/src/ui/iced/popover.rs:922-928`：`Popover` 收到 `Escape` 键时无条件执行 `dismiss(shell, &self.on_dismiss); shell.capture_event();`——`on_dismiss=None` 时 `dismiss` 不发任何消息，却照样 `capture_event()`。
    3. `D:/autostack/auto-ui/crates/auto-ui-runtime/src/ui/iced/renderer/subscriptions.rs:334-337`：全局快捷键订阅检查 `status == Captured` 直接 `return None`，于是 `actions` 中 `shortcut: "Escape"` 的 `ClearSelFilter`（`app.at:147`）永不派发。
  - 对照：更多扩展条是普通流式 `row`、地址编辑不是 popover、行菜单 `popover` 虽有 `on_dismiss` 但实测也未拦截 `ClearSelFilter`（`CtxClose` 或 `ClearSelFilter` 均正常退出），故这些非 `alert-dialog` 弹层 Esc 正常。
- **复现输入与命令**：
  - 环境：`cwd = D:/autostack/auto-explorer-p012`，`AUTO_UI_TOOL_BIN=D:/autostack/auto-ui/target/debug/auto-ui-tool.exe`、`AUTO_LANG_ROOT=D:/autostack/auto-lang`、`AUTO_UI_ROOT=D:/autostack/auto-ui`、`AUTO_AV_CACHE_DIR=D:/autostack/plan-artifacts/explorer-plan-012/cache-final`（先确认 `test_explorer_layout.cache_ready() == True`）。
  - 直接命令：`python -B D:/autostack/plan-artifacts/explorer-plan-012/review-shots/replay_f01_modal_esc.py`（脚本内置自建临时目录、Win32 `SendInput` 注入真实 Esc 与清场）。
  - 核心输入序列：`AUTO_UI_SCRIPT = "1:send:0:Tick,2:send:0:Tick,3:send:0:Tick,4:send:0:Tick,50:send:0:SelectItem:0,70:send:0:<打开步骤>,150:send:0:Tick"`，`AUTO_VM_WINDOW=1024x720`，`AUTO_UI_HOLD_MS=20000`，在进程启动后约 4.2s（弹层已打开）对聚焦的 ACE 窗口 `SendInput` 发送 VK_ESCAPE 按下+抬起。打开步骤分别取 `NewFolderOpen`、`StartRename:0`、`DeleteSel`，对照取 `MoreToggle`；正控则将 `90:send:0:ClearSelFilter` 直接作为消息送入。
- **期望 vs 实际**（统一一次重跑结果，完整 JSON 在 `review-shots/f01_replay_summary.json`）：

  | 用例 | 输入 | `SendInput` 返回值 | `ClearSelFilter` 分发次数 | 退出后 `open` 标志实测 | `focus_owner` | rc / 墙钟(s) |
  |---|---|---|---|---|---|---|
  | `phys_esc_new` | 物理 Esc，`new_modal_open` | 2 | **0** | **期望 false，实际 `new_modal_open=true`** | 期望 `btn-new-folder`，实际 `main-list`（弹层未退） | rc=0 / 5.576 |
  | `phys_esc_rename` | 物理 Esc，`rename_open` | 2 | **0** | **期望 false，实际 `rename_open=true`** | 期望 `main-list` 并恢复行选中，实际弹层未退 | rc=0 / 5.638 |
  | `phys_esc_confirm_del` | 物理 Esc，`confirm_del_open`（弹层内无输入框，排除文本框吞键） | 2 | **0** | **期望 false，实际 `confirm_del_open=true`** | 期望 `main-list`，实际 `main-list`（弹层未退） | rc=0 / 5.618 |
  | `phys_esc_more_control`（同场对照） | 物理 Esc，`more_open` | 2 | 1 | `more_open=false`（符合期望） | `btn-more`（符合期望） | rc=0 / 5.566 |
  | `programmatic_clearselfilter_posctrl`（正控） | 脚本 `send:ClearSelFilter` 于 `confirm_del_open` | — | 1 | `confirm_del_open=false`（handler 分支逻辑本身正确） | `main-list` | rc=0 / `errors=[]` |

  所有运行 `errors=[]`。`f01_phys_esc_new_after_esc.png`、`f01_phys_esc_rename_after_esc.png`、`f01_phys_esc_confirm_del_after_esc.png` 与 Esc 前画面一致，弹层仍在屏幕中央。既有正式用例 `test_real_keyboard_esc_closes_overlays` 之所以通过，是因为它只测了 `more_open` 与 `addr_editing` 两个非 `alert-dialog` 场景；`test_overlay_close_restores_focus_model` 全部用按钮取消，未覆盖模态物理 Esc。
- **最小修复方向与复核 oracle**（二选一，均属本计划有界 work 修复，不需重定 AC）：
  - **方案 A（兑现 SPEC/设计已写的 Esc 模态退出）**：使 `alert-dialog` 的 Escape 能够触发对应取消 handler（`CancelRename`、`NewModalClose`、`CancelDelete`、`CancelDeleteSel`，粘贴冲突保持不自动提交），并在 `FocusReturn` 后归还焦点。由于 `popover.rs` 在派发内容子控件之前捕获 Escape，`app.at` 内层 `onkeydown` 无法拦截；若框架不改（且本计划不越权改 `auto-ui`），可将模板中这 4 类需 Esc 的模态改用支持 `on_dismiss` 的容器/弹层形式（或给 `popover` 配置等价模态样式与关闭回调），注意保持 checkbox 计数不变量与 `alert-dialog-cancel/action` 按钮路径。修复后须满足：在新增或修改的真实键盘用例中对至少新建/重命名/删除确认模态用 `SendInput` Esc 实测弹层关闭、只多一层退出、焦点归还符合 SPEC §3，且 `review-shots/replay_f01_modal_esc.py`（或等价新脚本）中三个 `phys_esc_*` 用例 `ClearSelFilter`（或直接取消消息）按预期触发、`open` 标志变 `false`。
  - **方案 B（对齐已批准 AC 与规范文本到实际行为）**：核对 AC-03 原文仅要求「弹层退出后焦点回原控件」（取消按钮路径已全部验证通过，并未要求模态必须物理 Esc 关闭），则修正 `SPEC.md` §3 与 `docs/design/explorer-layout.md` §5：删除「Esc 一次关一层覆盖新建/重命名/删除确认/多选删除确认」的不实承诺，明确写为「扩展条、地址编辑、行右键菜单支持 Esc 退出并归还焦点；`alert-dialog` 模态框因桌面模态 popover 捕获 Esc 且无 dismiss 回调，当前经「取消」按钮退出并归还焦点」，并同步清理或注释说明 `ClearSelFilter` 中仅脚本可达的模态分支。复核 oracle：规范文字与真窗物理 Esc 实测行为逐句一致，且既有按钮退出焦点归还测试与真实 Esc 测试全过。若 merge 评审认为键盘 Esc 关模态属基本桌面可访问性必需，则必须走方案 A。
  - 修复完成后重跑 `test_explorer_layout.py` 全 8 例（如新增用例则逐例 ≤10s）并重走 AC-04 复审。

### 非阻断观察项（不要求单独阻断，建议修复轮顺手处理或 merge 核对）

- **N-1（`ClearSelFilter` 模态分支可达性）**：即 F-01 的代码层表现；无论选方案 A 或 B，都不应把只能由 `send:ClearSelFilter` 脚本触发的分支当作真实键盘行为写入 SPEC。
- **N-2（`more_open` 快捷键守卫覆盖措辞）**：SPEC §3 写「`more_open` 纳入导航/打开/重命名/预览等全局快捷键守卫」，但历史导航 `GoBack`/`GoForward`/`GoUp`（对应 `Alt+Left`/`Alt+Right`/`Backspace`，`app.at:3638-3670`）以及 `DeleteSel`/`PasteInto` 未加 `more_open` 守卫（扩展条打开时按 Backspace 仍会 `NavTo` 上一级且 `more_open` 保持打开）。设计 §6 对 Backspace/Alt+方向写的是「保留原守卫」相对诚实。建议在 `GoUp/GoBack/GoForward` 补 `more_open` 守卫（一行条件，低风险）或将 SPEC §3 措辞收窄为「列表方向键导航」。
- **N-3（模型焦点微边界，不影响画面主流程）**：
  - `PasteFinish`（`app.at:3127-3147`）未显式置 `focus_owner = "main-list"`，若触发粘贴前 `focus_owner` 为其他按钮名则保持原值；与设计 §5 粘贴冲突行写的固定 `main-list` 略有出入。
  - `ExecuteDelete` 路径中 `SelectItem(-1)` 会把 `focus_owner` 置为 `main-list`（结果符合预期），但 `focus_row_path` 未清空；`RetryLoad`/`ErrorBack` 在路径与 `home` 全空的极端退化下清 `load_error` 后未立即 `SyncListPhase()`（下一拍 `Tick` 恢复）。
- **N-4（极窄 534×400 逻辑宽超出规格下限）**：work 的 `eq150_534x400_more.png`（534×400 逻辑像素，低于本计划 800×600 最小档）中，顶栏「更多」按钮被挤压成细条、文字不绘，更多扩展条中「显示 / 隐藏侧栏」与「收起」被裁出右缘；面包屑末段紧贴铅笔钮。正式三档（1440/1024/800）及 683×480 逻辑宽均无此问题，故不违反 AC-02 三档要求。另外说明：DPI 逻辑像素本身已按系统缩放归一化字号，800 逻辑宽在 150% 与 200% DPI 下的布局比例基本一致，设计 §3 把「物理 800px @150% = 533 逻辑宽」作为 150% 缩放等效属于更严苛的窗口缩小压力测试而非真实 800 逻辑窗的 DPI 缩放；无需为此改代码，但文档表述可在后续顺手校准。

## 7. 冻结文档增量与 pending closeout gates

- 文档增量核对：`supersedes_spec_components: []`、`new_spec_components: []`、`touched_goals: []` 保持不变，仓库不使用 `specs.json`（未新增），符合 frontmatter 约定。SD-01 已核验一致；SD-02 需随 F-01 修复同步收敛。merge 负责规范发布，不在 review 阶段发布。
- Pending closeout gates（留归各自具名负责人，本次 `needs_fix` 不进入 merge）：
  1. **work（紧接 F-01 修复）**：按方案 A 或 B 修复 F-01，建议顺手处理 N-2；同步 SPEC §3 与 `docs/design/explorer-layout.md` §5 相关文字；新增或调整真实键盘覆盖（若改代码/测试）并重跑 `test_explorer_layout.py` 保持 8/8（或新增数）全过且新增例 ≤10s。
  2. **T-04 / 独立复审（final 复核）**：在新冻结候选 commit 上针对 F-01 复跑 F-01 replay 脚本与布局套件，确认 SPEC/设计/实测一致后再给 `pass`；`reviewed_commit` 届时绑定新候选。
  3. **T-05 / merge（AC-05）**：归档计划到 `docs/plans/archive/` 并修正设计稿/计划互链；`docs/ROADMAP.md` B 项补齐实装/复审证据链接；核对远端提交、AutoOS 组合指针并在 AutoOS 台账如实登记：AutoOS 宿主运行时 `SetTheme` 瞬间选择保持联验、`EXPLORER-010-VUE` Vue 生成阻断、Linux A2R 本计划未实测、以及基线同现 `test_selection_over_window` `script_settled` 抖动（不得把候选正式套件写为 3/3 全过，除非后续运行真实全过）。

## 8. 结论

本次终审在精确 `c5408bb4a15d4479a22d6e1e0b16b51e39b2f7f8` 上独立完成了代码审读、缓存/无隐式构建追踪、机器占用检查、布局套件全量重跑（8/8，逐例 2.832–6.504s 均 ≤10s）、`test_quick_filters` 双跑及基线抖动亲证、`gen-vue` 隔离阻断核实、work 矩阵与状态截图目视核对，以及 6 组独立 AC-04 实窗与真实键盘 Esc 抽查。布局三档双主题、窄窗收纳、长路径坍缩、四态状态机、下载入口与按钮/非模态 Esc 焦点归还均表现良好；但 F-01 证明物理 Esc 对全部 `alert-dialog` 模态被框架层捕获且不关闭弹层，与本计划写入 `SPEC.md` §3（SD-02）及设计 §5 的 Esc 分层退出/焦点归还契约直接冲突。因此本次 final review 判 **needs_fix**，按本仓库既有惯例将 Review 文档提交于独立文档 commit（`reviewed_commit` 不变），共享计划账本在主检出以 `git commit --only` 单文件更新为 `status: executing`，待有界修复后进行针对性复审。

## 9. 修复后聚焦复验（Round 2 · repair round 1 re-review · review_scope: final）

- **复验范围**：从首轮 F-01 反例与正控、`04a515c..41500b7` 实际修复 diff 与 N-2/N-3 受影响路径出发做独立核对，非复述 work 说明。新 `reviewed_commit` = `41500b7468cd11a6dfc36e446e5ff606f88854a9`；`plan_revision: 1` 未变。F-01 采用首轮 Review 给出的**方案 B**（对齐 SPEC §3 与设计稿到已验证的 AC-03「弹层退出后焦点回原控件」合同，AC-03 原文一字未改、未弱化）。
- **工具与缓存身份**：与首轮完全同一 debug `auto-ui-tool.exe`（SHA-256 `13e77f3a…8acc6`）、同一 `AUTO_LANG_ROOT`/`AUTO_UI_ROOT`；`cache-final` 实测 `test_explorer_layout.cache_ready() == True`，`cache-qf3` 实测 `test_quick_filters.cache_ready() == True`。新增消息 `CtxRename`/`CtxDelete`/`GoForward` 已纳入 `PREP_MESSAGES` 体外预热清单；测试体仍由 `setUp` 强制 `cache_ready()`，体内零 Cargo/外部编译（首轮已追踪 `run_ace_explorer`/`Popen` 与宿主 `app-fast-v1` 进程内缓存路径，本轮未新增任何外部构建入口）。工具为 debug profile。
- **机器占用**：布局全量首跑前与第二次全量复跑前分别用 PowerShell CIM 核查，cargo/rustc/nextest/linker 及并发 ACE 测试进程均为 0（busy=0），无排队等待。复验输出目录独立使用 `D:/autostack/plan-artifacts/explorer-plan-012/review-shots-r2/`，未覆盖首轮 `review-shots/`。

### 9.1 本轮实跑测试与耗时（保留所有尝试，含首跑偶发失败）

| 测试模块 / 实际范围 | 结果与计数 | 准备/构建 | 发现(s) | 测试(s) | 清理(s) | 总墙钟(s) |
|---|---|---|---|---|---|---|
| `test_explorer_layout.py` 全量第 1 跑（`python -B -m unittest discover -s tests -p test_explorer_layout.py -v --durations=15`） | **9/10 通过，1 失败保留记录**：`test_real_keyboard_esc_closes_overlays` 报 `len(esc_rows)=1 != 2`；0 跳过 | 复用 `cache-final`（`cache_ready=True`，未跑 `--prepare`） | 未单独拆 | 41.472（unittest） | 含于各例 `elapsed` | 41.741 |
| `test_real_keyboard_esc_closes_overlays` 单独连跑 3 次（`PYTHONPATH=tests python -B -m unittest test_explorer_layout.ExplorerLayout.test_real_keyboard_esc_closes_overlays -v`） | **3/3 全过** | 同上复用 | — | 6.231 / 6.237 / 6.247 | 含于各例 | 3 次合计约 19s（shell 总段 19.497 含少量启动） |
| `test_explorer_layout.py` 全量第 2 跑（同命令复跑） | **10/10 通过，0 失败，0 跳过** | 同上复用（复跑前 busy=0） | 未单独拆 | 41.432（unittest） | 含于各例 `elapsed` | 41.684 |
| `test_quick_filters.py` 第 1 跑（`cache-qf3`，未改正式条件） | 2/3 通过，`test_selection_over_window` 同一 `script_settled=false`（`hold_ms=8100`）失败，其余 2 例通过 | 复用 `cache-qf3`（`cache_ready=True`） | 未单独拆 | 16.776 | 未单独拆 | 16.999 |

**10 个新用例逐例计时表**（均为本计划新增用例，含 setup/子进程/断言/清理；两次全量均逐例内嵌 `assert_under_10s()` 且全部 `<10.000s`）：

| 新用例 ID（前缀 `test_explorer_layout.ExplorerLayout.`） | 行为与判定器摘要 | Profile | 全量第 1 跑 elapsed(s) | 全量第 2 跑 elapsed(s) | ≤10s 门 |
|---|---|---|---|---|---|
| `test_controls_execute_core_flows` | 核心工具/筛选/预览/收藏/下载按钮流与 action 面 | debug ACE | 4.740273 | 4.702736 | Pass |
| `test_empty_nomatch_loading_and_reset_button` | loading/empty/nomatch/ready 状态机与清除筛选真钮 | debug ACE | 4.111948 | 4.079461 | Pass |
| `test_error_retry_and_back_buttons` | 错误保留原目录、Retry 失败保持、ErrorBack 真钮恢复 | debug ACE | 3.303435 | 3.255522 | Pass |
| `test_light_theme_real_window_selection` | 浅色真窗选中与文本预览保持、浅背景像素 | debug ACE | 2.765324 | 2.849074 | Pass |
| `test_modal_cancel_buttons_return_focus`（本轮新增） | 右键→重命名真钮开与真「取消」、右键→删除真钮开与真「取消」，行选中/`focus_owner` 归还 | debug ACE | 3.475998 | 3.497934 | Pass |
| `test_more_strip_blocks_navigation_until_closed`（本轮新增） | 扩展条开时 `GoUp`/`GoBack`/`GoForward` 拦截反例 + 收起后 `GoUp` 正常导航正控 | debug ACE | 4.240158 | 4.283665 | Pass |
| `test_more_strip_visible_and_closes_back_to_button` | 1024 扩展条文字标签可见与收起钮归还 `btn-more` | debug ACE | 4.787995 | 4.885971 | Pass |
| `test_narrow_800_controls_present_and_working` | 800×600 侧栏+预览同开、深路径展开、暗色像素与入口面 | debug ACE | 2.901160 | 2.917092 | Pass |
| `test_overlay_close_restores_focus_model` | 新建取消×2、地址取消、扩展条侧栏、右键复制焦点归属 | debug ACE | 4.779377 | 4.720724 | Pass |
| `test_real_keyboard_esc_closes_overlays` | 两次真实 `SendInput` Esc 依次退扩展条与地址编辑，`ClearSelFilter` 恰 2 次 | debug ACE | 6.364739（失败，计数 1） | 6.238736 | 耗时 Pass |

关于第 1 跑唯一失败的独立核查（不掩盖失败，也不误判为代码回归）：evidence `review-shots-r2/test_real_keyboard_esc_closes_overlays.evidence.json` 显示 Esc #1 已正常分发 `ClearSelFilter` 关闭扩展条并置 `focus_owner="btn-more"`；脚本后续 `AddrEdit` 也已执行（`addr_editing=true`、`focus_owner="addr-input"`），此后运行了多拍 `Tick` 才到测试计划的 Esc #2 时间点。测试内对两次 `send_real_esc()` 返回值的断言 `assertEqual(n, 2)` **均已通过**（OS 确认 2 个键盘事件已注入系统队列），但第 2 次 Esc 未在应用产生任何键盘分发，最终 `addr_editing=True`、`errors=[]`。随后同一未改代码单例 3/3 连过、全量第 2 跑 10/10 过，且第 2 次全量中该例 `ClearSelFilter` 恰好 2 次。判断为共享桌面下 `SetForegroundWindow` 后焦点/IME 瞬时外部窗口抢占导致的一次物理按键投递丢失（测试环境偶发，非本计划 handler 或布局回归），如实记录并建议 merge 回归时知悉该既有真实键盘用例的外部输入敏感性。耗时方面所有尝试全部 `<=6.365s <10s`。

`test_quick_filters.py` 本次 1 跑逐例时间：`4.228338 / 3.410675 / 9.136281s`；失败时 stderr 同样为 `FAST-HIT` 与 5 个目标 handler 全 `CACHE-HIT`，末行为 `node desktop verification deadline reached (frames=125, min_frames=2, script_settled=false)`，与首轮亲自在未改动基线复现的基线同现抖动签名一致。补充透明说明：本轮这一跑 QF 与 F-01 replay 脚本曾并行执行（两脚本窗口有重叠），但 QF 失败签名、缓存命中与 handler 完成特征与首轮串行及基线实跑完全相同，结论不变；F-01 replay 自身的物理 Esc 对照项（`MoreToggle`）在该轮已正确收到按键并关闭，结果自证有效。`gen-vue` 源码入口与 `back.api`/`fpack` 下载导入在 `04a515c..41500b7` 零改动，直接复用首轮隔离副本亲测的 `EXPLORER-010-VUE` 阻断证据，不重跑。

### 9.2 F-01 / N-2 / N-3 closure 表

| 项 | 首轮问题 | 修复核对（代码 diff + 实跑） | 复验 oracle 与实测证据 | Closure |
|---|---|---|---|---|
| F-01（AC-03 / SD-02） | 物理 Esc 在 `alert-dialog` 模态被框架 `on_dismiss=None` popover 捕获，`ClearSelFilter` 模态分支对物理键不可达，而 SPEC §3/设计 §5 声称 Esc 可关模态 | 采用方案 B：`SPEC.md` §3、`docs/design/explorer-layout.md` §5 表格与下文、§6 键位表全部改为如实写明物理 Esc 仅对扩展条、地址编辑、行右键菜单有效，模态退出走常显「取消」钮（`NewModalClose`/`CancelRename`/`CancelDelete`/`CancelDeleteSel`）或完成钮归还焦点；`ClearSelFilter` 模态分支明确标注为程序化调用路径。AC-03 原文未改 | ①本轮复跑 F-01 replay（`review-shots-r2/f01_replay_summary.json`）：三个模态物理 Esc 均 `ClearSelFilter` 0 次、模态保持 `true`（墙钟 5.79 / 5.919 / 5.904s，截图 `f01_phys_esc_confirm_del_after_esc.png` 目视弹层仍在），与文档描述完全一致；同场 `MoreToggle` 对照物理 Esc 1 次 `ClearSelFilter`、关闭且 `btn-more`；程序化正控关闭 `confirm_del_open` 并置 `main-list`。②新增 `test_modal_cancel_buttons_return_focus` 用 `await-click` 真按钮先证 `rename_open`/`confirm_del_open` 开，再证 `CancelRename`/`CancelDelete` 后关闭、`focus_owner="main-list"`、原行 `selected_name="item1.txt"`/`selected_id=0` 恢复（两次全量均过，3.476s/3.498s）。③另做单窗口实窗截图抽查，6 个按钮动作后两弹层均关、`item1.txt` 选中高亮（截图 `test_modal_cancel_buttons_return_focus.png` 目视核对）。SPEC/设计与实测逐句一致，AC-03 满足 | **Closed** |
| N-2（`more_open` 守卫） | `GoBack`/`GoForward`/`GoUp`/`DeleteSel`/`PasteInto` 未守卫 `more_open` | 5 个 handler 首行加 `if .more_open { return }`；`More*` 内部 handler 不调用这几个方法（`MoreReload` 调 `ReloadCurrent` 不受影响）；SPEC §3 守卫清单同步更新 | `test_more_strip_blocks_navigation_until_closed`（两次全量均过：4.240s/4.284s）反例证明扩展条打开时 `GoUp` 后路径仍为 `root/sub`（`more_open="true"`）、`GoBack` 路径仍 `root/sub`；正控证明 `MoreClose` 后 `GoUp` 正常导航回 `root`（`more_open="false"`）。正常关闭后行为无副作用 | **Closed** |
| N-3（焦点与状态瞬态） | `PasteFinish` 未固定 `main-list`、`ExecuteDelete` 留 `focus_row_path`、空目标 `RetryLoad`/`ErrorBack` 滞后一拍同步 | `PasteFinish` 尾部与 `ExecuteDelete`（顶部与尾部）清 `focus_row_path=""` 并置 `focus_owner="main-list"`；`RetryLoad`/`ErrorBack` 分支末尾补 `.SyncListPhase()`。纯 AutoLang 标量与既有方法调用，`vm`/`non-vm` 分支结构未动（全套件真 VM 实跑通过无语法问题） | 布局 10 例全过（含错误重试/返回、核心流与焦点模型用例）；全空路径下 `SyncListPhase()` 现立即按 `load_error==""` 重算五态。极微小边缘：`PasteFinish`/`ExecuteDelete` 尾部在 `NavTo` 后无条件置 `main-list`，仅在原地 `NavTo` 同时失败这一极罕见瞬时会覆盖错误态 `btn-retry` 焦点环，不影响本次 AC，作为非阻断注记保留 | **Closed** |
| N-4（534×400 超规格压力） | 低于 800×600 下限逻辑宽下扩展条挤压 | 设计稿 §7.2 末尾明确标注 534×400 低于正式三档下限、不计入 AC-02 也不声称完整不折行 | 文档表述诚实一致 | **Closed** |

### 9.3 AC、SD 与仓库纪律最终核对（绑定 `reviewed_commit = 41500b7`）

- **AC-01**：通过（同首轮；设计稿尺寸图、双主题 token 状态表、窄窗收纳与 PLAN-013 焦点/方向/键位追溯合同完整，且 §7 已更新为修复后源码哈希 `c531d450…`）。
- **AC-02**：通过（三档双主题单面板无控件覆盖或丢失，导航/筛选/收藏/下载入口/预览正常，主题选择保持结论同首轮：模型与双 `AUTO_UI_THEME` 启动轨内成立，AutoOS `NativeThemeCarrier` 运行时 `SetTheme` 瞬间列为宿主联验项）。work 在修复后源码上重跑了 `matrix_v3` 14/14（本轮复审未重复跑整套矩阵，复用首轮亲自重跑布局用例及本轮全量 10 例中的浅色/800 实窗截图用例并辅以本轮实窗截图；10 例中的 `test_light_theme_real_window_selection` 与 `test_narrow_800_controls_present_and_working` 均在本轮亲自重跑通过并产出新截图）。
- **AC-03**：通过（四态可区分、重试/返回可用、弹层经取消/收起/菜单项/有效物理 Esc 路径退出后焦点回原控件或主列表；模态物理 Esc 边界已如实写入 SPEC §3 与设计 §5，不再是虚假承诺）。
- **AC-04**：通过（两轮均由未参与实现的独立 reviewer 在同一冻结候选上对照三种设计稿独立抽查窄窗、长路径/长文件名、焦点恢复与下载入口，记录复核证据与剩余边界）。
- **SD-01**（SPEC §1.5、§2）与 **SD-02**（SPEC §3）：均与实现及实测行为一致；AC-03 文字未变，`supersedes_spec_components`/`new_spec_components`/`touched_goals` 仍为 `[]`，无 `specs.json` 写入；checkbox 不变量（行 1 + 表头 1 + 粘贴冲突模态 1）保持。

### 9.4 最终结论与 merge-owned pending closeout gates

- **最终 verdict：`pass`（review_scope: final，reviewed_commit `41500b7468cd11a6dfc36e446e5ff606f88854a9`）。** 首轮唯一阻断项 F-01 与非阻断顺手项 N-2/N-3/N-4 均已闭合；10 个新用例耗时全部 ≤10s（最大实测 6.365s）、无隐式构建、缓存源绑定有效。Plan 进入 `status: reviewed`、`current_step: 4`、T-04 勾选。
- **Merge-owned pending closeout gates（T-05 / AC-05 负责，本次复审绝不提前标完成）**：
  1. 归档 Plan 到 `docs/plans/archive/` 并修正文档互链与链接可达性（归档后本 Review 链接需指向归档后正确相对路径）；`docs/ROADMAP.md` B 项补齐实装证据与复审记录链接（当前已链接设计稿）；AC-05 归档记录追溯到复审提交（实现候选 `41500b7` 与后续文档提交 SHA）与交付文件。
  2. 核对远端提交与 AutoOS 组合指针，按 AutoOS 组合流程核对交付版本。
  3. AutoOS 台账如实登记验证边界与基线同现项：①AutoOS `NativeThemeCarrier` 宿主运行时 `SetTheme` 瞬间的选择保持联验；②Vue `gen-vue` 因 `EXPLORER-010-VUE`（`back.api`）阻断未交付 Vue 生成验证；③Linux A2R 实窗本计划未执行；④`test_quick_filters.py` 的 `test_selection_over_window` 在固定 `hold_ms=8100` 存在基线同现 `script_settled` 收敛抖动（不得写成正式 3/3 稳定通过，除非后续真实全过）；⑤真实 `SendInput` 键盘用例在共享桌面下存在极低概率的外部焦点/IME 丢键偶发（本轮第 1 跑 9/10 已如实保留，后续复跑 10/10）；⑥`alert-dialog` 模态不支持物理 Esc 关闭（框架 popover 捕获，SPEC §3 已明示模态走「取消」钮退出），若后续宿主/框架支持需在新计划再验收。
