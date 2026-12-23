---
plan_id: PLAN-016
status: executing
feature_name: "递归搜索与后台文件任务"
author: [Codex]
created_at: 2026-12-22
updated_at: 2026-12-24
plan_revision: 2
supersedes_spec_components: []
new_spec_components: []
touched_goals: []
affects: [auto-explorer/files]
current_step: 0
total_steps: 6
---

# PLAN-016 · 递归搜索与后台文件任务

## 0. 变更摘要

[浏览器优化路线 · F](../ROADMAP.md) · 本版 P1。让用户区分当前目录过滤与递归搜索，搜索可提前出结果、可取消，复制移动可在浏览其他目录时继续并报告逐项结果。

## 1. 目标

用户能在一个面板搜索子目录，把结果交给另一个面板，在不丢失目标和进度的情况下继续工作。搜索取消、文件任务取消、关闭面板具有不同且明确的效果。

## 2. 架构方案

读任务归属具体面板及查询序号，写任务归属窗口内的任务管理器。两者共享有限后台资源，导航与可见区域优先。文件任务沿用 PLAN-013 固定的操作和源目标，进度展示独立于当前路径。

## 3. 技术栈

AutoLang / AutoUI、目录遍历与文件操作后端、现有 Tick 和冲突对话框、ACE 端点与生成客户端、Linux A2R、Vue。隔离测试目录和可控的慢任务。

## 4. 需求分析与背景调查

以 `auto-explorer@fb6e71a` 和 2026-12-22 用户确认的 A–G 范围为立项依据。[需求 F5、F7、P-7](../REQUIREMENTS.md)、[设计 §10–12、13.8](../DESIGN.md)、[SPEC §1.9、4、5.5](../../SPEC.md) 和 [文件操作 §3–6](../specs/spark-file-operations.md) 记录宿主差异。`src/front/app.at` 的 RunTreeSearch 在 VM 分支先取 fs.walk 全量结果再限量，ACE PasteInto 逐项等待，现有 Tick 分片仅覆盖部分路径。参考 [Arke 复用根目录清单与丢弃过期查询](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/crates/app/src/explorer/search.rs#L151-L181)。

依赖 PLAN-013 的任务参数及 PLAN-014 的增量读取和失效机制。本计划只验证新搜索结果的预览路由，跨计划流程留到统一回归。下载服务及其队列不并入文件复制任务。 本次授权仅立项。PLAN-007 继续负责下载集成，不改其交付边界。

## 5. 详细设计

### 搜索

- 明示「当前目录」与「含子目录」。本目录按已有快照做名称、类型与大小写过滤。递归范围支持名称、类型、大小区间和修改日期区间，标明边界及单位。不能读取的属性不当作零值。
- 变更词、范围、根目录或关闭面板即废弃旧请求。遍历按批返回并限制待处理工作，显示已扫描数、命中数、跳过项及停止原因。保留 60000 条扫描、2000 条命中的提示，限制应作用于遍历生产端。结果按完整路径区分同名文件，退出返回原根。
- 若宿主缺少递归能力，明示限制，保留本目录过滤。能力缺失单独列为待验，不能视为跨端等价。

### 文件任务

- 普通粘贴、两侧专用操作和拖放都提交不可变的源目标清单。状态覆盖排队、执行、等待冲突决定、取消中、已取消、完成及部分或全部失败。每项记录实际落盘结果。切目录、换侧和收起双面板不取消写任务。
- 文件冲突按宿主既有能力拒绝或显式选择。取消停止派发新项，在途项等待真实结果。已完成项保留，未完成移动必须保源，临时副本不可误报成功。重试仅重放指定失败项并重查冲突。重启验证盘上结果，本版不承诺进程退出后自动续传。
- 任务完成仅通知受影响的仍在显示该目录的面板。显示完成数、失败数、未执行数、原因与可执行的下一步。

### 规范增量

- SD-01 · `SPEC.md` §1.9、5.5。同步遍历后截断改为有界分批、明确范围和停止原因、丢弃过期结果。对应 AC-01、02。
- SD-02 · `SPEC.md` §4 与 `docs/specs/spark-file-operations.md` §3、4、6。补充跨面板后台任务、取消与部分成功的落盘保证，区分各宿主。对应 AC-03、04。

### 设计与路线回写

执行时在 `docs/DESIGN.md` §10、11 加入查询和任务状态转换，在 README 与路线 F 项公布支持矩阵和恢复方式。新增或变更 API 时同步 `src/back/api.ts`。

## 6. 测试设计

**本计划验证范围**　执行、复审和合并前只核验本计划新增内容。复用同一候选版本的有效证据，缺失、失效或修复后只补对应专项用例，不重跑其他计划套件。PLAN-011 至 PLAN-017 全部归档后，按[统一验证安排](../ROADMAP.md#plan-011-至-017-验证安排)独立执行一次 Explorer 全套回归，不作为本计划复审或合并的前置条件。

仅执行新增 `python -B tests/test_search_transfers.py -v` 中的流式搜索和后台任务用例。使用同名异路径、拒读、属性边界、60001 条路径和 2001 命中语料，慢遍历中连续改词三次再换根。以 199、200、201 项任务验证在途取消，检查冲突、拒写、源消失、失败重试和重启后的逐项结果。只验证新任务与目标面板、预览及下载状态的交界，按宿主记录差异。

## 7. 验收标准

- AC-01 · work · 本目录过滤不重读目录，递归搜索首批早于全量完成。条件边界、同名异路径、拒读与截断提示均准确。
- AC-02 · work · 改词、换根、取消后旧结果回写为零。一个调度周期内停止派发旧工作，分别记录在途调用返回和资源释放。搜索不阻塞另一侧浏览。
- AC-03 · work · 任务可见、可取消，导航后目标不变。成功、失败和未执行数之和等于提交总数，磁盘结果与逐项状态相符。
- AC-04 · work · 移动失败保源，旧目标未获明确覆盖决定时不变。重试不重复已成功项，任务不影响 AutoGet 下载状态及另一侧无关选择。
- AC-05 · review · 独立复审在同一候选提交上检查迟到查询、取消在途移动和失败重试的记录，核对磁盘、任务统计及宿主能力声明，记录复核证据与缺口。
- AC-06 · merge · 归档记录能追溯到复审提交、交付文件和验证范围。核对远端提交与 AutoOS 组合指针。

## 8. 执行步骤

独立检出 `D:/autostack/auto-explorer` 的 `main`。启动 work 时复核基线与依赖，按下列任务登记进度。实施与独立复审顺序使用同一检出。

- [ ] T-01 · work · 接收 A、C、D 能力与任务接口后，在 `src/front/app.at` 的 ScopeToggle、RunTreeSearch、ExitTreeSearch 及后端核实读写取消边界（AC-01、02、03）。
- [ ] T-02 · work · T-01 后实现流式查询、筛选和上限控制，对照旧查询迟到与主动取消（AC-01、02）。
- [ ] T-03 · work · T-01 后统一 PasteInto、PasteLoop、XferCancel、XferFinish 与 `src/back/api.at` 执行状态，核对端点消费者和重试（AC-03、04）。
- [ ] T-04 · work · T-02、03 后新增 `tests/test_search_transfers.py`，联验搜索到传输、取消和重启，更新 §5 规范（AC-01 至 AC-04）。
- [ ] T-05 · review · T-04 后冻结候选，独立核对 §6、AC-01 至 AC-04，结论写入 §9（AC-05）。
- [ ] T-06 · merge · T-05 通过后归档到 `docs/plans/archive/`，更新路线链接并按组合流程核对交付版本（AC-06）。

## 9. 复审记录

- 2026-12-24 · stage: work · PLAN-016 r2 · outcome: executing_started · 检出 `D:/autostack/auto-explorer`（`main`，启动时 `43ec914` 干净、与 `origin/main` 同步核对；按 §8 同一检出不建 worktree，单写入者）。用户「完成计划016」授权交付既定范围（work→review→merge 及修复闭环）。依赖回执：C=PLAN-013 已归档（`docs/plans/archive/013-dual-pane.md`）、D=PLAN-014 已归档（`014-large-directories.md`）、E=PLAN-015 已归档并 merge cleaned（`015-navigation-preview.md`）。暂存与缓存隔离目录 `D:/autostack/plan-artifacts/plan-016/explorer-search/`（已登记 `.retention/policy.json` `id: explorer-plan-016`，不触碰既有 `plan-016/auto-forge` 子目录）。T-01 能力核实结论：①Windows ACE 包面（`Env.track()=="ace"`，非 VM）宿主支持无模块状态 `#[api]` 单层分页与逐项端点（PLAN-014/015 同范式已实测），`fs.read_dir` 单次单层 syscall 不可外部抢占，取消粒度为「当前有界页 `.wait` 返回后停止派发后续页/项，并以单调世代+panel_id+状态三重守卫丢弃迟到回包」，不伪称 OS 级抢占；②`fs.metadata`/`fs.mtime` 底层原生在错误时可返回 0，后端 `fs_search_page` 以 `fs.canonical` 非空校验可读性，不可读显式输出 `-1`，真实 0 字节文件 canonical 成功仍为 0；③VM 内联分支用有界单层 `fs.read_dir` 切片+同步属性读取接入同一状态机，`fs.walk` 全量同步接口退役；④冲突策略按宿主区分：非 VM 默认拒绝冲突（目标不变），VM 默认显式询问（进入 `waiting_conflict`），并提供显式冲突策略入口使非 VM 亦可显式选择覆盖/跳过/保留两者。文件任务与 AutoGet 下载队列完全分离。
- 2026-12-22 · stage: new · PLAN-016 r1 · outcome: pass · next: 待启动 work，先核对 C、D 的输出。仅完成计划编写，尚无实施或验收结论。
- 2026-12-22 · stage: new · PLAN-016 r2 · outcome: pass · next: work。按用户要求调整 §6–8 验证范围，单项只验新增内容，移交全套回归至七项全部归档后。原进度及功能目标不变。

## 10. 待澄清事项

已定稿（2026-12-24 work，T-01）：
- **底层调用可中断边界**：宿主无 `fs.walk` 流式句柄，单次 `fs.read_dir` 单层目录读取与单文件 `copy`/`rename` 原生 syscall 不可从外部线程安全强杀。故搜索按「单层目录 + 有界 offset/limit（≤500，默认 200）」无句柄游标分页，后台写任务按「单一项/小片（≤4 项且 ≤25ms，至少 1 项）」步进。取消在当步/当前在途 `.wait` 返回前即停止后续新项派发（同一调度周期内不再派发旧世代任务）：`XferCancel` 立即置 `job_state="cancelling"`（可观测「取消中」），在途项返回后如实记账并转入 `cancelled`；搜索 `SearchCancel` 同步停止派发并转入 `cancelled`、保留已命中部分结果供查看/选用。资源释放以清空待扫目录队列 `ts_dirs=[]`、游标复位、`ts_inflight==0`、`ts_queue_released` 递增与 `ts_inflight_returns` 计数分别留证。
- **三种「关闭/取消」语义区分**：①取消搜索（`SearchCancel`/搜索条取消钮）：停止遍历、废弃在途代际，保留当前已命中的 `search_mode` 结果视图；②退出搜索（`ExitTreeSearch`/Esc 清筛选）：取消遍历并退出虚拟结果视图，`NavTo` 返回 `search_origin` 原根快照；③收起/关闭双面板中的非存活槽（`ToggleDualPane` 收起）：仅废弃被收起面板的未完成搜索会话，存活槽浏览与所有窗口级后台写任务均继续运行。
- **属性与区间单位**：大小区间以字节（B）整数闭区间 `[min,max]` 输入（空=不限），修改日期区间以 `YYYY-MM-DD`（UTC 当日 00:00:00–23:59:59，epoch 秒闭区间）输入（空=不限）；大小区间与日期区间仅约束普通文件（目录无单文件大小语义，启用时目录不命中）；属性不可读（`sz<0` 或 `mt<0`）时不当作 0，相关筛选激活则不命中并计入 `ts_skipped`（跳过项=拒读目录数+属性不可读跳过项数），未启用对应筛选时允许按名称命中且大小显示 `--`（`d_size` 保留负值不填 0）。60000 扫描上限与 2000 命中上限作用于生产端（请求页 `limit` 不超过剩余扫描预算、命中即停派发与入队），提示与 `stop_reason`（`done`/`hit_cap`/`scan_cap`/`cancelled`/`root_denied`）同步标明。
- **任务状态字段与旧字段兼容**：canonical 任务状态 `job_state` 覆盖 `queued`/`running`/`waiting_conflict`/`cancelling`/`cancelled`/`done`/`partial_failure`/`failed`（全失败）及启动前拒绝态；旧字段 `job_last_status` 同步镜像，唯全失败时保留 `"partial_failure"` 以满足 PLAN-013 旧套件 `in ("done","partial_failure")` 完成谓词，全失败由 `job_state=="failed"` 与中文标签「全部失败」区分。逐项桶：`ji_state` 为 `ok`→成功、`fail`→失败，其余（`queued`/`running`/`waiting_conflict`/`skipped`/`cancelled`）计入未执行；恒等式 `job_ok_count + job_fail_count + job_unexec_count == job_total_count` 由 `JobRecount` 每次重算保证，`job_unexec_sum_bad` 恒为 0。写任务不跨进程自动续传：任务终态（含取消）写 `fileman.job_journal`（紧凑分隔串，上限 500 项），重启后在首个 Tick 载入并把未终结项记为 `cancelled`（未执行），经 `fs_verify_paths` 一次往返核验落盘存在性并记录核验计数。
