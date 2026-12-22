---
plan_id: PLAN-012
status: executing
feature_name: "文件浏览器布局与视觉层次"
author: [Codex]
created_at: 2026-12-22
updated_at: 2026-12-22
plan_revision: 1
supersedes_spec_components: []
new_spec_components: []
touched_goals: []
affects: [auto-explorer/files]
current_step: 1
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
- [ ] T-02 · work · T-01 后用现有主题调整单面板和公用控件，保留 `ToggleDownloads`、`ToggleSidebar` 和预览入口（AC-02）。
- [ ] T-03 · work · T-02 后验证实窗、空态、焦点与主题，记录尺寸矩阵，按 §5 更新规范（AC-01 至 AC-03）。
- [ ] T-04 · review · T-03 后冻结候选，独立核对 §6、AC-01 至 AC-03，结论写入 §9（AC-04）。
- [ ] T-05 · merge · T-04 通过后归档到 `docs/plans/archive/`，更新路线链接并按组合流程核对交付版本（AC-05）。

## 9. 复审记录

- 2026-12-22 · stage: new · PLAN-012 r1 · outcome: pass · next: 待启动 work，先做布局稿。仅完成计划编写，尚无实施或验收结论。
- 2026-12-22 · stage: work · PLAN-012 r1 · status: executing · current_step: 1/5 · 基线 `cf8fc0d`。因 PLAN-011 正在同一主检出 `D:/autostack/auto-explorer` 并行测量未改动的 `src/front/app.at` 基线（§4 允许 A/B 并行，组合规约要求单写入者），经等价局部调整在独立 clone `D:/autostack/auto-explorer-p012`（分支 `plan-012-dev`，base `cf8fc0d`）实施代码与文档，计划状态通过主检出 `git commit --only` 单文件同步，落地阶段合并回 `main`。scratch 为独立目录 `D:/autostack/plan-artifacts/explorer-plan-012`（避开 `plan-012/` 下既有 Reader 材料）。T-01 完成：设计稿 `docs/design/explorer-layout.md`（commit `aa9e293`），含三种布局尺寸图、双主题语义 token 状态表、窄窗收纳表、PLAN-013 焦点/方向合同与键位冲突裁定。T-02 进行中。

## 10. 待澄清事项

由 B 执行人用 T-01 尺寸稿确认两侧最小可用宽度、覆盖层阈值与键位占用。将实测约束交给 C，再固定分隔条拖动范围。
