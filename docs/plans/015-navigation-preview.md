---
plan_id: PLAN-015
status: drafting
feature_name: "导航现场恢复与快速预览"
author: [Codex]
created_at: 2026-12-22
updated_at: 2026-12-22
plan_revision: 1
supersedes_spec_components: []
new_spec_components: []
touched_goals: []
affects: [auto-explorer/files]
current_step: 0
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

以下验证均待执行。用 `python -B tests/test_quick_filters.py --prepare` 及 `python -B -m unittest discover -s tests -p test_quick_filters.py -v` 回归，新增 `python -B tests/test_navigation_preview.py -v`。在 5000 项目录中滚至窗口外第 3200 项，进出子目录、删除锚点、变更排序、切侧、重启并注入坏偏好。验证文本边界、空文件、无效编码与慢图片。让左侧目录统计延迟返回，同时在右侧预览文本。对照枚举次数、焦点路径及画面。

## 7. 验收标准

- AC-01 · work · 进入再返回恢复同一路径及可见位置，锚点消失有确定回退。两侧历史互不污染、批选不复活。
- AC-02 · work · 重启后按目录恢复显示设置，两个正在显示同一路径的面板可保留各自状态，坏偏好不影响启动。
- AC-03 · work · 预览跟随焦点，迟到内容不得覆盖新目标，快速查看关闭后焦点正确。已支持类型和不支持格式均有明确反馈。
- AC-04 · work · 仅选中文件夹时新增递归遍历次数为零。显式计算后显示进度，取消或切换目标后无过期更新，不把部分大小当总值。
- AC-05 · review · 独立复审在同一候选提交上实测跨窗口回退、同目录两侧偏好、预览竞态及无操作时的目录读取次数，记录复核证据与缺口。
- AC-06 · merge · 归档记录能追溯到复审提交、交付文件和验证范围。核对远端提交与 AutoOS 组合指针。

## 8. 执行步骤

独立检出 `D:/autostack/auto-explorer` 的 `main`。启动 work 时复核基线与依赖，按下列任务登记进度。实施与独立复审顺序使用同一检出。

- [ ] T-01 · work · C、D 接口确定后在 `src/front/app.at` 的 NavTo、GoBack、GoForward、GoUp 接入历史锚点和缺失回退（AC-01）。
- [ ] T-02 · work · T-01 后在 Init、SetViewMode、排序入口接入有界偏好存储并验证单侧隔离（AC-02）。
- [ ] T-03 · work · T-01 后调整 PreviewToggle、PreviewRun 与 Tick，加入快速查看和按需统计（AC-03、04）。
- [ ] T-04 · work · T-02、03 后新增 `tests/test_navigation_preview.py`，回放迟到事件和重启，更新 §5 规范（AC-01 至 AC-04）。
- [ ] T-05 · review · T-04 后冻结候选，独立核对 §6、AC-01 至 AC-04，结论写入 §9（AC-05）。
- [ ] T-06 · merge · T-05 通过后归档到 `docs/plans/archive/`，更新路线链接并按组合流程核对交付版本（AC-06）。

## 9. 复审记录

- 2026-12-22 · stage: new · PLAN-015 r1 · outcome: pass · next: 待启动 work，先确认 C、D 的锚点和请求接口。仅完成计划编写，尚无实施或验收结论。

## 10. 待澄清事项

E 执行人于 T-02 前根据存储上限确定偏好条数及清退规则，T-03 前结合 B、C 真窗键位表确定快速查看按键，保留按钮入口与既有多选键。
