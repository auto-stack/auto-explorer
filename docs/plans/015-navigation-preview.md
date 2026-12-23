---
plan_id: PLAN-015
status: executing
feature_name: "导航现场恢复与快速预览"
author: [Codex]
created_at: 2026-12-22
updated_at: 2026-12-23
plan_revision: 2
supersedes_spec_components: []
new_spec_components: []
touched_goals: []
affects: [auto-explorer/files]
current_step: 4
total_steps: 6
---

# PLAN-015 · 导航现场恢复与快速预览

## 0. 变更摘要

[浏览器优化路线 · E](../ROADMAP.md) · 本版 P1。返回目录时找回刚才浏览的位置。预览跟随活动面板，用户主动请求时再统计整个文件夹。

## 1. 目标

用户从数千张图片中进入一层子目录后返回，能从原位置继续浏览。快速切换文件、面板和目录时，预览始终对应当前选择。

## 2. 架构方案

把面板导航历史、目录显示偏好和共享预览分开。历史项保存稳定路径锚点和相对位置，目录偏好仅存少量展示设置，预览请求绑定面板身份、导航序号、焦点路径及预览序号。

## 3. 技术栈

AutoUI、AutoLang、现有 storage、媒体缩略图与文本读取接口。Windows ACE、Linux A2R、Vue 功能分别核对，沿用现有宿主媒体能力。

## 4. 需求分析与背景调查

以 `auto-explorer@fb6e71a` 和 2026-12-22 用户确认的 A–G 范围为立项依据。[需求 F1、F6](../REQUIREMENTS.md)、[设计 §8–9](../DESIGN.md)、[SPEC §1.7–1.9、2.5](../../SPEC.md) 和 [PLAN-010](archive/010-quick-filters-preview.md) 是连续预览基线。`src/front/app.at` 的 GoBack、GoForward 取路径，PreviewRun 支持文本头和信息卡，VM 路径可启动目录统计。借鉴 [Arke 逐目录记忆](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/features.md#L41-L47)、[按需计算](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/features.md#L88-L89) 和 [快速查看](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/features.md#L115-L130)。

依赖 PLAN-013 活动侧与 PLAN-014 路径定位、窗口及失效信号。PLAN-012 给出预览覆盖层与键盘规则。 本次授权仅立项。PLAN-007 继续负责下载集成，不改其交付边界。

## 5. 详细设计

1. 离开目录前记录焦点路径、可见首项及偏移。后退、前进和返回上一级等数据到达后按路径找回位置。锚点被删时定位到相邻可见项或列表开头，明确清理旧预览。恢复浏览位置不恢复已失效的批量选择。
2. 当前会话保留各侧独立的历史。跨会话偏好仅记视图、排序、列宽和预览开合或宽度，按目录设上限并清退旧项。已打开的另一侧不因同路径偏好更新而跳动。损坏、目录消失和持久化不可用时回退默认。
3. 共享预览可调宽，提供快速查看、上一项、下一项和关闭。沿用 Alt+P，候选 F3 或空格须先查多选和输入冲突。关闭浮层后焦点回发起列表。沿用 UTF-8 前 8192 字节、二进制回退和 PDF、Word 信息卡，图片按宿主能力显示。
4. 文件夹初始只展示已知属性。点击计算大小才启动遍历，支持停止、进度与部分失败标识。切换目标或关闭后丢弃旧回包并释放工作，不沿链接重复遍历。

### 规范增量

- SD-01 · `SPEC.md` §1.5、1.7。由历史路径列表扩展为每侧的滚动和焦点锚点、目录显示偏好与回退规则。对应 AC-01、02。
- SD-02 · `SPEC.md` §1.8、2.5。由固定宽度及自动目录统计改为可调共享预览、快速查看和按需统计。对应 AC-03、04。

### 设计与路线回写

后续在 `docs/DESIGN.md` §9 记录预览状态转换和偏好迁移，README 记录最终键位、支持类型和大小计算入口。路线 E 项列明各宿主能力。

## 6. 测试设计

**本计划验证范围**　执行、复审和合并前只核验本计划新增内容。复用同一候选版本的有效证据，缺失、失效或修复后只补对应专项用例，不重跑其他计划套件。PLAN-011 至 PLAN-017 全部归档后，按[统一验证安排](../ROADMAP.md#plan-011-至-017-验证安排)独立执行一次 Explorer 全套回归，不作为本计划复审或合并的前置条件。

仅执行新增 `python -B tests/test_navigation_preview.py -v` 中的历史锚点、目录偏好、按需统计和快速查看用例。在 5000 项目录定位到第 3200 项，进出子目录、删除锚点、变更排序、切换面板、重启并注入损坏偏好。让慢图片与左侧统计延迟返回，核对右侧内容、枚举次数、关闭后的焦点和过期回包。文本与二进制样本仅用于新增预览路径。

## 7. 验收标准

- AC-01 · work · 进入再返回恢复同一路径及可见位置，锚点消失有确定回退。两侧历史互不污染、批选不复活。
- AC-02 · work · 重启后按目录恢复显示设置，两个正在显示同一路径的面板可保留各自状态，坏偏好不影响启动。
- AC-03 · work · 预览跟随焦点，迟到内容不得覆盖新目标，快速查看关闭后焦点正确。已支持类型和不支持格式均有明确反馈。
- AC-04 · work · 仅选中文件夹时新增递归遍历次数为零。显式计算后显示进度，取消或切换目标后无过期更新，不把部分大小当总值。
- AC-05 · review · 独立复审在同一候选提交上核对跨窗口回退、同目录两侧偏好、预览竞态及无操作时的目录读取次数，记录复核证据与缺口。
- AC-06 · merge · 归档记录能追溯到复审提交、交付文件和验证范围。核对远端提交与 AutoOS 组合指针。

## 8. 执行步骤

独立检出 `D:/autostack/auto-explorer` 的 `main`。启动 work 时复核基线与依赖，按下列任务登记进度。实施与独立复审顺序使用同一检出。

- [x] T-01 · work · C、D 接口确定后在 `src/front/app.at` 的 NavTo、GoBack、GoForward、GoUp 接入历史锚点和缺失回退（AC-01）。
- [x] T-02 · work · T-01 后在 Init、SetViewMode、排序入口接入有界偏好存储并验证单侧隔离（AC-02）。
- [x] T-03 · work · T-01 后调整 PreviewToggle、PreviewRun 与 Tick，加入快速查看和按需统计（AC-03、04）。
- [x] T-04 · work · T-02、03 后新增 `tests/test_navigation_preview.py`，回放迟到事件和重启，更新 §5 规范（AC-01 至 AC-04）。
- [ ] T-05 · review · T-04 后冻结候选，独立核对 §6、AC-01 至 AC-04，结论写入 §9（AC-05）。
- [ ] T-06 · merge · T-05 通过后归档到 `docs/plans/archive/`，更新路线链接并按组合流程核对交付版本（AC-06）。

## 9. 复审记录

- 2026-12-23 · stage: work · PLAN-015 r2 · outcome: implementing_verifying · 进展与外部占用如实记录：产品代码与 SD-01/SD-02（`SPEC.md` §1.5/1.7/1.8/2.5）、`docs/DESIGN.md` §9、`README.md` 已落地；体外 `--prepare` 多次实测收敛到 `cache_ready=true`、预热趟 `lazy=0` 且 `owner_fail=0`（最近一次预热 72 消息 `prepare_wall_s=1231.981s`，pass 1 `lazy=72` / pass 2 `lazy=0`，debug 工具 SHA-256 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b` 未变，未跑其他计划套件）。专项套件 `tests/test_navigation_preview.py` 在机器较空闲的一轮（formal_run2）已有 16/23 通过且逐例 `lazy=0`/`owner_fails=0`/≤10s，其余暴露的问题已逐项定位并修复：真实 bug 修复含①目录大小统计在预览开启但未开启宿主定时器 `running` 时不自动推进（`PreviewCalcSize` 开启 `running=true`，`PreviewSizeFinish`/`PreviewStopSize`/`PreviewRun` 恢复 `running=(load_active && !load_paused)`）；②后端 ACL 拒绝目录因 `fs.canonical` 失败返回空串曾被误判为链接跳过，改为仅 canonical 非空且路径不同才判链接跳过（真实拒绝读取计部分失败）；测试侧拆小 5000 项单次 handler 指令量（避免超 60M 步上限）与减少跨消息状态发布往返。随后外部其他代理在 `.wt/edit-035` 的多个 `auto-ui-tool` 测试窗口及 `node` 等任务将整机 CPU 拉至 93–100%（差分实测约 9 个他方窗口持续各耗 ~1.1 核），formal_run3 在并发争抢下 19 例超时（`lazy=0`、`owner_fails=0`）。按 test-discipline 不杀他方进程、不并发抢跑，已启动后台 ≤20s 分片占用观察脚本，待连续两次整机 CPU ≤45% 后自动执行正式套件并回执耗时与结果。`ClearSelFilter` 基线懒批次约 4.2MB 超本工具 8MiB 瞬时 CAS 双缓冲预算属既有框架边界，本计划不改动该基线处理器也不在测试中调用它（快速查看关闭用 `F3` 切换与按钮入口，SPEC/README 已同步）。
- 2026-12-23 · stage: work · PLAN-015 r2 · outcome: executing_started · 检出 `D:/autostack/auto-explorer`（`main`，起点 `5fe3934ae86addcd37312502787aeda78bd5a3cd` = `origin/main`，按 §8 同一检出不建独立 worktree；启动时工作区干净）。依赖回执：C=PLAN-013 已归档（`docs/plans/archive/013-dual-pane.md`），D=PLAN-014 已归档（`docs/plans/archive/014-large-directories.md`，merge 终态 `5fe3934`）；B=PLAN-012 已归档。§10 决定：跨会话逐目录偏好上限定为 24 条（LRU 按最近写入序从队首清退，编码总长上限 12000 字符）；快速查看键位定为 `F3`（`bind` 原始键名注册，避开 `actions` 大小写归一与 `component_shortcut_key` 裸空格 `" "` 命名；空格保留给原生按钮/勾选激活与多选语义，F3 不触发文本输入或批量选择，并保留预览头「快速查看」与工具栏「快看」双按钮入口；输入聚焦/地址编辑/菜单/模态守卫统一拦截），沿用 `Alt+P` 切换侧边预览。
- 2026-12-22 · stage: new · PLAN-015 r1 · outcome: pass · next: 待启动 work，先确认 C、D 的锚点和请求接口。仅完成计划编写，尚无实施或验收结论。
- 2026-12-22 · stage: new · PLAN-015 r2 · outcome: pass · next: work。按用户要求调整 §6–8 验证范围，单项只验新增内容，移交全套回归至七项全部归档后。原进度及功能目标不变。

## 10. 待澄清事项

已定稿（2026-12-23 work）：①跨会话逐目录偏好上限 24 条、编码总长 ≤12000 字符，按单调 `seq` 从队首 LRU 清退（§9 启动回执与 SPEC §1.5 SD-01 已写）。②快速查看键位定稿 `F3`（`bind` 原始键名；裸空格在 `component_shortcut_key` 归一为 `" "` 且与按钮/勾选激活及多选冲突故不绑），保留 `Alt+P` 侧边预览开关、工具栏「快看」与预览头「快速查看」双按钮入口及「上一项/下一项/关闭」按钮；输入聚焦/地址编辑/菜单/模态守卫拦截；关闭走 `F3` 切换或关闭按钮回 `focus_owner="main-list"` 且不清批选（物理 Esc 在 ACE 框架本就不触发 `Escape` action，SPEC 既有边界已载，`ClearSelFilter` 基线懒批次超缓存存盘预算故不动它）。
