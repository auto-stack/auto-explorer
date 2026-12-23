# PLAN-014 · 大目录加载与交互性能交付报告

## 1. 交付范围、提交与复审追溯

- **Plan**：`PLAN-014`（`plan_revision: 2`），本版路线图 D 项（[ROADMAP](../ROADMAP.md)）。交付范围严格按用户确认口径：**执行、复审与合并只验证本计划新增的大目录/增量加载行为与 AC-01~AC-04 对应专项**；其余计划套件与 **PLAN-011–017 统一全套 Explorer 回归按 [ROADMAP 统一验证安排](../ROADMAP.md#plan-011-至-017-验证安排) 留待七项全部归档后独立执行一次**，本轮未跑、也不标为已通过。同口径基线报告见 [PLAN-011 报告](plan-011.md)。
- **交付内容（非 VM ACE 车道为主）**：
  - 后端新增首包组合端点 `fs_first_batch(path, req_seq, meta_limit)`（`src/back/api.at`，一次返回 `fs.read_dir` 原生全名表 JSON 与首页三列属性，`meta_limit` 前端传 480、后端钳 `1..700`），并同步提供 `fs_names_all`/`fs_meta_page` 与 `src/back/api.ts` 类型/封装；`fs_list` 兼容保留，取消 8000 项快照截断（`d_trunc=false`）。
  - 非 VM `NavTo` 根 handler 内联单次 `.wait` 首包：全量名称一次入 `d_name`、三列属性按 `total_n` 精确预填并写回前 `meta_count` 项、首批发布计数 `b0`（覆盖前 120 个非 dot 名称的前缀），`load_active=(b0<total)`、`running=load_active`；`req_seq` 与 `panel_id` 双守卫丢弃过期回包并计 `stale_dropped_total`；`not_found`/`denied`/`not_dir`/通用 `read` 分类错误可 `RetryLoad` 且不伪装空目录。
  - 非 VM 自动定时器按 `running = load_active && !load_paused` 门控（模型 `interval=250`）：首批后启用根定时器，`Tick` 纯同步零 `.wait` 每次推进 `d_total +2000`（`enum_calls` 不增、不强改 `view_total`），末片 `load_active=false` 自动停表，`SetLoadPaused` 支持暂停/恢复。**精度边界**：`running` 自动推进的是已入 `d_name` 的**名称发布计数 `d_total`**；`EnrichChunk(meta_limit)` 在代码中**没有任何产品 UI 绑定**（仅测试/`Scen*` 调用），因此 >480 项真实 `size`/`mtime`/`is_dir` 属性**不会自动后台补齐**，未补齐项 `size_str="--"`、`d_isdir=false` 占位并影响种类过滤与目录优先分类。
  - `SelectResults` 加载中（`load_active`）一律拒绝全选；由 `view_d_total`/`view_load_active` 脏守卫在完成后先 `ResetSelection()+RefreshView()` 再判 `view_total>5000` 上限与按全量 `view_indices` 全选；保留 5000 选择 / 500 传输独立上限。
  - 派生索引缓存 `dc_*`（≤16 项、6 平行数组同清同写），扩窗 `GrowRender`/勾选命中派生缓存；有界窗口 `render_cap=12`、`render_step=12`；`size/date` 在有界键（非负 `km<=510`）且 `kept<=60000` 时走 `packed_dir_size_sort` 1024 桶计数排序快路径（目录优先与稳定性经等价验证），越界（如 >510 文件大小或 epoch mtime）自动回退稳定归并 `sort_int_asc`/`sort_int_desc` + 目录优先分区。
  - `name` 快路径为字典序目录优先（非数字段自然序）；`fk==0` 极简过滤不累计 `total_bytes`；非 VM `thumb_q` 由窗口候选去重 ≤120，`thumb_src` 空回落 `FileIcon`（`image.thumb` 解码仅 VM 轨）。

- **提交与复审追溯链**（全部在 `D:/autostack/auto-explorer` `main` 顺序执行，按 Plan §8 未建独立 worktree；远端推送均为普通快进、无强推/rebase 已推提交）：
  - 起点基线：`0b3152a91e4352aff3161cf5fb189e30bcf3e291`。
  - 首轮实现提交 `a22765f`：`a22765f75fe483d628a08a59a883c7dc107ac80f`；首轮 work `execution_done` 提交（即 Round 1 `reviewed_commit`）：`6d99e2f13a4624f4327cc511ee3836e80bd85aac`（外部同步曾将 `6d99e2f` 先于本地推送到 `origin/main`，后续均在其上普通快进追加提交，未改写历史）。
  - Round 1 独立复审 `needs_fix` Review 提交：`3688c25c37ee89f81f9248bd7e2ebf44fa422cba`（[Review](../reviews/plan-014.md) §1–§7 原文）；Round 1 `needs_fix` Plan 回执提交：`b31a908afcd4bea96e931e4ed3db8742aec95b68`（修复预算 1/3）。
  - 第 1 轮有界修复实现/测试/规范提交 `impl_fix`：`878ceed801f00d0bef8cd767757549aaafb1c09a`（7 文件：`src/front/app.at`、`src/front/components/fs_util.at`、`tests/test_large_directory.py`、`SPEC.md`、`docs/DESIGN.md`、`README.md`、`docs/specs/spark-file-operations.md`）；修复后 Plan `execution_done` 提交（即 Round 2 `reviewed_commit`）：**`993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3`**（实测 `impl_fix..reviewed_commit` 仅改 `docs/plans/014-large-directories.md`）。
  - Round 2 独立复审 **`pass`** Review 提交：`df3115cc8d800baa360fdf30b0853859d488c13b`（`reviewed_commit` 绑定 `993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3`，两轮同一独立评审员，Round 1 原文逐字保留于 Review 存档）；Plan 置 `reviewed` 提交：`95299620964b26427fd636a7463bfa1421c0559b`。经核对 `reviewed_commit`（`993b9fe`）到合并前 HEAD 的产品代码、测试与 `SPEC.md` diff 为 **0**。
  - 本次归档/报告 merge 提交与最终 `cleaned` 回执提交 SHA 记录于归档后 Plan §9 的 merge 回执（归档文件：[014-large-directories.md](../plans/archive/014-large-directories.md)）。

## 2. 验证范围、测试纪律与实测结果

### 2.1 验证范围、体外准备回执与测试环境

- 只执行本计划专项 `tests/test_large_directory.py`（共收集 36 例：五规模可达性、边界错误、双面板并发隔离、派生缓存/排序/过滤/全选、7 组 AC-04 冷/热测量，以及新增 F-02+F-03 双红控自然定时全选回归 `test_ac01_timer_progress_and_full_select_all_after_load`）。未执行其他计划套件，未跑 cargo/rustc 或 `--release` 构建，debug 工具 `D:/autostack/auto-ui/target/debug/auto-ui-tool.exe` 全程未重编（SHA-256 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`）。
- **体外 `--prepare` 回执**（独立子命令在测试体外完成，测试体零构建、零懒编译）：`prepare_wall_s=752.984s`，`warmed_messages=39`，各趟 `lazy_compiles/owner_fail_lines` = `[(39, 0), (0, 0)]`，`converged_lazy_zero=True`、`cache_ready=True`、`boundary_unreadable_verified=True`。曾因历史多版本复用缓存把命名空间撑满至 256MiB 上限导致存盘告警不收敛，改用全新空缓存命名空间后收敛；正式 `cache_ready` 在复审全部运行与探针前后均实测为 True。
- **测试环境设置（已披露，经 Round 2 复审裁定接受）**：测试 `McpAce.start` 将每个测试子 `auto-ui-tool` 窗口进程 CPU 亲和性固定到 4 个逻辑 vCPU（默认掩码 `0xF0` = 逻辑处理器 4–7，环境变量 `PLAN014_CPU_AFFINITY_MASK` 可覆盖，`0` 关闭）。原因是本机为 20 逻辑线程 VMware 客户机，20 核间 AV 小对象分配/Rc 颠簸导致 `cold_ms` 与消息墙钟大幅抖动；固定 4 核只收窄测试子进程调度位置，不改时钟、不改 10s 预算门、不改样本和断言。测试 `McpAce.wait_until` 以 `setUp` 起点 `_t0` 对内部等待超时按 `9.4 - elapsed` 封顶（超时仍会抛 `AssertionError` 失败，绝不跳过或当作通过），保证内层超时不再把预算门拖成双重失败；`run_scen` 在执行期只轮询标量 `diag_seq`，提交后一次读回检查点与 `diag_str1`。

### 2.2 test-discipline 模块/阶段耗时表

| Test module / actual scope | Result and executed/excluded counts | Preparation/build | Discovery | Tests | Cleanup | Total wall time |
|---|---|---|---|---|---|---|
| `tests/test_large_directory.py` 全量单套件 `python -B tests/test_large_directory.py -v`（复审员 R2 第 1 轮 `r2-full-1`） | `OK`，执行 36 / 排除（skip）0，共 36 例；逐例 min/median/max = 2.079572/3.321251/5.768548s | 测试外显式 `--prepare` 预热（复用源绑定缓存 `cache_ready=true`；复审未重跑 prepare）；跑前机器占用有界等待 60.0s（与测试墙钟分开） | 未单独拆出（含于测试子进程启动） | `Ran 36 tests in 123.039s` | 含于各例 LIFO 清理预算门与 `tearDownModule`（未单独拆出） | 外层子进程总墙钟 `outer_wall_s=123.241s` |
| `tests/test_large_directory.py` 全量单套件 `python -B tests/test_large_directory.py -v`（复审员 R2 第 2 轮 `r2-full-2`） | `OK`，执行 36 / 排除（skip）0，共 36 例；逐例 min/median/max = 2.000231/3.091483/5.811640s | 测试外显式 `--prepare` 预热（复用源绑定缓存 `cache_ready=true`；复审未重跑 prepare）；跑前机器占用有界等待 0.0s（与测试墙钟分开） | 未单独拆出（含于测试子进程启动） | `Ran 36 tests in 122.492s` | 含于各例 LIFO 清理预算门与 `tearDownModule`（未单独拆出） | 外层子进程总墙钟 `outer_wall_s=122.691s` |
| `tests/test_large_directory.py` 全量单套件 `python -B tests/test_large_directory.py -v`（复审员 R2 第 3 轮 `r2-full-3`） | `OK`，执行 36 / 排除（skip）0，共 36 例；逐例 min/median/max = 2.032503/3.092712/5.991299s | 测试外显式 `--prepare` 预热（复用源绑定缓存 `cache_ready=true`；复审未重跑 prepare）；跑前机器占用有界等待 10.0s（与测试墙钟分开） | 未单独拆出（含于测试子进程启动） | `Ran 36 tests in 122.819s` | 含于各例 LIFO 清理预算门与 `tearDownModule`（未单独拆出） | 外层子进程总墙钟 `outer_wall_s=122.998s` |
| `tests/test_large_directory.py` 全量单套件 `python -B tests/test_large_directory.py -v`（work 有界修复后 `green-run-1`） | `OK`，执行 36 / skip 0；逐例 min/median/max = 1.976690/3.012098/5.959183s | 测试外 `--prepare`（源绑定缓存）；跑前占用门等待 1.795s（与测试墙钟分开） | 未单独拆出 | `Ran 36 tests` `OK`（逐例 36/36 ≤10s） | 含于各例 LIFO 清理预算门（未单独拆出） | 测试子进程总墙钟 `process_wall_s=122.365s` |
| `tests/test_large_directory.py` 全量单套件 `python -B tests/test_large_directory.py -v`（work 有界修复后 `green-b1`） | `OK`，执行 36 / skip 0；逐例 min/median/max = 2.125881/3.192441/5.718658s | 测试外 `--prepare`（源绑定缓存）；跑前占用门等待 1.737s（与测试墙钟分开） | 未单独拆出 | `Ran 36 tests` `OK`（逐例 36/36 ≤10s） | 含于各例 LIFO 清理预算门（未单独拆出） | 测试子进程总墙钟 `process_wall_s=123.309s` |
| `tests/test_large_directory.py` 全量单套件 `python -B tests/test_large_directory.py -v`（work 有界修复后 `green-b2`） | `OK`，执行 36 / skip 0；逐例 min/median/max = 2.030654/3.023442/5.877888s | 测试外 `--prepare`（源绑定缓存）；跑前占用门等待 1.647s（与测试墙钟分开） | 未单独拆出 | `Ran 36 tests` `OK`（逐例 36/36 ≤10s） | 含于各例 LIFO 清理预算门（未单独拆出） | 测试子进程总墙钟 `process_wall_s=122.184s` |

说明：Preparation/占用等待列如实写明体外准备复用与跑前占用门等待秒数（与测试执行分开，不并入逐例墙钟）；`Discovery` 与独立 `Cleanup` 未在 unittest 自报或逐例计时中单独拆出，按要求写「未单独拆出/含于清理预算门」，不编造拆分秒数。逐例 `wall_s` 均为从 `setUp` `_t0` 到清理后预算门 `_budget_gate` 的精确墙钟。

### 2.3 独立复审员亲跑 3 轮默认完整套件：全部 36 例逐例精确计时

Round 2 独立复审员亲跑 3 次 `python -B tests/test_large_directory.py -v`（绑定 `993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3`），三轮均 `Ran 36 tests`、`OK`、0 fail/0 error/0 skip：

| 轮次 | unittest 原行 | 逐例 `wall_s` min / median / max（s） | `lazy`/`owner`/`skip` |
|---|---|---|---|
| `r2-full-1` | `Ran 36 tests in 123.039s` | 2.079572 / 3.321251 / 5.768548 | 全 0 / 全 0 / 0 |
| `r2-full-2` | `Ran 36 tests in 122.492s` | 2.000231 / 3.091483 / 5.811640 | 全 0 / 全 0 / 0 |
| `r2-full-3` | `Ran 36 tests in 122.819s` | 2.032503 / 3.092712 / 5.991299 | 全 0 / 全 0 / 0 |

三轮合计 108/108 次执行均精确 `wall_s <= 10.0`、`le_10s=True`、`ok_before_budget=True`、`lazy_compiles=0`、`owner_fails=0`、`skipped=False`。三轮各自 `wall_s` 最大值分别为 `5.768548s`、`5.811640s`、`5.991299s`（距 10.000s 硬门 >4s 裕量）。各轮 `TIMINGS` 均为纯 36 键且与日志 `CASE_WALL` 逐值一致（复审员核对）。

| 用例方法 | F1 `wall_s` | F2 `wall_s` | F3 `wall_s` | 三轮 `lazy`/`owner`（每轮） | 三轮均 ≤10s |
|---|---:|---:|---:|---|---|
| `test_ac01_error_denied_and_retry` | 2.262170 | 2.291431 | 2.390539 | 0 / 0 | 是 |
| `test_ac01_error_not_dir_classified` | 2.175595 | 2.238019 | 2.233937 | 0 / 0 | 是 |
| `test_ac01_error_notfound_retry_and_recover` | 3.046112 | 3.091483 | 3.092712 | 0 / 0 | 是 |
| `test_ac01_error_unknown_cursor_read_classified` | 3.049211 | 3.068169 | 3.025681 | 0 / 0 | 是 |
| `test_ac01_first_batch_before_slow_enum_and_paced_control` | 4.237024 | 4.277176 | 4.223757 | 0 / 0 | 是 |
| `test_ac01_scale_10000_complete_unique_tail` | 3.548362 | 3.574584 | 3.623008 | 0 / 0 | 是 |
| `test_ac01_scale_5000_complete_unique_tail` | 2.940897 | 2.922944 | 3.008991 | 0 / 0 | 是 |
| `test_ac01_scale_500_complete_unique_tail` | 2.490109 | 2.466041 | 2.454509 | 0 / 0 | 是 |
| `test_ac01_scale_8000_complete_unique_tail` | 3.347457 | 3.414279 | 3.299955 | 0 / 0 | 是 |
| `test_ac01_scale_8001_complete_unique_tail` | 3.339808 | 3.442337 | 3.330865 | 0 / 0 | 是 |
| `test_ac01_tail_10000_search_and_select` | 4.414623 | 4.550308 | 4.652973 | 0 / 0 | 是 |
| `test_ac01_timer_progress_and_full_select_all_after_load` | 4.259116 | 4.363877 | 4.243066 | 0 / 0 | 是 |
| `test_ac02_late_aba_batches_zero_cross_write` | 3.041964 | 2.900534 | 2.904096 | 0 / 0 | 是 |
| `test_ac02_latest_navigation_wins_no_cross_write` | 2.870806 | 2.884133 | 2.907456 | 0 / 0 | 是 |
| `test_ac02_left_paused_right_nav_and_select_isolated` | 3.007185 | 2.958650 | 2.943430 | 0 / 0 | 是 |
| `test_ac02_paused_left_resume_progress_and_no_cross_write` | 3.929132 | 3.927594 | 3.936261 | 0 / 0 | 是 |
| `test_ac02_repeated_switching_reclaims_tasks` | 3.321251 | 3.326301 | 3.334918 | 0 / 0 | 是 |
| `test_ac02_thumb_queue_stale_drop_on_switch` | 2.569587 | 2.624960 | 2.583168 | 0 / 0 | 是 |
| `test_ac03_date_order_converges_after_meta_focus_kept` | 2.701528 | 2.695231 | 2.744073 | 0 / 0 | 是 |
| `test_ac03_filter_and_select_derived_cache_hit` | 3.674427 | 2.606148 | 2.719067 | 0 / 0 | 是 |
| `test_ac03_grow_and_toggle_zero_sort_filter_enum` | 3.573914 | 3.473534 | 3.513603 | 0 / 0 | 是 |
| `test_ac03_media_queue_dedup_budget_and_stale_drop` | 2.481170 | 2.389026 | 2.460425 | 0 / 0 | 是 |
| `test_ac03_select_all_cap_5000_refusal` | 2.079572 | 2.000231 | 2.032503 | 0 / 0 | 是 |
| `test_ac03_select_all_excludes_unmatched_and_cap_kept` | 4.459595 | 4.372727 | 4.377712 | 0 / 0 | 是 |
| `test_ac03_select_blocks_partial_loading_and_header_toggle` | 4.252814 | 4.150371 | 4.050886 | 0 / 0 | 是 |
| `test_ac03_size_desc_full_order_focus_kept` | 2.632533 | 2.610364 | 2.654760 | 0 / 0 | 是 |
| `test_ac03_size_order_converges_after_meta_focus_kept` | 2.679308 | 2.623256 | 2.716296 | 0 / 0 | 是 |
| `test_ac03_sort_hide_zero_reenum` | 2.649365 | 2.642553 | 2.593099 | 0 / 0 | 是 |
| `test_ac03_type_sort_small_no_reenum` | 2.756190 | 2.847508 | 2.695461 | 0 / 0 | 是 |
| `test_ac04_10000_filter_cold_hot` | 5.222599 | 5.363107 | 5.330438 | 0 / 0 | 是 |
| `test_ac04_10000_sort_cold_hot` | 5.768548 | 5.811640 | 5.991299 | 0 / 0 | 是 |
| `test_ac04_5000_filter_cold_hot` | 4.523118 | 4.608605 | 4.775532 | 0 / 0 | 是 |
| `test_ac04_5000_first_cold_hot` | 4.473319 | 4.533280 | 4.583709 | 0 / 0 | 是 |
| `test_ac04_5000_hidden_cold_hot` | 4.122781 | 4.244142 | 4.162257 | 0 / 0 | 是 |
| `test_ac04_5000_sort_cold_hot` | 4.093662 | 4.160152 | 4.223308 | 0 / 0 | 是 |
| `test_ac04_500_first_cold_hot` | 3.015704 | 3.010377 | 2.978278 | 0 / 0 | 是 |

### 2.4 无亲和诊断对照与失败/修复记录保留

- 复审员另跑一轮无亲和性诊断对照（`PLAN014_CPU_AFFINITY_MASK=0`，标签 `r2-diag-noaffinity`）：`Ran 36 tests in 153.751s`，结果 `FAILED (failures=1)`（rc=1），逐例 `wall_s` min/median/max = **2.163078 / 3.271901 / 9.507459s**——**36/36 用例墙钟仍全部 ≤10s**（`lazy=0`、`owner_fails=0`、skip 0），唯一失败为 `test_ac04_10000_sort_cold_hot` 在内层 `BenchDerive` 等待超时（~7.73s 动态封顶，`ok_before_budget=False`，用例墙钟 9.507459s 未超 10s）。该诊断轮如实保留于 Review §8 与仓外证据，佐证亲和性只降尾抖而非掩盖超 10s 用例。
- work 有界修复过程还保留了修复前失败与中间未全绿轮（Round 1 复审 3 轮 `needs_fix` 失败记录于 `review-evidence/`；work `repair-run-1..3`/`final-run-1..3` 内层超时或超 10s 轮、`targeted-*.log` 定向失败日志等）。`green-run-2` 曾在按 `build_proc_count==0` 的跑前占用门等待中因他方常驻 rustup shim 包装计数不释放而由 work 主动终止，该次从未启动测试进程。关键数值与失败原因已写入 Plan §9、Review 与本报告，关键全绿证据具名留存（见 §6）。

## 3. AC-04 冷/热 p50/p95 实测对照与诚实结论

### 3.1 独立复审三轮实测（进程内 `last_derive_ms` 口径）

口径：`last_derive_ms` 为 `RefreshView` 进程内入口到窗口物化结束（不含其后 `SyncListPhase`/`PANE_SYNC` 尾部镜像与宿主 `package_view`/帧提交/截图外部时间）；冷序列每次同步清空全部 6 个 `dc_*` 平行数组强制未命中（`flow_i4=0` 证明零缓存命中）；热序列为固定 `ck` 缓存命中（`flow_i6=nh` 证明每次命中），且每例强断言冷末 `view_total`、热末 `view_total` 与 Python manifest 预期全量匹配数相等（`view_total_verified`）。分位数用最近秩 `ceil(p*n)`（1 基）由 Python 计算，Review 已逐行复算一致。

| 组 | `(nc,nh,w)` | 目标 ms | 冷 p50/p95（F1 / F2 / F3，ms，附 F3 raw） | 热 p50/p95（F1 / F2 / F3，ms，附 F3 raw） | F3 `gap_ms`（p−目标） | `view_total` 核验 | `NavTo` `ms_first_meta` ms（F3） | `all_targets_met` 与布尔项 |
|---|---|---|---|---|---|---|---|---|
| 500 首屏含元数据（first） | `(nc,nh,w)=(4,4,0)` | 150 | 50/54 / 52/52 / 49/50（F3 raw `[49, 49, 50, 50]`） | 6/6 / 6/7 / 7/7（F3 raw `[7, 7, 7, 7]`） | cold_p50_minus_target=-101.0, cold_p95_minus_target=-100.0, hot_p50_minus_target=-143.0, hot_p95_minus_target=-143.0 | `483` | `162` | false（未达：`['nav_first_meta_internal_le_target']`；达项：`['cold_p50_le_target', 'cold_p95_le_target', 'hot_p50_le_target', 'hot_p95_le_target']`） |
| 5000 首屏含元数据（first） | `(nc,nh,w)=(2,2,0)` | 400 | 443/454 / 451/453 / 442/456（F3 raw `[456, 442]`） | 13/13 / 14/14 / 13/14（F3 raw `[13, 14]`） | cold_p50_minus_target=42.0, cold_p95_minus_target=56.0, hot_p50_minus_target=-387.0, hot_p95_minus_target=-386.0 | `4833` | `333` | false（未达：`['cold_p50_le_target', 'cold_p95_le_target']`；达项：`['hot_p50_le_target', 'hot_p95_le_target', 'nav_first_meta_internal_le_target']`） |
| 5000 size 排序（sort） | `(nc,nh,w)=(1,1,0)` | 80 | 740/740 / 746/746 / 767/767（F3 raw `[767]`） | 13/13 / 13/13 / 14/14（F3 raw `[14]`） | cold_p50_minus_target=687.0, cold_p95_minus_target=687.0, hot_p50_minus_target=-66.0, hot_p95_minus_target=-66.0 | `4833` | `338` | false（未达：`['cold_p50_le_target', 'cold_p95_le_target']`；达项：`['hot_p50_le_target', 'hot_p95_le_target']`） |
| 5000 隐藏切换（hidden） | `(nc,nh,w)=(2,2,0)` | 80 | 244/250 / 260/262 / 246/253（F3 raw `[246, 253]`） | 12/13 / 13/14 / 12/15（F3 raw `[15, 12]`） | cold_p50_minus_target=166.0, cold_p95_minus_target=173.0, hot_p50_minus_target=-68.0, hot_p95_minus_target=-65.0 | `5000` | `327` | false（未达：`['cold_p50_le_target', 'cold_p95_le_target']`；达项：`['hot_p50_le_target', 'hot_p95_le_target']`） |
| 5000 过滤（filter） | `(nc,nh,w)=(2,2,0)` | 80 | 451/460 / 474/475 / 478/487（F3 raw `[478, 487]`） | 11/12 / 12/12 / 11/12（F3 raw `[12, 11]`） | cold_p50_minus_target=398.0, cold_p95_minus_target=407.0, hot_p50_minus_target=-69.0, hot_p95_minus_target=-68.0 | `4500` | `335` | false（未达：`['cold_p50_le_target', 'cold_p95_le_target']`；达项：`['hot_p50_le_target', 'hot_p95_le_target']`） |
| 10000 排序（size） | `(nc,nh,w)=(1,1,0)` | 100 | 1470/1470 / 1477/1477 / 1479/1479（F3 raw `[1479]`） | 19/19 / 19/19 / 18/18（F3 raw `[18]`） | cold_p50_minus_target=1379.0, cold_p95_minus_target=1379.0, hot_p50_minus_target=-82.0, hot_p95_minus_target=-82.0 | `9666` | `560` | false（未达：`['cold_p50_le_target', 'cold_p95_le_target']`；达项：`['hot_p50_le_target', 'hot_p95_le_target']`） |
| 10000 名称过滤（filter） | `(nc,nh,w)=(1,1,0)` | 100 | 919/919 / 946/946 / 967/967（F3 raw `[967]`） | 18/18 / 17/17 / 21/21（F3 raw `[21]`） | cold_p50_minus_target=867.0, cold_p95_minus_target=867.0, hot_p50_minus_target=-79.0, hot_p95_minus_target=-79.0 | `9000` | `527` | false（未达：`['cold_p50_le_target', 'cold_p95_le_target']`；达项：`['hot_p50_le_target', 'hot_p95_le_target']`） |

### 3.2 A 外部基线对照与口径/样本局限（必须一并阅读）

A 外部基线（来自 PLAN-011 外部点击到截图帧上界口径，含宿主提交/截图轮询，与上表内部 `last_derive_ms` 口径不同）引用键值如下：

| A 外部基线键 | 实测 ms |
|---|---|
| `cold_500_process_metadata_ms` | 6010.6332 |
| `filter_500_p50_ms` | 1294.7518 |
| `filter_500_p95_ms` | 80919.1666 |
| `hidden_500_p50_ms` | 1336.2946 |
| `hidden_500_p95_ms` | 1543.2904 |
| `sort_500_p50_ms` | 1255.3309 |
| `sort_500_p95_ms` | 1427.5774 |

- **AC-04 未达标事实（未达项不得标为通过，全部如实记 `false`）**：三轮 × 7 组共 **21/21 行 `all_targets_met=false`**。主要未达项：
  - 500 首屏真实 `NavTo` `ms_first_meta` 三轮为 **170 / 179 / 162 ms**（未达 150 ms，`nav_first_meta_internal_le_target=false`；`cold` 名称快路径派生 49–52 ms 达 150、热 ~6–7 ms 达 150，但整体 `first` 组因真实首屏元数据未达而 `all_targets_met=false`）；5000 `first` 冷派生 p50/p95 约 **442–456 ms**（未达 400 ms），其 `ms_first_meta` 324–333 ms 达 400 ms。
  - 5000 `sort`/`hidden`/`filter` 冷派生 p50/p95 均未达 80 ms；10000 `sort` 冷 p50/p95（单样本 1470/1477/1479 ms）与 10000 `filter`（919/946/967 ms）均未达 100 ms。**热序列（派生缓存命中）各组 p50/p95 均达对应目标 ms**，这反映的是派生索引缓存命中收益，冷全量重派生仍明显超目标。
- **口径与样本局限（如实披露，不将内部毫秒等同于 A 外部体验延迟）**：上表是进程内 `last_derive_ms` 而非 A 的外部点击到截图帧上界；`cold`/`hot` 样本数按每例 ≤10s 预算选定，多处 `nc=1` 或 `nh=1` 使 p50/p95 退化为单样本（最近秩对 n=1 返回该样本），统计意义有限，与 A 外部 n=20 不同；`filter` 组固定 `search_q="file-0"`，在 5000/10000 上分别匹配 4500/9000 个非隐藏项（宽前缀匹配，非窄词）；A 语料文件尺寸均 ≤96B（≤510），因此 AC-04 `size` 排序冷样本全部命中 `packed_dir_size_sort` 计数快路径（普通 >510B 文件或 epoch mtime `date` 排序走归并回退，`date` 回退另有探针验证）；`10000_*` 两组 A 无 10000 可达基线故 `A_baseline_external_ms` 为空对象，5000 组引用的 A `sort_500`/`filter_500` 等为 500 项外部值仅作跨规模参考。

## 4. AC/SD 核对摘要与功能验收结论

- **AC-01（work）**：五规模 500/5000/8000/8001/10000 `d_name` 全量名称无缺失、无重复、无截断（`d_trunc=false`、长度与集合等于 manifest），首批可见含真实元数据早于慢枚举完成；`denied`/`not_found`/`not_dir`/异常游标通用 `read` 分类与 `RetryLoad` 恢复通过；自然定时计数推进到完成自动停表。按契约核对通过（>480 属性不自动补齐作为已披露边界记录）。
- **AC-02（work）**：左暂停右导航/选择隔离、A→B→A 与 B→A→B 顺序无跨写、`req_seq`/`panel_id` 双守卫与 `l_panel_id != r_panel_id`、反复切换任务回收通过。外部并发双 `.wait` 同时挂起动态乱序回包未触发（宿主限制，作为验证缺口登记台账），复审裁定非阻断但须入 DEBTS。
- **AC-03（work）**：扩窗/单次勾选 `sort_runs`/`filter_runs`/`enum_calls` 增量为 0（派生缓存命中）；切换排序/隐藏/过滤不重枚举；500 补齐 `meta_ready` 后 size asc/desc、date asc 全序与 Python `os.stat` oracle 一致且 `scroll_anchor_path` 保持（严格 `flow_s2` 校验）；`SelectAll` 排除隐藏与未匹配项，加载中拒绝部分全选，>5000 上限拒绝（标量注入边界用例已披露）。
- **AC-04（work）**：冷/热 p50/p95 分列、raw 数组、`targets_met` 布尔、`gap_ms` 与 A 基线对照**均已记录且未达项全部标 `false` 无冒称通过**（满足 AC-04「记录每项实测对照和差距，未达项不得标为通过」的诚实记录契约）；但性能数值目标本身多数未达（见 §3），作为部分达标/未达项移交报告与 DEBTS。
- **AC-05（review）**：Round 1 `needs_fix` 后第 1 轮有界修复（预算 1/3），Round 2 由同一独立评审员独立复验判 **`pass`**（绑定 `993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3`，三轮默认全套 36/36 全绿 ≤10s、`lazy=0`、`owner_fails=0`）。
- **AC-06（merge）**：本报告、归档 Plan、ROADMAP/README/Review 链接更新、远端提交核对、AutoOS 子模块 pin 与 DEBTS 台账按合并流程落地（证据见归档 Plan §9 merge 回执）。
- **SD-01 / SD-02**：已写入 `SPEC.md` §1、§1.10/§1.11、§2.5（旧口径加现行覆盖说明）与 `docs/specs/spark-file-operations.md` §3，同步 `docs/DESIGN.md` 与 `README.md`。

## 5. 剩余边界、未测项与移交台账（拟登记 AutoOS `docs/plans/DEBTS.md`）

以下各项**未在本计划中宣称闭环**，已登记在 AutoOS `docs/plans/DEBTS.md`（远端提交 [`39c8575`](https://github.com/auto-stack/auto-os/commit/39c85759c9a88634dd7edf912f09d9b66bdc43bd)，AutoOS 远端 `origin/main` 已核对为该提交）：

1. **AC-04 性能未达标及测量口径/小样本局限**（已登记 `EXPLORER-014-AC04-PERF`）：500 `ms_first_meta` 162–179ms 未达 150、5000 `first` 冷 442–456ms 未达 400、5000/10000 冷排序/隐藏/过滤未达 80/100ms（热缓存命中达标）；内部 `last_derive_ms` 与 A 外部帧口径差异、`nc/nh=1` 单样本退化、`"file-0"` 宽前缀、≤510 计数快路径代表 A 尺寸分布、A 基线 500 跨规模参考与 10000 空基线。
2. **>480 项真实元数据不自动补齐及 `d_isdir` 占位分类影响**（已登记 `EXPLORER-014-META-ENRICH`）：F-02 修复只让 `d_total` 名称计数自动推进并停表；`EnrichChunk` 无任何产品 UI 绑定，第 480 项之后 `size`/`mtime`/`is_dir` 保持 `"--"`/`false` 占位，不仅 `size_str` 不准还影响 `filter_kind` 种类过滤与目录优先排序分类；显式 `EnrichChunk` 补齐后还需触发派生刷新才恢复正确分类。登记复现/补测与关闭条件（如产品接入有界可见区属性调度或按规格正式决策调整边界）。
3. **外部并发双挂起 `NavTo` 乱序回包动态触发缺口**（已登记 `EXPLORER-014-CONCURRENT-PARK`）：宿主多实例并发 `.wait` 第二挂起 >11s 不结算；`req_seq+panel_id` 双守卫与 `stale_dropped_total` 已静态核对及面板 ID/顺序隔离验证，但并发乱序动态增量未触发实测。
4. **字典序/统计字段/注入与窗口边界精度**（已登记 `EXPLORER-014-ORDER-BOUNDARY`）：`name` 为字典序目录优先非数字自然序；`fk==0` 不累计 `total_bytes`；`d_path`/`d_ext`/`d_type`/`d_nkey` 平行大数组不维护内容（行与全选路径现算）；`ScenDualRight` 正式用例测右导航+选择（右搜索隔离另有复审/R1 探针证据）；`view_total=5001` 超上限测试为配平 `view_d_total` 的标量注入边界；500 全序 oracle 在 `meta_ready=500` 下验证；缩略图预算样本窗口小。
5. **平台车道与物理输入未测**（复用/关联既有债项）：物理 `SendInput`/真实像素点击抓帧未重测（使用 MCP `autoui_state`/`msg`/`fixture` 车道，符合不抢前台纪律；关联既有 `EXPLORER-013-SENDINPUT`）；Vue `fpack` 轨未测（既有阻断）；Linux ARM64 A2R 包未出（既有 `OS108-EXPLORER-A2R-EMITTER-GAPS`）；冷启动 `running` 初值 false 的既有引导行为。
6. **测试宿主调度与外部编译并发敏感性**：测试子窗口默认固定 4 核亲和性 `0xF0` 抗跨 vCPU 尾抖；无亲和诊断轮在出现外部 `rustc` 时 `10000_sort` 出现 1 例内层超时（但 36/36 墙钟仍 ≤10s）。本机存在其他代理间歇 `cargo`/`rustc` 构建与测试窗口，评审/重跑须按 test-discipline 做有界占用检查。
7. **统一全套回归待七项后**：PLAN-011 至 PLAN-017 全部归档后独立执行一次 Explorer 全功能回归（见 [ROADMAP](../ROADMAP.md#plan-011-至-017-验证安排)），本报告不将其标为已通过。

## 6. 证据索引与留存

- 正式 Review：[docs/reviews/plan-014.md](../reviews/plan-014.md)（Round 1 原文 + Round 2 §8 closure，自包含 36 例×3 轮精确墙钟与 AC-04 原始数组表）。
- 归档 Plan：[docs/plans/archive/014-large-directories.md](../plans/archive/014-large-directories.md)（§9 含 work 三轮全绿回执、Round 1 `needs_fix`、Round 2 `pass` 与 merge `cleaned` 回执）。
- **AutoOS 组合指针与 DEBTS（远端已验证）**：
  - Explorer 交付/归档 pin 目标：`2a1dc5d0c517cc8ad93af6117c745ce083008958`（已在 Explorer 远端 `origin/main`；其 `src`/`tests`/`SPEC.md` 树与 `reviewed_commit` `993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3` 完全一致）。
  - AutoOS pin 提交：`b33606284d91620dbd9716b0c2075afa108e9e16`（`https://github.com/auto-stack/auto-os/commit/b33606284d91620dbd9716b0c2075afa108e9e16`），将 `apps/auto-explorer` gitlink 推进到上述 `2a1dc5d0c517cc8ad93af6117c745ce083008958`；pin 后 AutoOS 远端 `git ls-tree origin/main apps/auto-explorer` 实测为 `160000 commit 2a1dc5d0c517cc8ad93af6117c745ce083008958`。
  - AutoOS DEBTS 提交：`39c85759c9a88634dd7edf912f09d9b66bdc43bd`（`https://github.com/auto-stack/auto-os/commit/39c85759c9a88634dd7edf912f09d9b66bdc43bd`），也是实测 AutoOS 远端 `origin/main` SHA `39c85759c9a88634dd7edf912f09d9b66bdc43bd`；4 条 `EXPLORER-014-AC04-PERF`、`EXPLORER-014-META-ENRICH`、`EXPLORER-014-CONCURRENT-PARK`、`EXPLORER-014-ORDER-BOUNDARY` 均实测存在于远端 `docs/plans/DEBTS.md`。
  - 健康门：隔离临时 clone 内 pin 前（初始化递归子模块后）、pin 推送后、DEBTS 推送后三次 `pwsh scripts/check-app-submodules.ps1` 均 `rc=0` 输出 `healthy`（`manifest_repo_entries=28 missing_pac_at=0`）；临时 clone 已全部删除，`D:/autostack` 下无 `tmp-plan014-os-closeout-*` 残留，本机 `/d/autostack/auto-os` 本地工作区/分支/子模块状态未被触碰。
- **具名留存（retention）**：仓外证据根下仅保留具名子集 `D:/autostack/plan-artifacts/plan-014/explorer/retained/`（约 1.55 MB、209 个主要证据文件，含 `review-evidence/`（Round 1 与 `round2/`）、`work-evidence/`、`repair-evidence/`、`repair-runs/`、`scripts/` 与 `cleanup-summary.json`）；`explorer/` 下其余缓存/语料/探针/日志已全部删除（释放约数百 MB 缓存），`D:/autostack/plan-artifacts/plan-014/` 顶层 Reader/其他数字命名空间共享项前后逐项核对完全未动。已在 `D:/autostack/plan-artifacts/.retention/policy.json` 的 `plans` 注册 `id: "explorer-plan-014"` 条目（写明精确 `scope`、保留项与释放条件，与 `reader-014` 等其他共享命名空间条目区分）。
