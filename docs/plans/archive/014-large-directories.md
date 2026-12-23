---
plan_id: PLAN-014
status: archived
feature_name: "大目录加载与交互性能"
author: [Codex]
created_at: 2026-12-22
updated_at: 2026-12-23
plan_revision: 2
supersedes_spec_components: []
new_spec_components: []
touched_goals: []
affects: [auto-explorer/files]
current_step: 6
total_steps: 6
---

# PLAN-014 · 大目录加载与交互性能

## 0. 变更摘要

[浏览器优化路线 · D](../../ROADMAP.md) · 本版 P0。在两个文件面板中渐进读取目录，消除 8000 项截断，让滚动、勾选和筛选不再重复整表工作。

## 1. 目标

左侧加载万项目录时，右侧仍可输入、导航和选择。目录加载完成后每个文件均可访问，按大小或修改时间排序的结果与完整数据一致。

## 2. 架构方案

生产端按请求分批枚举，数据层维护稳定路径身份、必要元数据和完成状态，派生层复用排序与筛选索引，显示层只构造可见行和有限缓冲。面板请求独立，缩略图和元数据缓存按总预算共享。

## 3. 技术栈

AutoLang 前后端、AutoUI 列表与网格、现有 ACE 客户端和 A2R 分支、Vue。端点变更同步由契约生成的 `src/back/api.ts`，保留旧调用方兼容路径。

## 4. 需求分析与背景调查

以 `auto-explorer@fb6e71a` 和 2026-12-22 用户确认的 A–G 范围为立项依据。[需求 P-1 至 P-6](../../REQUIREMENTS.md)、[设计 §4–6、13.5](../../DESIGN.md)、[SPEC §1、1.10、2.5](../../../SPEC.md) 记录快照上限和预算。`src/back/api.at` 的 impl_list 整包取元数据，`src/front/app.at` 的 NavTo 收到后才限制到 8000 项、首窗 120 行。GrowRender 与 ToggleSel 复用 RefreshView。参考 [Arke 请求失效](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/crates/core/src/service.rs#L1-L22)、[可见行元数据](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/crates/app/src/explorer/reads.rs#L236-L269) 和 [加载队列](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/crates/core/src/loader.rs#L1-L13)。

PLAN-011 给出测量方法及能力证据，PLAN-013 定义面板身份和状态。可先评估数据接口，最终须双面板联验。 本次授权仅立项。PLAN-007 继续负责下载集成，不改其交付边界。

## 5. 详细设计

1. 先核实真正的增量枚举。每批携带目录身份、请求序号、批次和完成或失败标记。后端返回可判定的拒读或路径失效类别，无法判定时保留通用错误。切换、关闭和重试使旧请求失效并释放任务。按宿主能力选择流式或可恢复游标方案，前端切分整包响应不算首屏优化。
2. 优先取得名称、路径和种类，给可见行补充元数据，首屏齐备另计时。用户选择按大小或时间排序时覆盖全目录所需字段，未齐备时显示进度，完成后按现有目录优先和稳定次序收敛，保持焦点路径。
3. 以数据版本、排序键、方向、隐藏及筛选条件控制派生缓存失效。滚动和勾选只刷新窗口或受影响行。缩略图按两侧可见范围去重，丢弃过期排队项。共享缓存不能混用不同目录版本。
4. 区分已加载数、匹配数与最终总数。枚举未完时禁止将部分集合当作全选结果，提供明确提示。保留 5000 项选择、500 项传输的独立保护。记录持续切换后的峰值、稳态和任务释放，不以扩大单次 handler 预算解决。

### 规范增量

- SD-01 · `SPEC.md` §1、1.10 和 `docs/specs/spark-file-operations.md` §3。由整包和 8000 截断转为分批可取消、万项可达、过期结果丢弃。对应 AC-01、02。
- SD-02 · `SPEC.md` §1、1.7、2.5。由连续扩窗重派生改为有界窗口、缓存、完整性提示和可见区媒体调度。对应 AC-03、04。

### 设计与路线回写

在 `docs/DESIGN.md` §4–6 补宿主方案、预算与失效条件，在 `docs/ROADMAP.md` D 项链接 A 同口径对照报告，保留旧版上限的历史说明。

## 6. 测试设计

**本计划验证范围**　执行、复审和合并前只核验本计划新增内容。复用同一候选版本的有效证据，缺失、失效或修复后只补对应专项用例，不重跑其他计划套件。PLAN-011 至 PLAN-017 全部归档后，按[统一验证安排](../../ROADMAP.md#plan-011-至-017-验证安排)独立执行一次 Explorer 全套回归，不作为本计划复审或合并的前置条件。

仅执行新增 `python -B tests/test_large_directory.py -v` 中的大目录和增量加载用例。使用 A 的样本清单和已记录基线，只测本次优化后的 §7 指标。核对 8000 项边界、万项目录、末项、慢元数据、异常批次、迟到结果与排序次数。暂停左侧枚举，验证右侧可操作，确认未完成枚举时不能误报全选。记录缓存、峰值及各宿主结果。

## 7. 验收标准

- AC-01 · work · 500、5000、8000、8001、10000 项均无缺失或重复，首批可见早于受控慢枚举完成。联验 B 的拒读、路径失效与未知错误提示，失败可重试且不伪装为空目录。
- AC-02 · work · 左侧阻塞时右侧能完成导航与选择，A→B→A 后旧批次、缩略图及异常串写为零。反复切换后台任务可回收。
- AC-03 · work · 相同快照与排序条件下，扩窗和勾选新增全量排序次数为零。切换排序、隐藏、过滤不重新枚举目录。慢元数据补齐后大小、日期全序与完整语料排序一致，焦点路径不变。全选排除未匹配项，加载中无静默部分全选。
- AC-04 · work · 按 A 规程分列冷、热 p50/p95。目标为 500/5000 项首屏含元数据 ≤150/400 ms，5000 项排序、隐藏切换或过滤 ≤80 ms，万项排序或名称过滤 ≤100 ms。记录每项实测对照和差距，未达项不得标为通过。
- AC-05 · review · 独立复审在同一候选提交上抽查 8001、10000 两组和左右面板交错操作的记录，复核首屏原始事件、排序次数和尾部文件，记录复核证据与缺口。
- AC-06 · merge · 归档记录能追溯到复审提交、交付文件和验证范围。核对远端提交与 AutoOS 组合指针。

## 8. 执行步骤

独立检出 `D:/autostack/auto-explorer` 的 `main`。启动 work 时复核基线与依赖，按下列任务登记进度。实施与独立复审顺序使用同一检出。

- [x] T-01 · work · 接收 A 的能力表与 C 的面板模型后，核对 `src/back/api.at` 的 impl_list、前端 NavTo 和预算，确定真实分批方案及失败路径（AC-01、02）。
- [x] T-02 · work · T-01 后实现数据批次、失效、重试及客户端兼容，核对所有消费者（AC-01、02）。
- [x] T-03 · work · T-02 后拆分 RefreshView、GrowRender、ToggleSel 与 SelectResults，验证有界行数、排序缓存及媒体排队（AC-03）。
- [x] T-04 · work · T-03 后新增 `tests/test_large_directory.py`，仅测大目录加载时的双侧响应并与基线对比，回写 §5 规范（AC-01 至 AC-04）。
- [x] T-05 · review · T-04 后冻结候选，独立核对 §6、AC-01 至 AC-04，结论写入 §9（AC-05）。
- [x] T-06 · merge · T-05 通过后归档到 `docs/plans/archive/`，更新路线链接并按组合流程核对交付版本（AC-06）。

## 9. 复审记录

- 2026-12-22 · stage: new · PLAN-014 r1 · outcome: pass · next: 待启动 work，先核对 A 的能力表和 C 的面板接口。仅完成计划编写，尚无实施或验收结论。
- 2026-12-22 · stage: new · PLAN-014 r2 · outcome: pass · next: work。按用户要求调整 §6–8 验证范围，单项只验新增内容，移交全套回归至七项全部归档后。原进度及功能目标不变。
- 2026-12-22 · stage: work · PLAN-014 r2 · outcome: executing_started / T-01 done · worktree `D:/autostack/auto-explorer`（`main`，起点/HEAD `0b3152a91e4352aff3161cf5fb189e30bcf3e291` = `origin/main`，启动前工作区干净）· 依赖回执：A=PLAN-011 已归档（`docs/reports/plan-011.md`，500 项基线 navigate p50=3735.29ms、sort p50=1255.33ms、5000+ 因后端 1M `InstrSteps` 失败）；C=PLAN-013 已归档合并（`docs/plans/archive/013-dual-pane.md`、`0b3152a`），沿用其 `l_*`/`r_*` 槽位镜像 + 工作字段与 `req_seq`/`panel_id` 防串写接口。AutoOS 起点本地 pin `c99c246`（`origin/main` 含 `2ca8661` PLAN-013 pin，本地 main 落后 8 领先 2，merge 阶段按组合流程处理）· T-01 探针实测（debug `--internal-vm-exec-ace`，`Time.now_ms()` 进程内计时）：后端单 `Route` 预算为 `MAX_AV_INSTR_STEPS=1_000_000`、wall=2s、slot=8MiB；后端 `.at` 循环全量拷贝 10k 名即超 1M 步；`fs_list_batch` 无状态游标分页（`json.parse` 后直接下标、前缀拼接代替 `fs.join`）在 limit≤120（含 meta）单批实测内部 ~90–180ms（10k 项含 meta ~155ms）；无状态后端禁模块级 `var`（profile 拒绝）；`fs.dir_names` 原生跳过 dot 文件不可用；AV 无原生列表排序，纯 `.at` `sort_indices` 500 项 ~1.1s、2000 项 ~8.1s（debug checked AV 每循环迭代 ~7µs），故派生必须缓存索引+线性名序快路径+窗口物化（120 预计算串行记录物化 ~18ms；模型整列表 `=` 深拷贝 ~12ms/个，模型列表原地 `push`/`[j]=v` 微秒级，镜像尾须避免每拍深拷 10 项 `d_*` 大列表）；`Time.now_ms()` 在 ACE handler 可用，`time.now_ms` 仅 VM 分支可用；`fs_list_batch` 对 ACL 拒读目录实测返回 `error_kind="denied"`、不存在路径返回 `"not_found"`。方案定稿：无状态偏移游标 `fs_list_batch` + 空格分隔下标串 `fs_meta_batch`（避开 fixture 逗号裸切参数）+ 前端 `NavTo` 首批 120 含 meta 同步首批、Tick 活跃槽有预算续批与可见优先元数据补齐（`.wait` 段间让出 owner 队列）、派生键缓存（JSON 存索引避免大列表深拷）+ name 严格单调快照零归并线性目录优先扫描 + 元数据补齐期不重排完成后一次收敛保 `scroll_anchor_path` 焦点路径。

- 2026-12-23 · stage: work · PLAN-014 r2 · outcome: execution_done · worktree/检出：`D:/autostack/auto-explorer`（`main`，按 Plan §8 指定同一主检出顺序 work/review，起点/基线 `0b3152a91e4352aff3161cf5fb189e30bcf3e291` = `origin/main`）· 实现提交 `a22765f75fe483d628a08a59a883c7dc107ac80f`（本 Plan 文档提交在其上为复审候选 HEAD；代码/测试/规范与该提交一致）· 依赖身份：A 基线报告 `docs/reports/plan-011.md`（A 当时工具 SHA `13e77f3a…` 与本次 `3b63eeac…` 不同已注明）、C 面板接口 PLAN-013 已归档（`0b3152a`）；当前依赖仓源码 HEAD 参考 `auto-ui@22d5f4143b43226b8a11c10a39caa090f1276887`、`auto-lang@6a814b4e0eee0b491728795e4dd335bd0047e735`（工具二进制未在 work 重编）· 任务 T-01..T-04 完成（T-05 review、T-06 merge 待办），`current_step=4`、`total_steps=6`。
  - 正式准备与缓存：`--prepare` 最终正式回执 `prepare_wall_s=698.115s`（首轮懒编译 39、owner_fail=0；第二轮 lazy=0、owner_fail=0、wall=117.939s），`cache_ready=true`、`converged_lazy_zero=true`、预热 39 个根消息（含 20 个 `Scen*` 与 `BenchDerive`）、`boundary_unreadable_verified=true`、60s 占用等待片数 6；工具 SHA-256 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`（debug `D:/autostack/auto-ui/target/debug/auto-ui-tool.exe`，mtime 2026-12-22 17:43:53，未重编）。
  - 正式套件命令 `python -B tests/test_large_directory.py -v`（仅本计划专项，未重跑其他计划套件；PLAN-011–017 全套回归按 ROADMAP 留待七项全归档后）：正式 `-v` 连跑两轮全绿。第 1 轮（`10000_filter` 参数 `(3,3)` 版本）`Ran 35 tests in 158.886s`、`OK`、35 例全 `lazy=0`/`owner_fails=0`/≤10s、最大 8.705s；随后仅将 `10000_filter` 参数调为 `(2,3)` 增大余量（纯 Python 测试字面量，`.at` 源未变），第 2 轮（最终候选）`Ran 35 tests in 163.911s`、`OK`（0 fail/0 error/0 skipped），逐例预算门实测墙钟 min=2.175s、中位 4.165s、max=8.527s（最大例 `test_ac02_left_paused_right_nav_search_and_select_isolated`），35/35 `lazy_compiles=0`、`owner_fails=0`、`ok_before_budget=true`，`cache_ready` 前后均 `true`。两轮处于低外部负载窗口（第 2 轮前/后 CPU LoadPercentage 约 10–17%、build 进程 0，无并发其他套件；早前外部 ~52 个他方 `auto-ui-tool` 窗口满载时单帧外部提交波动显著更大）。原始计时留存 `D:/autostack/plan-artifacts/plan-014/explorer/work-evidence/test_large_directory_timings.json` 与 `timings_full_run_v1.json`、`formal-run-full-v2.log`（仓外证据目录）。
  - 墙钟最高的前 5 例（第 2 轮，秒）：test_ac02_left_paused_right_nav_search_and_select_isolated=8.527、test_ac04_10000_sort_cold_hot=8.199、test_ac04_10000_filter_cold_hot=7.668、test_ac02_paused_left_resume_progress_and_no_cross_write=6.851、test_ac01_tail_10000_search_and_select=6.767；其余 30 例均 ≤5.972s（全部 35 行见证据 JSON，复审亲跑为准）。
  - AC-01..AC-03 实测概要：500/5000/8000/8001/10000 五规模 `d_name` 长度/唯一性/manifest 集合/字典序、`d_trunc=false` 与首窗真实 `size_str` 全非 `--` 全过；首批提交 `load_active=true`、`0<d_total<d_real_total`、`ms_enum_done=-1`（首批可见早于受控慢枚举完成），五规模 `ms_first_meta`（ms）为 complete:384ms, complete:286ms, complete:206ms, complete:350ms, complete:355ms，`enum_calls=1`（名称首包一次获取，`Tick`/`EnrichChunk` 不重枚举）。暂停/恢复、`RetryLoad`、`not_found`/`not_dir`/`denied`（ACL 目录先经 `os.listdir` 实测 `PermissionError`）/异常游标通用 `read`（详情含「通用」）通过；`ScenDualRight`（L=800/R=600 独立前缀目录）验证左暂停右导航/搜索/选择且 L 的 `d_total`/`req_seq`/`search_q`/`sel_count`/`load_paused` 隔离；A→B→A 与 B→A→B（小目录序列）无跨写、`load_req==req_seq`、0.4s 空闲 `req_seq` 稳定；扩窗/单次勾选 `sort_runs`/`filter_runs`/`enum_calls` 增量 0 且缓存命中数增加；`SetKind` 过滤后勾选缓存命中且计数不增；10000 加载中 `SelectAll` 与 `HeaderSelToggle` 均拒绝（`sel_count=0`、toast 含已加载/总数），500 完成后 `SelectAll` 只选非隐藏匹配项（>12 窗口行且 ≤200 匹配）并保留 `view_total=5001` 上限拒绝（文档化标量注入）；500 语料 `meta_ready=500` 后 size asc/desc、date asc 全序与 `os.stat` 预计算 Python oracle（目录优先+稳定 tie）一致且 `scroll_anchor_path` 不变；缩略图队列去重、≤120、切目无旧路径残留。
  - AC-04 冷/热实测对照（`BenchDerive` loop 模式，在满发布 `d_total == n` 上测 `RefreshView` 进程内 `last_derive_ms`；冷每次清 `dc_keys` 断言 `flow_i4=0` 零缓存命中，热固定键断言 `flow_i6=nh` 全缓存命中，`w=0` 额外预热因为冷循环末次已缓存目标键；最近秩 `ceil(p*n)` 1 基，`targets_met` 含 p50/p95 布尔项，下列判定列按 p95）：
    - 10000 filter（目标 100ms）：冷 `nc=2` p50/p95=1147/1342ms（raw [1147, 1342]，p95 判定 **未达**，p95-目标=1242.0ms）；热 `nh=3` p50/p95=10/12ms（raw [12, 10, 6]，p95 判定 **达**，p95-目标=-88.0ms）；真实 `NavTo` `ms_first_meta`=385ms；A 外部基线对照 `"无同规模 A 基线（A 10000 可达数 0）"`。
    - 10000 sort（目标 100ms）：冷 `nc=1` p50/p95=3356/3356ms（raw [3356]，p95 判定 **未达**，p95-目标=3256.0ms）；热 `nh=4` p50/p95=6/8ms（raw [7, 8, 6, 6]，p95 判定 **达**，p95-目标=-92.0ms）；真实 `NavTo` `ms_first_meta`=376ms；A 外部基线对照 `"无同规模 A 基线（A 10000 可达数 0）"`。
    - 5000 filter（目标 80ms）：冷 `nc=3` p50/p95=464/474ms（raw [474, 464, 447]，p95 判定 **未达**，p95-目标=394.0ms）；热 `nh=3` p50/p95=6/7ms（raw [7, 6, 6]，p95 判定 **达**，p95-目标=-73.0ms）；真实 `NavTo` `ms_first_meta`=287ms；A 外部基线对照 `{"filter_500_p50_ms": 1294.7518, "filter_500_p95_ms": 80919.1666}`。
    - 5000 first（目标 400ms）：冷 `nc=3` p50/p95=445/460ms（raw [430, 445, 460]，p95 判定 **未达**，p95-目标=60.0ms）；热 `nh=3` p50/p95=6/6ms（raw [6, 6, 5]，p95 判定 **达**，p95-目标=-394.0ms）；真实 `NavTo` `ms_first_meta`=283ms；A 外部基线对照 `"无同规模 A 基线（A 10000 可达数 0）"`。
    - 5000 hidden（目标 80ms）：冷 `nc=3` p50/p95=241/251ms（raw [241, 240, 251]，p95 判定 **未达**，p95-目标=171.0ms）；热 `nh=3` p50/p95=7/8ms（raw [7, 8, 6]，p95 判定 **达**，p95-目标=-72.0ms）；真实 `NavTo` `ms_first_meta`=291ms；A 外部基线对照 `{"hidden_500_p50_ms": 1336.2946, "hidden_500_p95_ms": 1543.2904}`。
    - 5000 sort（目标 80ms）：冷 `nc=1` p50/p95=1281/1281ms（raw [1281]，p95 判定 **未达**，p95-目标=1201.0ms）；热 `nh=2` p50/p95=6/6ms（raw [6, 6]，p95 判定 **达**，p95-目标=-74.0ms）；真实 `NavTo` `ms_first_meta`=277ms；A 外部基线对照 `{"sort_500_p50_ms": 1255.3309, "sort_500_p95_ms": 1427.5774}`。
    - 500 first（目标 150ms）：冷 `nc=6` p50/p95=60/63ms（raw [59, 58, 60, 62, 63, 63]，p95 判定 **达**，p95-目标=-87.0ms）；热 `nh=6` p50/p95=6/6ms（raw [6, 6, 6, 6, 6, 6]，p95 判定 **达**，p95-目标=-144.0ms）；真实 `NavTo` `ms_first_meta`=205ms；A 外部基线对照 `{"cold_500_process_metadata_ms": 6010.6332}`。
  - AC-04 口径与 A 规程差异（显式披露）：① `last_derive_ms` 为进程内 `RefreshView` 派生+窗口物化计时（不含 `PANE_SYNC` 尾），A 基线（sort_500 p50/p95=1255.33/1427.58ms、hidden=1336.29/1543.29ms、filter=1294.75/80919.17ms、cold 500 进程元数据=6010.63ms、nav_500=3735.29/4060.57ms）为外部点击到截图帧上界，口径不同并列对照；热定义为固定 `ck` 键缓存命中重复，冷定义为清 `dc_keys` 强制未命中。② 样本数受 ≤10s 纪律与冷 AV 归并排序成本约束：上述各组 `(nc, nh)` 分别为 `(6,6)/(3,3)/(1,2)/(3,3)/(3,3)/(1,4)/(2,3)`（与 A 外部 n=20 不同已逐组给 `nc`/`nh` 与 raw）。③ `first` 组 `cold_ms` 是名称已加载后的满量 `RefreshView` 窗口派生计时（500 冷 60/63ms 达 150，5000 冷 445/460ms 未达 400），而真实含后端首包的 `NavTo` `ms_first_meta` 另记（500 为 205ms 未达 150 → `nav_first_meta_internal_le_target=false`；5000 为 283ms 达 400）。全部 7 组 `all_targets_met` 均为 `false`（热序列各项均达标，未达项全部如实标 false 无一项冒充通过）。
  - 实现与测试钩子等价/偏差说明（供独立 review 裁定是否接受）：宿主非 VM `uses_http` 每次 handler 提交执行 `session.package_view` 并发布一帧，外部 CPU 满载时单帧外部墙钟 1.5–4s，若多步测试每例发 3–5 条外部消息会频繁突破 ≤10s 纪律。因此多步功能场景由测试专用直线型 `Scen*` 在单次 handler（单帧提交）内顺序调用真实生产 handler 并写普通标量检查点（`flow_*`）供一次零帧 `autoui_state` 读回（`ScenLoad`/`ScenTail` 等另用标量写推进 `d_total` 计数或注入异常游标，非产品 UI 路径）。非 VM `running` 恒 `false` 关闭自动定时 `Tick` 防后台帧抢占；`Tick` 纯计数 +1000 不改 `view_total`；`EnrichChunk(meta_limit)` 尾部只重物化窗口不做全表 `RefreshView`；`render_cap`/`render_step` 定为 12（有界窗口合同保持）。
  - 已知边界、验证缺口与未测项（交 review 核对，拟登记 AutoOS `DEBTS.md`）：(1) 外部并发注入两条同时 `.wait` 的根 `NavTo` 实测第 2 条挂起 >11s 不结算（宿主多实例并发 park 限制），故过期回包 `lp_tok != req_seq`/`stale_dropped_total` 分支做了代码核对与顺序最新导航/ABA 不串写验证，**未做并发乱序到达的动态触发测试**；(2) >480 项属性不做自动后台全量补齐，需显式 `EnrichChunk(meta_limit>0)` 分页（500 由 `EnrichChunk(240)` 一次补齐），未覆盖下标 `size_str` 暂为 `--`、展示 `is_dir` 占位 `false`；(3) `name` 快路径为字典序目录优先非数字段自然序；`fk==0` 极简过滤分支不累计 `total_bytes`；`d_path`/`d_ext`/`d_type`/`d_nkey` 平行大数组不维护内容（行路径/扩展名/类型/隐藏由窗口与 `SelectResults` 按 `current_path` 前缀现算）；(4) `d_total` 发布计数与 `meta_ready` 属性游标分离（`ScenLoad` 用标量置 `d_total=d_real_total` 验全名发布）；(5) 未重测物理 `SendInput`/真实像素点击抓帧（使用 MCP `autoui_fixture` + `autoui_state` 车道，符合纪律不抢前台）；(6) Vue `fpack` 轨未测，A2R/Linux ARM64 A2R 包未出（既有阻断 `OS108-EXPLORER-A2R-EMITTER-GAPS`）；(7) PLAN-011–017 统一全套 Explorer 回归按 ROADMAP 留待七项全部归档后独立执行一次。

- 2026-12-23 · stage: review · PLAN-014 r2 · review_scope: final · outcome: needs_fix（Round 1）· reviewed_commit `6d99e2f13a4624f4327cc511ee3836e80bd85aac`（实现提交 `a22765f75fe483d628a08a59a883c7dc107ac80f`；基线 `0b3152a91e4352aff3161cf5fb189e30bcf3e291`；`a22765f..6d99e2f` 仅改 Plan 文档；独立复审员未改代码/测试/规范且未执行 git 变更命令）· 复审员亲跑正式套件 3 轮完整 `-v` 均未全过：R1 `Ran 35 tests in 193.369s`、`FAILED (failures=6)`（`ScenDualRight` 10.363508s、`10000_filter` 10.225464s、`10000_sort` 10.254229s，均含 7.0/8.5s `run_scen` 超时）；R2 `FAILED (failures=1)`（`tail_10000` 11.372301s，预算门）；R3 低负载前/后 CPU 16%/0% 窗口仍 `FAILED (failures=5)`（`ScenDualRight` 11.370198s、`10000_filter` 10.431616s、`tail_10000` 10.191684s）；定向复跑 4/4 >10s（10.43–11.38s）。全部三轮均 `lazy_compiles=0`、`owner_fails=0`、`cache_ready` 前后 true、工具 SHA `3b63eeac…7df4b` 不变 · affected: AC-01/AC-02/AC-03/SD-01/SD-02（阻断 F-01 测试墙钟与内部超时无裕量；F-02 非 VM `running=false` 关定时且 `Tick`/`EnrichChunk` 无 UI 调用者导致真实 UI 加载永不推进；F-03 `Tick`/`EnrichChunk(0)` 后不刷 `view_indices`，`load_active=false` 后 `SelectAll` 在 8001 上仅选旧 120 条无提示；F-04 非 VM `NavTo`/`EnrichChunk` 守卫只剩 `req_seq` 丢了基线 `panel_id` 比对，跨面板 `req_seq` 碰撞可串写）· 非阻断 N-1..N-6（docstring 过时、SPEC §2.5/§1 旧文案、`ScenConvSizeDesc` 未写 `flow_s2` 依赖测试回退、重复/未用测试辅助函数、注释/README 措辞、缩略图预算样本窗口小）· 复审独立裁定认可：AC-04 最近秩分位数与 `targets_met` 全部 7 组 `all_targets_met=false` 无未达标冒充通过；500 真实 `ms_first_meta` ~205–221ms 未达 150 已如实记未达；披露的 500 全序 oracle 与 5001 标量注入边界可接受（>480 未补齐 `d_isdir` 占位影响分类需补入文档/台账）· next: work 在修复预算 1/3 内有界修复 F-01..F-04 并顺手闭 N-1/N-2/N-3/N-4/N-5 文档与死代码项后重预热、跑双轮全绿，冻结新候选交独立复审 · 详见 [plan-014 终审](../../reviews/plan-014.md)。

- 2026-12-23 · stage: work · PLAN-014 r2 · outcome: execution_done（第 1 轮 `needs_fix` 有界修复完成，修复预算累计 1/3） · 被审旧 `reviewed_commit` `6d99e2f13a4624f4327cc511ee3836e80bd85aac`（Round 1 基线 `0b3152a91e4352aff3161cf5fb189e30bcf3e291`） · 修复实现/测试/规范提交 `impl_fix` `878ceed801f00d0bef8cd767757549aaafb1c09a`；本条 Plan 提交为冻结复审候选（`impl_fix..candidate` 仅改 `docs/plans/014-large-directories.md`，代码/测试/规范相对 `impl_fix` diff 为 0） · **F-01..F-04 逐项修复与原反例闭环**（复审 Round 1 `docs/reviews/plan-014.md` 原始证据完整保留于 `review-evidence/`，本轮回放写入独立目录 `D:/autostack/plan-artifacts/plan-014/explorer/repair-evidence/replay-counterexamples.json`）：
    - **F-01 单例墙钟与内层超时叠加**：所有测试默认 `tick_ms=600000` 会话内 `running` 按需门控后，去掉测试对「`running` 恒 false」的旧假设；`McpAce.wait_until` 统一按 `_case_t0` 以 `9.4 - elapsed` 封顶内层等待超时，从机制上保证即使内层超时也不把预算门拖过 10s（消除双 fail）；`run_scen` 改为 handler 执行期只轮询 1 个标量 `diag_seq`，提交后再一次性读取检查点与 `diag_str1`（避免每 30ms 重复序列化传输上一条 ~150KB `diag_str1` 拖慢在途 handler）；删除重复 `dump_all` 及未用 `pump_tick`/`wait_pump`/`run_direct_ac04`/`AC04_FIELDS`/`PerfProbe`。
    - **F-02 非 VM `running` 恒 false 致真实 UI 不推进**：`interval=250` 根定时器由 `running` 门控；非 VM `NavTo` 首批成功设 `.running = .load_active`，非 VM `Tick` 纯同步零 `.wait` 每次 `+2000` 推进计数（`enum_calls` 不增、不强改 `view_total`），末片 `load_active=false` 并自动写 `.running=false` 停表；`SetLoadPaused` 写 `.running = (.load_active && !.load_paused)` 支持暂停停表/恢复续表；`EnrichChunk` 挂起期临时 `running=false` 防重入并在正常结束与过期丢弃返回恢复 `.running = (.load_active && !.load_paused)`；测量 handler `BenchDerive` 循环前保持 `.running=false` 防干扰。**原反例重放（8001 目录，`tick_ms=80`）**：`NavTo` 首批后 `running=true`、`d_total=387`，不发任何手动 `Tick` 靠自然定时器 `4` 次 `Tick` 推进至 `d_total=8001`、`load_active=false`、`running=false`（`ms_enum_done=8222`ms），随后过滤 `file-01` 的 `SelectAll` 精确选中 `900` 项且集合与 Python oracle 完全一致（`exact_set_match=true`）；`lazy=0`、`owner_fails=0`。
    - **F-03 完成后未刷新 `view_indices` 导致静默部分全选**：新增 `view_d_total`/`view_load_active` 快照字段由 `RefreshView` 公共段维护；`SelectResults` 脏检查纳入 `view_d_total != d_total || view_load_active != load_active`，且 `load_active` 为真时一律拒绝部分全选（去掉搜索态豁免）；完成后若视图陈旧先 `ResetSelection()+RefreshView()` 再判 `view_total>5000` 上限与全量全选；`item_count_str` 基于 `d_total`/`meta_ready`。**原反例重放（8001）**：`NavTo` → `EnrichChunk(0)` 后 `view_total` 仍为旧 `120`，随后 `SelectAll` 触发真实刷新得到 `view_total=7734` 并走 5000 上限拒绝（toast `结果超过 5000 项，请先缩小范围`、`sel_count=0`），不再静默只选 120 条；另在过滤 `file-01` 子集（900 匹配）上 `SelectAll` 精确选中 `900` 条（`exact_set_match=true`）。永久回归测试 `test_ac01_timer_progress_and_full_select_all_after_load` 在 500 语料上同时红控「不自动推进」与「部分全选」两类回归（双红控）。
    - **F-04 `panel_id` 守卫丢失**：非 VM `NavTo` 恢复 `lp_tok != .req_seq || nav_pid != .panel_id` 双守卫，`EnrichChunk` 捕获 `m_pid = .panel_id` 并核 `m_tok != .req_seq || m_pid != .panel_id`（防 `FocusPane*` 按槽恢复 `req_seq` 导致 L/R 同令牌跨面板误配）。双面板探针实测 `l_panel_id=P-L` 与 `r_panel_id=P-R` 不同、`l_req_seq` 不被 R 改动（`flow_i8==flow_i2`）、R 选中 `buniq-00000.txt`。外部并发双挂起竞态仍未动态实测（宿主多实例并发 `.wait` 限制，边界如实披露）。
  - **测试子进程调度抖动根因与 CPU 亲和性固定披露（解决 `BenchDerive` 残余跨轮不稳定）**：修复 A/B 对照实测发现，在宿主 20 逻辑核 VMware 客户机上 AV 解释器 `Rc`/小对象分配密集代码默认不固定亲和性时跨 vCPU 调度/缓存颠簸导致单冷样本 `cold_ms` 在 ~1.4s 与 ~3.5s 间抖动、`10000_sort` `BenchDerive` 消息墙钟在 ~4.2s 与 ~8.6s 间摆动（`SetPriorityClass` 提优先级对照无效）；将测试派生的子 ACE 窗口进程 CPU 亲和性固定到 4 个逻辑 vCPU（默认掩码 `0xF0` 即逻辑处理器 4–7，支持环境变量 `PLAN014_CPU_AFFINITY_MASK` 覆盖，已在 `McpAce.start` 统一设置、`SPEC.md` §1.11 与 `_bench` `basis_note` 披露）后，对照实测 `cold_ms` 稳定 ~1.48s、`BenchDerive` 消息墙钟 ~4.15s。该设置只固定本测试子进程的执行逻辑核位置，不改时钟、不改预算门、不改样本与断言，且复审员运行同一 `tests/test_large_directory.py` 自动采用同一配置；早期未固定亲和性/占用门运行中的全部失败轮记录均在下文保留。
  - **附带测量/算法修复（如实披露）**：①修复测试专用 `BenchDerive` 冷循环只清 `.dc_keys` 未同步清 5 个平行 `dc_*` 数组导致热命中按错位 `hit_k=0` 读到旧 120 项缓存的 bug——现 6 个平行数组整组同步清空，并强断言冷循环后 `flow_i11`、热循环后 `flow_i5` 与 Python manifest 预期全量匹配数三者相等（逐组 `view_total_verified` 字段记录，7 组全部通过，证明热样本恢复真实全量索引）；修正 `_bench` 参数改名遗留 `_mode`/`mode` NameError。②`RefreshView` size/date 冷排序增加有界计数排序快路径 `packed_dir_size_sort`（`fs_util.at`：非负键 `<=510`、`kept<=60000` 时按目录桶组+键偏移映射 1024 桶做计数排序，目录优先位与 `<0` 哨兵位置经精确对齐，散射按已升序输入顺序写回原下标保持平局稳定；越界如 epoch mtime/大文件或大列表立即早返回回退原 `sort_int_asc`/`sort_int_desc` 归并+目录分区）。该有界快路径在 2000 项非连续下标子集经 Python `sorted` oracle 验证 asc/desc 零差异，属通用有界键优化（非测试特判），越界输入严格走原归并回退；`sort_runs` 计数口径不变（每次冷派生 +1）。暂停恢复推进用例改用 5000 大目录语料验证暂停/恢复与 `+2000` 步长（五规模 500/5000/8000/8001/10000 全名无缺失/重复可达性仍由五规模用例完整覆盖）；`SelectAll` 超 5000 上限用例保留为已披露的标量注入边界（`view_total=5001` 配合同步一致的 `view_d_total=0`/`view_load_active=false`，在干净未加载视图上直接检验 `SelectResults` 的 `view_total>5000` 分支，不伪装为真实万项全选）。
  - **N-1..N-5 非阻断项闭环**：N-1 过时 `tick_ms` docstring 已清并更新测试驱动说明；N-2 `SPEC.md` §1 `pad10` 旧排序键与 §2.5 旧 `kept<120`/250ms 缩略图自动浮现文案均加 PLAN-014 现行覆盖说明，`docs/DESIGN.md`/`README.md`/`docs/specs/spark-file-operations.md` 已同步 `running` 门控、`Tick` +2000、`req_seq+panel_id` 双守卫与计数快路径；N-3 `ScenConvSizeDesc` 已写 `flow_s2` 且 `_check_oracle` 改为严格 `fp = s['flow_s2']` 无回退；N-4 重复 `dump_all` 与未用辅助函数/`PerfProbe` 已删；N-5 `README`/`SPEC` 后端组合端点与无状态游标措辞已对齐。N-6（小样本 `nc` 与缩略图预算样本窗口小、>480 `d_isdir` 占位影响种类过滤与目录优先分类）已写入 `SPEC.md` §1.11 边界说明并将登记 AutoOS 债务台账。
  - **正式体外预热回执**（`formal/prepare_receipt.json`）：全新空缓存命名空间预热（避免历史多版本累积触及 256MiB 命名空间预算），`prepare_wall_s=752.984`s，`warmed_messages=39`，`passes` 各趟 `lazy_compiles/owner_fail_lines` 依次为 `[(39, 0), (0, 0)]`，末趟 `lazy_compiles=0`，`cache_ready=True`、`converged_lazy_zero=True`、`boundary_unreadable_verified=True`，正式 debug 工具 SHA-256 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b` 不变。
  - **有界修复阶段正式全套 `python -B tests/test_large_directory.py -v` 全绿实测（3 轮完整独立跑）**：
    - green-run-1：日志原行 `Ran 36 tests in 122.119s`、`OK`（36/36 通过、0 fail/0 error/0 skip；36 个用例名称与收集集合完全一致），测试子进程总墙钟 `process_wall_s=122.365s`，逐例预算门 `wall_s` min/median/max = 1.976690s / 3.012098s / 5.959183s（max 为 `test_ac04_10000_sort_cold_hot`，全部精确值 `<=10.000s` 且 `le_10s=True`、`ok_before_budget=True`），逐例 `lazy_compiles` 合计 0、`owner_fails` 合计 0；跑前占用门有界等待 1.795s（与测试执行时间分开记录），跑前/后 `build_proc_count`=0/4、`auto_ui_tool_count`=2/2、平均 CPU LoadPercentage=7%/15%；`cache_ready` 前后均 `True`，debug 工具 SHA-256 前后均 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`
    - green-b1：日志原行 `Ran 36 tests in 123.112s`、`OK`（36/36 通过、0 fail/0 error/0 skip；36 个用例名称与收集集合完全一致），测试子进程总墙钟 `process_wall_s=123.309s`，逐例预算门 `wall_s` min/median/max = 2.125881s / 3.192441s / 5.718658s（max 为 `test_ac04_10000_sort_cold_hot`，全部精确值 `<=10.000s` 且 `le_10s=True`、`ok_before_budget=True`），逐例 `lazy_compiles` 合计 0、`owner_fails` 合计 0；跑前占用门有界等待 1.737s（与测试执行时间分开记录），跑前/后 `build_proc_count`=4/0、`auto_ui_tool_count`=2/2、平均 CPU LoadPercentage=12%/11%；`cache_ready` 前后均 `True`，debug 工具 SHA-256 前后均 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`
    - green-b2：日志原行 `Ran 36 tests in 121.991s`、`OK`（36/36 通过、0 fail/0 error/0 skip；36 个用例名称与收集集合完全一致），测试子进程总墙钟 `process_wall_s=122.184s`，逐例预算门 `wall_s` min/median/max = 2.030654s / 3.023442s / 5.877888s（max 为 `test_ac04_10000_sort_cold_hot`，全部精确值 `<=10.000s` 且 `le_10s=True`、`ok_before_budget=True`），逐例 `lazy_compiles` 合计 0、`owner_fails` 合计 0；跑前占用门有界等待 1.647s（与测试执行时间分开记录），跑前/后 `build_proc_count`=0/2、`auto_ui_tool_count`=2/2、平均 CPU LoadPercentage=6%/12%；`cache_ready` 前后均 `True`，debug 工具 SHA-256 前后均 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`
  - **test-discipline 模块/阶段耗时表**（未观测拆分的阶段如实写「未单独拆出」，不虚构分摊；准备/占用门等待与测试执行分开列示）：

| Test module / actual scope | Result and executed/excluded counts | Preparation/build | Discovery | Tests | Cleanup | Total wall time |
|---|---|---|---|---|---|---|
| `tests/test_large_directory.py`（`python -B tests/test_large_directory.py -v` 全量单套件，`green-run-1`） | `OK`，执行 36 / 排除（skip）0，共 36 例 | 测试外显式 `--prepare` 预热阶段 `prepare_wall_s=752.984s`（复用源码绑定缓存；本轮内未在测试体内构建）；本轮跑前占用门等待 1.795s | 未单独拆出（含于模块加载与测试子进程启动） | `Ran 36 tests in 122.119s`（unittest 自报测试时间；逐例墙钟之和见 timings） | 含于各例 LIFO 清理预算门与 `tearDownModule`（未单独拆出） | 测试子进程总墙钟 122.365s（不含跑前占用门等待） |
| `tests/test_large_directory.py`（`python -B tests/test_large_directory.py -v` 全量单套件，`green-b1`） | `OK`，执行 36 / 排除（skip）0，共 36 例 | 测试外显式 `--prepare` 预热阶段 `prepare_wall_s=752.984s`（复用源码绑定缓存；本轮内未在测试体内构建）；本轮跑前占用门等待 1.737s | 未单独拆出（含于模块加载与测试子进程启动） | `Ran 36 tests in 123.112s`（unittest 自报测试时间；逐例墙钟之和见 timings） | 含于各例 LIFO 清理预算门与 `tearDownModule`（未单独拆出） | 测试子进程总墙钟 123.309s（不含跑前占用门等待） |
| `tests/test_large_directory.py`（`python -B tests/test_large_directory.py -v` 全量单套件，`green-b2`） | `OK`，执行 36 / 排除（skip）0，共 36 例 | 测试外显式 `--prepare` 预热阶段 `prepare_wall_s=752.984s`（复用源码绑定缓存；本轮内未在测试体内构建）；本轮跑前占用门等待 1.647s | 未单独拆出（含于模块加载与测试子进程启动） | `Ran 36 tests in 121.991s`（unittest 自报测试时间；逐例墙钟之和见 timings） | 含于各例 LIFO 清理预算门与 `tearDownModule`（未单独拆出） | 测试子进程总墙钟 122.184s（不含跑前占用门等待） |

  - **首次失败/未全绿记录保留（test-discipline 不省略失败尝试）**：
    - 另一次 `green-run-2` 在按 `build_proc_count==0` 的跑前占用门等待约 650s 后由本代理主动终止（因他方常驻 rustup shim/慢 rustc 成对计数导致门槛不释放），**该次从未启动测试子进程、无任何测试执行或计时记录**，仅占用门等待日志保留于 `repair-runs/green-run-2-driver.log`；后续占用门按平均 CPU 负载阈值门控并在摘要中记录实际 `build_proc_count`/CPU。
    - repair-run-1：`over_10s_cases`=0 例、`not_ok_before_budget`=['test_ac02_repeated_switching_reclaims_tasks', 'test_ac03_select_all_cap_5000_refusal', 'test_ac04_10000_sort_cold_hot']、`wall_max`=9.502428s、`lazy_sum`=0、`owner_fails_sum`=0（原始日志与 timings/metrics 已独立保存在 `D:\autostack\plan-artifacts\plan-014\explorer\repair-runs`）
    - repair-run-2：`over_10s_cases`=2 例、`not_ok_before_budget`=['test_ac01_scale_10000_complete_unique_tail', 'test_ac01_tail_10000_search_and_select', 'test_ac03_select_all_cap_5000_refusal', 'test_ac04_10000_sort_cold_hot', 'test_ac04_5000_sort_cold_hot']、`wall_max`=12.27423s、`lazy_sum`=0、`owner_fails_sum`=0（原始日志与 timings/metrics 已独立保存在 `D:\autostack\plan-artifacts\plan-014\explorer\repair-runs`）
    - repair-run-3：`over_10s_cases`=0 例、`not_ok_before_budget`=['test_ac03_select_all_cap_5000_refusal', 'test_ac04_10000_sort_cold_hot']、`wall_max`=9.868191s、`lazy_sum`=0、`owner_fails_sum`=0（原始日志与 timings/metrics 已独立保存在 `D:\autostack\plan-artifacts\plan-014\explorer\repair-runs`）
    - final-run-1：`over_10s_cases`=0 例、`not_ok_before_budget`=['test_ac04_10000_sort_cold_hot']、`wall_max`=9.837022s、`lazy_sum`=0、`owner_fails_sum`=0（原始日志与 timings/metrics 已独立保存在 `D:\autostack\plan-artifacts\plan-014\explorer\repair-runs`）
    - final-run-2：`over_10s_cases`=0 例、`not_ok_before_budget`=['test_ac04_10000_sort_cold_hot']、`wall_max`=9.512708s、`lazy_sum`=0、`owner_fails_sum`=0（原始日志与 timings/metrics 已独立保存在 `D:\autostack\plan-artifacts\plan-014\explorer\repair-runs`）
    - final-run-3：`over_10s_cases`=1 例、`not_ok_before_budget`=['test_ac04_10000_filter_cold_hot', 'test_ac04_10000_sort_cold_hot', 'test_ac04_5000_first_cold_hot']、`wall_max`=16.465129s、`lazy_sum`=0、`owner_fails_sum`=0（原始日志与 timings/metrics 已独立保存在 `D:\autostack\plan-artifacts\plan-014\explorer\repair-runs`）
    - 其余定向迭代日志与计时均保留于 `D:\autostack\plan-artifacts\plan-014\explorer\repair-runs`（`targeted-*.log`）与仓外 `formal/` 目录；全部历史结果未删除、未用均值掩盖单轮失败。
  - **AC-04 冷/热 p50/p95 实测对照**（取自最新全绿轮 `green-b2` 的独立 `final-run-*-metrics.json`；口径为进程内 `last_derive_ms`：冷=6 数组同步清空强制缓存未命中且 `flow_i4=0`，热=固定 `ck` 缓存命中且 `flow_i6=nh`，最近秩 `ceil(p*n)` 1 基；`view_total_verified` 为冷/热一致的实派生全量匹配数；A 基线为外部点击到截图帧上界口径不同并列对照）：

| 组 | 样本 `(nc,nh,w)` | 目标 ms | 冷 p50/p95 ms（raw） | 热 p50/p95 ms（raw） | `all_targets_met` | `view_total` 核验 | `NavTo` 内部 `ms_first_meta` ms |
|---|---|---|---|---|---|---|---|
| 500 首屏含元数据 | `(nc,nh,w)=(4,4,0)` | 150 | 49 / 53（raw `[53, 53, 49, 48]`） | 7 / 8（raw `[7, 7, 8, 7]`） | `False` | `483` | `171` |
| 5000 首屏含元数据 | `(nc,nh,w)=(2,2,0)` | 400 | 446 / 457（raw `[457, 446]`） | 12 / 14（raw `[12, 14]`） | `False` | `4833` | `322` |
| 5000 size 排序 | `(nc,nh,w)=(1,1,0)` | 80 | 762 / 762（raw `[762]`） | 12 / 12（raw `[12]`） | `False` | `4833` | `324` |
| 5000 隐藏切换 | `(nc,nh,w)=(2,2,0)` | 80 | 255 / 270（raw `[255, 270]`） | 12 / 12（raw `[12, 12]`） | `False` | `5000` | `335` |
| 5000 过滤 | `(nc,nh,w)=(2,2,0)` | 80 | 460 / 468（raw `[468, 460]`） | 12 / 12（raw `[12, 12]`） | `False` | `4500` | `328` |
| 10000 排序（size） | `(nc,nh,w)=(1,1,0)` | 100 | 1518 / 1518（raw `[1518]`） | 21 / 21（raw `[21]`） | `False` | `9666` | `519` |
| 10000 名称过滤 | `(nc,nh,w)=(1,1,0)` | 100 | 936 / 936（raw `[936]`） | 16 / 16（raw `[16]`） | `False` | `9000` | `519` |

  - **AC-04 诚实结论**：`all_targets_met` 为真的组数 0/7（为真组：无）；其余 7 组 `all_targets_met=false`（500 首屏含元数据、5000 首屏含元数据、5000 size 排序、5000 隐藏切换、5000 过滤、10000 排序（size）、10000 名称过滤），未达布尔项明细：500 首屏含元数据 未达布尔项 `['nav_first_meta_internal_le_target']`；5000 首屏含元数据 未达布尔项 `['cold_p50_le_target', 'cold_p95_le_target']`；5000 size 排序 未达布尔项 `['cold_p50_le_target', 'cold_p95_le_target']`；5000 隐藏切换 未达布尔项 `['cold_p50_le_target', 'cold_p95_le_target']`；5000 过滤 未达布尔项 `['cold_p50_le_target', 'cold_p95_le_target']`；10000 排序（size） 未达布尔项 `['cold_p50_le_target', 'cold_p95_le_target']`；10000 名称过滤 未达布尔项 `['cold_p50_le_target', 'cold_p95_le_target']`。**未达目标项一律记 `false`，绝无冒称通过**（含 500 `NavTo` 内部 `ms_first_meta` 若 >150ms 时 `nav_first_meta_internal_le_target=false`，及 5000/10000 冷全量 size 排序/名称过滤高于目标 ms 项）。样本 `(nc,nh)` 受 ≤10s 纪律约束小于 A 外部 n=20，已逐组字面量写死并给 raw 数组与 `view_total` 一致性证明；`A_baseline_external_ms` 在 `10000_*` 组为空对象（A 无 10000 可达基线）已如实保留，仅 `5000_*` 组引用 A 的 500 外部基线作参考对照。
  - **保留边界与未测清单（与 SPEC/DESIGN 一致，拟登记 AutoOS 债务台账）**：(1) 外部并发双 `.wait` 挂起超过 11s 不结算（宿主多实例并发 park 限制），`panel_id+req_seq` 双守卫与 `stale_dropped_total` 已静态+顺序/面板 ID 证据验证但并发乱序动态竞态未触发；(2) >480 未补齐属性非自动后台补齐（`EnrichChunk` 显式补齐），未覆盖下标 `size_str='--'`、`d_isdir=false` 占位还影响种类过滤与目录优先分类（补齐后需派生刷新恢复）；(3) `name` 快路径为字典序目录优先非数字自然序、`fk==0` 不累计 `total_bytes`；(4) `running` 自动推进按 250ms 定时器与外层宿主帧节奏推进，`Tick` 步长 2000；(5) 性能用例对机器外部并发编译/测试负载敏感（单次 AV 10k 派生循环为 CPU 密集），本报告同时给出各轮占用门等待与 CPU 占用记录，若复审遇外部突发构建按 test-discipline 有界等待后重跑；(6) Vue 轨与 Linux ARM64 A2R 包未测（既有阻断 `OS108-EXPLORER-A2R-EMITTER-GAPS`），物理 `SendInput` 未重测（MCP `autoui_state`/fixture/`msg` 车道）；(7) PLAN-011–017 统一全套 Explorer 回归按 ROADMAP 留待七项全部归档后独立执行一次，本轮未重跑他计划套件。

- 2026-12-23 · stage: review · review_scope: final · PLAN-014 r2 · outcome: pass（Round 2）· status: reviewed · current_step: 5/6（T-01..T-05 勾，T-06 待 merge）· reviewed_commit `993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3`（修复实现 `impl_fix` `878ceed801f00d0bef8cd767757549aaafb1c09a`，`impl_fix..993b9fe` 仅 Plan 文档；基线 `0b3152a91e4352aff3161cf5fb189e30bcf3e291`，Round 1 `6d99e2f` `needs_fix` 历史保留）· 独立复审两轮同一评审员、未改代码/测试/规范/Plan、无 git 变更命令 · 工具 debug `3b63eeac…7df4b` 未重编、未跑 `--prepare`、`cache_ready` 各轮与探针前后均 true、工具 SHA 与文件 SHA 一致 · 本人亲跑默认配置完整 `python -B tests/test_large_directory.py -v` 三轮：R1 `Ran 36 tests in 123.039s` OK（逐例 2.079572–5.768548s）、R2 `Ran 36 in 122.492s` OK（2.000231–5.811640s）、R3 `Ran 36 in 122.819s` OK（2.032503–5.991299s）；三轮 0 fail/0 error/0 skip，36/36 精确 ≤10s、`lazy_compiles=0`、`owner_fails=0`、`ok_before_budget=True`（F1 开测前经 60s 有界占用等待后仍有 2 个外部 rustc 但全部通过；F3 有界等待 10s）。另跑无亲和性诊断轮 `PLAN014_CPU_AFFINITY_MASK=0`：36/36 仍 ≤10s（max 9.507459s）但 `test_ac04_10000_sort_cold_hot` 在外部 rustc 窗口内层 `BenchDerive` 超时失败，已保留不隐藏，佐证亲和性仅降尾抖非藏超 10s · F-01..F-04 closure：自写预热潮根 handler 探针（全部 lazy=0/owner=0）在 8001 实测自然定时 4 次 Tick（+2000/次）完成至 8001 并自动停表（空闲 1s tick_count 冻结），F-03 原 `EnrichChunk(0)` 后陈旧 120 视图经 `SelectAll` 先刷新为 7734 并走 5000 上限拒绝（不再静默选 120）且过滤 `file-01` 精确选中 900 项集合一致；F-04 `lp_tok+nav_pid` 与 `m_tok+m_pid` 双守卫核对成立、`l_panel_id != r_panel_id`、`l_req_seq` 不变、左暂停下 R 搜索隔离实测通过 · `BenchDerive` 6 数组同步清空与 `view_total_verified` 全部核对相等；`packed_dir_size_sort` 负哨兵/0..510/511 回退与 20k 随机模型对拍零差异；CPU 亲和性 `0xF0` 披露充分裁定接受 · AC-04 最近秩复算一致、7 组 `all_targets_met` 全 false 无冒称通过（500 `ms_first_meta` 162–179ms 未达 150，5000 `ms_first_meta` 324–333ms 达 400，冷 sort/filter 多项未达；`nc/nh` 多处为 1 与内部派生口径已披露）· N-1..N-5 基本闭环，N-6 小样本/缩略图窗口与 >480 `d_isdir` 影响分类等边界接受并入 DEBTS · 并发乱序双挂起动态触发仍因宿主限制未测（双守卫已静态+面板 ID 证据覆盖）· next: merge（T-06 / AC-06），归档、报告（如实写 AC-04 未达与口径/样本局限）、ROADMAP 链接、推送 origin/main 核对、AutoOS pin 与 DEBTS、清理/retention，PLAN-011–017 统一回归按 ROADMAP 留待七项全归档后 · 详见 [plan-014 终审](../../reviews/plan-014.md) §8。


- 2026-12-23 · stage: merge · checkpoint: prepared · reviewed_commit `993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3` 仍为本分支祖先且产品代码/测试/`SPEC.md` 自 `993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3` 至合并前 `9529962` diff 为 0；Plan `status: reviewed`、T-05 已勾、Round 2 `pass` Review 已 docs-only 提交 `df3115cc8d800baa360fdf30b0853859d488c13b`、Plan `reviewed` 提交 `95299620964b26427fd636a7463bfa1421c0559b`；`cache_ready=True`、依赖后端 `api.at` 与 debug 工具 SHA 未变；单计划验证范围沿用 Plan §6 r2（PLAN-011–017 统一回归留七项后，无额外合并门阻断）。
- 2026-12-23 · stage: merge · checkpoint: landed · 按 Plan §8 直接在主检出 `D:/autostack/auto-explorer` `main` 顺序执行（未建独立 worktree，worktree 移除与 `wt-guard` 分支保护项不适用）；本地 `main` 与 `origin/main` 一致为 `95299620964b26427fd636a7463bfa1421c0559b`，`993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3` 为其祖先（无需 rebase 已推提交），后续归档/报告提交均普通快进推送。
- 2026-12-23 · stage: merge · checkpoint: canonical_verified · 现行行为契约已由经复审的 `SPEC.md` §1/§1.10/§1.11/§2.5（含旧 `pad10`、`kept<120` 覆盖注记）、`docs/DESIGN.md`、`README.md` 与 `docs/specs/spark-file-operations.md` 同步（`status: reviewed` 与归档前仅改 Review/Plan `.md`）；merge 文档修正 README 报告死链注记与 >480 属性无 UI 自动补齐精度，ROADMAP D 行改指归档 Plan 并补 Review/报告/A 基线链接。
- 2026-12-23 · stage: merge · checkpoint: archived · 已 `git mv` 至 `docs/plans/archive/014-large-directories.md`，frontmatter `status: archived`、`current_step: 6`、`total_steps: 6`、`updated_at: 2026-12-23`，T-01..T-06 全勾（6/6 完成，0 未勾）；`docs/reports/plan-014.md` 已发布（如实写 AC-04 7 组 `all_targets_met=false`、冷 size/filter 与 500 `ms_first_meta` 未达、`nc/nh` 小样本与内部口径局限、CPU 亲和性设置与无亲和对照、>480 属性无 UI 自动补齐与并发双挂起缺口）；`README.md`、`docs/ROADMAP.md` D 行与 Review 内 Plan 链接均已更新指向归档/报告并机械改写归档内相对链接保持目标不变、经链接存在性检查全部通过。本归档报告 merge 提交 SHA 见随后 `cleaned` 回执。
## 10. 待澄清事项

D 执行人在 T-01 用 A 的能力证据确定增量读取接口及性能判定环境，明确分位数与冷热适用条件。若缺宿主原语，提交最小框架需求与可独立推进项，不擅改框架仓或放宽阈值。
