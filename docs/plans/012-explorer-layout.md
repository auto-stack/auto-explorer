---
plan_id: PLAN-012
status: execution_done
feature_name: "文件浏览器布局与视觉层次"
author: [Codex]
created_at: 2026-12-22
updated_at: 2026-12-22
plan_revision: 1
supersedes_spec_components: []
new_spec_components: []
touched_goals: []
affects: [auto-explorer/files]
current_step: 3
total_steps: 5
---

# PLAN-012 · 文件浏览器布局与视觉层次

## 0. 变更摘要

[浏览器优化路线 · B](../ROADMAP.md) · 本版 P0。用同一套导航、工具和状态样式覆盖单面板、双面板及双面板加预览。先定布局，再改造共用控件和单面板。

## 1. 目标

使用户能一眼分清当前目录、选中文件、活动面板与复制方向。窄窗中仍能编辑路径、搜索、切换面板和执行文件操作。

## 2. 架构方案

窗口共享工具栏、收藏与设备侧栏、文件任务入口和一份预览。文件面板自带历史导航、路径、筛选、视图切换、文件区域和状态条。B 交付可复用布局与单面板，C 接入两个实际面板并验收交互。

## 3. 技术栈

AutoUI 语义主题、现有图标和 AutoLang 视图。浅色与深色均沿用宿主主题，不编辑 vendor 快照。Windows 桌面与 Linux A2R 实窗、Vue 窗口分别核验。

## 4. 需求分析与背景调查

以 `auto-explorer@fb6e71a` 和 2026-12-22 用户确认的 A–G 范围为立项依据。[需求 F1、F2、F8](../REQUIREMENTS.md)、[设计 §3、8](../DESIGN.md)、[主题合同](../specs/theme-adoption.md) 及 [SPEC §1.5、2、3](../../SPEC.md) 约束现有导航与弹层。`src/front/app.at` 顶栏同时容纳路径、筛选、下载、视图与新建，预览固定宽度。借鉴 [Arke 的语义颜色与焦点状态](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/design.md#L12-L33)。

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

以下验证均待执行。新建设计对照页，取 1440×900、1024×720、800×600 三档，覆盖 100% 和 150% 缩放、长中英文文件名、深路径与空结果。用 `python -B tests/test_quick_filters.py --prepare` 后接 `python -B -m unittest discover -s tests -p test_quick_filters.py -v`。实窗逐键检查路径编辑、菜单关闭以及字号放大后可访问性。Vue 用 `auto-ui-tool gen-vue .` 后验证同场景，生成阻断单列。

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
- [ ] T-04 · review · T-03 后冻结候选，独立核对 §6、AC-01 至 AC-03，结论写入 §9（AC-04）。
- [ ] T-05 · merge · T-04 通过后归档到 `docs/plans/archive/`，更新路线链接并按组合流程核对交付版本（AC-05）。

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

## 10. 待澄清事项

由 B 执行人用 T-01 尺寸稿确认两侧最小可用宽度、覆盖层阈值与键位占用。将实测约束交给 C，再固定分隔条拖动范围。
