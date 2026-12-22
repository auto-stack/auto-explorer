---
plan_id: PLAN-012
status: archived
feature_name: "文件浏览器布局与视觉层次"
author: [Codex]
created_at: 2026-12-22
updated_at: 2026-12-22
plan_revision: 1
supersedes_spec_components: []
new_spec_components: []
touched_goals: []
affects: [auto-explorer/files]
current_step: 5
total_steps: 5
---

# PLAN-012 · 文件浏览器布局与视觉层次

## 0. 变更摘要

[浏览器优化路线 · B](../../ROADMAP.md) · 本版 P0。用同一套导航、工具和状态样式覆盖单面板、双面板及双面板加预览。先定布局，再改造共用控件和单面板。

## 1. 目标

使用户能一眼分清当前目录、选中文件、活动面板与复制方向。窄窗中仍能编辑路径、搜索、切换面板和执行文件操作。

## 2. 架构方案

窗口共享工具栏、收藏与设备侧栏、文件任务入口和一份预览。文件面板自带历史导航、路径、筛选、视图切换、文件区域和状态条。B 交付可复用布局与单面板，C 接入两个实际面板并验收交互。

## 3. 技术栈

AutoUI 语义主题、现有图标和 AutoLang 视图。浅色与深色均沿用宿主主题，不编辑 vendor 快照。Windows 桌面与 Linux A2R 实窗、Vue 窗口分别核验。

## 4. 需求分析与背景调查

以 `auto-explorer@fb6e71a` 和 2026-12-22 用户确认的 A–G 范围为立项依据。[需求 F1、F2、F8](../../REQUIREMENTS.md)、[设计 §3、8](../../DESIGN.md)、[主题合同](../../specs/theme-adoption.md) 及 [SPEC §1.5、2、3](../../../SPEC.md) 约束现有导航与弹层。`src/front/app.at` 顶栏同时容纳路径、筛选、下载、视图与新建，预览固定宽度。借鉴 [Arke 的语义颜色与焦点状态](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/design.md#L12-L33)。

可与 PLAN-011 的调查并行。先将尺寸和焦点约定交给 PLAN-013，双面板操作归 PLAN-013，预览内容与尺寸记忆归 PLAN-015。 本次授权仅立项。PLAN-007 继续负责下载集成，不改其交付边界。

## 5. 详细设计

- 顶栏保留新建、常用操作、单双面板、预览和更多菜单。合并低频入口时保留可见名称、提示和键盘访问。下载入口、类型计数、Aa 与隐藏项开关仍可到达。
- 单面板路径可编辑。双面板各有路径与筛选，公用侧栏只改变活动侧。两侧各显示项目数和选择数，跨栏命令显示目标方向或目标名。
- 设计默认、悬停、键盘焦点、选中、非活动侧保留选中、禁用、拖动目标。用边框、图标或文字冗余表达活动状态。文件名优先，大小右对齐，日期不随选中跳动。
- 按可用宽度先收纳低频动作、次要列，再折叠侧栏或将预览转为可关闭的覆盖层。保留切回双侧的入口，不静默丢失另一侧状态。长路径折叠仍可展开、编辑。
- 分开设计加载中、空目录、无匹配、权限拒绝、路径失效。无匹配提供清除筛选，失败提供重试或返回。现有 DirListing 只有 ok、path、entries，原因未知时显示通用读取失败。PLAN-014 增补错误分类后再联验细分提示。

### 规范增量

- SD-01 · `SPEC.md` §1.5、§2。由单一顶栏扩展为共享工具与面板内导航，明确窄窗收纳和多种焦点外观。对应 AC-01、02。
- SD-02 · `SPEC.md` §3。补充空态、错误及覆盖层焦点恢复规则。对应 AC-03。

### 设计与路线回写

新增 `docs/design/explorer-layout.md` 记录三种布局、尺寸规则、状态图和快捷键冲突表。`docs/ROADMAP.md` B 项分别链接设计和实装证据。双面板稿件不能代替 C 的验收。

## 6. 测试设计

> **归档后补充（2026-12-22）**　按[统一验证安排](../../ROADMAP.md#plan-011-至-017-验证安排)，执行、复审和合并前只核验本计划新增的布局、状态与焦点行为。已有证据有效时不重复启动 UI。PLAN-011 至 PLAN-017 全部归档后，独立执行一次 Explorer 全套回归。本计划已归档，无需补跑。以下保留原 r1 测试设计和 §9 实际记录，供追溯。

原测试设计包括以下项目。新建设计对照页，取 1440×900、1024×720、800×600 三档，覆盖 100% 和 150% 缩放、长中英文文件名、深路径与空结果。用 `python -B tests/test_quick_filters.py --prepare` 后接 `python -B -m unittest discover -s tests -p test_quick_filters.py -v`。实窗逐键检查路径编辑、菜单关闭以及字号放大后可访问性。Vue 用 `auto-ui-tool gen-vue .` 后验证同场景，生成阻断单列。

## 7. 验收标准

- AC-01 · work · 三种布局都有尺寸图、两套主题、窄窗策略和可追溯到 PLAN-013 的焦点及操作方向说明。
- AC-02 · work · 真窗单面板在三档尺寸下无控件覆盖或丢失，能执行导航、筛选、收藏、下载入口和预览，切换主题不改变选择。
- AC-03 · work · 空目录、无匹配、加载和失败可区分，重试或返回可用，弹层退出后焦点回原控件。
- AC-04 · review · 独立复审在同一候选提交上对照三种设计稿抽查窄窗、长路径、焦点恢复与下载入口，记录复核证据与缺口。
- AC-05 · merge · 归档记录能追溯到复审提交、交付文件和验证范围。核对远端提交与 AutoOS 组合指针。

## 8. 执行步骤

独立检出 `D:/autostack/auto-explorer` 的 `main`。启动 work 时复核基线与依赖，按下列任务登记进度。实施与独立复审顺序使用同一检出。

- [x] T-01 · work · 无前置。梳理 `src/front/app.at` 顶栏、侧栏和底栏，在新建设计文档中交付布局与状态稿（AC-01）。
- [x] T-02 · work · T-01 后用现有主题调整单面板和公用控件，保留 `ToggleDownloads`、`ToggleSidebar` 和预览入口（AC-02）。
- [x] T-03 · work · T-02 后验证实窗、空态、焦点与主题，记录尺寸矩阵，按 §5 更新规范（AC-01 至 AC-03）。
- [x] T-04 · review · T-03 后冻结候选，独立核对 §6、AC-01 至 AC-03，结论写入 §9（AC-04）。
- [x] T-05 · merge · T-04 通过后归档到 `docs/plans/archive/`，更新路线链接并按组合流程核对交付版本（AC-05）。

## 9. 复审记录

- 2026-12-22 · stage: new · PLAN-012 r1 · outcome: pass · next: 待启动 work，先做布局稿。仅完成计划编写，尚无实施或验收结论。
- 2026-12-22 · stage: work · PLAN-012 r1 · status: executing · current_step: 1/5 · 基线 `cf8fc0d`。因 PLAN-011 正在同一主检出 `D:/autostack/auto-explorer` 并行测量未改动的 `src/front/app.at` 基线（§4 允许 A/B 并行，组合规约要求单写入者），经等价局部调整在独立 clone `D:/autostack/auto-explorer-p012`（分支 `plan-012-dev`，base `cf8fc0d`）实施代码与文档，计划状态通过主检出 `git commit --only` 单文件同步，落地阶段合并回 `main`。scratch 为独立目录 `D:/autostack/plan-artifacts/explorer-plan-012`（避开 `plan-012/` 下既有 Reader 材料，已登记 `policy.json` 条目 `explorer-plan-012`）。T-01 完成：设计稿 `docs/design/explorer-layout.md`（commit `aa9e293`），含三种布局尺寸图、双主题语义 token 状态表、窄窗收纳表、PLAN-013 焦点/方向合同与键位冲突裁定。
- 2026-12-22 · stage: work · PLAN-012 r1 · outcome: pass · status: execution_done · current_step: 3/5 · worktree: 独立 clone `D:/autostack/auto-explorer-p012`，branch `plan-012-dev`，base `cf8fc0d`，work 候选 HEAD `c5408bb`（T-02 实现 `6d7526e`、T-03 测试与规范 `c5408bb`，前序设计 `aa9e293`）。`src/front/app.at` SHA-256 `4db1efd2e92cfb337d8545b137efc9f3524aa5c4c8aba093505fec64f865ef30`；debug `auto-ui-tool.exe` SHA-256 `13E77F3A210671B408CA428909FBA1F975E190958431BD04FD726EAAF7BDACC6`（auto-ui `9263a5d`、auto-lang `6766cd8`、Windows x64 Python 3.14）。T-01..T-03 完成，对应 AC-01..AC-03 与 SD-01（SPEC §1.5、§2）/SD-02（SPEC §3）；`ToggleDownloads`、`ToggleSidebar`、预览入口消息均保留。next: review（AC-04、AC-05 留 T-04/T-05）。
  - 测试实际运行表（Windows x64，debug 工具，私有 `AUTO_AV_CACHE_DIR`；全部在测试体外显式 `--prepare`，用例体内零 Cargo/编译；机器占用已查，运行前 CPU 约 25–29%、无 cargo/rustc/link 构建）：
    | 范围 | 结果与计数 | 准备(s) | 发现 | 测试(s) | 清理 | 总墙钟(s) |
    |---|---|---|---|---|---|---|
    | `test_explorer_layout.py`（新增 8 例） | 8/8 通过，0 跳过，均 ≤10s | 80.092（内层 79.866，一次零补漏） | 含于测试内未拆 | 35.216（unittest 报） | 含于用例内 | 35.458 |
    | `test_quick_filters.py` 第 1 跑（新缓存 `cache-qf2`） | 2/3（1 失败保留） | 62.233（`--prepare` rc=0） | 未拆 | 16.511 | 未拆 | 16.729 |
    | `test_quick_filters.py` 第 2 跑（同源码同条件复跑） | 3/3 通过 | 复用第 1 跑准备 | 未拆 | 16.807 | 未拆 | 17.011 |
    | 实窗矩阵 `matrix_v3`（14 个尺寸/主题/缩放等效/状态场景，最终源码） | 14/14 断言通过，rc=0、errors=[] | 复用已预热缓存 | — | — | — | 50.356（单场景 2.39–6.41s） |
  - 新增用例逐例计时（含 setup、子进程与清理；门 ≤10.000s）：`test_controls_execute_core_flows` 4.703s（PASS，搜索/Aa/预览/行选中/清筛选/更多收藏/隐藏开关/下载开合真实按钮输入）、`test_empty_nomatch_loading_and_reset_button` 4.104s（PASS，loading Tick 日志+空目录+无匹配+清除筛选钮）、`test_error_retry_and_back_buttons` 3.802s（PASS，失败保留 current_path、Retry/ErrorBack 真钮点击恢复）、`test_light_theme_real_window_selection` 2.845s（PASS，浅色像素 >230、选中与文本预览不变）、`test_more_strip_visible_and_closes_back_to_button` 5.256s（PASS，扩展条可见与收起钮归还焦点）、`test_narrow_800_controls_present_and_working` 3.029s（PASS，800×600 侧栏+预览同开暗色像素与入口齐全）、`test_overlay_close_restores_focus_model` 5.212s（PASS，新建模态取消/地址取消/扩展条/右键复制焦点归属）、`test_real_keyboard_esc_closes_overlays` 6.265s（PASS，Win32 `SendInput` 两次真实 Esc 各关闭一层并归还焦点，`dispatch_log` 恰好 2 条 `ClearSelFilter`）。早期探索脚本不计入正式用例；修复过程中曾出现超时失败均已在暂存区与后续迭代覆盖，上述为最终源码正式结果。
  - `test_quick_filters` 失败说明与基线对照（不改正式测试条件/断言）：失败均为 `test_selection_over_window` 在固定 `hold_ms=8100` 报 `script_settled=false`，`errors=[]`、5 个目标 handler 全部 `Ok` 执行。未改动基线 `app.at` 在同工具/同条件下正式套件 4 跑 1 过 3 败（同样 3 败均为该用例 `script_settled=false`），单步 A/B 对照两边 `InvertSel` 均在 ~5.1–5.6s 结算但最终 `script_settled` 间歇不收敛。诊断回放（显式放宽 `hold_ms=16000`，非正式通过声明）逐项通过原测试全部 5 组断言（`view_total/render_cap=123/120`、`sel=123/246`、`0`、`1`、`122/244`）。判定为基线同现的宿主测试 `script_settled` 收敛抖动，首败与 3/3 复跑证据均保留在 `D:/autostack/plan-artifacts/explorer-plan-012/final-test-logs/` 供复审独立核查。
  - 设计与视觉修正记录：T-03 实窗截图发现并修正两处纯模型断言漏掉的视觉缺陷——(1) 顶栏「更多」原用 `popover` 时逻辑 `more_open=True` 但实窗内容不可见、触发钮文字不绘，改为流式「更多」工具扩展条（5 个文字项+「收起」，不悬浮遮挡，实窗截图目视核对 1024/800 全可见）；(2) 面包屑 `whitespace-nowrap` 在 683 逻辑宽横向溢出胶囊，改为 `max-w-[6rem] md:max-w-[7rem] xl:max-w-[10rem] truncate` 后 683/534 深路径截图无溢出。另修 `RefreshView` 尾部漏调 `SyncListPhase` 导致 `list_phase` 滞后一拍的问题。
  - 主题、Vue 与平台边界（如实单列，未标通过项绝不声称通过）：①浅色/深色均沿用宿主语义 token（未改 vendor），真窗以 `AUTO_UI_THEME=light/dark` 启动轨核验双主题完整界面与选择/筛选/预览正常；独立 `--internal-vm-exec-ace` 车道无运行时宿主 `SetTheme` 推送脚本入口，应用内 handler 翻转 `dark_mode` 不重染原生 token，故未交付自换肤按钮；早期探针实测 `dark_mode` 模型翻转时 `selected_name`/`sel_count`/`preview_f_name` 保持不变，宿主运行时 `SetTheme` 瞬间的选择保持需在带 `NativeThemeCarrier` 的 AutoOS 宿主联验（详见设计稿 §7.2）。②Vue `auto-ui-tool gen-vue .` 候选 `rc=1`（18.79s）与基线 `rc=1`（13.90s）同报已知 `source.module-missing: module fpack::fp_download_list: unknown module back.api`（DEBTS `EXPLORER-010-VUE`），Vue 生成与运行态单列阻断。③Linux A2R 实窗未执行（`spark-arm64-dev` ARM64 交叉包显式构建车道，本计划 AC 未列 A2R 硬门，参照 PLAN-010 边界如实记录）；`tests/ace_acceptance.py` 未作为本计划通过门运行。④真实键盘 `SendInput` Esc 已覆盖菜单关闭与路径编辑取消；字号放大以逻辑等效窄宽（960/683/534）加固定行高/防溢出约束核验，未改系统全局 DPI。
- 2026-12-22 · stage: review · PLAN-012 r1 · review_scope: final · outcome: needs_fix · status: executing · current_step: 3/5（T-01..T-03 保留完成，T-04 未勾选；Review 文档单独提交 `04a515c8e37d699646b57798db37eb6822b338cf`，位于实现分支 `docs/reviews/plan-012.md`；reviewed_commit 固定为 `c5408bb4a15d4479a22d6e1e0b16b51e39b2f7f8`）。正式 Review：[plan-012.md](../../reviews/plan-012.md)。独立终审在冻结 `D:/autostack/auto-explorer-p012`（实现树干净，`app.at` SHA-256 `4db1efd2…65ef30`、debug 工具 SHA-256 `13e77f3a…8acc6`、`cache-final`/`cache-qf2` `cache_ready()` 均 True、跑前全机无 cargo/rustc 进程）上亲跑与目视核对：①`test_explorer_layout.py` 复审独立重跑 **8/8 通过**，逐例 `elapsed` 为 4.779866 / 4.043424 / 3.309805 / 2.832159 / 5.678097 / 3.158050 / 4.841621 / 6.503670s（全 ≤10s），unittest 35.148s、外层墙钟 35.405s，测试体零外部构建。②AC-01 与 SD-01（SPEC §1.5/§2）通过；AC-02 三档双主题真窗无控件覆盖丢失，入口与选择/预览正常（运行时宿主 `SetTheme` 因独立 ACE 无脚本入口列为 AutoOS 宿主联验残余项，模型与双启动轨选择保持成立）。③独立基线对照亲自复现 `test_quick_filters.py` 的 `script_settled=false`：未改动基线 `app.at`（`e23edcc7…`）固定 `hold_ms=8100` 3 跑 2 败同签名且所有失败运行 evidence 内 5 组功能断言全为 True，候选 `hold_ms=16000` 诊断回放 rc=0 全过，判定为基线同现宿主抖动、不阻断本计划 AC（复审 2 跑正式套件均 2/3，记录保留）；`gen-vue` 隔离副本复现 `rc=1`（18.448s）同一 `EXPLORER-010-VUE`；A2R 未测属已披露非 AC 硬门边界。④AC-04 独立抽查实跑 800 深路径+下载面板+预览同开（rc=0，2.938s）、1024 更多条「下载任务」跳转（`more_open=false`、`downloads_open=true`、`focus_owner=btn-more`）、右键菜单真实 `SendInput` Esc（`ClearSelFilter` 一次、`ctx_id=-1`、`focus_owner=main-list`、行选中保持）均通过；**但发现阻断 finding F-01**：物理键盘 Esc 作用于 `new_modal_open`/`rename_open`/`confirm_del_open` 三类 `alert-dialog` 模态时，`SendInput` 均返回 2 但 `ClearSelFilter` 分发均为 **0**、弹层保持 `true`（墙钟 5.576/5.638/5.618s，截图目视弹层仍在屏），而同场 `MoreToggle` 对照 Esc 关闭且归还 `btn-more`、程序化 `send:ClearSelFilter` 正控立即关闭 `confirm_del_open` 并置 `focus_owner=main-list`。根因为框架 `alert-dialog` 置 `on_dismiss=None`（`composite.rs:201`）且 `popover.rs:922-928` 对 Escape 无条件 `dismiss`+`shell.capture_event()`，`subscriptions.rs:334` 拦截 `Captured` 事件，导致 `app.at:2483-2498` 前 5 个模态分支对真实键盘不可达，与 SPEC §3（SD-02）和设计 §5 的 Esc 分层退出/归还焦点承诺不符（AC-03 / SD-02 判不一致）。next: work 按 F-01 标准 finding 包做有界修复（方案 A 兑现模态物理 Esc 退出+真实 Esc 回归，或方案 B 对齐 SPEC §3/设计 §5 到已验证按钮退出行为；建议顺手核 `GoUp/GoBack/GoForward` 的 `more_open` 守卫），重跑布局套件后重新走 T-04 final 复审。AC-05 与 T-05 仍属 merge pending closeout gates（另含 ROADMAP 实装证据链接、AutoOS `SetTheme` 联验、Vue/A2R/`script_settled` 基线台账如实登记）。

- 2026-12-22 · stage: work · PLAN-012 r1 · repair_round: 1 · outcome: pass · status: execution_done · current_step: 3/5（T-01..T-03 完成；T-04 待复审复验后由 reviewer 勾选）· worktree `D:/autostack/auto-explorer-p012` 分支 `plan-012-dev` · 新候选提交 **`41500b7468cd11a6dfc36e446e5ff606f88854a9`**（前序候选 `c5408bb` 与 Review 文档提交 `04a515c` 均保留在分支历史中；`plan_revision: 1` 未变，本次为有界等价修复与合同措辞校准）。修复后 `src/front/app.at` SHA-256 `c531d4502ca7a7eb115e013596c9bb4e07be0689bdaf1ef5527916aabc62e0aa`。按 reviewer 建议的 F-01 方案 B 执行（未改框架 `popover.rs`、未改 AC-03 验收意图——AC-03 要求“弹层退出后焦点回原控件”，模态取消按钮路径与扩展条/地址编辑/行右键菜单物理 Esc 路径均已实测归还焦点）。next: review 聚焦复验。
  - 首轮发现 closure 表：
    | Finding | 违反的不变量 / 依据 | 覆盖路径与改动 | 永久断言 | 当前结果 / 残余边界 |
    |---|---|---|---|---|
    | F-01（major） | SPEC §3 原写模态 Esc 退出与真键盘实测不符（框架 `alert-dialog` popover `on_dismiss=None` 且捕获 Escape，`subscriptions.rs` 跳过 Captured） | 采用复审方案 B 对齐合同：SPEC §3 与设计稿 §5/§6 如实写明物理 Esc 覆盖扩展条/地址编辑/行右键菜单；`alert-dialog` 模态退出走常显「取消」钮并归还焦点；`ClearSelFilter` 模态分支保留为程序化路径。AC-03 文字未改 | 新增 `test_modal_cancel_buttons_return_focus`（右键→重命名取消与右键→删除取消，先证 `rename_open`/`confirm_del_open` 真开、再证取消后关闭且 `selected_name`/`selected_id` 回原行、`focus_owner=main-list`）+ 原 `test_real_keyboard_esc_closes_overlays` 与 `test_overlay_close_restores_focus_model` 保持 | 修复版布局套件 10/10 通过；残余边界仅为框架物理 Esc 不关闭模态本身（已明确写入 SPEC §3 合同与 Review 边界，非隐藏缺口） |
    | N-2（非阻断顺手收口） | 扩展条打开时 `GoBack/GoForward/GoUp/DeleteSel/PasteInto` 未加 `more_open` 守卫，与 SPEC §3 守卫措辞不一致 | 上述 5 个 handler 首行加 `if .more_open { return }`，SPEC §3 同步列明守卫清单 | 新增 `test_more_strip_blocks_navigation_until_closed`（进入子目录后开扩展条点 `GoUp/GoBack/GoForward` 路径不变；收起扩展条后再点 `GoUp` 正常回上级 `root` 正控） | 通过（正控区分了守卫生效与误禁导航） |
    | N-3（非阻断顺手收口） | `PasteFinish`/`ExecuteDelete` 焦点小残留、空目标 `RetryLoad`/`ErrorBack` 瞬时未同步 `list_phase` | `PasteFinish`/`ExecuteDelete` 固定清理 `focus_row_path` 并置 `focus_owner="main-list"`；`RetryLoad`/`ErrorBack` 尾部加 `SyncListPhase()` | 由相关核心流程、错误重试返回与焦点用例覆盖（10 例套件全绿） | 通过 |
    | N-4（观察项说明） | 534×400 超规格压力尺寸下扩展条末端挤压 | 设计稿 §7.2 末尾明确标注 534×400 低于正式三档下限（800×600），不作为 AC-02 通过尺寸也不声称扩展条完整；§3 已说明 150% 逻辑预算等效非 DWM 缩放 | 文档核对 | 已记录 |
  - 修复后验证计时（最终候选 `41500b7`、`app.at` sha `c531d450…`；测试体外 `--prepare`：布局预热 `86.196s` 一次零补漏通过，QF 新缓存 `cache-qf3` `--prepare` `55.101s` rc=0；跑前 CPU 32.5%、无 cargo/rustc/link）：
    - `python -B -m unittest discover -s tests -p test_explorer_layout.py -v --durations=15`：**10/10 通过**，测试段 `41.286s`、外层墙钟 `41.496s`；逐例 elapsed（含 setup/子进程/清理）依次为：`4.655993, 4.007889, 3.288536, 2.759838, 3.454734, 4.455397, 4.868249, 2.919086, 4.719230, 6.156706` s（按套件 stdout 顺序；新两例分别为 `3.454734s`、`4.455397s`，全部 ≤6.16s < 10s）。原始日志 `final-test-logs/layout_suite_repair1.log`。
    - `python -B -m unittest discover -s tests -p test_quick_filters.py -v`：未改正式测试条件，跑 2 次均 `2/3`（`Ran 3 tests` `16.394s` / `16.485s`，外层 `16.582s` / `16.684s`），唯一失败仍为已知基线同现 `test_selection_over_window` 固定 `hold_ms=8100` `script_settled=false`（复审员首轮已独立判定不阻断 AC）。日志 `final-test-logs/quick_filters_repair1_*.log`。
    - `matrix_v3` 实窗矩阵在修复后源码重跑：**14/14 断言通过**，外层 `47.177s`（`final-test-logs/matrix_v3_repair1.log`）。`gen-vue` 未因本次文档/守卫修复产生新预期——`src/back/api.ts` 与 `app.at` 下载导入未变，Vue 阻断仍为 `EXPLORER-010-VUE`（如复审需要可复跑）。
- 2026-12-22 · stage: review（repair round 1 re-review）· PLAN-012 r1 · review_scope: final · outcome: pass · status: reviewed · current_step: 4/5 · T-04 已勾选（T-05 仍未勾选，merge 所有 closeout gates 不提前完成）。reviewed_commit = `41500b7468cd11a6dfc36e446e5ff606f88854a9`（分支 `plan-012-dev` 实现树在复验前后 HEAD 为该值且 `git status --short` 干净，`app.at` SHA-256 `c531d4502ca7a7eb115e013596c9bb4e07be0689bdaf1ef5527916aabc62e0aa`；`04a515c..41500b7` 仅改 `SPEC.md`、设计稿、`app.at`、`test_explorer_layout.py`）。Review 文档单独提交 **`84f4b36468397ad96aa0a64a3f80414acd0e16f8`**（`docs/reviews/plan-012.md`，文档专用提交，位于 `41500b7` 之后，`reviewed_commit` 不变），正式 Review 链接：[plan-012.md](../../reviews/plan-012.md)。复验环境同首轮（debug `auto-ui-tool` SHA `13e77f3a…8acc6`），`cache-final` 与 `cache-qf3` 跑前实测 `cache_ready()=True`，全量跑前 CIM 查无 cargo/rustc/nextest/linker 占用。本轮实测：①`python -B -m unittest discover -s tests -p test_explorer_layout.py -v --durations=15`（`PLAN012_EVIDENCE_DIR=…/review-shots-r2`）第 1 跑 9/10（仅 `test_real_keyboard_esc_closes_overlays` 报 `ClearSelFilter` 计数 1≠2：Esc #1 与后续 `AddrEdit` 均已生效，两次 `SendInput` 返回值断言=2 均过而第 2 次物理 Esc 未进入应用分发，判断为共享桌面焦点/IME 外部投递偶发丢失，该次 `elapsed=6.364739s`；单独连跑该例 3/3 全过，6.231/6.237/6.247s）；全量第 2 跑 **10/10 通过**，unittest `41.432s`、墙钟 `41.684s`，逐例 `elapsed`：`test_controls_execute_core_flows` 4.702736、`test_empty_nomatch_loading_and_reset_button` 4.079461、`test_error_retry_and_back_buttons` 3.255522、`test_light_theme_real_window_selection` 2.849074、`test_modal_cancel_buttons_return_focus` 3.497934（首跑亦过 3.475998）、`test_more_strip_blocks_navigation_until_closed` 4.283665（首跑亦过 4.240158）、`test_more_strip_visible_and_closes_back_to_button` 4.885971、`test_narrow_800_controls_present_and_working` 2.917092、`test_overlay_close_restores_focus_model` 4.720724、`test_real_keyboard_esc_closes_overlays` 6.238736 s——10 例所有尝试全部 ≤10s，测试体零外部构建。②F-01 按方案 B 闭合：SPEC §3、设计 §5/§6 如实写明物理 Esc 仅覆盖扩展条/地址编辑/行右键菜单，`alert-dialog` 模态经常显「取消」钮退出并归还焦点，`ClearSelFilter` 模态分支明确为程序化路径；复跑 `replay_f01_modal_esc`（输出至 `review-shots-r2`）三个模态物理 Esc 均 0 次 `ClearSelFilter` 且模态保持 `true`（5.790/5.919/5.904s，截图目视弹层仍在），同场 `MoreToggle` 对照 Esc 1 次关闭归还 `btn-more`、程序化正控立即关闭 `confirm_del_open`；新增 `test_modal_cancel_buttons_return_focus` 正反断言加实窗截图确认两弹层取消后关闭、`item1.txt` 选中恢复。N-2 闭合（5 个 handler 首行 `more_open` 守卫 + 新用例 `GoUp/GoBack/GoForward` 拦截反例与收起后 `GoUp` 导航正控均通过）；N-3/N-4 闭合（`SyncListPhase` 与焦点清理无副作用，`vm` 分支真跑通过）。③`test_quick_filters.py`（`cache-qf3`）本轮 1 跑 `2/3`（unittest `16.776s`、墙钟 `16.999s`，逐例 `4.228338/3.410675/9.136281s`，仅已知基线同现 `script_settled` 失败；该跑曾与 F-01 replay 并行窗口重叠但签名与基线完全一致，已在 Review 透明说明）；`gen-vue` 阻断复用首轮隔离亲测 `EXPLORER-010-VUE`（导入未变）。AC-01..AC-04 与 SD-01（SPEC §1.5/§2）、SD-02（SPEC §3）最终全部判一致通过。剩余 **merge-owned pending closeout gates**（归 T-05 / merge，未标完成）：归档至 `docs/plans/archive/` 并修正链接、ROADMAP B 补齐实装/复审证据链接、AC-05 追溯复审提交与远端/AutoOS 组合指针核对，以及 AutoOS 台账如实登记宿主 `NativeThemeCarrier` 运行时 `SetTheme` 选择保持联验、`EXPLORER-010-VUE` Vue 阻断、Linux A2R 未执行、基线同现 `script_settled` 抖动、共享桌面 `SendInput` 偶发丢键边界与模态物理 Esc 捕获说明。

- 2026-12-22 · stage: merge · PLAN-012 r1 · checkpoint: prepared / landed / canonical_verified · 实现审查提交 `41500b7468cd11a6dfc36e446e5ff606f88854a9` 与 Review 文档提交 `84f4b36468397ad96aa0a64a3f80414acd0e16f8` 原样保留在分支祖先中（分支并入主检出 Plan 账本生成合并提交 `bd4f6bb7bb6e5a4d2e8ef8d6810e222f2c625fa1`），主检出 `D:/autostack/auto-explorer` `main` 以 `git merge --ff-only` 从 `18ef698` 快进落地到 `bd4f6bb`，未改 PLAN-011 未跟踪文件 `tests/measure_browse.py`。树内 `src/front/app.at` blob `84dc871952b2fe77b2c326989ae158c7c25e8bba` 与 `41500b7` 完全一致（`git diff 41500b7 bd4f6bb -- src tests SPEC.md docs/design README.md` 为空），`docs/reviews/plan-012.md` 在树。报告 `docs/reports/plan-012.md` 已发布，Plan 已 `git mv` 归档到 `docs/plans/archive/012-explorer-layout.md`，`status: archived`，修正归档与 Review 相对链接，ROADMAP B 项链接更新。AC-01..AC-04 与 SD-01/SD-02 均经独立终审通过（`reviewed_commit` `41500b7`）。T-05 与 AC-05 的远端推送、AutoOS 组合指针核对和清理仍在进行，`current_step` 暂记 4（cleanup/远端核对未完成前不虚增到 5）。

- 2026-12-22 · stage: merge · PLAN-012 r1 · checkpoint: archived / cleaned · outcome: pass · status: archived · current_step: 5/5（T-01..T-05 全部完成）。归档与报告提交 **`920a8d1bdc996839f742e82ccbe11697456e62bb`** 已推送 app 远端（`git push origin main` `cf8fc0d..920a8d1`），`git ls-remote origin refs/heads/main` 实测为 `920a8d1`。AutoOS 子模块 `D:/autostack/auto-os/apps/auto-explorer`（原干净 detached `cf8fc0d`）显式 detach 到该确切交付提交，`check-app-submodules.ps1` 返回 `rc=0`、`[app-submodules] healthy`，gitlink 单独提交 `0057e2c0f3881c6b3cf7e83b2765f2c188455887`；另单独提交 DEBTS 债项 `5cf39b4418a32ef727c148a96e2e9fa1f953e077`（登记 `EXPLORER-012-ACE` `script_settled` 与 `SendInput` 外部投递抖动），两提交非强推至 `auto-os` 远端成功（`e4ed9e4..5cf39b4`），`git ls-remote` 核实 AutoOS `origin/main` = `5cf39b4`、`git ls-tree origin/main apps/auto-explorer` = gitlink **`920a8d1`**，与 app 远端交付提交及子模块本地 HEAD 三方一致（子模块 clean/detached）。AC-05 追溯链：实现/复审 `41500b7` → Review 文档 `84f4b36` → merge `--ff-only` `bd4f6bb` → 归档报告 `920a8d1`（AutoOS pin）→ 最终清理收据子提交。AutoOS 原有他人 WIP（`108` 计划修改、其他未跟踪目录）全部未触碰。清理：`wt-guard.ps1` 对 `D:/autostack/auto-explorer-p012` 返回 clean（exit 0，0 reparse point），已验证全部提交为 `main` 祖先且工作树干净后移除临时 clone（`plan-012-dev` 分支随 clone 删除，主检出无该分支引用）；scratch 大缓存与探针目录已删除。因正式 Review 与 `EXPLORER-012-ACE` 引用了原始重跑脚本与 evidence JSON，按具名持有纪律在 `policy.json`（条目 `explorer-plan-012`）登记未解决问题证据持有：保留 `review-shots`、`review-shots-r2`、`test-shots`、`matrix-v3`、`matrix-v2`、`final-test-logs`、`tools` 子目录，owner=Auto Explorer maintainer，关闭条件为 `EXPLORER-012-ACE` 关闭并转移/归档复现材料后按规则复核删除。

## 10. 待澄清事项

由 B 执行人用 T-01 尺寸稿确认两侧最小可用宽度、覆盖层阈值与键位占用。将实测约束交给 C，再固定分隔条拖动范围。
