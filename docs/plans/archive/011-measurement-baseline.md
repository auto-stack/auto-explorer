---
plan_id: PLAN-011
status: archived
feature_name: "性能基线与双面板架构验证"
author: [Codex]
created_at: 2026-12-22
updated_at: 2026-12-22
plan_revision: 2
supersedes_spec_components: []
new_spec_components: []
touched_goals: []
affects: [auto-explorer/files]
current_step: 5
total_steps: 5
---

# PLAN-011 · 性能基线与双面板架构验证

## 0. 变更摘要

[浏览器优化路线 · A](../../ROADMAP.md) · 本版 P0。建立用户操作到画面可用的测量方法，验证双面板并行浏览需要的宿主能力。

## 1. 目标

回答打开目录后多久能点到文件、多久可以遍历全部结果，以及一侧读盘是否拖慢另一侧。给 PLAN-013、014、016 提供可重复的基线，保留失败样本。

## 2. 架构方案

一次导航关联面板标识、请求序号、目标目录和开始时间。区分首行可见、首屏可操作、首屏元数据齐备、枚举完成四个时间点。内部计时解释耗时构成，真实窗口输入与帧记录验证用户等待时间。

## 3. 技术栈

AutoLang / AutoUI、Windows ACE、Linux A2R 真窗、Vue 生成与交互，Python 生成固定语料并统计分位数。测试探针与正式产品行为隔离。

## 4. 需求分析与背景调查

以 `auto-explorer@fb6e71a` 和 2026-12-22 用户确认的 A–G 范围为立项依据。[需求 §3](../../REQUIREMENTS.md) 原有 P-1 至 P-8，[设计 §2、13.5–13.8](../../DESIGN.md) 和 [SPEC §1、1.10](../../../SPEC.md) 记录内部计时与预算限制。`src/front/app.at` 的 NavTo 在部分读盘之后才开始计时，ACE 经 `src/back/api.at` 的 impl_list 等待整包响应。`tests/perf_check.py` 不能证明首帧已可交互。参考 [Arke 的基准说明](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/benchmarks.md)，不移用其机器上的数值。

本计划可先行。PLAN-012 可以并行画稿。双面板实装与大目录调度分别归 PLAN-013、014。 本次授权仅立项。PLAN-007 继续负责下载集成，不改其交付边界。

## 5. 详细设计

1. 用同一份生成清单建立 0、500、5000、8000、8001、10000 项样本，再加含长中文路径、图片和拒读目录的边界样本。对照目录清单与可达路径集合。
2. 记录系统、磁盘、构建模式、引擎、工具及源码版本、视图模式和缓存条件。分开报告首次启动、应用已启动后的首次访问、重复访问。独立应用缓存不等于冷磁盘缓存，无法控制时标为未知。
3. 从实际输入事件计时。首行须能响应选中，首屏须有真实文件和元数据。对换列排序、隐藏切换和筛选击键，分别测输入到新结果可操作的间隔，记录枚举与排序次数。每组至少采 20 次，保留逐次原始值和超时数。n 为有效样本数，p95 取升序第 ceil(0.95×n) 项，另列 p50。无有效样本不计算分位数。失败单列，不能删掉失败后宣布通过。
4. 用隔离探针验证异步列举、增量元数据、可见行范围、滚动定位、后台任务取消和过期响应丢弃。分别记录宿主支持、应用可自行实现、需要框架支持三类结果及备选方案。双面板未实装时只测双请求探针，实窗联验归 PLAN-014。

### 规范增量

- SD-01 · `SPEC.md` §1 性能口径、§6 测试。现有内部计时增补用户输入至可交互帧的测量定义，保留历史数据及其适用范围。对应 AC-01、02。

### 设计与路线回写

后续执行时在 `docs/DESIGN.md` §13 补测量边界，新增 `docs/reports/plan-011.md` 记录样本与能力矩阵，在 `docs/ROADMAP.md` A 项链接报告。基线测量不修改产品阈值。

## 6. 测试设计

**本计划验证范围**　执行、复审和合并前只核验本计划新增内容。复用同一候选版本的有效证据，缺失、失效或修复后只补对应专项用例，不重跑其他计划套件。PLAN-011 至 PLAN-017 全部归档后，按[统一验证安排](../../ROADMAP.md#plan-011-至-017-验证安排)独立执行一次 Explorer 全套回归，不作为本计划复审或合并的前置条件。

只验证本计划新增的测量方法与宿主能力探针。先检查 `python -B tests/measure_browse.py --help` 与分位数、空样本、超时和占位行的判定。按 §5 在隔离目录生成指定规模的样本，采集首屏、枚举完成与输入反馈的原始事件，按宿主记录证据和缺口。需要对照时读取已有冷启动记录。复审从原始样本重算，不重复整轮采样。

## 7. 验收标准

- AC-01 · work · 报告含完整环境、样本构造、导航、换列、隐藏切换与过滤击键的原始时序及可重算 p50/p95。无帧信号的环境明确列缺口。
- AC-02 · work · 分离首屏和完整枚举。对 8001、10000 项报告实有数、可达数与缺失清单，零耗时内部样本不能替代真窗结果。
- AC-03 · work · 每条宿主路径给出探针证据、是否能取消底层工作、能否并行处理两个目录及受影响计划。无法实现时列明最小依赖与复测方式。
- AC-04 · review · 独立复审在同一候选提交上用原始记录重算至少一组 p95，复核一次超时和一个不同宿主的能力判断，记录复核证据与缺口。
- AC-05 · merge · 归档记录能追溯到复审提交、交付文件和验证范围。核对远端提交与 AutoOS 组合指针。

## 8. 执行步骤

独立检出 `D:/autostack/auto-explorer` 的 `main`。启动 work 时复核基线与依赖，按下列任务登记进度。实施与独立复审顺序使用同一检出。

- [x] T-01 · work · 无前置。核对 `tests/mkbig.py`、`tests/perf_check.py` 及 NavTo，定义输入和帧事件并生成样本（AC-01）。**复审后补：修复版 harness 预留逐次原始时刻/身份字段；旧 raw 缺绝对时刻已披露且不补造。**
- [x] T-02 · work · T-01 后新增 `tests/measure_browse.py` 与采样说明，跑正负对照，保存原始数据（AC-01、02）。**复审后补：行带结构、证据标签/manifest 核对、占位/空骨架/仅名称三类负向 selftest；旧证据最终帧复验通过，旧 campaign 受“不重开窗口”约束未重跑。**
- [x] T-03 · work · T-02 后核实 `src/back/api.at` 与 `src/front/app.at` 的宿主能力，在新报告中记录限制并同步 §5 测量规范（AC-02、03）。
- [x] T-04 · review · T-03 后冻结候选，独立核对 §6、AC-01 至 AC-03，结论写入 §9（AC-04）。
- [x] T-05 · merge · T-04 通过后归档到 `docs/plans/archive/`，更新路线链接并按组合流程核对交付版本（AC-05）。

## 9. 复审记录

- 2026-12-22 · stage: new · PLAN-011 r1 · outcome: pass · next: 待启动 work，先做 T-01。仅完成计划编写，尚无实施或验收结论。
- 2026-12-22 · stage: new · PLAN-011 r2 · outcome: pass · next: work。按用户要求调整 §6–8 验证范围，单项只验新增内容，移交全套回归至七项全部归档后。原进度及功能目标不变。
- 2026-12-22 · stage: work · PLAN-011 r2 · outcome: execution_done（T-01–T-03 / AC-01–03，失败与未测边界见报告） · 实施提交 `a98d855`（`D:/autostack/auto-explorer` main）。交付 `tests/measure_browse.py`、`docs/reports/plan-011.md`、`plan-011-raw.json`、`plan-011-missing.json`、SPEC §1/§6、DESIGN §13.9、ROADMAP A 报告链接。实测绑定基线快照 `cf8fc0d`（产品源同 `fb6e71a`；PLAN-012 随后已合入 main，新布局未假作此基线）；500 项 20 次真窗采样（导航/换列/隐藏 20/20 有效，过滤 19/20 有效 + 1 次 120s 超时），状态核对通过；0 状态成功但冷启动稳定帧未取得，5000/8000/8001/10000 在 ACE `InstrSteps 1,000,000` 被拒绝，可达 0，缺失清单在 `plan-011-missing.json`。Vue 生成复现 `source.module-missing`（20.5s），A2R 无 Linux 工具/就绪包未运行。用户指示：5000 以上不再重复测、不要继续打开窗口。next: 独立复审 T-04。
- 2026-12-22 · stage: review · PLAN-011 r2 · review_scope: final · outcome: needs_fix · 独立评审 `review011` 复核 `2d8cb4b`，AC-02 pass、AC-03 披露边界可接受；AC-01 的 F-01（raw 缺逐次 t_input/时间点/面板/请求/目标身份，报告误称含完整时戳）与 F-02（真行/占位只靠亮像素计数，缺清单校验和负向 selftest）阻断。正文见 [复审](../../reviews/plan-011.md)。next: 回 work 修复 F-01/F-02，再复核。
- 2026-12-22 · stage: work(repair) · PLAN-011 r2 · outcome: repair submitted for focused re-review · 修复提交 `698f678`：`tests/measure_browse.py` 新增三条真行带与证据 labels manifest 内容核对、占位/空骨架/仅名称负向 selftest；对留存 500 evidence 的最终帧离线复验（120 个可见名称、类型/大小/日期、无占位文案）。未来运行保存 `t_input_ns/t_frame_ns`、冷启动起止点和 panel/request/target 身份；旧 raw 不回填伪造时刻，报告已删除“完整时戳”误述并明确旧 campaign 未用加强守卫重跑。selftest PASS 0.1432 s；复算原 p50/p95 不变。用户仍：不重开桌面窗口、不重复测 5000+。next: 对 `698f678` 做聚焦复核。
- 2026-12-22 · stage: review · PLAN-011 r2 · review_scope: final（repair focused acceptance） · outcome: pass · 独立 `review011` 复核候选 `c091324`（修复 `698f678`）：F-01 在已披露的旧 raw 缺绝对时刻限制下解除阻断（未来字段已添、原 80 条时延与超时原样保留，不再误称完整时戳）；F-02 解除阻断（三条有内容行带、labels 对 manifest 核验、占位/空骨架/仅名称负例 selftest；留存 500 evidence 独立重算 120 名称匹配、7 类类型、22 大小、1 日期、0 占位）。[复审](../../reviews/plan-011.md)。next: merge T-05。
- 2026-12-22 · stage: merge · PLAN-011 r2 · **prepared / landed / canonical_verified / archived / cleaned**. Reviewed candidate `c091324e14b24f1ff1d8a67033a6383593995d1f`（含 `698f678` 修复）通过聚焦复审；落地前 `origin/main` 未变（`607bdc5`），没有 rebase，快进推送交付 `c99c24677e06e34b899113e3564ba85c832dabf6`，`git ls-remote` 与本地 `HEAD` 一致。`git diff --stat c091324..c99c246` 仅 `docs/ROADMAP.md`、归档计划、报告与复审（docs-only），实现与契约在复审候选后未改。归档到 `docs/plans/archive/011-measurement-baseline.md`，路线 A 链接已更新。AutoOS `apps/auto-explorer` 精确固定到 `c99c246`；父仓交付提交 `8d9b170275dd33e848e4025d98141e5fbe4bbd31` 已推至 `auto-os` `main` 并核对 `ls-tree`，其他 WIP 未动。清理：`wt-guard.ps1` 对基线树与依赖副本返回 clean 后移除 `D:/autostack/.wt/plan-011`；`clean-corpus` 恢复拒读夹具 ACL，随后删除 `plan-artifacts/plan-011` 剩余 3089 文件 / 49,418,769 B（完整证据已先折叠进 `docs/reports/plan-011-raw.json`、`plan-011-missing.json`），并在 `plan-artifacts/.retention/policy.json` 登记 `deleted-at-merge (no holds)`。无遗留 hold。

## 10. 待澄清事项

由本计划执行人于 T-01 确定各宿主的帧信号。无法捕获时先用真实输入加画面记录校准，未经验证的替代时钟不得用于 PLAN-014 达标判断。
