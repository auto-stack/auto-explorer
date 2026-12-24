---
plan_id: PLAN-017
status: archived
feature_name: "多标签工作区与目录比较可行性评估"
author: [Codex]
created_at: 2026-12-22
updated_at: 2026-12-25
plan_revision: 2
supersedes_spec_components: []
new_spec_components: []
touched_goals: []
affects: [auto-explorer/files]
current_step: 5
total_steps: 5
---

# PLAN-017 · 多标签工作区与目录比较可行性评估

## 0. 变更摘要

[浏览器优化路线 · G](../../ROADMAP.md) · 后续版本 P2。评估标签页、工作区恢复、双侧同步浏览和目录比较。交付产品决策材料，不进入本版发布条件。

## 1. 目标

区分哪些任务用两个文件面板已经足够，哪些需要多组目录和比较。分别给出建议立项、延期或放弃的理由和最小后续范围。

## 2. 架构方案

以一个窗口、一对面板为基线，比较「每个标签保存一组单双面板」与「两个文件区各有标签」两种交互。单独评估相对路径同步和只读比较，避免将文件同步写入混入浏览功能。

## 3. 技术栈

Markdown 场景、低保真交互图、现有 AutoUI 状态和资源能力调查。复用实际宿主证据，评估期不新增产品代码或依赖。

## 4. 需求分析与背景调查

以 `auto-explorer@fb6e71a` 和 2026-12-22 用户确认的 A–G 范围为立项依据。[旧版需求 F1、§5](../../REQUIREMENTS.md) 将标签页列为远期项。[设计 §3、7、8](../../DESIGN.md) 和 [SPEC §1、4、5](../../../SPEC.md) 描述单目录状态、操作与桌面互操作。参考 [Arke 的工作区、拆分和比较](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/features.md#L50-L62)。本版已把两个独立面板和单次路径定位纳入 PLAN-013，不依赖本评估。

以 PLAN-013、014 的可用性和资源数据及 PLAN-015、016 的持久化与任务规则为输入。可先整理案例，待本版证据齐备再做取舍。 本次授权仅立项。PLAN-007 继续负责下载集成，不改其交付边界。

## 5. 详细设计

- 为「在源码和备份之间复制」「在三组项目之间轮换」「重启恢复上次位置」「核对两份目录」绘制操作序列。比较操作步数、焦点切换、内存、关闭与恢复成本，列出用户出错后能否撤回或恢复。
- 对比标签与窗口的职责，明确关闭一个标签对任务、剪贴板、未完成搜索和其他面板的影响。工作区恢复考虑外置盘离线、路径失效、隐私清理和旧版本偏好迁移。
- 同步浏览仅评估相对路径联动、单侧缺目录、暂停和解除。目录比较区分仅左、仅右、属性不同、无法判断。大小及时间相同不能证明内容相同。评估大小写差异、时间精度、链接及拒读风险。
- 每项写出支持场景、成本依据、负面案例、所需能力和决策建议。未经后续立项不实施复制同步、覆盖或删除。

### 规范增量

本计划只交付可行性报告。现行 `SPEC.md` 和 `docs/specs/` 的行为不变，无 SD 增量。具体交互和兼容变更由后续获选的实施计划定义。

### 设计与路线回写

新增 `docs/design/workspaces-comparison.md`。在 `docs/ROADMAP.md` G 项分别记录四项评估结论与仍需产品决定的事项，不将研究结果标成已交付能力。

## 6. 测试设计

**本计划验证范围**　执行、复审和合并前只核验本计划新增内容。复用同一候选版本的有效证据，缺失、失效或修复后只补对应专项用例，不重跑其他计划套件。PLAN-011 至 PLAN-017 全部归档后，按[统一验证安排](../../ROADMAP.md#plan-011-至-017-验证安排)独立执行一次 Explorer 全套回归，不作为本计划复审或合并的前置条件。

仅走查本计划新增的评估报告和四组场景，复算操作步数并核对断盘、同名异内容、未完成传输、大小写碰撞及拒读等负例。用 `git diff --check`、`git diff --name-only <评估基线>..HEAD` 核对改动，引用 A、C、D、E、F 的已有证据。无产品功能变更，不运行产品测试或 UI。即使本计划最后完成，也须在归档后另行开展统一回归。

## 7. 验收标准

- AC-01 · work · 两种标签布局与现有双面板用同样的四组任务对比，区分实测、估算与未知项。
- AC-02 · work · 恢复、关闭、焦点、失效路径和活动任务归属有明确的候选规则。比较结果能表达未知状态，联动浏览不触发写入。
- AC-03 · work · 标签、工作区、同步浏览、目录比较各有独立建议、依据、风险与退出条件。无运行时代码、发布或本版前置变更。
- AC-04 · review · 独立复审在同一候选提交上逐项复算场景步数并检查结论是否遗漏负例或把评估误写成产品承诺，记录复核证据与缺口。
- AC-05 · merge · 归档记录能追溯到复审提交、交付文件和验证范围。核对远端提交与 AutoOS 组合指针。

## 8. 执行步骤

独立检出 `D:/autostack/auto-explorer` 的 `main`。启动 work 时复核基线与依赖，按下列任务登记进度。实施与独立复审顺序使用同一检出。

- [x] T-01 · work · 读取 PLAN-013 至 016 的状态边界，在新建 `docs/design/workspaces-comparison.md` 确定场景和相同的比较标准（AC-01）。
- [x] T-02 · work · T-01 后绘制两种标签方案、恢复流程及只读比较案例，按 §6 走查异常状态（AC-01、02）。
- [x] T-03 · work · T-02 后整合资源数据和风险清单，提交四项建议并限定后续授权范围（AC-03）。
- [x] T-04 · review · T-03 后冻结候选，独立核对 §6、AC-01 至 AC-03，结论写入 §9（AC-04）。
- [x] T-05 · merge · T-04 通过后归档到 `docs/plans/archive/`，更新路线链接并按组合流程核对交付版本（AC-05）。

## 9. 复审记录

- 2026-12-22 · stage: new · PLAN-017 r1 · outcome: pass · next: 后续版本评估启动时进入 work。仅完成计划编写，尚无实施或验收结论。
- 2026-12-22 · stage: new · PLAN-017 r2 · outcome: pass · next: work。按用户要求调整 §6–8 验证范围，单项只验新增内容，移交全套回归至七项全部归档后。原进度及功能目标不变。
- 2026-12-25 · stage: work · PLAN-017 r2 · outcome: executing_started · 检出 `D:/autostack/auto-explorer`（`main`，起点/HEAD `6daf704ca6be9dd2c93e7737ac44382cd24ae27c` = `origin/main`，启动前工作区干净；按 §8 同一检出不另建 worktree）。依赖回执：PLAN-013、014、015、016 均已归档；只复用本版已归档的布局、资源、持久化与任务边界，不重跑其专项或统一全套回归。G 仍是后续版本研究项，本会话只交付评估材料、路线回写与归档闭环，不进入产品代码或发布范围。
- 2026-12-25 · stage: work · PLAN-017 r2 · outcome: execution_done · 检出/分支同上（`main`，单写入者；无另建 worktree）；起点 `6daf704`，交付提交 `124b2c37230d0b81615de7fd81eaf93394c895a4`（`docs/ROADMAP.md`、新建 `docs/design/workspaces-comparison.md`，另含本计划开工回执 `9402e2c`；交付提交后仅本计划进度回执为 docs-only）。依赖：PLAN-013 `013-dual-pane.md`、PLAN-014 `014-large-directories.md`、PLAN-015 `015-navigation-preview.md`、PLAN-016 `016-search-transfers.md` 均 archived；不修改其代码/测试/SPEC，不运行产品测试或 UI。**T-01 至 T-03 / AC-01 至 AC-03（work 部分）**：评估文 §1 固定四项 R1–R4 与动作口径，§2–5 分项给出证据等级、W/S 两种标签图、工作区恢复流程/离线与隐私迁移、只读联动状态、目录比较四类结果及大小写/秒级 mtime/链接/ACL/大文件负例，§6 汇总四项独立建议与待决策，ROADMAP G 回写相同结论且均标“仅评估、未立项、未实装”。**实际验证（计划 §6 范围内）**：`python -B D:/autostack/plan-artifacts/plan-017/explorer-workspaces/verify_assessment.py` rc=0，墙钟 `0.186358s`，逐条算出 R1 三列均 9；R2 首轮回环 25/22/25、已配置后每次换组 6/1/2；R3 当前重建 7、候选自动恢复条件值 0；核对 36 个本地 Markdown 链接存在、核心状态/负例关键词齐全、无草稿词，读取 receipt `walkthrough-receipt.json`（4609 B，sha256 `c532ae4814f4ac849d94dc1d2738b0a5bb4d3cdffd63bd470a4d0a5476434000`）。`git diff --check 6daf704..HEAD` 无输出/退出成功；`git diff --name-only 6daf704..HEAD` 仅 `docs/ROADMAP.md`、`docs/design/workspaces-comparison.md`、`docs/plans/017-workspaces-comparison.md`；`git diff --name-only 6daf704 -- src tests` 为空，证明无产品代码/测试改动。新证据均属纸面走查/估算，未冒称运行时实测；真实标签内存/编译、联动 latest-wins、比较吞吐等未知项已列在评估文；未启动 PLAN-011–017 统一全套回归。**待 REVIEW/merge**：T-04 同候选独立逐项复算与终审，T-05 通过后归档写报告、推送并核对 AutoOS gitlink；当前不声明 AC-04/AC-05。
- 2026-12-25 · stage: review · PLAN-017 r2 · review_scope: final · outcome: pass · `reviewed_commit` `a52ca0ec18f47749ceb9065dd753abe6cafcea45`（work 完成 HEAD；冻结后未改评估文/ROADMAP）· 独立 reviewer `reviewer-017` 无本次工作/撰写历史，未见阻断性发现，确认 AC-01 至 AC-03 与 §5 证据支持；其正式记录 [plan-017.md](../../reviews/plan-017.md)（独立复核 R1–R4 同口径算式、对照当前源码/归档输入、只读脚本与 git 核验；notes：R4“至少三步”仅未预聚焦示意下界，非阻断）。T-04 完成；merge 只负责报告/归档/路线链接/推送与 AutoOS 组合指针，尚未声明 AC-05。
- 2026-12-25 · stage: merge · checkpoint: archived · outcome: merge_prepared_archived · `reviewed_commit` `a52ca0ec18f47749ceb9065dd753abe6cafcea45`（独立 final `pass` 绑定不变）；Review docs-only 提交 `80a454c95541b7b5054ba88e5a25e935774b85c4`。本提交仅 docs-only：计划由 `docs/plans/` 归档到 `docs/plans/archive/`（修正相对链接），新增[交付报告](../../reports/plan-017.md)，ROADMAP G 链接改指归档；`src/`、`tests/`、`SPEC.md`、`docs/specs/`、`docs/DESIGN.md`、评估文与 Review 正文自 `reviewed_commit` 无改动，全部 5 任务完成。待远端普通快进推送与隔离 AutoOS 指针核验（见后续 `cleaned` 回执）。
- 2026-12-25 · stage: merge · checkpoint: cleaned · outcome: merge pass（PLAN-017 r2 交付闭环；评估交付已完成，不等于功能立项或统一回归通过）。**归档交付提交** `59e2a265d4120e45a68a91a539f34b35762bb47c`（docs-only）；提交前重跑 `python -B D:/autostack/plan-artifacts/plan-017/explorer-workspaces/verify_merge.py` rc=0、墙钟 `0.133110s`：56 个本地 Markdown 链接存在（评估文 6、ROADMAP 32、报告 11、归档 Plan 7），归档态 `status: archived`、5/5 任务为 `[x]`，`git diff --check` 干净，`reviewed_commit` 至归档提交无产品/测试/规范/设计正文改动（Review 与归档报告/回执均 docs-only）。归档提交已普通快进推送，推送前后 `git ls-remote origin refs/heads/main` 由 `6daf704` 核对为 `59e2a265d4120e45a68a91a539f34b35762bb47c`（`git push origin main` 输出 `6daf704..59e2a26 main -> main`），本地 `main` clean 且工作区无未提交更改；本 `cleaned` 回执为紧随其后的 docs-only 提交并同样普通快进推送，最终远端 SHA 以推送后 `ls-remote` 为准（提交内不自指）。
- 2026-12-25 · stage: merge · pointer/health/cleanup 实测回执：AutoOS 在隔离临时 clone（主仓工作区、分支、子模块检出未触碰，事后 `status` 仍为既有脏状态且 HEAD 指针仍 `faa2ad62…`）从远端 `746a704` 检出；只暂存 `apps/auto-explorer` gitlink，子模块 detached 到 `59e2a265…`；父仓 pin 提交 `4c8fcf27e943493754f97c91dd6062d538160db4` 以普通快进 `746a704..4c8fcf2` 推送，`git ls-remote origin refs/heads/main` = 该提交，`git ls-tree origin/main apps/auto-explorer` 实测 `160000 commit 59e2a265d4120e45a68a91a539f34b35762bb47c`，父仓 clean。健康门 `pwsh -NoProfile -File …/scripts/check-app-submodules.ps1` 在 pin 前后均 `rc=1`：`manifest_repo_entries=29 missing_pac_at=4`（`auto-musk`、`jade-garden`、`jade-edit`、`auto-lookup`），前后输出相同且无 `MISMATCH`/`UNINITIALIZED`；这是隔离 clone 的既有清单覆盖基线，不冒称 `healthy`，新增 gitlink 已核对与远端组合指针一致。**具名清理**：仅删除已核验绝对路径 `D:/autostack/plan-artifacts/plan-017/explorer-workspaces`（删除前实测 7153 文件、678766420 逻辑字节、reparse 0，解析为预期路径；含工作走查、独立 review-evidence 与隔离 AutoOS clone）；删除后目标不存在、`plan-017` 下 `explorer-workspaces*` 残留 0、`plan-017/auto-forge`（2 文件）与既有 `tts-probe.wav` 原样未触碰，未新增 `tmp-plan017-os-closeout*` 或 worktree/branch，`.retention/policy.json` 未改、无具名 hold。清理前证据摘要已折叠在 Plan/Review/Report：`walkthrough-receipt.json` sha256 `c532ae4814f4ac849d94dc1d2738b0a5bb4d3cdffd63bd470a4d0a5476434000`、`merge-doc-check-receipt.json` sha256 `a3e86d94ff40ab86e9b928dd2532cb0176989bbc3ba2026d9af5d9752b81c763`、独立 `independent-review-check.json` sha256 `4d3f9809309f0e8ff498281a08232f376a4df96c48f8648ad8f655db7bd63990`；清理后仓外恢复性原始文件不再引用。R4 非阻断精度注、所有未知项与产品待决保留；按路线七项现已全部归档，011–017 统一全套回归由独立负责人执行，本计划未执行、未标通过。

## 10. 待澄清事项

产品负责人在评估报告后决定哪些能力进入后续版本。未选定前保留独立建议，不启动对应功能开发，也不影响本版双面板验收。
