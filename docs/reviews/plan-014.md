# PLAN-014 r2 · 大目录加载与交互性能终审

- Plan / revision：`PLAN-014` / r2（`docs/plans/014-large-directories.md`，`plan_revision: 2`）
- review_scope: final
- outcome: **pass（Round 2，第 2 轮修复后独立复验通过）**（Round 1 阻断项 F-01..F-04 全部独立闭环：本人亲跑默认配置完整 `python -B tests/test_large_directory.py -v` 三轮均 `Ran 36 tests`、`OK`、0 fail/0 error/0 skip，108/108 次用例执行精确 `wall_s <= 10.000s`（max 5.991299s）、`lazy_compiles=0`、`owner_fails=0`、`ok_before_budget=True`，`cache_ready` 前后 true；自写预热潮根 handler 探针在 8001 上复验 F-02 自然定时推进/自动停表、F-03 `EnrichChunk(0)` 后不再静默部分全选且 900 过滤全选精确匹配，F-04 `req_seq+panel_id` 双守卫核对成立。AC-04 测量口径差异已披露且 7 组 `all_targets_met=false` 无冒称通过；剩余性能未达项与边界留归 merge 报告/AutoOS DEBTS，详见文末 §8）
- reviewer: 独立终审子代理（两轮均未参与 PLAN-014 的设计、实现或 Plan 编写；评审全程未修改任何产品代码、测试、fixture、SPEC、README、DESIGN、ROADMAP 或 Plan 文件，未执行任何改变 git 状态的命令（无 `add/commit/checkout/switch/reset/restore/stash/push/pull/rebase/mv` 等），未终止或触碰任何其他会话进程；仓库内唯一写入文件为本文档 `docs/reviews/plan-014.md`，保持未提交，由父代理做 docs-only 提交；Round 1 证据保留于 `review-evidence/` 根目录原处未删改，Round 2 全部日志、脚本、探针与 JSON 证据写入仓外 `D:/autostack/plan-artifacts/plan-014/explorer/review-evidence/round2/`）
- reviewed_commit: `993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3`（当前有效 Round 2 绑定候选；修复实现提交 `impl_fix` `878ceed801f00d0bef8cd767757549aaafb1c09a`，Plan 回执文档提交 `993b9fe`；实测 `git diff --name-only 878ceed..993b9fe` 仅 `docs/plans/014-large-directories.md`；实测本地引用 `origin/main` 亦指向 `993b9fe`）
- 历史 reviewed_commit：Round 1 `6d99e2f13a4624f4327cc511ee3836e80bd85aac`（Round 1 结论 `needs_fix`，原始记录见 §1–§7 与「附 A」存档节）
- base: `0b3152a91e4352aff3161cf5fb189e30bcf3e291`（Plan 启动基线）
- worktree / branch：`D:/autostack/auto-explorer`，分支 `main`。Round 2 进入、三轮默认完整套件、无亲和诊断轮与全部探针结束后均实测 `HEAD=993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3`、`git status --short` 为空、`git diff` 为空（写入本文档前）；写入本文档后仅 `M docs/reviews/plan-014.md`（保持未提交）。四个交付源码/测试文件与工具 SHA-256 在 Round 2 跑前跑后一致。
- 关联文档：[Plan](../plans/archive/014-large-directories.md)（评审期间未改 Plan；进入时 frontmatter 为 `status: execution_done`、`plan_revision: 2`、`current_step: 4`、`total_steps: 6`，T-01..T-04 `[x]`、T-05/T-06 `[ ]`，§9 已含 Round 1 `needs_fix` 与 work 第 1 轮修复回执）

| 文件 / 工具 | Round 2 实测 SHA-256（`993b9fe`） | Round 1 实测 SHA-256（`6d99e2f`，历史） |
|---|---|---|
| `src/front/app.at` | `5660ceed5d624677ae376903451d8f4dcb3a6a10f9f487d6e568a61e156fd6de` | `747397e0e622196910eb3cfac39a4c4a53c04834b040596bf5bac3e5b7cdb5c4` |
| `src/back/api.at` | `9b3e26814ad957604faf6b8bb21cbb896549570f4dd51346f2794cf147856ee4` | `9b3e26814ad957604faf6b8bb21cbb896549570f4dd51346f2794cf147856ee4` |
| `src/back/api.ts` | `ed2f9a0579847601108be8cf7a86dced4074276070ed36deb2f593a4dd1546d3` | （Round 1 未单列，本轮实测） |
| `src/front/components/fs_util.at` | `8165ce1ce946f385a18ee9518968569dfa9458ad65630d3610fe6e39db6d7d74` | `f980479d2f494b0d2c64f0da93f02e832baa8fd5efae2fd16b368f3ac23f3a35` |
| `tests/test_large_directory.py` | `c424aaf65da458a417c8428e556193f044a2bc3d354354c142a4f48caf3a0619` | `4c55eacc8c7bb066e990669dfe78e4eef06e303c8a2e0e044cd6292e8d186c04` |
| 工具 `D:\autostack\auto-ui\target\debug\auto-ui-tool.exe`（debug，两轮均未重编） | `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b` | `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b` |

> 阅读指引：第 1–7 节为第 1 轮（`6d99e2f`，`outcome: needs_fix`）的原始独立终审正文，逐字原样保留（其中当时的结论、行号与哈希均指 Round 1 提交）。Round 1 原 `## 8.` 结论段正文亦 100% 原样保留于文末「附 A（Round 1 历史结论存档）」（仅为避免与下文 Round 2 章节编号 `## 8.` 重复而改该存档节标题，正文一字未改）。**当前有效结论与 Round 2 闭环证据见文末 `## 8. 第 2 轮修复后聚焦复验（Round 2）`。** Round 1 证据根目录 `EVID` 指 `D:/autostack/plan-artifacts/plan-014/explorer/review-evidence/`；Round 2 证据根目录记为 `R2DIR` = `D:/autostack/plan-artifacts/plan-014/explorer/review-evidence/round2/`；`work-evidence/` 与 Round 1 根目录证据文件全程未删除或覆盖。

## 1. 环境、机器占用与缓存/准备核验

### 1.1 工具、缓存与准备回执（未重跑 `--prepare`、未改缓存）

- 工具：测试模块 `resolve_tool()`（`tests/test_large_directory.py:75-84`）默认解析 `D:\autostack\auto-ui\target\debug\auto-ui-tool.exe`（debug 二进制）。评审员自测 SHA-256 为 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`，与 `prepare_receipt.json`、work 回执一致；全程未触发 Cargo/rustc/`--release`，未重编工具。
- 正式缓存目录：`D:/autostack/plan-artifacts/plan-014/explorer/formal/formal-main-cache`（`CACHE_DIR`）。评审员在运行前、每轮运行脚本内（前/后）、每个探针内及最终收尾均调用 `test_large_directory.cache_ready(APP_ENTRY, CACHE_DIR)`（逐文件核对 `watched_files` SHA-256，`tests/test_large_directory.py:113-126`）——**全部为 `True`**。全程**未运行 `--prepare`**、未删除或清理 `formal-main-cache`、未运行 `verify_warm_v8.py`。
- 正式准备回执：位于 `D:/autostack/plan-artifacts/plan-014/explorer/formal/prepare_receipt.json`（`ART_DIR` 下，非缓存目录内）：
  - `prepare_wall_s=698.115`、`cache_ready=true`、`converged_lazy_zero=true`、`warmed_messages=39`、`boundary_unreadable_verified=true`、`occupancy_waits_60s_slices=6`、`tool_sha256=3b63eeac…7df4b`。
  - `passes`：第 1 轮 `lazy_compiles=39, owner_fail_lines=0, wall_s=507.763`；第 2 轮 `lazy_compiles=0, owner_fail_lines=0, wall_s=117.939`。
- 语料与独立对账文件：`corpus-a` 五规模 manifest 与磁盘实测吻合（如 10000 目录字典序最后 5 项为 `file-09995.txt`…`file-09999.txt`，`file-09999.txt` 存在于磁盘）；`expected-meta-500.json` 由 `--prepare` 体外 `os.stat` 预计算（`tests/test_large_directory.py:658-670`）。

### 1.2 机器占用记录（只读检查，未干预任何外部进程）

快照方式为只读 PowerShell `Win32_Processor.LoadPercentage`、`Win32_OperatingSystem.FreePhysicalMemory` 与进程计数/命令行枚举。遵守纪律未杀任何外部 `auto-ui-tool.exe`、python 测试或桌面进程；本套件 `McpAce.close()` 只结束自身 `self.proc` 句柄/PID 树，评审探针全部放在 `try/finally: mc.close()` 中。

| 时点 | 时间戳（本地 +08:00） | CPU LoadPercentage | cargo/rustc/link/nextest 进程数 | `auto-ui-tool.exe` 总数 | 说明 / FreeMem |
|---|---|---:|---:|---:|---|
| 评审初始 | 2026-12-23T10:37:39 | 19% | 0 | 2 | 进入基线快照（`machine-before.json`），FreeMem 11707 MB |
| 正式 R1 前 / 后 | 10:38:57 / 10:42:13 | 20% / 39% | 0 / 0 | 2 / 2 | FreeMem 10999 → 7588 MB（`review-run-1-summary.json`） |
| 正式 R2 前 / 后 | 10:45:51 / 10:48:57 | 40% / 38% | 0 / 0 | 2 / 2 | FreeMem 9361 → 8617 MB（`review-run-2-summary.json`） |
| 定向 4 例重跑前 / 后 | 约 10:49:13 / 10:49:57 | 未单测（build count 0） | 0 / 0 | 未单测 | `review-targeted-rerun-summary.json` 记录 `count=0` |
| 5s CPU 差值采样 | 2026-12-23T10:50:13 | 44% | 0 | 外部在跑 | `cpu-sample-5s.json`：外部 `auto-ui-tool` PID 44976 消耗 7.766 CPU·s/5s（约 1.55 核满载）、外部 `python` PID 77156 4.734、`Everything` 4.719、`ChatGPT` 4.672、`ssh` 4.344、多个 `chrome` 约 2.3–3.1 CPU·s |
| 正式 R3 前 / 后 | 10:54:55 / 10:58:30 | 16% / 0% | 0 / 0 | 2 / 2 | FreeMem 9487 → 7193 MB（`review-run-3-summary.json`） |
| Run 3 后收尾快照 | 2026-12-23T11:00:10 | 60% | 0 | 2 | FreeMem 4423 MB；2 个 `auto-ui-tool` 均为 `edit-034` worktree 进程（`occupancy-after-run3.json`） |

- 外部并发任务（仅记录、不触碰）：评审期间观察到其他会话的测试/窗口进程，例如 PID `74016`（`specs/auto-edit/tests/m5_document_safety.py --suite core`，PLAN-034，创建于约 10:36:45，run 1 期间在跑）、PID `29724`（`auto-musk/tools/dsh/verify.py compare 094`，创建于约 10:40:46，run 1 期间启动）、PLAN-026 的 `ai_controlled_provider.py`（PID `68344`/`74684`）以及 `D:\autostack\.wt\edit-034\` 下持续重启的 `auto-ui-tool.exe` 实例。本套件每次启动使用独立动态 loopback 端口和 `case-work/ld-*` 临时目录，缓存只读 `FAST-HIT`（`cache_ready` 前后均 true），与外部进程不写同一位置。
- 负载与失败的归因边界（如实区分事实与推断）：R1/R2 前后 CPU 负载明显偏高（20→39%、40→38%，5s 差值采样实测 44% 且存在其他会话多核活跃 `auto-ui-tool`/python 任务），work §9 也披露其两轮通过发生在 10–17% CPU 低负载窗口。但 R3 在跑前/后 CPU 仅 16%/0%、build 进程为 0 的低负载窗口下仍出现 3 例超 10s（其中 2 例触发 8.5s `run_scen` 内部超时）。因此本文将外部机器负载/宿主帧调度波动视为已观察到的促成因素，**不把三轮失败简单归因于一次性外部尖峰而予以豁免**：0/3 完整轮满足 ≤10s 硬门，且内部 `run_scen` 超时同步复现，说明用例在当前共享主机常态负载下裕量不足（见 F-01）。
- 孤儿进程核查：全部正式轮前后与收尾时系统内 `auto-ui-tool.exe` 恒为 2 个外部 `edit-034` 实例；收尾时无任一进程命令行指向本评审 `auto-explorer` 的 `--internal-vm-exec-ace` 会话（评审探针 `process_closed=true`）。未留下评审孤儿进程。

### 1.3 测试纪律静态核查（`test-discipline.md`）

- 无测试体内外部构建：全文件检索 `subprocess.Popen` 仅出现在 `McpAce.start`（`:275`）启动 `[debug auto-ui-tool, "--internal-vm-exec-ace", app.at]`；`subprocess.run` 仅出现在 `McpAce.close()`（`:391`）对自身 PID 的 `taskkill` 兜底，以及体外 `--prepare`/只读 `machine_occupancy` 的 PowerShell 查询。测试调用链（含 `load_mb_module` 仅 `--prepare` 使用）无 Cargo/rustc/cl/link/cmake/包构建或 ensure-built 回退。工具固定 debug，无 `--release` 路径。
- 缓存缺失走具名失败而非按需编译：`setUp`（`:931-932`）先断言 `cache_ready(APP_ENTRY, CACHE_DIR)`，否则提示先跑 `--prepare`。
- 预算门与清理顺序真实：`setUp` 依次注册 `addCleanup(self._budget_gate)` → `_cleanup_tmp` → `_close_all_sessions`（`:930,935,936`），unittest LIFO 先关闭全部会话再删临时目录最后跑 `_budget_gate`；`McpAce.close()`（`:376-407`）在关闭日志句柄前缓存 `self._closed_log_text = self.log_text()`，之后 `log_text()`（`:215-217`）直接返回缓存文本，故清理后 `_budget_gate` 读到的仍是完整真实日志。`_budget_gate`（`:951-973`）逐例断言 `dt <= 10.0`、`lazy == 0`、`owner_fails == 0` 及测试体自身通过且无 skip（`ok_before_budget`）。
- 实际执行范围纪律：评审只运行了 Plan 指定的新套件 `tests/test_large_directory.py -v`（及同一模块内 4 个失败例的显式方法名定向诊断重跑），未运行其他计划套件，未运行 PLAN-011–017 统一回归（符合 Plan §6 r2 与 ROADMAP 七项全归档后统一验证安排）。未使用物理 `SendInput`，未抢前台。
- 静态说明中的两处小失真见 N-1（测试 docstring 写 `tick_ms="20"` 自然 Tick 会话与标量写范围，与实际不符；不影响上述无构建/预算门机制本身的真实性）。正式套件三轮所有 105 次用例执行的 `lazy_compiles` 与 `owner_fails` 实测均为 `0`、`skipped=0`。

## 2. 本次评审实际运行的命令、结果与耗时

### 2.1 实际命令与结果总览（首轮与后续所有失败均原样保留）

工作目录均为 `D:/autostack/auto-explorer`，被审 HEAD 均为 `6d99e2f13a4624f4327cc511ee3836e80bd85aac`。每轮完整运行由外层脚本 `EVID/run_formal.py <tag>` 计时并记录前后 `cache_ready` 与机器占用；日志写入 `EVID/<tag>.log`，新鲜 TIMINGS/METRICS 复制保存为 `EVID/<tag>-timings.json` / `<tag>-metrics.json`（套件自身 `tearDownModule` 也会写 `ART_DIR` 下正式 JSON；最终正式 `TIMINGS` 文件已核对为 R3 的 35 例值、逐值与 R3 `CASE_WALL` 一致）。

1. **正式 Run 1（R1）**：`python -u -B tests/test_large_directory.py -v`（实际由 `run_formal.py` 以 `sys.executable -u -B tests/test_large_directory.py -v` 子进程重定向执行）
   - 结果：`Ran 35 tests in 193.369s`，`FAILED (failures=6)`，`rc=1`，外层墙钟 **193.544s**；`skipped=0`、`lazy=0`、`owner_fails=0` 全部 35/35，`cache_ready` 前后 `true`。
   - **3 个不同用例失败**（unittest 的 `failures=6` 是这 3 例各自先在测试体 `run_scen` 超时失败、再在 `_budget_gate` 因 >10s 失败各记一条 failure 条目）：
     - `test_ac02_left_paused_right_nav_search_and_select_isolated`：`wall=10.363508s`，`timeout 8.5s waiting ScenDualRight commit`，且 `10.363508... not less than or equal to 10.0`。
     - `test_ac04_10000_filter_cold_hot`：`wall=10.225464s`，`timeout 8.5s waiting BenchDerive commit`，且 >10s。
     - `test_ac04_10000_sort_cold_hot`：`wall=10.254229s`，`timeout 8.5s waiting BenchDerive commit`，且 >10s。
   - 其余 32 例功能与预算全过。日志：`EVID/review-run-1.log`；对应失败会话日志当时已含 `CACHE-HIT`（无 `COMPILE`、无 `owner failed`），证明超时发生在 handler 提交/帧发布链而非懒编译。
2. **正式 Run 2（R2）**：同一命令 `python -u -B tests/test_large_directory.py -v`
   - 结果：`Ran 35 tests in 183.381s`，`FAILED (failures=1)`，`rc=1`，外层墙钟 **183.590s**；`skipped=0`、`lazy=0`、`owner_fails=0` 35/35，`cache_ready` 前后 `true`。
   - **1 个不同用例超 10s**：`test_ac01_tail_10000_search_and_select` 实测 `wall=11.372301s`（功能断言全部通过 `ok_before_budget=True`，仅 `_budget_gate` 报 `11.372301... not less than or equal to 10.0`）。其余 34 例功能与预算全过。日志：`EVID/review-run-2.log`。
3. **定向诊断重跑（targeted，非完整轮，标签明确）**：对前两次超时的 4 个不同方法执行一次
   `python -u -B tests/test_large_directory.py ScaleReachabilityTests.test_ac01_tail_10000_search_and_select DualPaneConcurrencyTests.test_ac02_left_paused_right_nav_search_and_select_isolated PerfMetricsTests.test_ac04_10000_filter_cold_hot PerfMetricsTests.test_ac04_10000_sort_cold_hot -v`
   - 结果：`Ran 4 tests in 42.940s`，`FAILED (failures=8)`（4 例均测试体超时 + 预算门各记一条），`rc=1`，外层墙钟 **43.106s**，`lazy=0`/`owner_fails=0`/`skipped=0`。四例墙钟为 **11.380288s、10.506619s、10.435244s、10.613986s**（详见 §2.4）。证明这 4 例的超时/超预算在重跑中可复现，不是只出现一次的假失败。日志：`EVID/review-targeted-rerun.log`。
4. **正式 Run 3（R3，低负载窗口复跑完整套件）**：同一命令 `python -u -B tests/test_large_directory.py -v`
   - 结果：`Ran 35 tests in 213.264s`，`FAILED (failures=5)`，`rc=1`，外层墙钟 **213.436s**；`skipped=0`、`lazy=0`、`owner_fails=0` 35/35，`cache_ready` 前后 `true`。
   - **3 个不同用例超 10s**（前 2 例另伴随 `run_scen` 8.5s 超时，第 3 例功能全过仅超预算，故 failure 条目 2×2+1=5）：
     - `test_ac02_left_paused_right_nav_search_and_select_isolated`：`11.370198s`，`timeout 8.5s waiting ScenDualRight commit`；
     - `test_ac04_10000_filter_cold_hot`：`10.431616s`，`timeout 8.5s waiting BenchDerive commit`；
     - `test_ac01_tail_10000_search_and_select`：`10.191684s`（`ok_before_budget=True`，仅预算门失败）。
   - 日志：`EVID/review-run-3.log`；R3 三个失败会话日志副本已另存为 `EVID/case-log-run3-*.log`（含 `CACHE-HIT` 行）。
5. **评审员独立补充探针（全部在 `EVID/` 下，不改产品/测试/缓存）**：
   - `probe_tick_8001.py`：真实根消息 `NavTo`/`SelectAll`/`Tick`×3/`EnrichChunk(0)`/`DiagDump`/显式 `RefreshView`（结果 `probe-tick-8001.json`）。其中显式根消息 `RefreshView` 触发了一次**探针会话内**的懒编译（`RefreshView` 根单元未在 `--prepare` 预热，`compile ms=10321`），**不在正式套件内**，正式 35 例 `lazy` 全 0。该步外部墙钟 15.159s（含 10.32s 编译）。
   - `spotcheck_ac05.py` 首次尝试：在真实根 `Tick` 5s 等待处提前超时退出（`try/finally` 正常关会话），未作为最终判定数据；后续 `probe_tick_8001.py` 用 20s 预算完整完成并证实根 `Tick` 确实可提交、单次外部墙钟为 2.736–4.146s（首次含根单元缓存装载更长）。此探针脚本本身仍在 `EVID/spotcheck_ac05.py` 保留备查，结论不引用其未完成部分。
   - `spotcheck_part2.py`：完成 10000 尾部文件探针（A）与 8001 `EnrichChunk(0)` 后 `SelectAll` 探针（B，均已落盘 `ac05-spotcheck-part2.json`），随后在左右交错 C 段因调用了**未预热的根 `ToggleSel`**（日志显示 `COMPILE ms=9656`）15s 等待超时退出（`try/finally` 关会话）；C 段随后由独立的 `spotcheck_dual.py` 重跑完成，脚本失败部分不冒充通过证据。
   - `spotcheck_dual.py`：完成 8 步真实根消息左右交错（结果 `ac05-dual-interleaved.json`）。其中根 `FocusPaneLeft` 未在 `--prepare` 预热，在本**探针会话**发生一次懒编译（`COMPILE ... msg=FocusPaneLeft ... ms=7586`），步骤墙钟 14.291s；步骤 8（两条已预热根消息）外部墙钟 16.326s。均不在正式套件内，正式套件 `lazy` 不受影响；但说明多步外部根消息交互在常规环境下帧提交耗时可达十余秒。

### 2.2 模块/套件耗时表（test-discipline 规定格式）

| 测试模块 / 实际范围（阶段） | 结果计数（执行/通过/失败/跳过） | 准备(s) | 发现(s) | 测试(s) | 清理(s) | 总墙钟(s) |
|---|---|---|---|---|---|---|
| `tests/test_large_directory.py` 完整 35 例，正式 R1（`python -u -B tests/test_large_directory.py -v`，HEAD `6d99e2f`，debug 工具） | 执行 35 / 32 通过 / 3 失败（failures 条目 6）/ 跳过 0 | 未单独拆出（复用 work 体外预热；本次未跑 `--prepare`；前置 `cache_ready`+占用检查与后置合计在外层墙钟减 unittest 时间的 0.175s 内，未逐项拆时） | 未单独拆出（与解释器启动/import/模块 teardown 合计在残余 0.175s 内） | 193.369（unittest `Ran 35 tests in 193.369s`，含各例内清理） | 未单独拆出（每例会话关闭与临时目录删除已计入该例 `wall_s`；`tearDownModule` 未单独计时） | 193.544（外层 `perf_counter` 墙钟） |
| 同模块完整 35 例，正式 R2 | 执行 35 / 34 通过 / 1 失败 / 跳过 0 | 未单独拆出（同上；残余 0.209s 内合计） | 未单独拆出 | 183.381 | 未单独拆出 | 183.590 |
| 同模块定向 4 例诊断重跑（非完整轮） | 执行 4 / 0 通过 / 4 失败（failures 条目 8）/ 跳过 0 | 未单独拆出（`occ_before` 在启动子进程前采集） | 未单独拆出（残余 0.166s 内合计） | 42.940 | 未单独拆出 | 43.106 |
| 同模块完整 35 例，正式 R3 | 执行 35 / 32 通过 / 3 失败（failures 条目 5）/ 跳过 0 | 未单独拆出（同上；残余 0.172s 内合计） | 未单独拆出 | 213.264 | 未单独拆出 | 213.436 |
| 评审独立探针（非正式测试用例，不计入 ≤10s 正式门，单列供透明度） | 4 个脚本共 7 个成功完成的会话/探针场景（另 2 次早期脚本尝试超时已如实列出） | 体外缓存预热复用 work（本评审未构建） | 未单独拆出 | 未单独拆出（单步外部墙钟已逐项记入 JSON） | 各会话 `mc.close()` 在 `finally` 内执行，未单独拆时 | `probe_tick_8001.py` 脚本墙钟 40.847s；`spotcheck_part2.py` 70.338s（含 A/B 成功与 C 中断）；`spotcheck_dual.py` 51.163s |

注：按 test-discipline「不得编造未单独观测的阶段时间」，上表准备/发现/测试/清理分列中未单独拆出的项均明确标注；各用例含 setup、子进程、断言与清理的墙钟以下表 `CASE_WALL`/`TIMINGS` 为准。三轮完整套件外层与 unittest 时间差分别为 0.175s、0.209s、0.172s（解释器启动/导入、发现、模块 `tearDownModule` 写 JSON 与进程退出合计），无隐藏资源等待（`--prepare` 未执行）。

### 2.3 全部 35 例逐例实测墙钟（三轮完整运行全列出；墙钟均含 setUp、子进程、断言、会话关闭与临时目录清理到预算门）

下表数据直接提取自三轮日志的 `CASE_WALL`（与 `TIMINGS` 一致；`R3` 的 `TIMINGS` 另与 `ART_DIR/test_large_directory_timings.json` 核对无误，35 个方法名与 unittest loader 加载出的 35 个测试完全一致）。三轮全部 105 次执行 `lazy_compiles=0`、`owner_fails=0`，`skipped=0`（表中 `lazy/owner` 列即 `0/0`）。`≤10s` 列判定为严格 `wall_s <= 10.0` 无四舍五入宽限；「结果」列同时标明预算失败还是功能断言+预算均失败。

| 用例方法 | R1 墙钟(s) | R1 lazy/owner | R1 ≤10s（结果） | R2 墙钟(s) | R2 lazy/owner | R2 ≤10s（结果） | R3 墙钟(s) | R3 lazy/owner | R3 ≤10s（结果） |
|---|---:|---|---|---:|---|---|---:|---|---|
| `test_ac03_filter_and_select_derived_cache_hit` | 4.846336 | 0/0 | 是（通过） | 3.878961 | 0/0 | 是（通过） | 4.071342 | 0/0 | 是（通过） |
| `test_ac03_grow_and_toggle_zero_sort_filter_enum` | 5.970553 | 0/0 | 是（通过） | 5.759407 | 0/0 | 是（通过） | 5.614938 | 0/0 | 是（通过） |
| `test_ac03_media_queue_dedup_budget_and_stale_drop` | 3.394772 | 0/0 | 是（通过） | 4.153287 | 0/0 | 是（通过） | 3.679831 | 0/0 | 是（通过） |
| `test_ac03_select_all_cap_5000_refusal` | 1.987541 | 0/0 | 是（通过） | 1.936838 | 0/0 | 是（通过） | 1.976866 | 0/0 | 是（通过） |
| `test_ac03_select_all_excludes_unmatched_and_cap_kept` | 7.204490 | 0/0 | 是（通过） | 7.025451 | 0/0 | 是（通过） | 7.330202 | 0/0 | 是（通过） |
| `test_ac03_select_blocks_partial_loading_and_header_toggle` | 5.226681 | 0/0 | 是（通过） | 5.395467 | 0/0 | 是（通过） | 5.156178 | 0/0 | 是（通过） |
| `test_ac03_sort_hide_zero_reenum` | 3.798236 | 0/0 | 是（通过） | 4.678679 | 0/0 | 是（通过） | 4.474814 | 0/0 | 是（通过） |
| `test_ac03_type_sort_small_no_reenum` | 3.851294 | 0/0 | 是（通过） | 4.736428 | 0/0 | 是（通过） | 4.496800 | 0/0 | 是（通过） |
| `test_ac02_late_aba_batches_zero_cross_write` | 4.525652 | 0/0 | 是（通过） | 6.909379 | 0/0 | 是（通过） | 6.073744 | 0/0 | 是（通过） |
| `test_ac02_latest_navigation_wins_no_cross_write` | 5.744795 | 0/0 | 是（通过） | 5.851348 | 0/0 | 是（通过） | 7.233714 | 0/0 | 是（通过） |
| `test_ac02_left_paused_right_nav_search_and_select_isolated` | **10.363508** | 0/0 | **否（断言+预算失败）** | 7.607507 | 0/0 | 是（通过） | **11.370198** | 0/0 | **否（断言+预算失败）** |
| `test_ac02_paused_left_resume_progress_and_no_cross_write` | 7.426040 | 0/0 | 是（通过） | 4.567290 | 0/0 | 是（通过） | 9.973294 | 0/0 | 是（通过） |
| `test_ac02_repeated_switching_reclaims_tasks` | 6.422756 | 0/0 | 是（通过） | 4.637326 | 0/0 | 是（通过） | 9.173098 | 0/0 | 是（通过） |
| `test_ac02_thumb_queue_stale_drop_on_switch` | 3.851140 | 0/0 | 是（通过） | 3.755981 | 0/0 | 是（通过） | 6.258587 | 0/0 | 是（通过） |
| `test_ac01_error_denied_and_retry` | 2.269769 | 0/0 | 是（通过） | 2.374812 | 0/0 | 是（通过） | 2.667493 | 0/0 | 是（通过） |
| `test_ac01_error_not_dir_classified` | 2.218141 | 0/0 | 是（通过） | 2.173448 | 0/0 | 是（通过） | 2.465185 | 0/0 | 是（通过） |
| `test_ac01_error_notfound_retry_and_recover` | 4.276278 | 0/0 | 是（通过） | 3.606625 | 0/0 | 是（通过） | 5.165951 | 0/0 | 是（通过） |
| `test_ac01_error_unknown_cursor_read_classified` | 4.378927 | 0/0 | 是（通过） | 3.673168 | 0/0 | 是（通过） | 4.683657 | 0/0 | 是（通过） |
| `test_ac01_first_batch_before_slow_enum_and_paced_control` | 7.464952 | 0/0 | 是（通过） | 4.843629 | 0/0 | 是（通过） | 7.321880 | 0/0 | 是（通过） |
| `test_ac04_10000_filter_cold_hot` | **10.225464** | 0/0 | **否（断言+预算失败）** | 6.586725 | 0/0 | 是（通过） | **10.431616** | 0/0 | **否（断言+预算失败）** |
| `test_ac04_10000_sort_cold_hot` | **10.254229** | 0/0 | **否（断言+预算失败）** | 7.991087 | 0/0 | 是（通过） | 9.076413 | 0/0 | 是（通过） |
| `test_ac04_5000_filter_cold_hot` | 6.736504 | 0/0 | 是（通过） | 7.434006 | 0/0 | 是（通过） | 9.107383 | 0/0 | 是（通过） |
| `test_ac04_5000_first_cold_hot` | 8.443543 | 0/0 | 是（通过） | 7.208935 | 0/0 | 是（通过） | 9.324790 | 0/0 | 是（通过） |
| `test_ac04_5000_hidden_cold_hot` | 6.337594 | 0/0 | 是（通过） | 5.857175 | 0/0 | 是（通过） | 7.892219 | 0/0 | 是（通过） |
| `test_ac04_5000_sort_cold_hot` | 8.517416 | 0/0 | 是（通过） | 6.577112 | 0/0 | 是（通过） | 7.953922 | 0/0 | 是（通过） |
| `test_ac04_500_first_cold_hot` | 9.278210 | 0/0 | 是（通过） | 6.416433 | 0/0 | 是（通过） | 8.413998 | 0/0 | 是（通过） |
| `test_ac01_scale_10000_complete_unique_tail` | 3.826320 | 0/0 | 是（通过） | 3.567994 | 0/0 | 是（通过） | 3.678708 | 0/0 | 是（通过） |
| `test_ac01_scale_5000_complete_unique_tail` | 3.400263 | 0/0 | 是（通过） | 3.975937 | 0/0 | 是（通过） | 3.154085 | 0/0 | 是（通过） |
| `test_ac01_scale_500_complete_unique_tail` | 3.442267 | 0/0 | 是（通过） | 3.503249 | 0/0 | 是（通过） | 3.014066 | 0/0 | 是（通过） |
| `test_ac01_scale_8000_complete_unique_tail` | 3.624599 | 0/0 | 是（通过） | 3.749246 | 0/0 | 是（通过） | 3.835785 | 0/0 | 是（通过） |
| `test_ac01_scale_8001_complete_unique_tail` | 4.001773 | 0/0 | 是（通过） | 3.507884 | 0/0 | 是（通过） | 3.785023 | 0/0 | 是（通过） |
| `test_ac01_tail_10000_search_and_select` | 6.267488 | 0/0 | 是（通过） | **11.372301** | 0/0 | **否（预算失败）** | **10.191684** | 0/0 | **否（预算失败）** |
| `test_ac03_date_order_converges_after_meta_focus_kept` | 4.448685 | 0/0 | 是（通过） | 7.000109 | 0/0 | 是（通过） | 4.566399 | 0/0 | 是（通过） |
| `test_ac03_size_desc_full_order_focus_kept` | 3.494941 | 0/0 | 是（通过） | 4.711040 | 0/0 | 是（通过） | 4.656032 | 0/0 | 是（通过） |
| `test_ac03_size_order_converges_after_meta_focus_kept` | 5.817697 | 0/0 | 是（通过） | 6.333194 | 0/0 | 是（通过） | 4.967231 | 0/0 | 是（通过） |

各轮精确统计（来源 `all-formal-runs-walls.json`）：

| 轮次 | 最小墙钟(s) | 中位墙钟(s) | 最大墙钟(s) | >10s 用例数（不同方法） | 超预算但功能断言全过（`ok_before_budget=true`） |
|---|---:|---:|---:|---:|---|
| R1 | 1.987541 | 4.846336 | 10.363508 | 3 | 0（3 例均先内层超时） |
| R2 | 1.936838 | 4.736428 | 11.372301 | 1 | 1（`test_ac01_tail_10000_search_and_select`） |
| R3 | 1.976866 | 5.165951 | 11.370198 | 3 | 1（`test_ac01_tail_10000_search_and_select`） |

横向对照：4 个不同用例在不同轮次反复越界——`test_ac02_left_paused_right_nav_search_and_select_isolated` 在 R1/R3/定向三次 >10s（10.364/11.370/10.507s）；`test_ac04_10000_filter_cold_hot` 在 R1/R3/定向三次 >10s（10.225/10.432/10.435s）；`test_ac04_10000_sort_cold_hot` 在 R1/定向两次 >10s（10.254/10.614s）；`test_ac01_tail_10000_search_and_select` 在 R2/R3/定向三次 >10s（11.372/10.192/11.380s）。对比 work 在低负载窗口第 2 轮的最大值 8.527s（`timings-from-work.json` 实测 min/median/max=2.174836/4.164834/8.527439s，与 work §9 报告一致），本套件 ≤10s 余量对宿主提交延迟高度敏感。

### 2.4 定向 4 例诊断重跑明细（保留标签，不与完整轮混淆）

| 新用例 ID（方法名） | 实测墙钟(s) | lazy_compiles / owner_fails | 结果 / ≤10s 门 |
|---|---:|---|---|
| `test_ac01_tail_10000_search_and_select` | 11.380288 | 0/0 | 否；`run_scen` 等 `ScenSelectMatch` 7.0s 超时 + `_budget_gate` 超 10s |
| `test_ac02_left_paused_right_nav_search_and_select_isolated` | 10.506619 | 0/0 | 否；`run_scen` 等 `ScenDualRight` 8.5s 超时 + `_budget_gate` 超 10s |
| `test_ac04_10000_filter_cold_hot` | 10.435244 | 0/0 | 否；`run_loop_ac04`→`run_scen` 等 `BenchDerive` 8.5s 超时 + `_budget_gate` 超 10s |
| `test_ac04_10000_sort_cold_hot` | 10.613986 | 0/0 | 否；`BenchDerive` 8.5s 超时 + `_budget_gate` 超 10s |

## 3. AC / SD 核对总表

| 项 | 独立结论 | 核对依据与关键边界（代码 + 本次实测 + 缺口） |
|---|---|---|
| AC-01（work） | **部分实测成立，但整体不通过（F-01、F-02、F-03）** | 正面证据充分：500/5000/8000/8001/10000 五规模 `d_name` 长度、唯一性、`set(names)==set(os.listdir)`、字典序、`d_trunc=false` 在三轮全过；首批 `d_total=b0`（如 8001 为 387、10000 为 454）`< d_real_total`、`load_active=true`、`ms_enum_done=-1`，`ms_first_row`/`ms_first_meta` 为正（R3 `ScenLoad` 检查点：500=217/217ms、5000=277/277ms、8000=344/344ms、8001=337/337ms、10000=358/358ms；评审独立真实根 `NavTo` 探针 8001=368/368ms、10000=468/468ms）；首窗 12 行 `DiagDump("files")` 实测为真实目录行（`dir-00010` 等）且 `size_str="0 B"`（非 `--`）。错误分类 `denied`（ACL 目录先经 `os.listdir` `PermissionError` 验证）/`not_found`/`not_dir`/异常游标 `read`（含「通用」）与 `RetryLoad` 持续报错及 `NavTo` 恢复均三轮全过且不伪装空目录（`app.at:5002-5019,3180-3194`、`fs_util.at:564`、`RetryLoad` 6844-6862）。**但**：① 相关用例自身在三轮中反复超 10s（F-01）；② 非 VM `NavTo` 一次 `fs_first_batch` 已把全部名称写入 `d_name`（名称获取本身不是逐批后端枚举，SPEC:266/274 已披露），后续 `Tick` 只是纯计数 +1000 且 `running=false` 关闭定时器、无任何 UI 触发入口，真实 UI 下目录永远停在 `b0` 前缀（F-02）；③ `EnrichChunk(0)` 标完成 `d_total` 后 `view_indices`/`view_total` 仍为首批前缀（F-03）。 |
| AC-02（work） | **不通过（F-04 跨槽令牌守卫回退 + F-01；并发迟到动态未触发边界单独裁定见 §5）** | 左暂停右导航/搜索/选择隔离有正面证据：R2 `ScenDualRight` 通过（7.608s），评审独立真实根消息 8 步交错探针（`ac05-dual-interleaved.json`）确认 R 侧 `NavTo`/`SetSearch`/`SelectItem` 期间 `l_d_total=120`、`l_load_paused=true`、`l_search_q=""`、`l_req_seq=1` 均不变，切回 L 恢复 `current_path/search_q` 正确。顺序 A→B→A（`ScenSwitch3`，800 全 `auniq-` 前缀）与 B→A→B（600 全 `buniq-` 前缀）三轮全过；`load_req==req_seq`、0.4s 空闲 `req_seq` 不变且 `running=false`（后端路由无状态无句柄/模块级 `var`，无后台常驻任务句柄，任务不驻留合理）。缩略图队列去重、`≤120`、切换后无旧目录路径残留三轮全过（窗口预算上限见 N-6）。**但**：过期回包 `stale_dropped_total` 分支从未动态触发（work 披露并发双挂起第 2 条 >11s 不结算）；且独立代码审查发现非 VM `NavTo` 守卫由基线 `0b3152a` 的 `panel_id && req_seq` 退化为仅 `lp_tok != .req_seq`，而 `FocusPane*` 按槽恢复 `req_seq`，存在跨面板序号碰撞导致旧回包写入另一面板工作字段的真实窗口（F-04）。 |
| AC-03（work） | **核心派生缓存与 500 全序收敛实测成立，但因加载完成后静默部分全选（F-03）与 F-01 不通过** | 正面证据：`ScenGrowSel`（5000）实测 `GrowRender`+`ToggleSel` 后 `sort_runs`/`filter_runs`/`enum_calls` 增量 0、`render_cap` 与 `derive_cache_hits` 增加；`ScenFilterHit` 证明 `SetKind` 后 `ToggleSel` 缓存命中且计数不增；`ScenSortHide`/`ScenTypeSort` 证明 sort/hide/kind 切换 `enum_calls` 恒 1 不重枚举（三轮全过）。500 语料 `EnrichChunk(240)` 后 `meta_ready=500`，size asc/desc、date asc 全序与体外 `os.stat` 预计算 oracle（`expected-meta-500.json`，Python 稳定 `sorted` + 目录优先分区、非 dot 池）逐项一致且 `scroll_anchor_path` 保持（三轮全过，代码 `RefreshView` 5481-5558 与 `sort_int_asc/desc` 稳定归并核对一致）。500 匹配全选（匹配数 >12 且 ≤200）排除隐藏/未匹配三轮全过。**但**：探针 B 用全真实根 handler 顺序 `NavTo`→`EnrichChunk(0)`（此时 `load_active=false`、`d_total=8001`）→`SelectAll`，实测 `sel_count=120`、`sel_paths` 120 条、toast 为空，而全量非隐藏匹配应为 7734（120 vs 7734 静默部分全选，F-03）。`>5000` 上限用 `fixture_scalars(view_total=5001)` 标量注入（SPEC:286 披露，分支本身验证成立）。边界语料选在 500 而非 10000 属已披露取舍（见 §5 裁定）。 |
| AC-04（work） | **测量与「未达不标通过」报告义务达成；按 A 规程口径有已披露偏离且大量目标未达；2 个 AC-04 用例自身超 10s（F-01）** | 7 组均给出冷/热原始数组、`nc`/`nh`（`(6,6)/(3,3)/(1,2)/(3,3)/(3,3)/(1,4)/(2,3)`，`w=0`）、最近秩 `ceil(p*n)` 1 基 p50/p95（评审用 Python `math.ceil` 独立复算全部一致）、`targets_met` 各布尔项、`gap_ms` 与 A 基线字段。三轮 `flow_i4==0`（冷全未命中）与 `flow_i6==nh`（热全命中）断言在通过的轮次/用例中均成立，`all_targets_met == all(targets_met.values())` 且 **work/R1/R2/R3 全部 7 组 `all_targets_met=false`，无未达冒充通过**。口径差异（内部 `last_derive_ms` 而非 A 的外部点击到截图帧、`nc` 最小为 1 导致 p50=p95 单样本、`first` 组主 `cold_ms` 是满量名称后的 `RefreshView` 派生而非 `NavTo` 首屏含元数据）在 SPEC:289-293、Plan §9 和 `basis_note` 中充分披露，且 `first` 组另把真实 `nav_first_meta_internal_le_target` 纳入 `all_targets_met`（500 `nav_ms_first_meta` 实测 205/219/215ms 均 >150 标为 false）。冷 size sort/filter 与 500 首屏含元数据等性能目标本身大量未达（如实标 false，须进交付报告与债务台账，不能总结成性能达标）。`test_ac04_10000_filter_cold_hot` 在 R1/R3/定向超 10s，`test_ac04_10000_sort_cold_hot` 在 R1/定向超 10s。详见 §6。 |
| AC-05（review） | **已由本独立评审完整执行并记录证据与缺口** | 在精确 `6d99e2f` 上亲跑 3 轮完整 `-v`（每轮 35 例、0 skip、全 lazy/owner=0，但 3 轮均有 >10s 失败）+ 1 次 4 例定向诊断重跑 + 独立真实根 handler 探针：8001（首批原始计时、`Tick`/`EnrichChunk(0)` 推进、`view_indices` 长度、`SelectAll`）、10000（首窗 12 行真实 `size_str`、尾部 `file-09999.txt` 检索与精确选中 1 条且磁盘存在）、左右交错 8 步记录（`l_*`/`r_*`/`req_seq`/`load_paused`/`selected_name` 快照）。同时核查首屏原始字段、`enum_calls=1`/`sort_runs`/`filter_runs` 计数及 `lazy`/`owner_fails`/`cache_ready`。证据均落盘 `EVID/`。 |
| SD-01 | **未完全闭环（关联 AC-01/AC-02 缺口；规范回写大部分准确但有具体失真）** | `SPEC.md` §1/§1.10 交叉引用与新增 §1.11、`spark-file-operations.md` §3 表与 §3.1 已回写；`api.at`/`api.ts` 新端点/字段/参数/URL 一致且旧 `fs_list`/`DirListing`/`impl_list` 原样保留（`git diff` 纯新增 203/68 行）。SPEC:295 对 `ScenLoad` 直接写 `d_total`/`ms_enum_done`、`ScenCursorErr` 注入 `load_cursor` 有明确披露（回应核查问题：SPEC 确实披露了测试处理器写 `d_total` 标量，并非伪称纯串调生产 handler）。但 SPEC:268 称 `Tick`/`EnrichChunk` 可由「UI 动作或测试 `autoui_fixture` 驱动」——源码证明无任何 UI 动作绑定二者（F-02）；SPEC:215（§1.7）与 SPEC:286（§1.11）承诺枚举完成后按全部匹配索引全选，被 F-03 动态反例证伪；`stale_dropped_total` 防串写在跨槽场景因 F-04 不成立。 |
| SD-02 | **派生缓存/窗口机制大部分落实，但受 F-03 全选完整性缺陷与 §2.5 未同步文字影响未完全闭环** | `RefreshView` 派生缓存键、`dc_*` ≤16 上限、缓存命中零过滤/排序循环、`render_cap=12`/`render_step=12`、size/date `sort_int_asc/desc` 与 name 线性快路径、缩略图 `schedule_thumb_queue` 均与 SPEC:282-288、`DESIGN.md` §4–6 PLAN-014 块基本相符（缓存键确实不含 `sel_paths` 与 `render_cap`，含 `dir_load_seq`/`meta_tag`/`dtot_key`）。但 SPEC:286/§1.7 的「完成后全选面向全部匹配」因 F-03 不成立；SD-02 点名更新的 `SPEC.md` §2.5（`:321-338`）仍保留旧 `kept < 120` 缩略图排队与「随 250ms Tick 渐进浮现」文字，与非 VM `render_cap=12` 窗口候选、`thumb_q` 预算、`running=false` 无 250ms Tick 的现状不一致（见 N-2，非独立阻断但须随修复同步）。 |

## 4. 阻断 Finding

### F-01（阻断 / major）新增测试用例在评审独立运行中反复超过 10.000s 硬门并触发内部 `run_scen` 超时（test-discipline 硬性 `needs_fix`）

- **ID / 严重度**：F-01 / major（测试纪律红线，直接按规则触发 `needs_fix`）。
- **判据与位置**：
  - `C:/Users/zhaop/.agents/skills/auto-plan-work/references/test-discipline.md:13-24`：每例含 setup、子进程、断言与清理必须 `<=10.000` 秒，精确值不得四舍五入宽限、不得以均值/P90 掩盖，Review 对超 10s 新用例「must return needs_fix, not pass or a nonblocking suggestion」，且须保留第一次结果。
  - 预算门源码：`tests/test_large_directory.py:951-973`（`_budget_gate` 中 `assertLessEqual(dt, 10.0)`、`lazy==0`、`owner_fails==0`）；内部场景等待超时：`run_scen`（`:598-608`，默认调用方传 `timeout=8.5` 或 `7.0`）。
- **实测证据（三轮完整 + 一次定向重跑，全部日志原样留存）**：
  - R1（`review-run-1.log`）：`Ran 35 tests in 193.369s`、`FAILED (failures=6)`。超 10s：`test_ac02_left_paused_right_nav_search_and_select_isolated=10.363508s`（`ScenDualRight` 8.5s 超时）、`test_ac04_10000_filter_cold_hot=10.225464s`（`BenchDerive` 8.5s 超时）、`test_ac04_10000_sort_cold_hot=10.254229s`（`BenchDerive` 8.5s 超时）。
  - R2（`review-run-2.log`）：`Ran 35 tests in 183.381s`、`FAILED (failures=1)`。`test_ac01_tail_10000_search_and_select=11.372301s`（功能断言全过 `ok_before_budget=true`，仅预算门失败）。
  - R3（`review-run-3.log`）：`Ran 35 tests in 213.264s`、`FAILED (failures=5)`。`test_ac02_left_paused_right_nav_search_and_select_isolated=11.370198s`（`ScenDualRight` 8.5s 超时）、`test_ac04_10000_filter_cold_hot=10.431616s`（`BenchDerive` 8.5s 超时）、`test_ac01_tail_10000_search_and_select=10.191684s`（仅预算失败）。
  - 定向重跑（`review-targeted-rerun.log`）：4 例全败，按上述顺序墙钟依次为 `11.380288 / 10.506619 / 10.435244 / 10.613986s`；内部超时依次为 `ScenSelectMatch` 7.0s（`test_ac01_tail_10000_search_and_select`）、`ScenDualRight` 8.5s（`test_ac02_left_paused_right_nav_search_and_select_isolated`）、两个 `BenchDerive` 各 8.5s（两个 10000 AC-04 用例），随后 `_budget_gate` 均报 >10s。
  - 每例都伴随 `lazy_compiles=0`、`owner_fails=0`；失败会话日志显示根 handler 懒单元为 `CACHE-HIT`（如 R1 `ScenDualRight` CACHE-HIT ms=506、`BenchDerive` CACHE-HIT ms=442），因此超时不是懒编译或编译器报错，而是 `uses_http` 根 handler 执行加每次提交 `session.package_view` 建帧/发布的端到端墙钟超出等待窗。
- **根因分析（结合宿主机制与负载事实）**：
  - 评审探针实测非 VM 外部根消息提交单次墙钟普遍为 0.6–4.1s（`Tick` 三次分别 4.146/2.736/2.879s，`NavTo` 2.4–2.8s，`SetSearch` 步 7.17s）；`ScenDualRight` 在单根 handler 内顺序执行 `NavTo`（内部含一次 `fs_first_batch` `.wait`）+ `SetLoadPaused` + `FocusPaneRight`（含 `l_d_*`/`r_d_*` 数组槽保存恢复与 frame model 投影）+ 第二次 `NavTo` + `SetSearch`（全量过滤 + 缓存写入）+ `ToggleSel`（内部 `RefreshView`）后单帧提交，处理器内工作量大且提交帧模型重；`BenchDerive` 单 handler 内做 1 次真实 `NavTo`（含 `.wait`）+ 多轮全量 10000 冷归并排序/过滤循环（仅一次冷 size 排序内部实测就需 1.2–3.7s）。这类单帧巨包 handler 在帧提交调度波动时很容易越过 7.0s/8.5s 的 `run_scen` 固定等待超时。
  - `run_scen` 的 `timeout`（7.0/8.5s）与用例 10s 预算共用同一时段：一旦 `run_scen` 等到 8.5s 才超时，加上后续 `mc.close()` 进程结束/句柄清理（约 0.5–1.5s），总墙钟几乎必然突破 10.0s（实测 10.225–11.380s）。也就是说，内层超时参数与外层 10s 硬门缺乏安全间隔（8.5s 等待 + 进程清理余量过小，7.0s 同理）。
- **最小修复方向与 closing oracle（交有界 work 修复，评审员不改代码）**：
  1. 在普通共享机常态负载（不要求极端 0% CPU 真空窗口）下提升套件鲁棒性：缩短单次 handler 内工作/模型规模或拆分帧提交负担（但任何拆成多外部消息的方案须先实测单帧提交成本，不能简单增加消息数导致帧数超 10s）；调整 `run_scen` 内部等待上限与 `McpAce` 超时，使内部等待上限与 10s 预算留有充足清理余量，并避免用拉长内部超时去「等过」超预算。
  2. 修复必须保持现有断言不削弱（不得删 `ScenDualRight`/`BenchDerive` 的功能断言或靠缩小样本把 AC-04 改成不可信数字——若调整 `nc`/`nh` 须同步披露并解释分位数意义，尤其避免 `nc=1` 时宣称 p95 统计意义）；必须重新体外 `--prepare` 使懒缓存与新 `.at`/测试消息一致并收敛 `lazy=0`（若只改 Python 字面量/等待参数则确认缓存仍源绑定，且 `--prepare` 预热消息参数同步）。
  3. 在新的冻结候选提交上由独立复审重跑完整 `python -B tests/test_large_directory.py -v` 达到 `Ran 35 tests`、`OK`（0 skipped），35/35 `wall_s <= 10.0`、`lazy_compiles=0`、`owner_fails=0`，且原 4 个失败用例的新墙钟明显低于 10s（非贴线通过）；首轮及修复前超 10s 证据继续保留。

### F-02（阻断 / major）非 VM 真实 UI 加载推进链断裂：`running=false` 关闭自动 `Tick` 且无任何 UI 调用 `Tick`/`EnrichChunk`/`SetLoadPaused`，用户界面下 `d_total` 永久停在首批前缀 `b0`

- **ID / 严重度**：F-02 / major（产品功能合同缺陷：AC-01 完整性可达/Plan §1「目录加载完成后每个文件均可访问」在非 VM 用户界面路径无法到达；同时使 SD-01 取消/暂停与 SD-02 元数据补齐仅对 MCP 测试注入有效）。
- **判据与代码路径**：
  - Plan §1「目录加载完成后每个文件均可访问」、§5.1–5.2 渐进读取与可见行元数据补齐、§7 AC-01/AC-03；`SPEC.md:268` 声称「枚举推进由显式 `Tick` / `EnrichChunk(meta_limit)` 消息（**UI 动作**或测试 `autoui_fixture` 驱动）…驱动」。
  - `src/front/app.at`：
    - `NavTo` 非 VM 分支把 `.running = false` 写在 `app.at:5064`；SPEC:268 自己披露宿主把根 `Tick` 定时器 `timer_enabled` 绑定到模型 `running` 字段。因此 `NavTo` 完成后定时 `Tick` 不会自动触发（评审探针实测 `tick_ms=600000` 下 `tick_count` 恒 0；即使不设长 tick，宿主绑定在 `running=false` 时定时器关闭）。
    - 全文检索 `.Tick`、`Tick` 消息名、`EnrichChunk`、`SetLoadPaused` 的全部引用：`Tick()` 只出现在测试专用 `ScenPace`（6016,6020）、`ScenCursorErr`（6061）、`ScenLResume`（6105,6108）；`EnrichChunk` 只出现在 `ScenSelectMatch`（6210）与三个 `ScenConv*`（6258,6276,6295）及自身定义（6407）；`SetLoadPaused` 只出现在 `ScenPace`/`ScenDualRight`/`ScenLResume`（6013,6019,6074,6102,6107）及自身定义（6382）。`view` 模板中的 `onclick`/`onmouseenter` 等绑定（如 `GrowRender` 绑定在 `app.at:1512,1544,2013,2045,2511,2543` 指向 `PaneGrowRender`/`GrowRender`）**没有任何一处绑定 `Tick`、`EnrichChunk` 或 `SetLoadPaused`**。
    - 用户可点的「加载更多」链路：`PaneGrowRender`（末尾 `:24713` 调 `.GrowRender()`）与键盘 `NavDown`/`NavPgDn`/`NavSelDown`（`:6937,6995,7031`）最终只走 `.GrowRender`（`:6628-6632`）：`render_cap += render_step` 后 `.RefreshView()`。而 `RefreshView` 的 `view_indices` 只在过滤循环 `while i < dtot`（`dtot = .d_total`，`:5395,5411`）范围内派生——`d_total` 停在 `b0` 时，`GrowRender` 扩窗也只能在 `b0` 内扩行，永远接触不到 `b0` 之后的文件。
    - 属性补齐同样断链：首包只写回前 `meta_count=480` 项真实属性（`:5030-5048`），其余下标 `d_size` 为 `-1`（展示 `--`）、`d_isdir` 占位 `false`。唯一拉取 `fs_meta_page` 的入口 `EnrichChunk(meta_limit)` 无 UI 调用者，故真实 UI 下第 480 项之后的元数据永远不会补齐。
- **运行时动态证据（`EVID/probe-tick-8001.json`、`ac05-spotcheck-part2.json`，真实根 `NavTo` 非 `Scen*`）**：
  - 8001 真实根 `NavTo` 提交后原始状态：`d_total=387`、`d_real_total=8001`、`view_total=120`、`meta_ready=480`、`load_active=true`、`load_paused=false`、`running=false`、`tick_count=0`、`ms_first_row=368`、`ms_first_meta=368`、`ms_enum_done=-1`、`enum_calls=1`、`item_count_str="已加载 387/8001 项 · 匹配 120"`。外部提交墙钟 2.425s。
  - 不作任何外部注入空闲 1.5s 后：`d_total` 仍为 `387`、`tick_count` 仍为 `0`、`load_active` 仍为 `true`。
  - 随后发送真实根 `SelectAll`：`sel_count=0`、toast `"目录枚举尚未完成（已加载 387/8001 项），请完成后再全选"`。即真实 UI 下全选会**无限期**停留在拒绝态。
  - 对比：正式测试里的推进全部依赖外部 MCP 显式注入 `Tick`/`EnrichChunk(0)`（评审探针证实手动发根 `Tick` 时 `d_total` 按 387→1387→2387→3387 计数增长、`enum_calls` 不变）或 `ScenLoad` 内直接标量赋值 `.d_total = .d_real_total`（`app.at:5970`）。这解释了为什么正式套件全绿却掩盖了真实 UI 永不推进的问题。
- **裁定理由**：SPEC/Plan 披露了「非 VM `running=false` 防后台帧抢占」「`Tick` 纯同步计数」「显式 `EnrichChunk`」这些机制名词，但把推进描述为「UI 动作或测试驱动」，而代码里不存在该 UI 动作。对真实桌面用户而言，万项目录在 ACE 轨只能看到/搜到初始 `b0` 子集（且 `b0` 仅 120 个非隐藏匹配项进入 `view_total`），不能靠界面完成加载或全选。这不是已披露的等价替代边界，而是核心加载目标的实现断链。
- **最小修复方向与 closing oracle**：
  1. 给出真实非 VM UI 可达的加载推进/完成路径（例如让定时 `Tick` 在受控预算下推进、或由窗口/按钮/加载完成事件显式驱动 `Tick`/`EnrichChunk`，并保证非 VM `Tick`/`EnrichChunk` 完成后派生索引同步刷新，见 F-03）。若受宿主单帧提交耗时约束不能自动连续推进，须有真实 UI 按钮/动作触发且文案如实告知用户「继续加载」，同时保证万项可达与加载中/完成后状态一致。
  2. 修正 SPEC:268 中无依据的「UI 动作」表述，使描述与实际绑定一致。
  3. 新增或修改正式用例（体外预热、单例 ≤10s、`lazy=0`），至少有一条路径通过真实 UI 可达消息（`mc.msg` 根消息或 VNode 动作）从 `NavTo` 推进到 `d_total == d_real_total`、`load_active=false` 且 `view_total`/`view_indices` 覆盖全量非隐藏匹配，不能只用 `ScenLoad` 直写 `d_total` 冒充完成。若 `RefreshView` 等根单元被外部消息直接调用，也须纳入 `--prepare` 预热以维持零懒编译。

### F-03（阻断 / major）非 VM `Tick` 与 `EnrichChunk` 不更新派生 `view_indices`/`view_total`：加载标记完成后 `SelectAll` 静默只选首批子集（实测 120/7734 项）

- **ID / 严重度**：F-03 / major（AC-03「全选排除未匹配项，加载中无静默部分全选」及 SD-01/SD-02 全选完整性合同缺陷；SPEC §1.7:215 与 §1.11:286 承诺被动态反例证伪）。
- **代码路径**：
  - `src/front/app.at:3179-3221` 非 VM `Tick`：把 `.d_total` 推进 `min(d_total+1000, d_real_total)`、`load_cursor=nxt`，末片置 `load_active=false` 并写 `ms_enum_done`，随后只改 `item_count_str`（`:3208` 用旧的 `.view_total.str()` 拼「匹配 X」）和 `.SyncListPhase()` 及侧标量，**不调用 `RefreshView()`，也不更新 `view_indices` 或 `view_total`**。
  - `src/front/app.at:6419-6456` `EnrichChunk`：若 `.load_active` 则直接写 `.d_total = m_tot`、`.load_active = false`；只拉一页属性并原地写 `d_size`/`d_mtime`/`d_isdir`；尾部 `:6457-6506` 只按当前旧 `.view_indices` 取前 `min(render_cap, view_indices.len())` 行重物化 `files_view`，并继续用旧 `.view_total` 写 `item_count_str`（`:6516`），**不重算 `view_indices`/`view_total`**。
  - `SelectResults`（`:6690-6734`）：加载中守卫为 `if .load_active && !.search_mode { ... return }`（`:6694`）。一旦 `load_active` 已被 `EnrichChunk(0)` 置 `false`，守卫放行；而 `:6699` 的脏条件只在 `view_query != search_q` 等过滤条件变化时才先 `RefreshView`，随后 `:6717` 直接遍历 `.view_indices` 生成全选路径。因此它选中的是**旧的 `view_indices`**（初始 `b0` 对应的非隐藏下标，仅约 120 项），并在最后才调 `.RefreshView()`（`:6733`）把 `view_total` 更新为全量匹配数——出现选中集大小与新 `view_total` 不一致的提交后状态。
- **动态实测证据（`EVID/ac05-spotcheck-part2.json` 探针 B，全程真实根消息，0 懒编译、0 owner fail）**：
  1. 真实根 `NavTo` 8001：初始 `d_total=387, view_total=120, load_active=true`。
  2. 真实根 `EnrichChunk(0)`：状态变为 `d_total=8001, load_active=false, view_total=120`；`DiagDump("indices")` 读回 `view_indices` 长度实测 **120**。
  3. 真实根 `SelectAll`（无 `SetSearch`）：提交后 `sel_count=120`、`DiagDump("sel")` 长度 **120**、`toast_msg=""`（无任何提示），而本次 `RefreshView` 尾部的 `view_total` 已变为 **7734**（8001 中非 dot 非隐藏匹配总数；Python 侧对 manifest 名表算得 `non_hidden_expected_total=7734` 一致）。
- **为何正式套件未发现（测试 oracle 盲区）**：
  - `drain_and_assert_scale`（`tests/test_large_directory.py:983-1013`）在 `ScenLoad` 之后只断言 `flow_i8 == n`（该值来自 `ScenLoad` 自己在 `app.at:5970` 直接写的标量 `.d_total`）和 `diag.names`（`d_name`）以及 `rows0`（前 12 行初始窗口 `files_view` 的 `size_str`）；**从未断言完成后的 `view_total` 或 `len(view_indices)`**。`flow_i6`（初始 `view_total`）只被断言 `>0`。
  - `test_ac03_select_all_excludes_unmatched_and_cap_kept` 与 `test_ac01_tail_10000_search_and_select` 走的 `ScenSelectMatch`（`:6208-6217`）在 `EnrichChunk(0)` 之后紧跟着调用 `.SetSearch(path_arg)`——`SetSearch` 内部会调 `.RefreshView()`（`:8522`），顺手刷新了陈旧的 `view_indices`，从而绕开了真实非搜索态全选路径的缺陷。
- **额外相关行为（同一根因）**：真实根 `Tick` 推进到 `d_total=3387` 时，`item_count_str` 显示 `"已加载 3387/8001 项 · 匹配 120"`，`view_total` 与 `view_indices` 均停留在 120（`probe-tick-8001.json` 实测）。在搜索/派生未刷新前，用户看到的「匹配数」和可浏览匹配列表与已加载计数不一致。
- **最小修复方向与 closing oracle**：
  1. 让 `Tick` 和 `EnrichChunk` 在完成计数发布时同步维护派生一致性：至少在 `load_active` 转为 `false` 且 `view_indices` 仍按旧 `d_total` 派生时重算 `view_indices`/`view_total`（或在 `view_indices` 同步失效时让 `SelectResults` 先 `.RefreshView()` 再取索引）。避免每 `Tick` 都付昂贵全表派生的同时，必须保证任何对外宣称「枚举完成（`load_active=false`）」的稳定状态上 `view_indices`/`view_total` 已覆盖当前 `d_total` 的匹配全集。若采用完成时一次 `RefreshView`，应把该成本计入对应 handler 并保证相关正式用例仍 ≤10s。
  2. 强化 `drain_and_assert_scale`/`ScenLoad` 与完成后全选 oracle：断言加载完成后 `view_total` 与 `len(view_indices)` 等于独立计算的当前非隐藏匹配数；新增（或在既有用例内调整顺序、保持预热与 ≤10s）`EnrichChunk(0)` 后**不经过 `SetSearch` 直接 `SelectAll`** 的断言，核对 `sel_count` 等于非隐藏全集（如 8001 对 7734，或选小语料保 ≤10s）且与 `view_total` 一致。
  3. 同步核对 SPEC §1.7:215、§1.11:274/286 对 `Tick`/`EnrichChunk` 后 `view_total`/`view_indices` 状态的描述，消除文档与代码不一致。

### F-04（阻断 / major）跨面板过期回包守卫回退：非 VM `NavTo` 丢失基线 `panel_id` 校验，而 `FocusPane*` 按槽恢复 `req_seq`，导致跨槽 `req_seq` 碰撞窗口（并发迟到分支又未动态触发）

- **ID / 严重度**：F-04 / major（AC-02「A→B→A 后旧批次…串写为零」「过期结果丢弃」SD-01 核心合同；静态代码审查确认基线已有的跨槽保护在新分支被削弱，且唯一可能覆盖该窗口的动态并发测试被披露为未执行）。
- **代码对比与路径**：
  - 基线 `0b3152a` 的 ACE 导航 `.wait` 守卫（`git show 0b3152a:src/front/app.at` 第 4422 行）：`if .panel_id == nav_pid && .req_seq == nav_tok`——同时核对**面板身份 `panel_id`** 与请求序号 `req_seq`，回包在槽位不匹配时落入 `stale_dropped_total` 丢弃。
  - 本计划非 VM `NavTo`（`src/front/app.at:4764-4766,4996-5071`）：入口虽捕获 `let nav_pid str = .panel_id`（`:4766`），但 `.wait` 返回后守卫只有 `if lp_tok != .req_seq { .stale_dropped_total += 1 } else { ... }`（`:4999-5001`），`nav_pid` 在守卫中**未被使用**（在 4760–5330 区间检索仅 4766 一处赋值）。
  - `FocusPaneRight`（`:13368,13372`）恢复 `.req_seq = .r_req_seq`、`.panel_id = .r_panel_id`；切回 L 的保存/恢复块同样按槽保存/恢复 `req_seq`（探针日志直接证实）。因此 `.req_seq` 是**每面板各自递增的序号，跨面板不唯一**。`EnrichChunk` 的过期守卫（`:6430`）同样只查 `m_tok != .req_seq`，未核对 `panel_id`。
- **碰撞窗口（可由探针状态直接支撑推演）**：
  - 评审双面板交错探针（`EVID/ac05-dual-interleaved.json`）实测：L 上 `NavTo` 后 `req_seq=1`；`FocusPaneRight` 切到 R 后工作字段 `req_seq` 变为 **0**（R 槽初始 `r_req_seq=0`）；R 上执行 `NavTo` 后 `req_seq` 变为 **1**。两个面板在同一时刻各自槽位的 `req_seq` 均为 1（随后 `l_req_seq=1`、`r_req_seq=1` 同时成立）。
  - 因此在真实事件队列语义下：用户在 L 发起 `NavTo`（`lp_tok=N`，进入 `fs_first_batch(...).wait` 挂起点）；在 L 的 `.wait` 未完成时切到 R（宿主 owner 队列在挂起段间可处理后续事件），R 槽当前 `req_seq` 恰也为 `N`（例如两面板的第 1 次或第 N 次导航）。此时 L 的迟到回包返回，检查 `lp_tok(N) != .req_seq(N)` 为 **false**，进入成功写回分支——而当前工作上下文的 `current_path`/`panel_id` 已是 R（`NavTo` 在 `.wait` 前把 `current_path` 设为 L，切 R 时恢复为 R，回包写回段并不恢复 L 的 `current_path`，却把 L 的 `nl` 写入 `.d_name`、重写 `d_size`/`d_isdir`/`meta_cursor`/`d_total` 并 `.RefreshView()`）。结果是在 R 的路径上渲染 L 目录文件名（跨面板串写），且因令牌检查通过连 `stale_dropped_total` 都不会增加。
  - 顺序测试无法覆盖该窗口：`ScenSwitch3`（`:6117-6133`）与 `ScenThumbSwitch`（`:6243-6253`）在同一 handler 内顺序调用 `.NavTo(p1)`、`.NavTo(p2)`、`.NavTo(p3)`，每个 `.NavTo` 内部的 `.wait` 都在该内联调用内结算后才执行下一个 `.NavTo`，不存在 L 请求在途时切到 R 的工作字段状态。测试也从未断言 `stale_dropped_total > 0`。
- **对 work 已披露「并发双挂起第 2 条 >11s 不结算」边界的裁定**：
  - 单独看「宿主多实例/多请求并发 park 限制导致无法做两条外部并发挂起 `.wait` 的动态乱序到达测试」，且 `lp_tok` 令牌守卫在代码上严密的话，可视为已披露的宿主验证缺口并登记 AutoOS `DEBTS.md`（与 PLAN-013 N-2 对串行模拟 ABA 的处理先例相近）。
  - **但本例不能按纯良性边界放行**：因为代码审查恰好发现该守卫相对基线漏掉了 `panel_id` 校验，而在 `req_seq` 按槽恢复的前提下跨槽 `lp_tok == req_seq` 是常态而非边缘小概率；此时恰恰最需要动态证据或更强的守卫证明防串写，却两者都缺（AC-02 明文要求「A→B→A 后旧批次…串写为零」及 SD-01「过期结果丢弃」）。因此 F-04 判为阻断项；宿主并发 park 限制本身仍记录为环境/验证手段约束，不是要求 work 在宿主 bug 上蛮力造并发，而是要求**先把守卫恢复为面板身份 + 序号双重判定**并补可在宿主可达范围内触发的守卫证据。
- **最小修复方向与 closing oracle**：
  1. 在非 VM `NavTo` `.wait` 返回守卫中恢复面板身份判断，例如 `if lp_tok != .req_seq || .panel_id != nav_pid { stale_dropped_total += 1 }`（注意同时检查该分支内 `current_path`/局部捕获路径一致性，避免只修一半；`EnrichChunk` 的 `m_tok` 守卫同理核对面板身份 `m_pid`）。
  2. 考虑 `FocusPaneLeft`/`FocusPaneRight` 保存工作 `req_seq` 时序：确认挂起中 `NavTo` 的 `lp_tok` 与槽镜像 `l_req_seq` 在切走/切回时不会因 `.l_req_seq` 滞后于工作 `.req_seq` 而误判同面板最新请求为过期（`NavTo` 尾部才写 `l_req_seq = .req_seq`，挂起期间切走由 `FocusPaneRight` 的保存块写 `l_req_seq`，需核对所有保存路径一致）。用单一局部 `nav_pid`/`panel_id` + 槽内单调序号保证同槽单调、跨槽不误配。
  3. 在宿主可结算的输入车道（若外部双并发挂起确实 >11s 不结算，应在报告中给出探针证据并用受控单事件挂起 + 切槽/新导航的可结算序列，或纯状态机/顺序段模拟在 `.wait` 返回瞬间 `panel_id != nav_pid` 且 `req_seq == lp_tok` 的状态）动态验证：命中跨槽同序号条件时 `stale_dropped_total` 增加 1 且 `d_name`/`current_path` 不被旧回包改写。相关新代码与消息须体外 `--prepare` 预热并保证正式用例 ≤10s、`lazy=0`。

## 5. 非阻断观察项与已披露边界裁定

### N-1（非阻断文档/测试注释精度）测试模块 docstring 两处描述与实际代码不符

- 位置：`tests/test_large_directory.py:16-17` 与 `:20-21`。
- 事实：docstring 称「natural-tick sessions (`tick_ms="20"`) verify timer-driven background enumeration」，但全部 35 个测试的 `make_session(...)` 均使用默认 `tick_ms="600000"`（检索无任何 `tick_ms="20"` 调用），且非 VM `running=false` 下定时器关闭；没有任何自然 Tick 定时驱动后台枚举的验证。docstring 又称标量 fixture 注入只用于 `load_cursor`/`load_active`/`load_paused`/`load_req` 和 `view_total(5001)`，未提 `ScenLoad`/`ScenTail`/`BenchDerive` 在 `.at` 内直接写 `d_total` 标量（不过 `SPEC.md:295` 与 Plan §9 对此披露准确）。建议修复 F-01..F-04 时一并修正 docstring。

### N-2（非阻断规范同步缺口）SD-02 点名的 `SPEC.md` §2.5 与 §1 排序旧摘要未随新实现同步

- `SPEC.md:328-332`（§2.5）仍写缩略图「`kept < 120`（THUMB_CAP）时排队…随 250ms Tick 渐进浮现」；实际 `RefreshView`（`app.at:5605-5658`）只在 `min(render_cap, kept, view_indices.len())` 窗口内以 `r_ty=="图像"` 收集候选并 `schedule_thumb_queue(..., 120)`，`render_cap` 初值 12，非 VM `running=false` 且无 250ms Tick 浮现（`thumb_src` 在 ACE 轨恒空回落 `FileIcon`，`:5628` 仅 VM 轨解码）。`SPEC.md:38`（§1 排序摘要）也仍写旧的「pad10 定宽 size/mtime 键 + `sort_indices`」（虽同节已指向 §1.11，§1.11:285 写的 `sort_int_asc/desc` 才是新代码实际路径）。属于 SD-02 回写完整性小缺口，建议随 F 修复顺手对齐，不单独阻断。

### N-3（非阻断 oracle 弱点）`ScenConvSizeDesc` 不写 `flow_s2` 导致 `_check_oracle` 用推算兜底锚点，且 size desc 用标量赋值替代 `SortBySize` 两次切换

- 位置：`src/front/app.at:6273-6290`（`ScenConvSizeDesc` 只设 `.scroll_anchor_path = .files_view[0].path`、`.sort_col="size"`、`.sort_dir="desc"` 再 `.RefreshView()`，从未写 `.flow_s2`）与 `tests/test_large_directory.py:1322`（`fp = s["flow_s2"] or (fallback...)`）。
- 影响：`ScenConvSizeDesc` 运行时 `flow_s2` 为空串，Python `_check_oracle` 用兜底值 `current_path + "/" + sorted(非隐藏名)[0]` 充当「设置前锚点」。在当前语料下首屏 `.files_view[0]` 恰好也是第一个非 dot 目录（`dir-...`），所以断言通过且 `flow_s5 == flow_s2`（经兜底）确实验证了 `RefreshView` 前后 `scroll_anchor_path` 未被改写；但它没有像 `ScenConvSizeAsc`/`ScenConvDateAsc` 那样把 handler 内实际设置的锚点读回做独立来源核对。另外 size desc 未走两次 `SortBySize` handler 而是直接写 `sort_col/sort_dir` 标量。建议 handler 内补写 `.flow_s2 = .scroll_anchor_path`（保持纯标量、不影响缓存源绑定之外的懒缓存，若改 `.at` 须重新 `--prepare`）以消除间接推断。不单独阻断（全序 oracle 本身独立且严格相等）。

### N-4（非阻断测试/模型整洁度）重复定义与未调用的草稿遗留代码、未预热的根单元说明

- `tests/test_large_directory.py` 中 `dump_all` 连续定义了两次且内容完全相同（`:477-486` 与 `:489-498`，后者覆盖前者）；`run_direct_ac04`（`:1370-1495`）、`AC04_FIELDS`（`:1364`）、`pump_tick`（`:525`）、`wait_pump`（`:542`）及 `app.at` 的 `PerfProbe`（`:6546`）/`LoadNamesAll`（`:6399`，内部只是 `.NavTo(.current_path)`）从未被正式测试调用（`PerfProbe` 与 `extra_pane_warm` 被体外 `--prepare` 预热，但测试体从不发送它们；`LoadNamesAll` 也未在 `extra_pane_warm` 或测试调用里出现——`LoadNamesAll` 若未来被 UI/外部触发会有未预热根单元懒编译风险，目前产品 UI 也无绑定）。建议清理死代码或明确其用途。
- 评审探针中遇到的根单元懒编译（`RefreshView` 根 handler、`ToggleSel` 根 handler、`FocusPaneLeft` 根 handler）均发生在**评审独立探针会话**且日志已明确列出，正式 35 例从未直接以根消息触发它们（正式测试用内部 `.RefreshView()`/`.ToggleSel()` 或已预热的 `Scen*`），所以正式套件三轮 `lazy_compiles=0` 是真实成立的，评审不把这些探针编译计为正式测试违规。同时提示：若修复 F-02/F-03 时改为让 UI 直接调用某个尚未预热的根 handler，必须同步纳入 `--prepare` 预热清单。

### N-5（非阻断措辞精度）`fs_util.at` 注释与 README 简写、AC-04 JSON 的 A 基线字段细节

- `src/front/components/fs_util.at:562` 注释写 `DirBatch/MetaBatch error_kind`（实际类型名是 `FirstBatch`/`MetaPage`/`DirNamesAll`，注释为早期草稿残留）。
- `README.md` 新增底部历史行写「历史 SNAP_CAP=8000 已在 PLAN-014 由分批游标取消」：名称枚举实际是单次 `fs_first_batch` 全量 `fs.read_dir` 返回 `names_json`（README 上方详细条目已准确写全名表一次返回，只有这句简写易让人误以为名称后端按游标分页）。
- `tests/test_large_directory.py` 的 `A_baseline_external_ms` 对 3 组 `first`/`10000 sort`/`10000 filter` 中 `a_keys=[]` 的组写成 `{}`（Plan §9  prose 写的是字符串 `"无同规模 A 基线（A 10000 可达数 0）"`），且 `5000 first` 的 JSON `A_baseline_external_ms` 未带 A 的 `nav_500_p50_ms=3735.2897/nav_500_p95_ms=4060.5706`（`A_BASELINE` 字典里有这两个键但 `a_keys` 传了 `[]`；Plan §9 prose 提到 nav_500 值但同组对照字段写无同规模基线）。跨规模对照（D 5000/10000 指标对照 A 500 基线）在 `basis_note` 有说明（A 5000/10000 可达数为 0，故只能列 A 500 外部值参考），建议报告与 merge 台账按此精确表述，不要把 5000/10000 数字与 500 外部截图基线直接当同规模同比结论。

### N-6（非阻断断言强度）缩略图预算测试只覆盖到窗口候选 ≤24 个，未触及 120 上限附近

- `ScenMediaGrow`（`app.at:6234-6241`）`NavTo` 后仅 `GrowRender()` 一次，`render_cap` 从 12 变 24，`thumb_q` 候选只取自当前 `files_view`（24 行以内）；测试断言 `0 < len(q) <= 120` 与 `flow_i1 > 12`（`render_cap=24`）。去重与旧路径清除（`ScenThumbSwitch` 切换后 `q` 内无 `imgs` 路径）有真实覆盖，`schedule_thumb_queue`（`fs_util.at:579`）代码 `while i < n && out.len() < budget` 上限逻辑简单清晰；但 `len(q) <= 120` 在候选本身最多约 24 个时属于宽松非临界断言。列为非阻断观察，修复轮若方便可用更多图像或更大窗口档位（保持 ≤10s）压实 120 预算边界。

### 已披露边界裁定（不单独作为额外阻断的理由与条件）

1. **边界验证语料规模（全序收敛与排除未匹配全选在 500，加载中全选拒绝在 10000，`>5000` 用标量注入）**：
   - Plan §7 AC-03 文本未强制要求全序收敛必须在 10000 上执行；SPEC:296 与 Plan §9 明确披露了「500 全序 `meta_ready=500` vs `os.stat` oracle（匹配数 >12 窗口行且 ≤200）+ 10000 加载中拒绝 + `view_total=5001` 上限标量注入」的分工。500 规模 `EnrichChunk(240)` 单页补齐到 `meta_ready=500` 确实走了真实 `fs_meta_page` 路由和原地三列写回，oracle 在 `--prepare` 体外用 `os.stat` 生成且比较的是完整 `view_indices` 顺序而非抽样行，非平凡；`>5000` 注入只驱动守卫分支已在 SPEC 披露。因此在 F-03 修复后，该语料/注入分工本身可接受，不需为凑 10000 全量 `os.stat` 排序重排而牺牲 ≤10s 硬门。merge/报告中须按此精度描述，不夸大为「万项排序全序已对照 oracle」。
2. **`>480` 属性不做自动后台补齐、未覆盖项 `size_str="--"` 且展示 `is_dir` 暂为 `false`、name 为字典序而非数字段自然序、`fk==0` 不累计 `total_bytes`、`d_path`/`d_ext` 等平行大数组不维护**：
   - 这些点在 SPEC:284-286、README 与 Plan §9 均已明确披露为实现取舍，且代码核对属实（`RefreshView` 用窗口行 `d_name`/`d_isdir` 现算行字段与 `path`，`SelectResults` 用 `npre + d_name[ix]` 生成路径，所以 `d_path` 空内容不影响已验证的 `SelectResults` 与窗口 `path`）。其中 `name` 字典序在目录优先下对 A 语料一致性已由 500 全序 name 快路径和排序缓存测试间接支撑；但 **`is_dir` 在 >480 下标占位 `false` 不仅影响展示，还会影响 `RefreshView` 过滤分类计数与目录优先排序在这些未补齐下标上的正确性**（例如未 `EnrichChunk` 到对应下标前，后半部真实目录会因 `d_isdir=false` 被当作非目录排/滤——此点虽未单独跑 oracle 动态复现，由 `:5426-5430,5528-5537` 直接读 `d_isdir` 可静态确认）。鉴于 SPEC:286 已如实写明「展示 `is_dir` 暂为占位 `false`」并记为待入 AutoOS 债务台账的设计取舍，评审不把它另立为新阻断 F 项，但要求 merge 在 DEBTS 台账中明确写出「未补齐区间 `is_dir=false` 不仅影响展示占位，也会使这些下标在 size/name/type 目录优先分区与文件夹筛选/计数中被视为文件，直到属性补齐并刷新」，不能只在报告里写成纯展示小瑕疵。结合 F-02（UI 根本不会调用 `EnrichChunk` 补齐），这也是 F-02 必须修复或明确产品入口的核心原因。
3. **未使用物理 `SendInput` / 真实像素点击抓帧、Vue `fpack` 轨未测、A2R / Linux ARM64 未出包（既有 `OS108-EXPLORER-A2R-EMITTER-GAPS`）**：
   - ROADMAP 锁屏/空闲规则与本仓先例（`docs/reviews/plan-012.md`、`plan-013.md`）允许在锁屏或用户桌面活跃时不做物理输入注入并记为待测；Plan §6 r2 只指定 `test_large_directory.py` 套件；Vue `fpack` 阻断与 A2R 缺口为既有基线问题。接受为已披露平台/环境边界，merge 在报告与 AutoOS `DEBTS.md` 如实登记（沿用 `EXPLORER-010-VUE` 等既有条目），不计为本次 review 通过项也不单独阻断。
4. **PLAN-011–017 统一 Explorer 回归推迟**：
   - Plan §6 r2、ROADMAP 验证安排明确留待七项全部归档后独立执行一次，不作为本计划复审/合并前置。本次评审遵守该范围未跑其他套件；merge 与后续七项统一验证不得把本轮 `needs_fix` 的套件结果计入统一回归通过。

## 6. AC-04 冷/热 p50/p95 对照、A 基线与口径裁定

### 6.1 逐组冷/热实测表（单位 ms；p50/p95 均为最近秩 `ceil(p*n)` 1 基，评审独立复算完全一致）

说明：
- 「冷/热（判定）」列分别给出 `cold_p50/p95` 和 `hot_p50/p95` 对目标的「达/未达」，与 JSON `targets_met` 布尔一致。
- `nav ms_first_meta` 为 `BenchDerive` 内部先跑一次真实 `.NavTo(pth)` 记录的进程内首屏含元数据耗时（`flow_i9`），只在 `first` 组进入 `targets_met`（键 `nav_first_meta_internal_le_target`），非 `first` 组列出供首屏参考（该列对非 `first` 组不参与 `targets_met`，表中括号留空）。
- 三份来源均为完整原始 JSON（work 存档复制到 `EVID/metrics-from-work.json`，评审 R2/R3 为本次自跑 `review-run-2-metrics.json`/`review-run-3-metrics.json`）。所有 21 行（7 组 × 3 次来源）的 `all_targets_met` 均为 **`false`**，无任何未达目标被标为通过。

| 组（规模/类型） | 来源 | 目标 ms | `nc/nh`（`w`） | 冷 `last_derive_ms` p50/p95（p50/p95 判定） | 热 `last_derive_ms` p50/p95（判定） | 真实 `NavTo` `ms_first_meta`（判定） | p95 减目标：冷 / 热（ms） | `all_targets_met` |
|---|---|---:|---|---|---|---|---|---|
| 500 first | work | 150 | 6/6 (0) | 60/63（达/达） | 6/6（达/达） | 205（未达） | -87.0 / -144.0 | false |
| 500 first | R2 | 150 | 6/6 (0) | 75/112（达/达） | 9/10（达/达） | 219（未达） | -38.0 / -140.0 | false |
| 500 first | R3 | 150 | 6/6 (0) | 114/149（达/达） | 12/13（达/达） | 215（未达） | -1.0 / -137.0 | false |
| 5000 first | work | 400 | 3/3 (0) | 445/460（未达/未达） | 6/6（达/达） | 283（达） | +60.0 / -394.0 | false |
| 5000 first | R2 | 400 | 3/3 (0) | 607/628（未达/未达） | 9/10（达/达） | 322（达） | +228.0 / -390.0 | false |
| 5000 first | R3 | 400 | 3/3 (0) | 1038/1038（未达/未达） | 15/24（达/达） | 276（达） | +638.0 / -376.0 | false |
| 5000 sort | work | 80 | 1/2 (0) | 1281/1281（未达/未达） | 6/6（达/达） | 277 | +1201.0 / -74.0 | false |
| 5000 sort | R2 | 80 | 1/2 (0) | 1965/1965（未达/未达） | 7/13（达/达） | 333 | +1885.0 / -67.0 | false |
| 5000 sort | R3 | 80 | 1/2 (0) | 2479/2479（未达/未达） | 14/14（达/达） | 282 | +2399.0 / -66.0 | false |
| 5000 hidden | work | 80 | 3/3 (0) | 241/251（未达/未达） | 7/8（达/达） | 291 | +171.0 / -72.0 | false |
| 5000 hidden | R2 | 80 | 3/3 (0) | 261/348（未达/未达） | 9/9（达/达） | 296 | +268.0 / -71.0 | false |
| 5000 hidden | R3 | 80 | 3/3 (0) | 582/591（未达/未达） | 14/15（达/达） | 279 | +511.0 / -65.0 | false |
| 5000 filter | work | 80 | 3/3 (0) | 464/474（未达/未达） | 6/7（达/达） | 287 | +394.0 / -73.0 | false |
| 5000 filter | R2 | 80 | 3/3 (0) | 643/821（未达/未达） | 10/13（达/达） | 513 | +741.0 / -67.0 | false |
| 5000 filter | R3 | 80 | 3/3 (0) | 931/1068（未达/未达） | 14/16（达/达） | 321 | +988.0 / -64.0 | false |
| 10000 sort | work | 100 | 1/4 (0) | 3356/3356（未达/未达） | 6/8（达/达） | 376 | +3256.0 / -92.0 | false |
| 10000 sort | R2 | 100 | 1/4 (0) | 3117/3117（未达/未达） | 8/9（达/达） | 366 | +3017.0 / -91.0 | false |
| 10000 sort | R3 | 100 | 1/4 (0) | 3686/3686（未达/未达） | 10/10（达/达） | 448 | +3586.0 / -90.0 | false |
| 10000 filter | work | 100 | 2/3 (0) | 1147/1342（未达/未达） | 10/12（达/达） | 385 | +1242.0 / -88.0 | false |
| 10000 filter | R2 | 100 | 2/3 (0) | 889/993（未达/未达） | 7/7（达/达） | 374 | +893.0 / -93.0 | false |
| 10000 filter | R3 | 100 | 2/3 (0) | 889/993（未达/未达） | 7/7（达/达） | 374 | +893.0 / -93.0 | false |

补充原始样本示例（R2/R3 `cold_raw_ms`/`hot_raw_ms`，全数组已在 JSON 中核对 `len` 等于 `nc`/`nh`）：
- `500 first` 冷 raw 数组：R3 实测 `[60, 66, 114, 129, 132, 149]`（最近秩 1 基第 3 项 p50=114、第 6 项 p95=149，差距 p95-target=-1ms 属临界通过）；R2 实测 `[70, 75, 108, 74, 82, 112]`（p50=75、p95=112），同组冷样本在会话间波动明显。
- 非 `first` 组冷样本波动随外部负载放大显著，例如 `5000 filter` 冷 raw R2 `[821, 643, 588]`（p95=821）、R3 单组 p95=1068（差距 +988ms）；`5000 sort` `nc=1` 各轮 raw 分别为 `[1281]`（work）/`[1965]`（R2）/`[2479]`（R3），R1 曾为 `[2781]`。

### 6.2 A 基线对照与口径/样本数差异裁定

A（PLAN-011，报告 `docs/reports/plan-011.md`，A 当时工具 SHA `13e77f3a…` 与本次 `3b63eeac…` 不同，work 已注明）记录的外部点击到截图帧基线（`A_BASELINE`，`tests/test_large_directory.py:61-72`）：

| A 基线键 | A 外部实测 (ms) | D 对应说明 |
|---|---:|---|
| `cold_500_process_metadata_ms` | 6010.6332 | A 冷进程+元数据外部观察；D `500 first` 的 `cold_ms` 不是同口径（见下），D 真实 `NavTo` `ms_first_meta` 内部为 205–221ms，但外部根 `NavTo` 提交墙钟实测约 2.4–2.8s |
| `nav_500_p50_ms` / `nav_500_p95_ms` | 3735.2897 / 4060.5706 | A 500 外部导航 p50/p95；D 的 `BenchDerive` 未把外部 `NavTo` 墙钟作为 `cold_ms`/`hot_ms` 样本 |
| `sort_500_p50_ms` / `sort_500_p95_ms` | 1255.3309 / 1427.5774 | D `sort` 用例在 5000/10000 上测（A 5000/10000 可达数为 0，无同规模 A 基线），测试 JSON 把 A 500 值列入 `A_baseline_external_ms` 供跨规模参考 |
| `hidden_500_p50_ms` / `hidden_500_p95_ms` | 1336.2946 / 1543.2904 | 同上：D 5000 hidden 与 A 500 hidden 跨规模并列 |
| `filter_500_p50_ms` / `filter_500_p95_ms` | 1294.7518 / 80919.1666 | 同上：A filter p95 高达 80.9s，A 10000 不可达；D 冷 filter p95 仅 464–1068ms（内部派生口径），外部单消息帧提交成本另计 |
| A 5000/8000/8001/10000 可达数 | 0 / 0 / 0 / 0 | D 在 `d_name` 全名可达性上消除了 A 的 8000 截断与不可达（五规模 `d_name` 集合对账三轮全过） |

对 AC-04「按 A 规程分列冷、热 p50/p95…记录每项实测对照和差距，未达项不得标为通过」的独立裁定：

1. **满足的部分**：
   - 冷、热确实分列测量且各自有原始样本与命中证明（冷每次清 `dc_keys` 并断言 `flow_i4 == 0`；热固定键重复并断言 `flow_i6 == nh`；`w=0` 不额外预热，热样本紧跟冷循环末次写入的目标键，是真实派生缓存命中重复）。
   - 分位数计算严格为最近秩 `ceil(p*n)` 1 基（评审独立函数逐组复算零误差）；`targets_met` 四个布尔项与 `first` 组额外 `nav_first_meta_internal_le_target` 的判定逻辑正确，`all_targets_met` 为合取且实测全 `false`，**完全符合「未达项不得标为通过」的硬性要求**。Plan §9、SPEC §1.11（:289-293）、`basis_note` 和 README 对未达项与口径差异的披露诚实、具体，没有发现掩盖失败的行为。
2. **与 A 规程的实质差异（已披露，需 merge/报告按真实口径呈现）**：
   - **计时口径不同**：A 是外部点击→截图帧上界（n=20），D 主样本是 handler 内部 `last_derive_ms`（`RefreshView` 入口到窗口物化结束，不含 `SyncListPhase`/`PANE_SYNC` 尾部镜像与宿主 `package_view` 帧提交外部等待）。内部热命中 6–15ms 不代表用户外部交互在 ~10ms 完成——评审探针实测外部根消息提交墙钟常为秒级（如 `Tick` 2.7–4.1s、`SetSearch` 步可达 7s）。
   - **`first` 组主 `cold_ms` 不是「首屏含元数据」耗时**：`BenchDerive` 先完成 `NavTo`，再把 `d_total` 强制设满 `d_real_total`、固定 `name/asc`，随后 `cold_ms` 测的是清派生缓存后的 `RefreshView` 全量名称排序/物化。因此出现 `500 first` 主 `cold` 60–114ms「达 150」而真实 `NavTo` `ms_first_meta` 205–221ms「未达 150」（测试靠额外把 `nav_first_meta_internal_le_target` 并入 `targets_met` 使 `all_targets_met` 保持 false，这一补救正确且必要）；而 `5000 first` 反过来主 `cold` 未达 400、真实 `ms_first_meta` 276–322ms 达 400。判断 500/5000 首屏含元数据是否达 150/400，**应看 `ms_first_meta` 列**：按该列 500 三次全未达（205/219/215 > 150），5000 三次均达（283/322/276 < 400）。
   - **样本量很小，`nc=1` 时分位数退化为单样本**：`5000 sort` 和 `10000 sort` 的 `nc=1`，`ceil(0.95*1)=1`，p50 与 p95 等于同一个样本值；`5000 filter` 等 `nc=3` 的 p95 也是 max 样本（`ceil(0.95*3)=3`）。这远弱于 A 的 n=20 分位数稳定性。考虑到 60M `InstrSteps` 根 handler 预算、单次全量 AV 归并排序 CPU 秒级、严格 ≤10s 每例硬门，以及 Plan §10 明确授权「D 执行人在 T-01 用 A 的能力证据确定增量读取接口及性能判定环境，明确分位数与冷热适用条件」，评审**接受这是经授权且已披露的测量规程偏离**，不单独以「未完全按 A 外部 n=20 规程」判 `needs_replan`；但要求修复 F-01 时不要靠进一步削减冷样本数来压 10s 墙钟，并在交付报告/ROADMAP 链接报告中显著标明 p95 在 `nc=1/2/3` 下的统计局限。
   - **热定义是「派生缓存命中热」而非「进程热冷启动」**：对 `sort` 组热只测固定 `size/asc` 键命中，不覆盖热进程下切换 `desc` 或新过滤词的冷键成本；SPEC:291-292 已定义此冷/热口径，按披露理解即可。

## 7. 契约文件一致性与其他代码核查汇总

- `src/back/api.at`（相对 `0b3152a` 纯新增 203 行）：
  - `fs_first_batch(path str, req_seq int, meta_limit int) -> FirstBatch`（`POST /api/fs/first-batch`，`api.at:666-720`）、`fs_names_all(path str, req_seq int) -> DirNamesAll`（`POST /api/fs/names-all`，`:530-560`）、`fs_meta_page(path str, cursor int, limit int, req_seq int, batch int) -> MetaPage`（`POST /api/fs/meta-page`，`:585-644`）。
  - 字段声明序与 SPEC:262-264 一致；`meta_limit`/`limit` 后端钳 `1..700`（`:608-610,689-691`）；`fs_meta_page` `cursor<0 || cursor>total` 返回 `bad_range`（`:611-613`）；错误码 `not_found`/`denied`/`not_dir`/`bad_range`/`read` 与 `batch_err_fields` 前端映射（`denied`/`not_found`/`not_dir` 专属文案，其余含 `bad_range` 归 `read` 且详情含「通用」）一致。旧 `impl_list`/`fs_list`/`DirListing` 未改（`impl_list` 在 `api.at:67` 保持原实现）。
  - 一处后端小观察（非阻断）：`fs_names_all`/`fs_first_batch`/`fs_meta_page` 中 `fs.read_dir` 返回 `""` 且 `File.exists(can)` 为真时直接归为 `denied`（空目录 `fs.read_dir` 若返回 `"[]"` 则不受影响，`json.parse` 后 `total=0`；若空目录原生返回 `"[]"` 已验证五规模非空目录正常）。空目录未在本套件单独作为规模用例测试，非本 Plan 规模验收项。
- `src/back/api.ts`（纯新增 68 行）：`FirstBatch`、`DirNamesAll`、`MetaPage` 三个 interface 字段名/类型与 `api.at` 一一对应；`fs_first_batch`/`fs_names_all`/`fs_meta_page` 均为 `method: 'POST'`、URL 分别为 `/api/fs/first-batch`、`/api/fs/names-all`、`/api/fs/meta-page`，`body: JSON.stringify(...)` 键名与 `api.at` 参数名完全一致；`fs_list`/`DirListing`/`DirEntry` 原样保留（`api.ts:11-32`）。注意 `api.ts` 这些函数走外部 HTTP `fetch` 路径，而本评审非 VM `NavTo` 在进程内 `.wait` 调用 `fs_first_batch` 路由；契约本身一致。
- `src/front/components/fs_util.at`：`sort_int_asc`/`sort_int_desc`（`:482,522`）底向上归并、`<=`/`>=` 左稳定、不动原列表返回索引列表 `ci`；外层 `RefreshView` 对 `merged_i` 做稳定目录优先分区，与 Python oracle（先稳定 key 排序再 `[dirs]+[files]`）顺序严格等价。`hidden_name` 改 `starts_with(".")` 与原逻辑等价；`ext_of`/`natural_key` 重写逻辑审查与 name 测试行为相符。
- `DESIGN.md` §4（:170-173）、§5（:191-194）、§6（:233）与 SPEC §1.11 大体准确记录了最终实现参数（`fs_first_batch` 480、`b0` 扫描上限 4000、`render_cap/step=12`、`dc_*` 上限 16、`meta_tag`/`dtot_key` 缓存键），但同样未披露 F-02 的「UI 无推进入口」与 F-03 的「`EnrichChunk`/`Tick` 后 `view_indices` 陈旧」问题；`DESIGN.md:194` 写「元数据补齐后…一次收敛并按 `scroll_anchor_path` 保持焦点路径」，其「元数据补齐后一次收敛」指的是缓存键 `meta_tag` 变化触发下一次 `RefreshView` 重算，不会自动在 `EnrichChunk` 尾部触发全表 `RefreshView`（SPEC:279 已明确尾部不调 `RefreshView`），两处文字连读才完整，建议修复 F-03 时把触发时机写直白。
- Plan 冻结 frontmatter 与任务状态核对：`plan_revision: 2`、`status: execution_done`、`current_step: 4`、`total_steps: 6`，T-01..T-04 `[x]`、T-05/T-06 `[ ]`，`supersedes_spec_components: []`、`new_spec_components: []`、`touched_goals: []`（与本仓前序计划 SD 直接编辑规范文件的做法一致，无 `specs.json` 写入）。本次 `needs_fix` 后 frontmatter 不应置 `reviewed`，建议迁移见 §8。

## 附 A（Round 1 历史结论存档）结论、Plan 状态建议与后续关闭门

> 本节为 Round 1（`6d99e2f`，`needs_fix`）原第 8 节正文原样存档；正文未改动一字，仅改本节标题以避免与下方 Round 2 `## 8.` 重号。当前有效结论见文末 `## 8. 第 2 轮修复后聚焦复验（Round 2）`。

### 8.1 最终裁定

**最终结论：`outcome: needs_fix`**，被审提交严格绑定 `reviewed_commit = 6d99e2f13a4624f4327cc511ee3836e80bd85aac`。PLAN-014 当前**不具备进入 merge 的条件**，不应勾选 T-05、不应置 `status: reviewed`，也不执行本轮归档/pin/推送。

裁定依据汇总（四条阻断相互独立，任一条都足以阻止 `pass`）：
1. **F-01（测试纪律硬门）**：独立亲跑 3 轮完整 `-v` 全部未通过 ≤10s 门（`Ran 35 tests in 193.369s / 183.381s / 213.264s`，`FAILED (failures=6 / 1 / 5)`），4 个不同新用例超 10.000s（最大 11.372301s），多例同时触发 7.0s/8.5s `run_scen` 内部超时；定向 4 例重跑 4/4 再超 10s。`lazy=0`、`owner_fails=0`、`skipped=0`、`cache_ready=true` 虽全部满足，但不能抵消超 10s 硬门。work 的两轮全绿证据（低负载窗口 min 2.175s/max 8.527s）属实保留，但不代表在当前候选与主机常态负载下可重复通过。
2. **F-02（非 VM 真实 UI 加载永不推进）**：`running=false` + 零 UI 调用 `Tick`/`EnrichChunk`/`SetLoadPaused` 导致真实界面 `d_total` 停在 `b0`（实测 8001 停在 387/8001、1.5s 空闲无推进、根 `SelectAll` 被拒），SPEC 所谓「UI 动作驱动」无代码支撑；名称虽一次全入 `d_name`，派生 `view_indices` 与可访问集不覆盖全量。
3. **F-03（加载完成后静默部分全选）**：`Tick`/`EnrichChunk(0)` 不刷新 `view_indices`/`view_total`，在 `EnrichChunk(0)` 置 `load_active=false` 后直接 `SelectAll` 动态实测选中 **120/7734** 个非隐藏匹配项且无任何提示，正式测试靠 `ScenSelectMatch` 内 `SetSearch` 顺带 `RefreshView` 和 `ScenLoad` 直写 `d_total` 漏检。
4. **F-04（跨面板过期回包守卫回退）**：相对基线丢失 `panel_id` 校验，而 `req_seq` 按槽恢复（探针实测 L 与 R `req_seq` 同为 1），在 L `.wait` 挂起期间切到同序号 R 的窗口下旧回包可写入 R 工作上下文而不计 `stale_dropped_total`；并发迟到分支又仅有顺序 `NavTo` 测试。

同时如实肯定已验证成立的成果：后端 `fs_first_batch`/`fs_names_all`/`fs_meta_page` 与 TS 契约一致且旧接口保留；五规模 `d_name` 全量无缺失无重复 `d_trunc=false`；首批 12 行真实元数据与 `ms_first_row`/`ms_first_meta` 内部字段非负；四类错误分类、`RetryLoad` 不伪装空目录与恢复；派生缓存键不含选择与 `render_cap` 使扩窗/勾选零排序零枚举；sort/hide/kind 切换零重枚举；500 全量 size asc/desc/date asc 与独立 `os.stat` oracle 全序一致且保焦点路径；左暂停右隔离在真实根消息探针下成立；顺序 ABA 与缩略图切换队列去重/清旧成立；AC-04 未达项全部诚实标 `false`（`all_targets_met=false`）且最近秩分位数与差距计算准确。

### 8.2 建议的 Plan 状态迁移与 §9 回执（由父代理/共享计划账本执行，本评审员未改 Plan）

- 建议 frontmatter 迁移（沿用 `needs_fix` 仓库惯例，保持成果进度不提前勾任务）：
  - `status: executing`（回到有界修复态）；
  - `plan_revision: 2` 不变（F-01..F-04 属实现与测试预算修复，不改 AC 文本合同）；
  - `current_step: 4` 与 `total_steps: 6` 不变；T-01–T-04 保持 `[x]`（T-05 需要在新冻结候选复审通过后再勾，T-06 仍 `[ ]`）；
  - `updated_at` 由账本负责人按当日更新。
- 建议在 Plan §9 追加以下短回执（相对链接按 `docs/plans/` 位置写 `../reviews/plan-014.md`）：

```text
- 2026-12-23 · stage: review · review_scope: final · PLAN-014 r2 · outcome: needs_fix · status: executing · current_step: 4/6（T-01..T-04 保持完成，T-05/T-06 未勾）· reviewed_commit `6d99e2f13a4624f4327cc511ee3836e80bd85aac`（实现 `a22765f75fe483d628a08a59a883c7dc107ac80f`；`a22765f..6d99e2f` 仅改 Plan 文档）· base `0b3152a91e4352aff3161cf5fb189e30bcf3e291`，进入/收尾 HEAD 与 SHA-256、cache_ready 核验一致，debug 工具 `3b63eeac…7df4b` 未重编、未跑 `--prepare` · 独立复审三轮完整 `python -u -B tests/test_large_directory.py -v` 均未过 ≤10s 门：R1 `Ran 35 in 193.369s` FAILED(failures=6)、3 例超 10s（10.363508/10.225464/10.254229s，均含 8.5s `run_scen` 超时）；R2 `Ran 35 in 183.381s` FAILED(failures=1)，`test_ac01_tail_10000_search_and_select=11.372301s`（功能断言过）；R3（前后 CPU 16%/0%、build 0）`Ran 35 in 213.264s` FAILED(failures=5)，3 例 11.370198/10.431616/10.191684s；三轮 35 例全部 lazy=0、owner_fails=0、skipped=0，cache_ready 前后 true。定向 4 例重跑亦全超 10s（11.380288/10.506619/10.435244/10.613986s）；原始日志与 JSON 全留于仓外 `review-evidence/`（阻断 F-01 按 test-discipline 必须 needs_fix）。另独立发现三项产品/合同阻断：F-02 非 VM `running=false` 且无 UI 调用 `Tick`/`EnrichChunk`/`SetLoadPaused`（SPEC「UI 动作」无绑定，实测 8001 `NavTo` 后 `d_total=387` 空闲不动、UI 下加载永不完成/全选恒拒）；F-03 `Tick`/`EnrichChunk(0)` 不更新 `view_indices`/`view_total`，实测 8001 `EnrichChunk(0)`（`load_active=false`）后直接 `SelectAll` 静默选中 120/7734 项（正式 `ScenSelectMatch` 的 `SetSearch` 顺带 `RefreshView` 漏检）；F-04 非 VM `NavTo` 过期守卫丢掉基线 `panel_id == nav_pid` 仅查 `lp_tok != req_seq`（`app.at:4999`），而 `FocusPane*` 按槽恢复 `req_seq`（探针实测 L/R 均 `req_seq=1`），跨槽同序号在途回包可误写当前面板。并发双挂起 >11s 宿主限制本身作披露边界记录，但不能豁免已证守卫缺陷；AC-04 冷/热口径差异已披露且 7 组 `all_targets_met=false`（复算最近秩分位数无误、未达均标 false；真实 500 `ms_first_meta` 205–219ms 未达 150、5000 `ms_first_meta` 276–322ms 达 400；冷 size sort 大幅超 80/100ms 目标须入报告/DEBTS）。SD-01/SD-02 随 F-02/F-03/F-04 未闭环。next: work 在 `main` 有界修复 F-01..F-04（修复守卫补 `panel_id`、打通真实 UI 可达推进/补齐与完成后派生刷新、保证直接全选 oracle，消除 7/8.5s 内层超时与 10s 预算互挤并留足清理余量，改 `.at` 或预热消息后重新体外 `--prepare` 收敛 lazy=0，顺手处理 N-1/N-2/N-3 文档精度）→ 冻结新候选交独立复审重验 F-02/F-03/F-04 定向探针与三轮/完整 `-v` 35 例 ≤10.000s、0 skip、0 lazy/owner 后，再置 `reviewed` 进入 merge · 详见 [plan-014 终审](../reviews/plan-014.md)。
```

### 8.3 Merge-owned pending closeout gates（本轮 `needs_fix` 下 merge 不得启动；以下为修复后某轮独立 review 给出 `pass` 之后 T-06/merge 才执行的关门清单）

本轮为 `needs_fix`，merge 对当前候选**不承担也不应执行任何归档/推送/pin 动作**。以下清单供修复后复审通过时的 merge 阶段对照执行，其中凡标注「条件」者须以届时最新 `pass` Review 的实际剩余边界为准：

1. **Plan 归档与进度收口（T-06 / AC-06）**：将 `docs/plans/014-large-directories.md` 归档到 `docs/plans/archive/`；frontmatter 更新为归档态（参考 `013-dual-pane.md` 的 `status: archived`、`current_step: 6`、`total_steps: 6`、T-05/T-06 勾选，并在 §9 依次追加 review `pass` 与 merge 回执，记录 `reviewed_commit`、Review 文档提交与最终交付提交）；修正归档后 Plan 内相对链接层级（如 `../ROADMAP.md`/`../DESIGN.md` 在 `archive/` 下需改为 `../../...`）与指向 Review 的链接。
2. **ROADMAP 链接与交付报告**：更新 `docs/ROADMAP.md:14` D 项，链接归档后的 `plans/archive/014-large-directories.md` 与交付报告（Plan §5 还要求在 D 项链接 A 同口径对照报告 `reports/plan-011.md` / D 报告中的 A 对照章节）；撰写 `docs/reports/plan-014.md`（`README.md` 新增段落已链接到 `docs/reports/plan-014.md` 并注「交付后发布」，merge 须补齐该文件或同步修正链接避免死链）。报告须如实写明：AC-04 内部 `last_derive_ms` vs A 外部截图帧、样本量 `nc/nh`（含 `nc=1` p95 单样本局限）及全部未达目标项与差距，不得把 AC-04 写成「性能指标全达标」；写明非 VM 首包全名 + 计数推进/显式补齐的真实机制与修复后的 UI 触发方式；保留 `>480` 元数据、`is_dir` 占位对过滤/排序的影响、name 字典序、`fk==0` 字节合计、`d_path` 数组取舍及并发验证边界。
3. **远端提交核对**：在 Explorer `main` 提交 Review、Plan 状态/报告/归档更新后推送到 `origin/main`（非强推、ff 或普通合并），用 `git ls-remote origin refs/heads/main` 实测远端等于交付提交，并记录 `reviewed_commit`（被审代码/测试/规范 SHA）与后续纯文档提交的区别。当前评审观察时本地引用 `origin/main` 已在 `6d99e2f`，merge 前须重新核对上游是否又有他人提交。
4. **AutoOS 组合指针（pin）与远端一致性**：参考 `013-dual-pane.md` merge 回执的安全做法——本机 `/d/autostack/auto-os` 本地检出可能有其他计划未推送提交，不要擅自 pull/rebase/改动他人工作树；在基于 AutoOS `origin/main` 的独立临时 clone 中把 `apps/auto-explorer` gitlink 更新到已推送并验证的 Explorer 交付提交并推送（ff、非强推），前后运行 `pwsh scripts/check-app-submodules.ps1` 确认 `rc=0` 且输出 `healthy`；推送后用 `git ls-tree origin/main apps/auto-explorer` 与交付提交三方核对一致。同时核对 Plan §9 提到的 AutoOS 本地/远端起点差异已处理清楚，临时 clone 用完清理。
5. **AutoOS `DEBTS.md` 台账登记（不得把未测/未达写成通过）**，至少核对并登记（沿用 `EXPLORER-010-VUE`、`EXPLORER-012-ACE` 等既有条目格式，给复现/补测与关闭条件）：
   - AC-04 未达性能目标清单（以最终候选复审实测为准：500 首屏含元数据 `ms_first_meta` 对 150ms、5000/10000 冷 sort/filter 对 80/100ms 等，含真实口径与样本量说明）；
   - 若修复后并发双挂起乱序回包仍因宿主限制未做外部动态触发，登记「`stale_dropped_total` 外部并发迟到动态触发缺口」及已补的替代守卫/静态证据（前提是新守卫已含 `panel_id`）；
   - 未自动后台补齐的元数据（`size_str="--"`、`is_dir` 占位对排序/过滤的影响及用户如何显式触发补齐）、字典序 name 非数字自然序、`fk==0` 不累计 `total_bytes`、`d_path`/`d_ext`/`d_type`/`d_nkey` 平行数组不维护的边界（若修复轮未消除）；
   - 500 语料全序 oracle 与 `view_total=5001` 标量注入的直接/间接证据等级（若测试未改）；物理 `SendInput`/像素点击未测、Vue `fpack` 既有阻断（`EXPLORER-010-VUE`）、A2R/Linux ARM64 包缺口（`OS108-EXPLORER-A2R-EMITTER-GAPS`）。
6. **清理、缓存与 artifact 留存（retention）**：确认无进程占用后清理临时 work 目录与一次性探针/诊断产物；对保留的正式缓存/证据按 artifact 留存政策在 `D:/autostack/plan-artifacts/.retention/policy.json` 的 `plans` 登记具名条目（参考 `explorer-plan-013` 格式），写明保留子集、原因与关闭条件；大缓存删除前核查无 `auto-ui-tool` 引用，主检出最终保持 `main` 干净且与远端同步（评审探针脚本和证据位于 `review-evidence/`，归档引用其关键结论后由 merge 按留存政策决定去留，不在本 review 中删除）。
7. **PLAN-011–017 全套 Explorer 统一回归**：按 Plan §6 r2 与 ROADMAP 验证安排，留待 PLAN-011–017 七项全部归档后独立执行一次；不作为本计划 merge 的前置，也不得提前标记为已通过。物理 `SendInput` 若届时会话解锁且处空闲环境，可由操作员按 ROADMAP 规则另测（本计划套件当前无该物理用例）。

---

**Review 证据索引（仓外 `D:/autostack/plan-artifacts/plan-014/explorer/review-evidence/`）**：

- 正式运行日志与汇总：`review-run-1.log` / `review-run-1-summary.json`、`review-run-2.log` / `review-run-2-summary.json`、`review-run-3.log` / `review-run-3-summary.json`；三轮逐例墙钟合并 `all-formal-runs-walls.json`；三轮 timings/metrics 快照 `review-run-{1,2,3}-timings.json` 与 `-metrics.json`。
- 定向重跑：`review-targeted-rerun.log` / `review-targeted-rerun-summary.json`。
- 失败会话日志留存副本：`case-log-run3-test_ac02_left_paused_right_nav_search_and_select_isolated.log`、`case-log-run3-test_ac04_10000_filter_cold_hot.log`、`case-log-run3-test_ac01_tail_10000_search_and_select.log`（R1/R2 各用例日志另在 `ART_DIR/case-logs/<test_name>/s0.log`，R3 覆盖了同路径最后一轮——R3 已单独复制上述 3 份，R1/R2 的日志全文证据以 `review-run-1.log`/`review-run-2.log` 完整保存的 `CASE_WALL` 与 traceback 为准，如实说明）。
- 独立探针结果 JSON：`probe-tick-8001.json`（8001 首批、`Tick`×3、`EnrichChunk(0)`、显式 `RefreshView` 及根 `RefreshView` 探针懒编译证据）、`ac05-spotcheck-part2.json`（10000 首窗真实 `size_str` 与 `file-09999.txt` 精确尾部选中、`EnrichChunk(0)` 后 `SelectAll` 120/7734 静默部分全选）、`ac05-dual-interleaved.json`（8 步真实根左右交错 `l_*`/`r_*`/`req_seq` 快照与 `FocusPaneLeft` 探针懒编译行）。
- 机器占用与哈希：`machine-before.json`、`occupancy-after-run3.json`、`cpu-sample-5s.json`、`procs-after-run1.json`、`sha256-before.txt`。
- work 只读对照副本：`timings-from-work.json`、`metrics-from-work.json`（源文件在 `work-evidence/` 未改动）。


## 8. 第 2 轮修复后聚焦复验（Round 2）

- 复验身份：与 Round 1 同一独立终审子代理（两轮均未参与本计划设计与实现，修复由 work 方实施；本轮未改任何代码/测试/规范/Plan，未执行任何改变 git 状态的命令，仓库内唯一写入仍为本文档）。沿用 `test-discipline.md` 与 Round 1 标准，门槛未降低（≤10.000s 精确硬门、`lazy_compiles=0`、`owner_fails=0`、`skipped=0`、`cache_ready` 源绑定）。
- 冻结基线与提交链：进入时 `HEAD=993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3`，分支 `main`，`git status --short` 与 `git diff` 均为空；本地引用 `origin/main` 同为 `993b9fe`。`impl_fix` = `878ceed801f00d0bef8cd767757549aaafb1c09a`；实测 `git diff --name-only 878ceed801f00d0bef8cd767757549aaafb1c09a 993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3` 仅输出 `docs/plans/014-large-directories.md`。`6d99e2f..993b9fe` 共 4 个提交：`3688c25`（Round 1 Review 文档）、`b31a908`（Plan `needs_fix` 回执）、`878ceed`（有界修复实现）、`993b9fe`（Plan 修复完成回执）。原始基线 `0b3152a91e4352aff3161cf5fb189e30bcf3e291`，Round 1 被审 `6d99e2f13a4624f4327cc511ee3836e80bd85aac`。
- 跑前、三轮默认套件、无亲和诊断轮与全部探针结束后均实测 `HEAD=993b9fe...` 不变，源码/测试文件与工具 SHA-256 与顶部 Round 2 表完全一致；写入本文档前 `git status --short` 与 `git diff` 均为空，写入后仅 `M docs/reviews/plan-014.md` 保持未提交。

### 8.1 环境、机器占用、有界等待与缓存/准备核验

- 工具：`D:/autostack/auto-ui/target/debug/auto-ui-tool.exe`（debug）SHA-256 实测 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`，两轮均未重编、未触发任何 `--release`/Cargo/rustc 构建。源码文件 SHA-256 见顶部 Round 2 列（`app.at` `5660ceed…`、`api.at` `9b3e2681…`（未变）、`fs_util.at` `8165ce1c…`、`test_large_directory.py` `c424aaf6…`）。
- 缓存与准备：本轮**未重跑 `--prepare`**，未删除或清理 `formal/formal-main-cache`，未运行 `verify_warm_v8.py` 或 `supplement_warm.py`。所有正式轮与所有独立探针前后调用 `cache_ready(APP_ENTRY, CACHE_DIR)` **均为 `True`**。`ART_DIR/prepare_receipt.json` 实测：`prepare_wall_s=752.984`、`warmed_messages=39`、`cache_ready=true`、`converged_lazy_zero=true`、`boundary_unreadable_verified=true`、`tool_sha256=3b63eeac…7df4b`、`occupancy_waits_60s_slices=0`；`passes` 第 1 趟 `lazy=39, owner_fail_lines=0, wall_s=700.135`，第 2 趟 `lazy=0, owner_fail_lines=0, wall_s=42.325`。直接检索 `warm-pass-2-log.txt` 确认 `ScenSelectAllDump`、`NavTo`、`Tick`、`SortBySize`、`SortByDate`、`DiagDump`、`SelectAll`、`SetSearch`、`EnrichChunk` 均为 `CACHE-HIT`（这也是本轮自写探针全部保持 `lazy_compiles=0` 的原因）。
- CPU 拓扑与亲和性机制（供 §8.5 裁定）：只读 `Win32_Processor` 实测本机为 **14 物理核 / 20 逻辑处理器**（VMware 客户机非对称 vCPU 拓扑）。测试 `McpAce.start`（`tests/test_large_directory.py:281-288`）对 `self.proc`（本测试自己派生的子 `auto-ui-tool` 进程）调用 `SetProcessAffinityMask` 设为默认掩码 `0xF0`（逻辑处理器 4–7，共 4 个逻辑处理器；若失败直接抛错）。默认三轮 `SetProcessAffinityMask` 全部成功。

机器占用与有界等待记录（只读 PowerShell 快照；所有等待与测试墙钟分开计时，未杀任何他方进程）：

| 时点 | 时间戳（2026-12-23 +08:00） | CPU LoadPercentage | cargo/rustc/link/nextest 进程 | `auto-ui-tool.exe` 数 | 记录文件（均在 `R2DIR`） |
|---|---|---:|---:|---:|---|
| Round 2 进入初始 | 16:35:20.57 | 12% | 0 | 2 | `machine-before.json`（FreeMem 9130 MB） |
| 默认 F1 占用门起点后第 1 个 10s 片 | 16:37:44.17 | 23% | 2（`rustc.exe` ×2） | 2 | `r2-full-1-summary.json` `occupancy_wait_slices` |
| 默认 F1 占用门第 6 个片（累计 60.0s） | 16:38:42.73 | 18% | 2（`rustc.exe` ×2） | 2 | 6 片各 10.0s（末片 9.998s），CPU 各片 23/16/14/15/21/18%，build 数 6 片均 2 |
| 默认 F1 实际开测前 / 结束后 | 16:38:44.44 / 16:40:49.43 | 15% / 9% | 2 / 0（结束时 2 个 `rustc` 已退出） | 2 / 2 | `occupancy_before` / `occupancy_after` |
| 默认 F2 开测前 / 结束后 | 16:41:30.73 / 16:43:35.12 | 14% / 18% | 0 / 0 | 2 / 2 | `r2-full-2-summary.json`（占用等待 0s） |
| 无亲和诊断轮开测前 / 结束后 | 16:43:43.60 / 16:46:19.27 | 19% / 10% | 0 / 2（结束时新增 `rustc.exe` ×2） | 2 / 2 | `r2-diag-noaffinity-summary.json`（占用等待 0s） |
| 默认 F3 占用门等待 1 个 10s 片后 | 16:46:47.63 | 1% | 0（开测前初查 build>0，单片后归零释放） | 2 | `r2-full-3-summary.json`（累计有界等待 10.0s） |
| 默认 F3 开测前 / 结束后 | 16:46:49.31 / 16:48:53.99 | 3% / 13% | 0 / 0 | 2 / 2 | `r2-full-3-summary.json` |
| 全部收尾后快照 | 16:56:31.16 | 32% | 0 | 2 | `occupancy-final.json`：2 个工具均为 `D:\autostack\.wt\edit-035\` 外部实例；无任何本评审孤儿进程 |

说明：按 test-discipline 占用规则做了 ≤60s 切片有界等待（每片 10s，单次总等待 ≤60s），未因他方 `rustc` 不退出而无限等待或杀进程。默认 F1 在等满 60.0s 后仍有 2 个外部 `rustc.exe` 的情况下开测，**36 例仍全部 ≤5.77s 且 `OK`**，说明 F-01 修复后的裕量不依赖「零外部编译」的理想真空条件。所有 `auto-ui-tool.exe` 快照计数恒为 2 个外部 worktree 进程，评审探针均在 `try/finally` 调用 `mc.close()` 并核实进程退出。

正式 JSON 处理与完整性：每轮自跑前把 `formal/test_large_directory_timings.json` 与 `test_large_directory_metrics.json` 移入 `R2DIR/pre-run-aside-<tag>/`（首次运行前的工作原件已备份到 `R2DIR/formal-json-pre-r2-backup/`，未删除），使套件 `tearDownModule` 每轮只写本轮数据；每轮结束立即复制为 `R2DIR/<tag>-timings.json` 与 `<tag>-metrics.json`。三轮默认运行均为纯 **36 个键**，已逐键与日志 `CASE_WALL` 正则搜索（非 `startswith`，共 36 条）核对 `wall_s`（6 位小数）、`lazy_compiles`、`owner_fails`、`ok_before_budget`、`le_10s` 完全一致，且 36 个方法名与 `unittest.defaultTestLoader` 加载集合完全相等。三轮默认 `METRICS` 均含全部 13 个预期键（7 个 AC-04 组 + 5 个规模 + `paced_first_batch`）；无亲和诊断轮因 1 个 AC-04 用例在写 `METRICS` 前超时，该轮 `METRICS` 为 12 个键（如实记录，不补造缺失键）。

### 8.2 本次评审亲自执行的命令与次数

1. **默认配置完整正式套件（正式判定依据）共 3 次**：通过 `R2DIR/run_formal_r2.py <tag>` 在 `cwd=D:/autostack/auto-explorer` 以 `python -B tests/test_large_directory.py -v`（子进程 argv `[sys.executable, "-B", "tests/test_large_directory.py", "-v"]`）亲跑 3 次，标签依次为 `r2-full-1`、`r2-full-2`、`r2-full-3`。**3/3 全部 `rc=0`、`OK`、36 通过、0 fail/0 error/0 skip**；全部 108 次用例执行 `lazy_compiles=0`、`owner_fails=0`、`ok_before_budget=True`、`skipped=False`、精确 `wall_s <= 10.0`（三轮各自 max 分别为 5.768548s、5.811640s、5.991299s）。
2. **无 CPU 亲和性诊断完整套件（标签明确的诊断对照，不替代默认正式判定）共 1 次**：`run_formal_r2.py r2-diag-noaffinity '{"PLAN014_CPU_AFFINITY_MASK":"0"}'`（命令同为 `python -B tests/test_large_directory.py -v`，仅环境变量将亲和性掩码设为 0 关闭固定）。结果 `rc=1`，`Ran 36 tests in 153.751s`、`FAILED (failures=1)`：36/36 用例墙钟仍全部 ≤10s（max 9.507459s），35/36 功能断言通过，唯一失败为 `test_ac04_10000_sort_cold_hot` 内层 `BenchDerive` 等待超时（`timeout 7.730522099975497s waiting BenchDerive commit`，发生在开测前 CPU 19%/build 0、结束时出现 2 个外部 `rustc.exe` 的外部编译窗口）。完整保留日志/JSON 并计入占用证据，绝不隐藏。
3. **独立自写探针（全部在 `R2DIR/`，不改产品/测试/正式缓存）**：
   - `probe_r2_closure.py`（最终一次完整成功执行，结果 `closure-probes.json`，墙钟 40.875s）：4 个独立会话验证 F-02（8001 自然定时推进/自动停表/全选）与 F-03（8001 `EnrichChunk(0)` 反例与精确全选）、F-04（双守卫/面板 ID/左暂停下右侧搜索隔离）与 `packed_dir_size_sort`（负哨兵键、≤510 快路径、>510/epoch 回退 oracle）。**4 个探针会话全部 `lazy_compiles=0`、`owner_fails=0`、`cache_ready` true**。该脚本前几次调试运行曾因探针脚本自身失误提前失败（①谓词要求 `meta_ready>=12` 却漏在 `mc.state([...])` 字段列表里放入 `"meta_ready"`；②误以为自然 `running=false` 初值下 boot 定时器会自走而等待 `booted=true`——经静态与 `diag_boot_and_natural.py` 核实初始 `running=false` 时定时器确实不自走，`NavTo` 自身置 `booted=true` 完成初始化）。上述调试失败均为探针脚本自身缺陷而非被测产品失败，相关 JSON/日志保留于 `R2DIR/`（`probe1-standalone-*.json`、`diag-*.json/log`），结论只引用收敛成功的最终运行与诊断实测轨迹。
   - 补充状态轨迹诊断：`diag_natural_8001.py`（`diag-natural-8001.json`，5.988s 完成 8001 自然定时）与 `diag_boot_and_natural.py`（`diag-boot-and-natural.json`，含前 4s `running=false` 自然空闲无 `Tick` 轨迹 + `NavTo` 后 4 次自然 `Tick` 至 8001 在 5.713s 完成，均 `lazy=0`/`owner=0`）。两者均在无人为超时打断的情况下证实 8001 自然定时行为。
   - 纯 Python 模型核对（不启动进程、不改仓内文件）：对 `packed_dir_size_sort` 做逐行 Python 移植并与原 `sort_int_asc/desc` 归并 + 目录优先分区 reference 做 20,000 组随机对拍（含非连续打乱 `orig_idxs` 排列、键 `-1/0..510/511/512/1000`、大量平局、`n=0/1` 边界；其中 `fast_cases=12,492` 组走快路径，**0 差异**；其余 7,508 组正确走回退判定；`n=60001` 早返回 `ok=0` 验证通过）。
- 范围纪律：只运行了本计划 `tests/test_large_directory.py`（默认全量 3 次、同套件环境诊断 1 次）与仓外自写探针；未运行其他计划套件或 PLAN-011–017 统一回归，未用物理 `SendInput`。

### 8.3 模块/套件与阶段耗时表（test-discipline 格式）

| 阶段 / 测试模块与实际范围 | 结果计数（执行/通过/失败/skip） | 准备/构建(s) | 发现(s) | 测试(s) | 清理(s) | 总墙钟(s) |
|---|---|---|---|---|---|---|
| 默认正式 F1：`python -B tests/test_large_directory.py -v`（HEAD `993b9fe`，默认亲和性 `0xF0`） | 执行 36 / 通过 36 / 失败 0 / skip 0 | 未单独拆出（复用 work 已收敛缓存，本轮未跑 `--prepare`；前置 `cache_ready` 检查未单独计时；占用门有界等待 **60.0s 另计**） | 未单独拆出（与启动/import/teardown 合计在 unittest 与外层残余 0.202s 内） | 123.039（unittest `Ran 36 tests in 123.039s`） | 未单独拆出（每例 LIFO 清理已含在各例 `wall_s` 内；模块 `tearDownModule` 未单独拆时） | 123.241（测试子进程外层墙钟；不含 60.0s 占用等待） |
| 默认正式 F2：同命令、同默认配置 | 执行 36 / 通过 36 / 失败 0 / skip 0 | 未单独拆出（占用门等待 0s） | 未单独拆出（残余 0.199s 内合计） | 122.492 | 未单独拆出 | 122.691 |
| 默认正式 F3：同命令、同默认配置 | 执行 36 / 通过 36 / 失败 0 / skip 0 | 未单独拆出（占用门有界等待 **10.0s 另计**） | 未单独拆出（残余 0.179s 内合计） | 122.819 | 未单独拆出 | 122.998（不含 10.0s 占用等待） |
| 无亲和诊断轮：`PLAN014_CPU_AFFINITY_MASK=0 python -B tests/test_large_directory.py -v`（诊断对照） | 执行 36 / 通过 35 / 失败 1（`10000_sort` 内层超时；36/36 仍 ≤10s）/ skip 0 | 未单独拆出（占用门等待 0s） | 未单独拆出（残余 0.192s 内合计） | 153.751 | 未单独拆出 | 153.943 |
| 体外预热（复用证据，本轮未执行 `--prepare`） | `warmed_messages=39`，末趟 lazy=0/owner=0 | work 本轮预热 `prepare_wall_s=752.984`（pass 1 700.135 + pass 2 42.325 之和与其余准备开销合计） | 不适用（非测试发现） | 预热本身非测试用例 | 未单独拆出 | 752.984（work 回执，非本次评审会话执行） |
| 独立自写探针 `probe_r2_closure.py`（非正式测试用例，不计 ≤10s 门） | 4 个探针会话全部断言通过、`lazy=0`、`owner_fails=0` | 未单独拆出（复用预热缓存） | 未单独拆出 | 未单独拆出（各步/各段实测时间已逐项记入 JSON） | 各会话 `finally: mc.close()`（未单独拆时） | 脚本总墙钟 40.875（含自然定时器推进与多次根消息帧提交；不冒称单例 10s 门成绩） |

### 8.4 全部 36 例逐例精确计时（每次完整运行一张表；数值取自本轮 `TIMINGS` JSON 并与 `CASE_WALL` 逐值核对一致）

三轮默认运行所有 36 例均为 `结果=通过`、`ok_before_budget=true`、`≤10s=是`；无亲和诊断轮仅 `test_ac04_10000_sort_cold_hot` 一行功能失败（`wall_s=9.507459s` 仍 ≤10s），其余 35 行通过。

#### 默认正式 F1（`r2-full-1`，`Ran 36 tests in 123.039s`，`OK`，min/median/max = 2.079572 / 3.185231 / 5.768548s）
| 用例方法 | wall_s | lazy_compiles | owner_fails | ok_before_budget | ≤10s | 结果 |
|---|---:|---:|---:|---|---|---|
| `test_ac03_filter_and_select_derived_cache_hit` | 3.674427 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_grow_and_toggle_zero_sort_filter_enum` | 3.573914 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_media_queue_dedup_budget_and_stale_drop` | 2.481170 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_select_all_cap_5000_refusal` | 2.079572 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_select_all_excludes_unmatched_and_cap_kept` | 4.459595 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_select_blocks_partial_loading_and_header_toggle` | 4.252814 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_sort_hide_zero_reenum` | 2.649365 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_type_sort_small_no_reenum` | 2.756190 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_late_aba_batches_zero_cross_write` | 3.041964 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_latest_navigation_wins_no_cross_write` | 2.870806 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_left_paused_right_nav_and_select_isolated` | 3.007185 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_paused_left_resume_progress_and_no_cross_write` | 3.929132 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_repeated_switching_reclaims_tasks` | 3.321251 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_thumb_queue_stale_drop_on_switch` | 2.569587 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_denied_and_retry` | 2.262170 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_not_dir_classified` | 2.175595 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_notfound_retry_and_recover` | 3.046112 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_unknown_cursor_read_classified` | 3.049211 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_first_batch_before_slow_enum_and_paced_control` | 4.237024 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_timer_progress_and_full_select_all_after_load` | 4.259116 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_10000_filter_cold_hot` | 5.222599 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_10000_sort_cold_hot` | 5.768548 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_filter_cold_hot` | 4.523118 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_first_cold_hot` | 4.473319 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_hidden_cold_hot` | 4.122781 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_sort_cold_hot` | 4.093662 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_500_first_cold_hot` | 3.015704 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_10000_complete_unique_tail` | 3.548362 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_5000_complete_unique_tail` | 2.940897 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_500_complete_unique_tail` | 2.490109 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_8000_complete_unique_tail` | 3.347457 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_8001_complete_unique_tail` | 3.339808 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_tail_10000_search_and_select` | 4.414623 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_date_order_converges_after_meta_focus_kept` | 2.701528 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_size_desc_full_order_focus_kept` | 2.632533 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_size_order_converges_after_meta_focus_kept` | 2.679308 | 0 | 0 | true | 是 | 通过 |

#### 默认正式 F2（`r2-full-2`，`Ran 36 tests in 122.492s`，`OK`，min/median/max = 2.000231 / 3.079826 / 5.811640s）
| 用例方法 | wall_s | lazy_compiles | owner_fails | ok_before_budget | ≤10s | 结果 |
|---|---:|---:|---:|---|---|---|
| `test_ac03_filter_and_select_derived_cache_hit` | 2.606148 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_grow_and_toggle_zero_sort_filter_enum` | 3.473534 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_media_queue_dedup_budget_and_stale_drop` | 2.389026 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_select_all_cap_5000_refusal` | 2.000231 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_select_all_excludes_unmatched_and_cap_kept` | 4.372727 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_select_blocks_partial_loading_and_header_toggle` | 4.150371 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_sort_hide_zero_reenum` | 2.642553 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_type_sort_small_no_reenum` | 2.847508 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_late_aba_batches_zero_cross_write` | 2.900534 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_latest_navigation_wins_no_cross_write` | 2.884133 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_left_paused_right_nav_and_select_isolated` | 2.958650 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_paused_left_resume_progress_and_no_cross_write` | 3.927594 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_repeated_switching_reclaims_tasks` | 3.326301 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_thumb_queue_stale_drop_on_switch` | 2.624960 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_denied_and_retry` | 2.291431 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_not_dir_classified` | 2.238019 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_notfound_retry_and_recover` | 3.091483 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_unknown_cursor_read_classified` | 3.068169 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_first_batch_before_slow_enum_and_paced_control` | 4.277176 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_timer_progress_and_full_select_all_after_load` | 4.363877 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_10000_filter_cold_hot` | 5.363107 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_10000_sort_cold_hot` | 5.811640 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_filter_cold_hot` | 4.608605 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_first_cold_hot` | 4.533280 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_hidden_cold_hot` | 4.244142 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_sort_cold_hot` | 4.160152 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_500_first_cold_hot` | 3.010377 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_10000_complete_unique_tail` | 3.574584 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_5000_complete_unique_tail` | 2.922944 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_500_complete_unique_tail` | 2.466041 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_8000_complete_unique_tail` | 3.414279 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_8001_complete_unique_tail` | 3.442337 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_tail_10000_search_and_select` | 4.550308 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_date_order_converges_after_meta_focus_kept` | 2.695231 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_size_desc_full_order_focus_kept` | 2.610364 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_size_order_converges_after_meta_focus_kept` | 2.623256 | 0 | 0 | true | 是 | 通过 |

#### 默认正式 F3（`r2-full-3`，`Ran 36 tests in 122.819s`，`OK`，min/median/max = 2.032503 / 3.0591965 / 5.991299s）
| 用例方法 | wall_s | lazy_compiles | owner_fails | ok_before_budget | ≤10s | 结果 |
|---|---:|---:|---:|---|---|---|
| `test_ac03_filter_and_select_derived_cache_hit` | 2.719067 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_grow_and_toggle_zero_sort_filter_enum` | 3.513603 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_media_queue_dedup_budget_and_stale_drop` | 2.460425 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_select_all_cap_5000_refusal` | 2.032503 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_select_all_excludes_unmatched_and_cap_kept` | 4.377712 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_select_blocks_partial_loading_and_header_toggle` | 4.050886 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_sort_hide_zero_reenum` | 2.593099 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_type_sort_small_no_reenum` | 2.695461 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_late_aba_batches_zero_cross_write` | 2.904096 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_latest_navigation_wins_no_cross_write` | 2.907456 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_left_paused_right_nav_and_select_isolated` | 2.943430 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_paused_left_resume_progress_and_no_cross_write` | 3.936261 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_repeated_switching_reclaims_tasks` | 3.334918 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_thumb_queue_stale_drop_on_switch` | 2.583168 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_denied_and_retry` | 2.390539 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_not_dir_classified` | 2.233937 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_notfound_retry_and_recover` | 3.092712 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_unknown_cursor_read_classified` | 3.025681 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_first_batch_before_slow_enum_and_paced_control` | 4.223757 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_timer_progress_and_full_select_all_after_load` | 4.243066 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_10000_filter_cold_hot` | 5.330438 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_10000_sort_cold_hot` | 5.991299 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_filter_cold_hot` | 4.775532 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_first_cold_hot` | 4.583709 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_hidden_cold_hot` | 4.162257 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_sort_cold_hot` | 4.223308 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_500_first_cold_hot` | 2.978278 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_10000_complete_unique_tail` | 3.623008 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_5000_complete_unique_tail` | 3.008991 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_500_complete_unique_tail` | 2.454509 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_8000_complete_unique_tail` | 3.299955 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_8001_complete_unique_tail` | 3.330865 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_tail_10000_search_and_select` | 4.652973 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_date_order_converges_after_meta_focus_kept` | 2.744073 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_size_desc_full_order_focus_kept` | 2.654760 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_size_order_converges_after_meta_focus_kept` | 2.716296 | 0 | 0 | true | 是 | 通过 |

#### 无 CPU 亲和性诊断轮（`r2-diag-noaffinity`，`PLAN014_CPU_AFFINITY_MASK=0`，`Ran 36 tests in 153.751s`，`FAILED (failures=1)`，min/median/max = 2.163078 / 3.268648 / 9.507459s；明确标记为诊断对照，不计入默认 3 轮通过）
| 用例方法 | wall_s | lazy_compiles | owner_fails | ok_before_budget | ≤10s | 结果 |
|---|---:|---:|---:|---|---|---|
| `test_ac03_filter_and_select_derived_cache_hit` | 2.982735 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_grow_and_toggle_zero_sort_filter_enum` | 6.244186 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_media_queue_dedup_budget_and_stale_drop` | 2.908266 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_select_all_cap_5000_refusal` | 2.532466 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_select_all_excludes_unmatched_and_cap_kept` | 7.007405 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_select_blocks_partial_loading_and_header_toggle` | 6.853453 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_sort_hide_zero_reenum` | 2.820030 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_type_sort_small_no_reenum` | 3.164983 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_late_aba_batches_zero_cross_write` | 3.265395 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_latest_navigation_wins_no_cross_write` | 3.527495 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_left_paused_right_nav_and_select_isolated` | 3.030209 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_paused_left_resume_progress_and_no_cross_write` | 5.180197 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_repeated_switching_reclaims_tasks` | 3.271901 | 0 | 0 | true | 是 | 通过 |
| `test_ac02_thumb_queue_stale_drop_on_switch` | 2.517855 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_denied_and_retry` | 2.231431 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_not_dir_classified` | 2.163078 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_notfound_retry_and_recover` | 2.979074 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_error_unknown_cursor_read_classified` | 2.995818 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_first_batch_before_slow_enum_and_paced_control` | 5.283862 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_timer_progress_and_full_select_all_after_load` | 5.065220 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_10000_filter_cold_hot` | 8.478816 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_10000_sort_cold_hot` | 9.507459 | 0 | 0 | false | 是 | 功能断言失败（内层 `BenchDerive` 超时） |
| `test_ac04_5000_filter_cold_hot` | 6.638919 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_first_cold_hot` | 6.186591 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_hidden_cold_hot` | 5.264052 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_5000_sort_cold_hot` | 6.048487 | 0 | 0 | true | 是 | 通过 |
| `test_ac04_500_first_cold_hot` | 3.065432 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_10000_complete_unique_tail` | 5.077083 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_5000_complete_unique_tail` | 3.072907 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_500_complete_unique_tail` | 2.505420 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_8000_complete_unique_tail` | 3.643864 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_scale_8001_complete_unique_tail` | 3.490615 | 0 | 0 | true | 是 | 通过 |
| `test_ac01_tail_10000_search_and_select` | 6.757198 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_date_order_converges_after_meta_focus_kept` | 2.701121 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_size_desc_full_order_focus_kept` | 2.601571 | 0 | 0 | true | 是 | 通过 |
| `test_ac03_size_order_converges_after_meta_focus_kept` | 2.662442 | 0 | 0 | true | 是 | 通过 |

### 8.5 F-01..F-04 逐项独立 closure 证据

#### F-01（Round 1 阻断：单例墙钟与内层超时叠加 >10s）——**已闭环（closure 通过）**
- 机制核查（代码静态）：
  - `McpAce.wait_until`（`tests/test_large_directory.py:377-381`）统一按 `mc._case_t0`（`make_session` 中设为 `setUp` 的 `self._t0`，`:935`）封顶 `min(timeout, max(0.5, 9.4 - elapsed))`；内层超时不再自由膨胀到 8.5s 之后无限叠加。
  - `run_scen`（`:554-567`）在 handler 执行期只轮询单标量 `diag_seq`（`interval=0.03`），确认提交后一次性读取 `SCEN_STATE_FIELDS` 与 `diag_str1`——消除了每 30ms 重读上一条 ~150KB `diag_str1` 的重复序列化/RPC 负载，方向合理（R1 的超时诊断日志正是 `autoui_state` 携带大字符串轮询时内层 8.5s 超时）。
  - 测试 `.py` 死代码清理属实：重复 `dump_all` 现只保留 1 份，`pump_tick`/`wait_pump`/`run_direct_ac04`/`AC04_FIELDS` 与 `PerfProbe` 均已删除（`app.at` 与 `prepare_caches` 中亦无 `PerfProbe`）。预算门 `_budget_gate`（LIFO 清理后执行）、`lazy`/`owner` 统计、`cache_ready` setUp 断言均无削弱。
- 实测 closure：
  - 本人亲跑 3 轮默认完整 `python -B tests/test_large_directory.py -v` 全部 `Ran 36 tests`、`OK`（0 fail/0 error/0 skip）。**36/36 键与 `CASE_WALL` 精确一致**，每轮全部 `lazy_compiles=0`、`owner_fails=0`、`ok_before_budget=True`、`le_10s=True`、`skipped=False`。
  - 三轮墙钟：F1 min/median/max = **2.079572 / 3.185231 / 5.768548s**，F2 = **2.000231 / 3.079826 / 5.811640s**，F3 = **2.032503 / 3.0591965 / 5.991299s**；合并 108 次执行最大 **5.991299s**，距 10.000s 硬门有 >4.0s 真实裕量（R1 为 10.225–11.372s 多次超限）。F1 更是在开测前仍有 2 个外部 `rustc.exe` 的负载窗口下达到 max 5.769s。
  - 无亲和诊断轮也有 36/36 `wall_s <= 10.0`（max 9.507459s）、`lazy=0`/`owner=0`/skip 0；唯一失败是该轮的 `BenchDerive` 内层提交超时（7.73s 动态封顶等待到期）而非超 10s 预算。默认 3 轮稳定全绿且裕量充足，F-01 的测试纪律阻断解除。work 保留其修复过程中的 `repair-run-1..3`/`final-run-1..3` 失败轮记录（Plan §9:129-137），本次复审也不删除自身无亲和诊断失败记录。

#### F-02（Round 1 阻断：非 VM `running=false` 恒定关闭定时器、无推进入口）——**已闭环（closure 通过）**
- 宿主机制独立核实（只读源码，未改框架）：
  - `auto-lang` `crates/core/src/source/cst/project.rs:7643-7700` `admit_legacy_interval_tick`：当组件存在无参 `.Tick` handler 与 `var interval int = <正整数字面量>` 时合成 `role="timer", name="Tick", num=Some(ms)`；若存在 `bool` 字段 `running`，生成条件表达式 `self.running` 作为成员 `value`（即定时器启用条件）。`app.at` 现为 `var interval int = 250`（`app.at:265`）、`var running bool = false`（`:266`），故合成 250ms `Tick` 定时器且 `timer_enabled` 绑定 `running`。
  - `auto-ui` `live.rs:410-416` 每帧通过 `session.timer_enabled(index, &limits)` 读取 `timer_enabled`；`ace_package_bridge.rs:1037-1058` `dispatch_due_timer` 在 `!frame.timer_enabled[timer]` 时不派发并顺延 deadline，在 `http_work` 在途时跳过（防在途 HTTP 重叠），启用后才按到期触发。外层桌面 `BridgeTick` 步进周期在 Windows 生产环境默认 **20ms**（`ace_node_desktop.rs:8814-8817` `tick_interval_override_ms().unwrap_or(20)`），`AUTO_UI_TICK_INTERVAL_MS` 仅作宿主步进周期覆盖。因此产品正常运行（环境变量未设）下，`running=true` 会真实驱动每 250ms 一次的根 `Tick`。
- 应用侧门控与代码一致性：
  - 非 VM `NavTo` 首批成功尾部写 `.running = .load_active`（`app.at:5077`）；非 VM `Tick` 每次 `d_total = min(d_total + 2000, ntot)`、`enum_calls` 不变、零 `.wait`，末片置 `load_active=false` 后 `.running = (.load_active && !.load_paused)` 自动停表（`:3196-3212`）。
  - `SetLoadPaused` 写 `.running = (.load_active && !.load_paused)`（`:6431-6435`）；`EnrichChunk` 入口挂起前 `.running=false`（`:6468`），在过期丢弃返回（`:6484`）与正常结束（`:6592`）均恢复 `.running = (.load_active && !.load_paused)`（探针静态核对恢复语句在 `EnrichChunk` 体内出现 2 次）。`BenchDerive` 在循环前已置 `load_active=false`/`running=false`（`:6365` 一带），测量循环不受后台推进干扰。`NavTo` 错误分支 `!fb.ok` 仍置 `running=false`（SPEC:272 一致）。
  - 预填数组由常量 10000 项 JSON 改为按 `total_n` 循环 `push`（`:5026-5043`，前置已清空三列数组）——长度精确等于 `total_n`（R1 常量 10000 项在小于 10000 目录里长度会超过 `total_n` 的问题也一并改善），SPEC/DESIGN/README/spark §3 均已同步此实现与 `≤2000` 步长、`running` 门控。
- 独立动态证据（不依赖正式测试自身断言）：
  - 自写探针 `probe_r2_closure.py` 会话 1（`tick_ms="60"`，`lazy=0`/`owner=0`）在 **8001**（R1 卡死在 `d_total=387` 的规模）实测：真实根 `NavTo` 首批 `d_total=387`、`d_real_total=8001`、`meta_ready=480`、`view_total=120`、`running=true`、`load_active=true`、`ms_first_row=ms_first_meta=467ms`、`ms_enum_done=-1`（外部首包提交墙钟 1.797s）；之后**不发任何手动 `Tick`/`EnrichChunk`**，靠自然定时器 `tick_count` 从 0 增至 **4**（净增 4 次自然 `Tick`，与步长 +2000 序列 387→2387→4387→6387→8001 完全对应）完成 `d_total=8001`、`load_active=false`、`running=false`，`ms_enum_done=4830ms`（内部时钟）；自然完成段外部墙钟 4.447s。
  - **自动停表/任务静止验证**：完成后空闲 1.0s，`tick_count` 保持 4 不变、`running` 保持 `false`、`d_total` 保持 8001（`timer_stopped_on_idle=true`）——证明末片后定时器真正停表、无后台持续抢占，也补上了 R1 `running` 假设改变后的任务静止证据。补充诊断 `diag_natural_8001.py`（`ms_enum_done=4595ms`）与 `diag_boot_and_natural.py`（`ms_enum_done=4489ms`）独立复现同一轨迹。
  - 完成后真实全选（同一会话）：未过滤 `SelectAll` 触发视图刷新至 `view_total=7734` 后按 5000 上限拒绝（`sel_count=0`、toast `结果超过 5000 项，请先缩小范围`）；随后真实根 `SetSearch("file-01")` + `SelectAll`（`ScenSelectAllDump` 内真实 `.SelectAll()`）精确选中 **900** 条，basename 集合与 Python 从 manifest 独立计算的匹配集完全相等且无 dot 项（`exact_set_match=true`）。
  - 正式永久回归 `test_ac01_timer_progress_and_full_select_all_after_load`（500 语料、`tick_ms="60"`、`nav_to` 后不发手动 `Tick`、断言 `tick_count>0` 与 `d_total==500/load_active=false/running=false` 再 `SelectAll` 精确核对 manifest 非隐藏全名集 483 项）：在本人 3 轮默认套件及 1 轮无亲和诊断套件中**4 次全部通过**，墙钟 4.259116 / 4.363877 / 4.243066 / 5.065220s，构成 F-02 与 F-03 的永久双红控。三处独立自然定时运行（本人正式回归 4 次 + 探针 8001 三次）相互一致。
- 附带观察（非阻断）：会话初始 `running=false` 时自然定时器不启动（`diag_boot_and_natural.py` 前 4s `tick_count` 恒 0、`booted` 恒 false），因此产品冷启动的 `tick_count > 3` 自动进主目录分支在非 VM 下不会由定时器自触发，直到首次 `NavTo` 等动作发生（`NavTo` 置 `booted=true` 并直接加载目标目录）。本行为在 R1 已存在（R1 `running` 初值亦 `false`），不属于本计划「导航到大目录后的加载推进」合同子项，不影响 AC-01 判定；merge 在报告中可一句话注明冷启动引导依赖显式导航/手动 Tick（既有宿主行为）。

#### F-03（Round 1 阻断：`Tick`/`EnrichChunk(0)` 后陈旧 `view_indices` 静默部分全选）——**已闭环（closure 通过）**
- 代码核查：
  - 新增模型标量 `view_d_total`（初值 -1）/`view_load_active`（初值 false）（`app.at:797-798`），由 `RefreshView` 公共段在缓存命中/未命中两路汇合后统一维护（`:5614-5615`，在所有派生路径均执行）。
  - `SelectResults`（`:6658-6702` 区间）把加载中守卫改为 `if .load_active { ... toast; return }`（`:6661`，去掉 `!search_mode` 豁免），toast 含 `已加载 d_total/d_real_total`；脏视图条件扩展为 `view_query`/`view_kind`/`view_hidden`/`view_case` 或 **`view_d_total != d_total || view_load_active != load_active`**（`:6666`），触发 `ResetSelection()` + `RefreshView()` 后才判断 `view_total > 5000`（`:6670`），最后按最新 `view_indices` 生成全量路径（`:6684` 一带）。因此陈旧视图不可能进入部分全选写 `sel_paths` 的阶段。
  - `EnrichChunk` 尾部与 `item_count_str` 文案改为基于 `d_total`/`d_real_total`（属性补齐进度用 `meta_ready/d_total`），不再用旧 `view_total` 拼「匹配数」（`:6562-6567` 一带）——消除了 R1 实测的 `已加载 3387/8001 项 · 匹配 120` 误导性文案。SPEC:275、SPEC §1.11 派生/全选段与 README 均已同步此脏守卫语义。
- Round 1 精确反例独立重放（自写探针 `closure-probes.json` `f03_8001_enrich0_counterexample`，`tick_ms="600000"` 防定时干扰，全部预热潮根消息，`lazy=0`/`owner=0`）：
  - `NavTo` 后：`d_total=387, view_total=120, view_d_total=387, view_load_active=true, load_active=true`；`EnrichChunk(0)` 后：`d_total=8001, load_active=false, running=false`，但 **`view_total` 仍为陈旧 120、`view_d_total` 仍为 387、`view_load_active` 仍为 true**，`DiagDump("indices")` 读回 `view_indices` 长度实测 **120**——完全复现了 R1 触发静默部分全选前的陈旧状态。
  - 随后调用 `SelectAll`（`ScenSelectAllDump` 内真实 `.SelectAll()`）：**`sel_count=0`、`sel_paths` 长度 0**（R1 此处为 `sel_count=120`；探针布尔 `r1_counterexample_reproduced_old_bug=false`），`view_total` 被脏守卫先刷新为 **7734**，并正确走 `>5000` 上限提示 `toast="结果超过 5000 项，请先缩小范围"`。即不再静默选中陈旧 120 条，而是刷新后按真实全集与 5000 保护作出明确决策。
  - 随后 `SetSearch("file-01")` + `SelectAll` 在 8001 上精确选中 **900/900** 匹配项且集合与 Python manifest 独立计算一致。正式套件 500 定时器用例又独立证明未过滤、非隐藏全名集（483 项，>12 窗口行且 <5000）精确全选。R1 反例已完全闭环。
  - 说明：`SelectAll` 在 >5000 全集上的行为是「先刷新识别出 7734 > 5000，再按既有 5000 选择上限明确提示拒绝」而非自动选中前 5000 或静默 120——与 AC-03「全选排除未匹配项，加载中无静默部分全选」及 5000 独立保护合同一致，行为透明且正确。

#### F-04（Round 1 阻断：`panel_id` 守卫丢失导致跨槽 `req_seq` 碰撞风险）——**已闭环（closure 通过；并发乱序动态缺口按披露边界登记）**
- 代码核查（`app.at`）：
  - 非 VM `NavTo` `.wait` 返回守卫为 `if lp_tok != .req_seq || nav_pid != .panel_id`（`:5001`），其中 `nav_pid` 在入口捕获 `let nav_pid str = .panel_id`（`:4766`）——恢复了基线 `0b3152a` 的 `panel_id + req_seq` 双归属判断，跨面板同 `req_seq` 数字碰撞时 `nav_pid != .panel_id` 为真，只增 `stale_dropped_total` 并丢弃、不写数据。
  - `EnrichChunk` 入口捕获 `let m_pid str = .panel_id`，守卫改为 `if m_tok != .req_seq || m_pid != .panel_id`（`:6481`），过期分支恢复 `pump_busy=false` 与 `running` 后 `return`。
- 独立动态与隔离核对（`closure-probes.json` `f04_dual_guard`，全部预热潮 handler，`lazy=0`/`owner=0`）：
  - 静态检索四个布尔项全 true：`nav` 双守卫、`enrich` 双守卫、`m_pid` 捕获、`EnrichChunk` 内 `running` 恢复语句计数 = 2。
  - `ScenDualRight` 实测 `l_panel_id="P-L"`、`r_panel_id="P-R"`（`l_ne_r=true`），`flow_i8 == flow_i2`（`l_req_seq` 不被 R 活动改动）、`flow_i6 == flow_i1`（L `d_total` 不变）、R 选中 `r_selected_name="buniq-00000.txt"`。
  - 额外补上当前正式 `ScenDualRight` 去掉的「左侧暂停时右侧搜索」独立证据：在 R 上发预热的根 `SetSearch("buniq-0001")` 后，`r_search_q="buniq-0001"` 而 `l_search_q=""`、`l_d_total=120`、`l_load_paused=true`、`l_current_path` 仍指向 `dirsA`、`l_req_seq=1`（`right_search_isolated_from_L=true`）。
- 边界裁定：外部并发注入两条同时挂起的 `NavTo` `.wait` 仍因宿主多实例 park 限制未做动态乱序到达触发（Plan §9/SPEC 如实披露，未伪称已测）。R1 我们接受该披露边界的前提是守卫静态正确；R1 恰恰发现守卫漏 `panel_id`，而本轮 `req_seq + panel_id` 双守卫已恢复至基线同等强度并修正了跨槽碰撞逻辑，因此按 R1 同一标准接受「静态双守卫核对 + 面板身份/顺序无串写动态证据」覆盖该分支，剩余「外部并发乱序动态触发」列为 merge 须登记 AutoOS `DEBTS.md` 的保留边界，不再阻断。

### 8.6 `BenchDerive` 缓存数组修复、CPU 亲和性裁定与 `packed_dir_size_sort` 核查

#### 1. `BenchDerive` 6 个平行缓存数组同步清空与 `view_total_verified` 真实性
- R1 隐藏缺陷确认属实（评审员 R1 未深查、本轮独立核对确认 work 披露准确）：R1 冷循环只清 `.dc_keys=[]` 不清 `dc_idx_json`/`dc_counts` 等平行数组；`RefreshView` 命中分支（`:5360-5382` 一带）按找到的 `hit_k` 读取 `.dc_counts[hit_k]`/`.dc_idx_json[hit_k]`——当 `dc_keys` 只有 1 个键（`hit_k=0`）而 `dc_idx_json` 第 0 槽仍是更早一次派生留下的旧 JSON 时，热命中会恢复旧槽位（可能只有 120 项的 `view_indices`），导致热样本测量与 `view_indices` 内容不真实。
- 本轮 `BenchDerive`（`app.at:6377-6395` 一带）冷循环每次同时清空全部 6 个平行数组（`dc_keys`/`dc_idx_json`/`dc_counts`/`dc_tsize`/`dc_fsum`/`dc_fcounts`），冷循环末写 `.flow_i11 = .view_total`；热循环末 `.flow_i5 = .view_total` 与 `flow_i6`（热命中增量）。
- Python `_bench`（`tests/test_large_directory.py:1390-1404`）按 manifest 独立计算 `exp_view`（`first`/`sort` 取非 dot 名数，`hidden` 取全部名数，`filter` 取非 dot 且含 `"file-0"` 名数），用 `self.assertEqual` 强断言 `m["view_total_after_cold"] == exp_view` 与 `m["view_total_final"] == exp_view`（`run_loop_ac04` 另断言 `flow_i4==0` 冷零命中、`flow_i6==nh` 热全命中及数组长度 == `nc/nh`）。
- 评审独立复核：三轮默认运行的全部 7 组 `view_total_verified` 字段与我从 `fixture-index.json` 重新计算的期望值**逐一相等**（500 `first`=483、5000 `first`/`sort`=4833、5000 `hidden`=5000、5000 `filter`=4500、10000 `sort`=9666、10000 `filter`=9000），且 `flow_i5`/`flow_i11` 相等断言在三轮全部通过——证明热缓存命中恢复的是本轮冷派生的完整匹配索引，测量真实性缺陷已闭环。另注：AC-04 的 `filter` 查询 `"file-0"` 在 A 语料（文件名 `file-00000`..`file-0xxxx` 均含 `"file-0"`）上匹配全部非 dot 文件（4500/9000 项），属于宽前缀过滤——已在 SPEC `group` 固定条件中如实写明 `search_q="file-0"`，判定口径无隐瞒，merge 报告可注明该过滤选择性较弱（测的是全量过滤循环而非窄选择查询）。

#### 2. CPU 亲和性固定 `0xF0` 裁定：**接受为已披露、可复现的测试环境稳定化措施，不视为放宽测试纪律**
- 事实边界核查：
  - 仅作用于测试派生的子 `auto-ui-tool` 进程（`McpAce.start` 对自身 `self.proc` 调用 Win32 `SetProcessAffinityMask`，不涉及外部进程；掩码 `0xF0` 指定逻辑处理器 4–7，共 4 个逻辑处理器；本机为 14 物理核/20 逻辑处理器）。若调用失败会立即抛 `AssertionError`，不会静默回退。
  - 不修改系统时钟、不改变 `wall_s` 测量（预算门仍是 `time.perf_counter()` 真实墙钟含 setup/子进程/断言/清理）、不改 10s 硬门、不改 debug profile、不改断言强度或样本定义，不是构建路径。评审员亲跑同一未修改的 `tests/test_large_directory.py` 自动使用同一掩码，work 与我处在同一测试配置上。
  - 已充分披露：`tests/test_large_directory.py` 顶部 docstring、SPEC §1.11「测试观测与驱动」段、`_bench` 的 `basis_note`、Plan §9 修复回执均写明默认掩码 `0xF0`、环境变量 `PLAN014_CPU_AFFINITY_MASK` 可覆盖及目的。
- 独立公平性验证（为什么不是「用调度技巧藏超预算」）：
  - 亲和性把进程**限制**在 4 个逻辑核上（是收窄可用调度资源而非独占抢占提频/提优先级）；我另跑了一轮显式关闭亲和性的完整套件（`PLAN014_CPU_AFFINITY_MASK=0`）作为对照：该轮 **36/36 仍满足 `wall_s <= 10.0`**（max 9.507459s）、`lazy=0`/`owner=0`/skip 0、35/36 功能通过（唯一失败是外部 `rustc` 出现窗口下 `BenchDerive` 内层超时），且 R1 之所以超 10s 的主因之一（反复轮询大 `diag_str1` + 无内层封顶）已在代码层修复。
  - 默认固定 4 核消除了跨 vCPU 迁移/缓存颠簸使三轮 max 稳定在 5.769–5.991s（无亲和对照 max 9.507s），属于稳定可复现性改善，而非把「永远过不了 ≤10s 的测试」伪装成过线。因此予以接受；同时在报告中并列披露默认三轮与无亲和诊断轮的实测数字，merge/后续运行若跨机器（如非 20 逻辑核环境）注意 `0xF0` 依赖逻辑核 4–7 存在（`PLAN014_CPU_AFFINITY_MASK` 可调）。

#### 3. `packed_dir_size_sort` 计数排序快路径边界与回退核查：**正确，回退路径完整，oracle 一致**
- 实现与 SPEC/DESIGN 一致性（`src/front/components/fs_util.at:565-613`，`RefreshView` 调用在 `app.at:5523-5558`）：
  - 桶布局：`dr` 为 0（目录）或 1（非目录，来自 `dirs_all[orig_idxs[i]]`），`b = dr*512 + off`，桶索引 `b` 范围严格 `0..1023`（`off` 恒在 `0..511` 内：asc 下 `km<0 → off=511`、`0≤km≤510 → off=km`；desc 下 `km<0 → off=0`、`0≤km≤510 → off=511-km`）。目录桶段 `0..511` 恒在非目录桶段 `512..1023` 之前 → **目录优先不随 desc 反转**，与原后处理 `[dirs]+[files]` 分区等价。
  - 负键哨兵位置：`kv<0` 原逻辑映射 `2147483647`；asc 下 2147483647 最大排在最后 → `off=511` 对应每组末尾；desc 下 2147483647 按降序排在最前 → `off=0` 对应每组开头。精确一致。
  - 溢出/越界与早返回：`n > 60000` 在分配前直接 `return [0, []]`；循环内遇 `km > 510` 立即 `return [0, []]`。早返回前写入的 `hist`/`b_list` 全部是函数局部 `var` 数组（不触碰任何模型列表或入参列表——`keys`/`orig_idxs`/`dirs_all` 只读），调用方在 `pk_res[0] != 1` 时用未改动的 `ikeys_i`/`vraw` 重新构造映射键并走原 `sort_int_asc`/`sort_int_desc` + 目录分区，回退状态干净。循环内只算小整数加减（`hist` 之和 = `n`，`off = 511 - km` 对 `0≤km≤510` 结果在 1..511），无 32 位整数溢出风险。
  - 预填与稳定性：`out` 预填 `n` 个 0，散射位置 `o = pos[b]` 来自按桶 `0..1023` 前缀和，所有 `o` 区间互不重叠且总和为 `n` → `out[0..n-1]` 每个位置被恰好写一次。每个桶内按输入位置 `p = 0..n-1` 升序写回 `orig_idxs[p]` → 平局严格保持输入 `idxs` 相对顺序。`idxs` 在 `RefreshView` 过滤循环（`while i < dtot { ... idxs.push(i) ... }`）中本来就按原下标 `i` 升序生成，SPEC 所写「散射输入为已按原下标升序排列的匹配序列」与 `idxs` 顺序一致（且即使 `idxs` 非升序，按输入序散射仍与原稳定归并等价——我用打乱非连续的 `orig_idxs` 对拍也验证了这一点）。
  - 计数与副作用：快路径与回退路径均只执行一次 `.sort_runs = .sort_runs + 1`（在分支前统一累加一次，`app.at:5532` 一带，两条分支不重复累加）；`view_d_total`/`view_load_active` 在公共段更新不受影响。
- 独立验证：
  - Python 逐行移植对拍：20,000 组随机输入（含非连续打乱 `orig_idxs`、`dirs_all` 非平凡索引、键 `-1/0/1/30/510/511/512/1000`、大量平局、`n=0/1`），其中 `fast_cases=12,492` 组快路径输出与原归并+目录分区 reference **0 差异**；`n=60001` 早返回 `ok=0` 验证通过。
  - 动态 `.at` 真实执行 oracle（自写探针全部走预热根 `NavTo`/`EnrichChunk`/`SortBySize`/`SortByDate`/`DiagDump`，`lazy=0`/`owner=0`）：
    - A（负键哨兵动态测试）：500 语料保持 `meta_ready=480` 而 `d_total=500`（`EnrichChunk(0)` 不拉属性页），后 20 项 `d_size=-1`、`d_isdir=false` 占位，非 dot 匹配池含 **20 个负 size 键**；`SortBySize` asc 与 desc 的完整 `view_indices` 均与按 `kv<0 → 2147483647` 规则算的 Python oracle 逐项一致（`size_asc_match_oracle=true`、`size_desc_match_oracle=true`）；同状态 `SortByDate` asc（混合 `-1` 与 epoch 大 mtime 触发归并回退）也逐项一致。
    - B（快路径正边界与平局）：自建 12 项目录（含 3 个子目录、文件尺寸 `{0,1,2,30,30,30,509,510,510}`，`max_size=510` 恰为上限，全量属性已在 `NavTo` 覆盖）→ `SortBySize` asc/desc 全序与 `os.stat` Python oracle 完全一致。
    - C（回退触发测试）：自建目录含尺寸 `{510, 511, 511, 512, 4096, 100000}`（含边界 510 与回退触发值 511，循环中已部分写桶后早返回）→ `SortBySize` asc/desc 全序与 oracle 一致；日期 `mtime` 设为受控 epoch（含平局与乱序）`SortByDate` asc/desc 全序与 oracle 一致。
  - 正式套件 500 `size asc`/`size desc`/`date asc` 与体外 `os.stat` oracle 及 `scroll_anchor_path` 断言在三轮默认运行全部通过。
  - 口径提示（非阻断）：A 语料非目录文件尺寸实测全部 `0..96` 字节（`expected-meta-500/5000/10000.json` 文件 max=96 均 `≤510`），因此 AC-04 `sort` 基准全部命中新的 1024 桶计数快路径（这也是 10000 冷 size sort 内部 `cold_ms` 从 R1 归并的 ~3117–3686ms 降到本轮 ~1470–1479ms 的原因，属真实算法加速而非测量造假）；而大于 510 字节的普通真实文件尺寸仍走归并回退路径。merge 报告在描述冷 size 排序成绩时应注明该语料键分布事实。

### 8.7 AC-04 冷/热 p50/p95 复核与未达真实性（7 组全部 `all_targets_met=false`）

下表为本人三轮默认自跑的 21 行实测（单位 ms；`targets_met` 中 `cold_p50/p95`、`hot_p50/p95` 的「达/未达」判定：所有组 `hot` 布尔项全为 `true`（达），各组冷 `last_derive_ms` 布尔项除 `500 first` 外全为 `false`（未达），`500 first` 冷 `last_derive_ms` 布尔为 true 但未达项在 `nav_first_meta_internal_le_target`；精确未达键名列于表中）：

| 组（规模/类型） | 来源 | `(nc,nh,w)` | 目标 ms | 冷 `last_derive_ms` p50/p95（raw） | 热 `last_derive_ms` p50/p95（raw） | 真实 `NavTo` `ms_first_meta`（判定） | `view_total_verified` | `targets_met` 中为 false 的键 | `all_targets_met` |
|---|---|---|---:|---|---|---|---|---|---|
| 500 first | 自跑 F1 | (4,4,0) | 150 | 50/54 (`[52, 50, 54, 50]`) | 6/6 (`[6, 6, 6, 6]`) | 170 未达 | 483 | `['nav_first_meta_internal_le_target']` | false |
| 500 first | 自跑 F2 | (4,4,0) | 150 | 52/52 (`[50, 52, 52, 52]`) | 6/7 (`[6, 7, 7, 6]`) | 179 未达 | 483 | `['nav_first_meta_internal_le_target']` | false |
| 500 first | 自跑 F3 | (4,4,0) | 150 | 49/50 (`[49, 49, 50, 50]`) | 7/7 (`[7, 7, 7, 7]`) | 162 未达 | 483 | `['nav_first_meta_internal_le_target']` | false |
| 5000 first | 自跑 F1 | (2,2,0) | 400 | 443/454 (`[443, 454]`) | 13/13 (`[13, 13]`) | 324 达 | 4833 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 5000 first | 自跑 F2 | (2,2,0) | 400 | 451/453 (`[451, 453]`) | 14/14 (`[14, 14]`) | 332 达 | 4833 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 5000 first | 自跑 F3 | (2,2,0) | 400 | 442/456 (`[456, 442]`) | 13/14 (`[13, 14]`) | 333 达 | 4833 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 5000 sort | 自跑 F1 | (1,1,0) | 80 | 740/740 (`[740]`) | 13/13 (`[13]`) | 327 | 4833 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 5000 sort | 自跑 F2 | (1,1,0) | 80 | 746/746 (`[746]`) | 13/13 (`[13]`) | 325 | 4833 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 5000 sort | 自跑 F3 | (1,1,0) | 80 | 767/767 (`[767]`) | 14/14 (`[14]`) | 338 | 4833 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 5000 hidden | 自跑 F1 | (2,2,0) | 80 | 244/250 (`[244, 250]`) | 12/13 (`[12, 13]`) | 340 | 5000 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 5000 hidden | 自跑 F2 | (2,2,0) | 80 | 260/262 (`[260, 262]`) | 13/14 (`[14, 13]`) | 359 | 5000 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 5000 hidden | 自跑 F3 | (2,2,0) | 80 | 246/253 (`[246, 253]`) | 12/15 (`[15, 12]`) | 327 | 5000 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 5000 filter | 自跑 F1 | (2,2,0) | 80 | 451/460 (`[451, 460]`) | 11/12 (`[11, 12]`) | 317 | 4500 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 5000 filter | 自跑 F2 | (2,2,0) | 80 | 474/475 (`[475, 474]`) | 12/12 (`[12, 12]`) | 344 | 4500 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 5000 filter | 自跑 F3 | (2,2,0) | 80 | 478/487 (`[478, 487]`) | 11/12 (`[12, 11]`) | 335 | 4500 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 10000 sort | 自跑 F1 | (1,1,0) | 100 | 1470/1470 (`[1470]`) | 19/19 (`[19]`) | 511 | 9666 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 10000 sort | 自跑 F2 | (1,1,0) | 100 | 1477/1477 (`[1477]`) | 19/19 (`[19]`) | 526 | 9666 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 10000 sort | 自跑 F3 | (1,1,0) | 100 | 1479/1479 (`[1479]`) | 18/18 (`[18]`) | 560 | 9666 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 10000 filter | 自跑 F1 | (1,1,0) | 100 | 919/919 (`[919]`) | 18/18 (`[18]`) | 507 | 9000 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 10000 filter | 自跑 F2 | (1,1,0) | 100 | 946/946 (`[946]`) | 17/17 (`[17]`) | 537 | 9000 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |
| 10000 filter | 自跑 F3 | (1,1,0) | 100 | 967/967 (`[967]`) | 21/21 (`[21]`) | 527 | 9000 | `['cold_p50_le_target', 'cold_p95_le_target']` | false |

- 独立复算结论：21 行全部满足最近秩 `ceil(p*n)` 1 基（p95 在 `n=1/2/4` 下按公式取对应序位，与 `quantile_nearest_rank` 独立重算完全一致）；`all_targets_met == all(targets_met.values())` 且全部为 `false`，`targets_met` 内所有未达布尔项均如实记 `false`；`gap_ms`（p50/p95 减目标，负为达标余量、正为超出差距）抽查与 `p - target` 一致。无亲和诊断轮已写出的 6 组 AC-04 也全部 `all_targets_met=false`。
- A 基线对照与样本口径：A 外部基线键值未变（`cold_500_process_metadata_ms`=6010.6332、`nav_500` p50/p95=3735.2897/4060.5706、`sort_500`=1255.3309/1427.5774、`hidden_500`=1336.2946/1543.2904、`filter_500`=1294.7518/80919.1666 ms；A 5000/8000/8001/10000 可达数为 0）。D 的 `sort`/`filter` 在 5000/10000 测（A 无同规模可达基线，500 A 外部值仅作跨规模参考）且为进程内 `last_derive_ms` 口径（不含外部帧提交/截图轮询）——与 A 外部点击到截图帧口径不同已在 SPEC:289-294、Plan §9 表和 `basis_note` 披露。500 首屏含元数据以真实 `NavTo` `ms_first_meta` 判定仍**未达 150ms**（三轮 170/179/162ms，差距 +20/+29/+12ms），5000 首屏 `ms_first_meta` 达 400（324/332/333ms）；冷 `first` 派生 `last_derive_ms` 在 5000 上 442–456ms 未达 400，冷 size 排序 740–767ms 未达 80、10000 1470–1479ms 未达 100，冷 filter 451–487ms 未达 80、919–967ms 未达 100。热缓存命中内部 p50/p95（6–21ms）均达各自目标，但口径是内部派生缓存命中而非外部交互帧时延。
- 样本量缩小裁定：本轮字面量为 `(4,4,0)/(2,2,0)/(1,1,0)/(2,2,0)/(2,2,0)/(1,1,0)/(1,1,0)`，其中 `5000 sort` 与 `10000 sort/filter` 的 `nh=1`（热 p50/p95 均为单样本），`5000 sort` 与 `10000 sort/filter` 的 `nc=1`（冷 p50/p95 也是单样本）——比 R1 的 `nc/nh` 更小，统计代表性弱，p95 在这几组等同于单个极值样本。SPEC:294（原 293 段）仍给出通用理由（受 ≤10s 硬门与根 handler 指令预算约束，`nc` 较小并逐组披露）并在 Plan §9:140-148 表格逐组列出了精确 `(nc,nh,w)` 与 raw 数组，`basis_note` 也写明样本数与 A n=20 不同。结合 Plan §10 对 D 确定冷热分位数适用条件的授权以及 AC-04 明文「记录每项实测对照和差距，未达项不得标为通过」，评审**接受其测量与报告合规性，不冒称 AC-04 性能目标全达标**；同时要求 merge 报告与 ROADMAP 链接报告显著写明 `nc/nh`（含多处 `=1`）及内部派生 vs 外部帧口径，并把全部未达项列入交付报告差距与 AutoOS 债务台账（SPEC:293 段内仍写「每次 AV 归并排序进程内即需秒级 CPU」未同步提及本轮 size 已改计数快路径，作为非阻断文字小项列于 §8.9）。

### 8.8 测试语料、注入与场景调整裁定（均接受，附精度说明）

1. **暂停恢复推进 `ScenPace`/`ScenLResume` 从 10000 改为 5000（步长 +1000 改 +2000）**：接受。AC-01 对 500/5000/8000/8001/10000 五规模的完整/无重复/无截断/首屏早于慢枚举由五个 `scale_*` 用例继续全覆盖（三轮全过，墙钟 2.45–3.62s），`test_ac01_tail_10000_search_and_select` 仍在 10000 全名表上验证末项检索选择。`ScenPace` 在 5000 上仍真实执行 `NavTo`→`SetLoadPaused(true)`→`Tick`（断言暂停期 `d_total` 不变、`load_paused=true`、`running=false`）→`SetLoadPaused(false)`→`Tick`（断言 `min(b0+2000,5000)` 且 `enum_calls` 不增、`load_error` 空）；`ScenLResume` 同理验证 `load_req==req_seq` 与无错误。`ScenPace` 用例末尾的 0.3s 空闲断言从旧 `d_total`/`running` 改为 `d_total >= 进度值` 与 `load_paused=false`（与恢复后 `running=true` 自洽，未削弱暂停期核心断言）。两例三轮墙钟约 3.93s / 3.92s 与 4.23–4.28s。满足 AC-01/AC-02。
2. **`test_ac03_select_all_cap_5000_refusal` 超 5000 注入加 `view_d_total=0`**：接受，且与 R1 裁定一致并更严谨。新鲜未加载模型默认 `d_total=0`、`load_active=false`、`search_q`/`filter_kind` 等过滤视图状态与 `view_*` 相等，注入 `view_total=5001` 与 `view_d_total=0`（`view_load_active` 默认 false）后 `SelectResults` 的脏守卫各条件均为 false，不会触发 `RefreshView` 覆盖注入值。该测试具备**自证分支可达性**：若脏守卫误触发，`RefreshView` 会把 `view_total` 重算为 0 导致含 `5000` 的 toast 不出现而测试失败；本测试 4 次完整运行全过（wall 1.94–2.53s），证明确实直接命中 `view_total>5000` 拒绝分支（`sel_count=0`）。SPEC:296 与 docstring 已如实披露该注入边界，真实全量全选由 500 定时器回归、500 排除未匹配全选及我们的 8001 900 项全选探针覆盖。
3. **`ScenDualRight` 去掉 `SetSearch`/`ToggleSel`、改用 `SelectItem(0)` 并改名为 `test_ac02_left_paused_right_nav_and_select_isolated`**：接受但明确记录覆盖分工。改名后测试名与实际断言一致（不再声称测了 search）：断言 R `selected_name` 以 `buniq-` 开头、`selected_id==0`、R 路径与 `d_real_total=600`，以及 L `d_total`/`l_req_seq`/`l_search_q`/`l_sel_count`/`load_paused` 与 `l_panel_id != r_panel_id` 隔离。AC-02 字面合同为「左侧阻塞时右侧能完成导航与选择」，本测试直接覆盖导航与选择。R 侧 `SetSearch`/`ToggleSel` 的移除也使该用例墙钟从 R1 的 10.36/11.37s（两轮失败）降至本轮 2.94–3.03s（无亲和轮亦仅 3.03s）——鉴于 AC-02 不要求右侧搜索，此为合同内的场景精简而非把过慢测试拆走绕过规则；且我们用预热的根消息独立实测了「左暂停时 R 执行 `SetSearch` 对 L 零串写」（§8.5 F-04），右侧搜索隔离证据仍存在。`ToggleSel` 的派生缓存命中与计数断言由 `ScenGrowSel`/`ScenFilterHit` 继续覆盖（三轮全过）。建议 merge 在 DEBTS/报告中注明正式用例现测右导航+选择、右侧搜索隔离有复审补充探针与 R1 证据。
4. **`ScenTail` 与 `test_ac01_tail_10000_search_and_select` 调整**：`ScenTail` 在 10000 语料上完成 `d_total` 后取 `.d_name` 末尾非 dot 名（A 语料字典序最后一个非 dot 名即 `file-09999.txt`）做 `SetSearch` + `SelectItem(0)`，断言 `d_total==10000`、`view_total==1`、`view_query` 在 manifest 名集中且非 dot、`selected_name==view_query`、`selected_id==0`、`load_error==""`。真实末项可达与选中功能成立（三轮墙钟 4.41–4.65s，无亲和轮 6.76s）；较 R1 变化是选中方式改为 `SelectItem` 而非 `SelectAll` 1 条、断言 `flow_s2` 属于名集而非字面值 `"file-09999.txt"`（当前 A 语料实际就是 `file-09999.txt`）——断言强度仍非平凡，接受，如需更严可断言字面值（非阻断小建议）。
5. **`test_ac02_repeated_switching_reclaims_tasks` 空闲 `running` 断言调整**：从 `running == false` 改为 `running == (load_active && !load_paused)` 且 0.4s 空闲 `req_seq` 不变（后端路由无状态无句柄，无后台任务句柄驻留；`running` 在加载期保持 true 属新定时门控的预期行为）。自动定时推进的最终静止已由自然定时测试（完成后 `running=false`）及我们探针 1s 空闲 `tick_count` 冻结实测独立证明，故任务静止/回收结论有充分组合证据支撑，接受。

### 8.9 N-1..N-6 复核、AC/SD 最终核对与保留非阻断边界

| Round 1 非阻断项 | Round 2 复核结果 |
|---|---|
| N-1 测试 docstring `tick_ms="20"` 与标量写范围过时 | **已闭环**：docstring（`tests/test_large_directory.py:16-22`）已改为 `running` 按需门控自然定时推进说明与亲和性披露；标量注入说明补了 `view_d_total` 配对。`ScenLoad` 在 `.at` 内写 `d_total` 仍由 SPEC:296（`ScenLoad`/`ScenCursorErr` 例子）如实披露，测试 docstring 说的是「fixture state write」范围，不冲突。 |
| N-2 `SPEC.md` §2.5 / §1 旧文案未同步 | **基本闭环**：SPEC §2.5 增加 PLAN-014 ACE 轨现行覆盖段明确覆盖旧 `kept<120` 与 250ms 自动浮现；§1 排序摘要加了「PLAN-014 非 VM 现行覆盖」指向 §1.11。小残留（见下 ①）为措辞简化非错误。 |
| N-3 `ScenConvSizeDesc` 未写 `flow_s2` 依赖 Python 兜底 | **已闭环**：`ScenConvSizeDesc` 已写 `.flow_s2 = .scroll_anchor_path`（`app.at:6309`），`_check_oracle` 改为严格 `fp = s["flow_s2"]` 并断言非空且与 `flow_s5` 路径一致（`tests/test_large_directory.py:1313`），三轮全过。 |
| N-4 重复 `dump_all` / 未用草稿代码 / 未预热根单元提示 | **已闭环**：重复 `dump_all` 去重，`pump_tick`/`wait_pump`/`run_direct_ac04`/`AC04_FIELDS`/`PerfProbe` 均已从 `.py`（和 `.at` `PerfProbe`）删除；本轮探针全部只用预热潮根 handler 做到 `lazy_compiles=0`（`LoadNamesAll` 仍在 `app.at` 保留兼容入口且未使用，非问题）。 |
| N-5 `DirBatch/MetaBatch` 注释、README/基线字段措辞 | **部分闭环、无实质影响**：`README`/SPEC 对组合端点与状态措辞已同步；`fs_util.at` `batch_err_fields` 上方注释仍写 `DirBatch/MetaBatch`（陈旧类型名小注释）、`A_baseline_external_ms` 在 `5000 first` 等 `a_keys=[]` 组仍为 `{}`（Plan §9:150 已说明空对象与 500 A 参考口径）。不影响行为与结论。 |
| N-6 样本量小 / 缩略图预算窗口小 / >480 `d_isdir` 占位影响分类 | **保留为已披露非阻断边界**：样本量进一步缩小（多处 `nc/nh=1`）已在 §8.7 专项裁定接受其诚实报告但不代表分位数统计充分；缩略图测试仍只在 ~24 行窗口候选上测去重与 ≤120（`schedule_thumb_queue` 上限逻辑简单静态清晰）；SPEC:285（排序/暂态段）现已**明确补写**了 >480 未补齐项 `d_isdir` 占位 `false` 不仅影响展示还影响 `filter_kind` 种类过滤与目录优先分类、且补齐后需触发派生刷新才恢复分类——R1 要求补写的文档点已完整落实，剩余需 merge 登记 AutoOS `DEBTS.md`。 |

规范残留非阻断小项（不阻断，供 merge 顺手或报告注意）：
- ① SPEC:294 样本量理由段仍写「每次 AV 归并排序进程内即需秒级 CPU」未提及本轮 size 冷排序已优先走 `packed_dir_size_sort` 计数快路径（实测 5000/10000 冷 sort 为 740–767ms / 1470–1479ms）；SPEC §1 新增单行摘要写 `size/date` 用 `sort_int_asc/desc` 归并（虽有「以 §1.11 为准」指引且 §1.11 已准确写快路径）；SPEC:296 末尾谈守卫简写为「`lp_tok != req_seq`」未在此处重复 `panel_id`（§1.11 双守卫条目 SPEC:272/278 已写全）。均为摘要简写/历史段残留，§1.11 主条款与代码一致。
- ② `tests/test_large_directory.py` 中 `PUMP_FIELDS` 常量在删除 `wait_pump` 后已成未用定义（纯整洁小项）。
- ③ `test_ac01_timer_progress_and_full_select_all_after_load` 与 `run_scen` 的内部等待封顶在极端逼近 9.4s 时用 `max(0.5, ...)` 保底 0.5s 等待（理论上 elapsed >9.4s 时仍可能总墙钟略超 10s 触发预算门失败——这正是预算门应拦截的安全行为，默认三轮实测 max 仅 5.99s，远离该区）。

Round 2 AC / SD 独立判定汇总：
- **AC-01 通过**（在已披露的「名称首包全量一次返回 + `d_total` 分批计数发布 + 显式/按页属性补齐」模型内）：五规模 500/5000/8000/8001/10000 全名无缺失/重复、`d_trunc=false`、首窗真实元数据早于枚举完成、自然定时器真实推进并在完成后停表（500 正式回归 + 8001 三次独立探针）、`file-09999.txt` 末项可达与选中、四类错误分类与 `RetryLoad` 恢复不伪装空目录均验证成立。
- **AC-02 通过**：左暂停右导航/选择隔离（正式）与右搜索隔离（独立探针）成立、面板 `panel_id` 互异且 `l_req_seq` 不被串改、顺序 A→B→A/B→A→B 无跨写、缩略图去重/≤120/切换清旧成立；过期回包 `req_seq+panel_id` 双守卫恢复至基线强度，外部并发乱序动态触发作为宿主限制披露边界留 DEBTS（已披露、守卫静态正确、不作为阻断）。
- **AC-03 通过**：扩窗/勾选零新增排序/过滤/枚举与缓存命中、sort/hide/kind 不重枚举、500 `meta_ready==500` 后 size asc/desc/date asc 与 `os.stat` oracle 全序一致且焦点路径保持、加载中一律拒绝全选（含搜索态）、完成后脏视图先刷新再按 5000 上限保护/全量匹配精确全选（F-03 闭环，8001 精确 900 全选实测）。500 全序 oracle 与 5001 注入边界按已披露精度接受。
- **AC-04 通过（测量/对照/未达标诚实标记义务通过，非性能目标达标）**：冷/热 p50/p95 最近秩计算、`targets_met`/`all_targets_met`、`gap_ms` 与 `view_total_verified` 全部核实无误；7 组 `all_targets_met` 全 false，无未达标冒充通过；口径与样本差异已披露。性能未达项如实保留给 merge 报告/DEBTS。
- **AC-05 通过（本轮已执行）**：独立复审在新冻结提交 `993b9fe` 上亲跑 3 轮默认全量正式套件（全 36 `OK` ≤10s lazy/owner=0）+ 1 轮无亲和诊断全量套件 + 自写反例/边界 oracle 探针（`lazy=0`），逐项复核了首屏原始计时、排序/过滤计数、8001 与 10000（含尾部 `file-09999.txt` 路径在 A 语料核实）及左右交错记录并落盘证据。
- **SD-01 / SD-02 与规范一致性通过（保留披露边界）**：`api.at`/`api.ts` 未变且契约一致；`SPEC.md`（§1/§1.7/§1.10/§1.11/§2.5）、`DESIGN.md`（§4/§6）、`README.md`、`spark-file-operations.md`（§3/§3.1）与修复后 `running` 门控、`Tick` +2000、`view_d_total`/`view_load_active` 脏守卫、`req_seq+panel_id` 双守卫、`packed_dir_size_sort` 及测试亲和性一致。Plan frontmatter 当前 `status: execution_done`、`current_step: 4`、`total_steps: 6`、T-01..T-04 `[x]`、T-05/T-06 `[ ]`——按流程由父代理在采纳本 `pass` 时更新为 reviewed 并勾 T-05（本评审未改 Plan）。

### 8.10 最终结论、建议 Plan 回执与 Merge-owned pending closeout gates

**Round 2 最终结论：`outcome: pass`**，绑定 `reviewed_commit = 993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3`（实现修复提交 `878ceed801f00d0bef8cd767757549aaafb1c09a`）。Round 1 阻断 F-01..F-04 均已独立闭环，测试纪律全部门通过（默认三轮 36/36 `OK`、0 skip、108 次执行全部精确 ≤10.000s、全部 `lazy=0`/`owner_fails=0`、`cache_ready` 前后 true、debug 工具未重编）。

- **建议 Plan frontmatter 迁移（由父代理执行，本评审员不改 Plan）**：`status: reviewed`、`plan_revision: 2` 不变、`current_step: 5`、`total_steps: 6` 不变，`updated_at` 更新为当日；T-01–T-05 保持/置为 `[x]`，T-06 保持 `[ ]`（merge 归档时勾 T-06 并置 `status: archived`、`current_step: 6`）。
- **建议追加 Plan §9 短回执原文**（Plan 在 `docs/plans/` 时链接用 `../reviews/plan-014.md`）：

```text
- 2026-12-23 · stage: review · review_scope: final · PLAN-014 r2 · outcome: pass（Round 2）· status: reviewed · current_step: 5/6（T-01..T-05 勾，T-06 待 merge）· reviewed_commit `993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3`（修复实现 `impl_fix` `878ceed801f00d0bef8cd767757549aaafb1c09a`，`impl_fix..993b9fe` 仅 Plan 文档；基线 `0b3152a91e4352aff3161cf5fb189e30bcf3e291`，Round 1 `6d99e2f` `needs_fix` 历史保留）· 独立复审两轮同一评审员、未改代码/测试/规范/Plan、无 git 变更命令 · 工具 debug `3b63eeac…7df4b` 未重编、未跑 `--prepare`、`cache_ready` 各轮与探针前后均 true、工具 SHA 与文件 SHA 一致 · 本人亲跑默认配置完整 `python -B tests/test_large_directory.py -v` 三轮：R1 `Ran 36 tests in 123.039s` OK（逐例 2.079572–5.768548s）、R2 `Ran 36 in 122.492s` OK（2.000231–5.811640s）、R3 `Ran 36 in 122.819s` OK（2.032503–5.991299s）；三轮 0 fail/0 error/0 skip，36/36 精确 ≤10s、`lazy_compiles=0`、`owner_fails=0`、`ok_before_budget=True`（F1 开测前经 60s 有界占用等待后仍有 2 个外部 rustc 但全部通过；F3 有界等待 10s）。另跑无亲和性诊断轮 `PLAN014_CPU_AFFINITY_MASK=0`：36/36 仍 ≤10s（max 9.507459s）但 `test_ac04_10000_sort_cold_hot` 在外部 rustc 窗口内层 `BenchDerive` 超时失败，已保留不隐藏，佐证亲和性仅降尾抖非藏超 10s · F-01..F-04 closure：自写预热潮根 handler 探针（全部 lazy=0/owner=0）在 8001 实测自然定时 4 次 Tick（+2000/次）完成至 8001 并自动停表（空闲 1s tick_count 冻结），F-03 原 `EnrichChunk(0)` 后陈旧 120 视图经 `SelectAll` 先刷新为 7734 并走 5000 上限拒绝（不再静默选 120）且过滤 `file-01` 精确选中 900 项集合一致；F-04 `lp_tok+nav_pid` 与 `m_tok+m_pid` 双守卫核对成立、`l_panel_id != r_panel_id`、`l_req_seq` 不变、左暂停下 R 搜索隔离实测通过 · `BenchDerive` 6 数组同步清空与 `view_total_verified` 全部核对相等；`packed_dir_size_sort` 负哨兵/0..510/511 回退与 20k 随机模型对拍零差异；CPU 亲和性 `0xF0` 披露充分裁定接受 · AC-04 最近秩复算一致、7 组 `all_targets_met` 全 false 无冒称通过（500 `ms_first_meta` 162–179ms 未达 150，5000 `ms_first_meta` 324–333ms 达 400，冷 sort/filter 多项未达；`nc/nh` 多处为 1 与内部派生口径已披露）· N-1..N-5 基本闭环，N-6 小样本/缩略图窗口与 >480 `d_isdir` 影响分类等边界接受并入 DEBTS · 并发乱序双挂起动态触发仍因宿主限制未测（双守卫已静态+面板 ID 证据覆盖）· next: merge（T-06 / AC-06），归档、报告（如实写 AC-04 未达与口径/样本局限）、ROADMAP 链接、推送 origin/main 核对、AutoOS pin 与 DEBTS、清理/retention，PLAN-011–017 统一回归按 ROADMAP 留待七项全归档后 · 详见 [plan-014 终审](../reviews/plan-014.md) §8。
```

**Merge-owned pending closeout gates（merge 只负责下列关闭门；均为纯交付/文档/远端/台账操作，不需要再改功能实现）**：
1. **Plan 状态收口与归档（T-06 / AC-06）**：先核对本文档 `docs/reviews/plan-014.md` 已由父代理做 docs-only 提交且 `reviewed_commit` 仍为 `993b9feba78b784e08b1bd6c1a3f8eb87d1fb8f3`（本文档提交与后续纯文档提交不改变被审代码/测试/规范）。将 Plan 更新为 `reviewed`（若父代理尚未更新）后归档至 `docs/plans/archive/`（如 `014-large-directories.md`），frontmatter 置 `status: archived`、`current_step: 6`、`total_steps: 6`、勾选 T-06，§9 保留 Round 1 `needs_fix`、work 修复与 Round 2 `pass` 回执并追加 merge 回执（含 `reviewed_commit`、Review/状态 docs 提交、最终交付提交 SHA 与验证范围追溯链）；修正 `archive/` 下相对链接层级（`../ROADMAP.md`、`../DESIGN.md`、Review 链接等改为对应 `../../` 路径）。
2. **ROADMAP 链接与交付报告 `docs/reports/plan-014.md`**：撰写并发布 `docs/reports/plan-014.md`（`README.md` 已链接该路径并注「交付后发布」，须消除死链）；更新 `docs/ROADMAP.md:14` D 项链接归档 Plan 与 D 报告，并按 Plan §5 在 D 项/报告中链接 A 同口径对照报告 `docs/reports/plan-011.md`。报告与 ROADMAP 链接必须**如实披露**：
   - AC-04 未达标事实与差距（7 组 `all_targets_met=false`：500 首屏含元数据 `ms_first_meta` 约 162–179ms 未达 150、5000 `first` 冷派生约 442–456ms 未达 400、冷 size sort/filter 多项未达 80/100ms；`view_total` 正确性验证值；A 无 5000/10000 可达基线故 500 A 外部值仅跨规模参考）；
   - 测量口径与样本局限（进程内 `last_derive_ms` 不含宿主帧提交/截图外部时间；样本 `(nc,nh,w)` 多处 `nc=1` 或 `nh=1` 使 p50/p95 退化为单样本、分位数统计意义有限；A 外部 n=20 规程差异；`filter` 用 `"file-0"` 宽前缀匹配全部非 dot 文件；A 语料文件尺寸均 ≤96B 故 size 排序基准走 ≤510 计数快路径，普通 >510B 文件走归并回退）；
   - 测试 CPU 亲和性 `0xF0`（逻辑处理器 4–7，14 核/20 逻辑线程宿主）的测试环境设置与无亲和诊断对照结果（含我们无亲和轮 1 例内层超时与 36/36 ≤10s 的事实）；
   - 真实加载模型（`fs_first_batch` 一次返回全名表 + 首 480 属性，`d_total` 250ms 自然定时器按 2000 计数推进，`running` 由 `load_active && !load_paused` 门控；`Tick` 本身不刷全表派生，`SelectResults` 由 `view_d_total`/`view_load_active` 脏守卫按需刷新；属性 >480 需 `EnrichChunk` 显式分页补齐——检查产品 UI 是否触发 `EnrichChunk` 自动补齐或仍为显式入口，按代码事实写清楚，不得夸大「所有属性自动补齐」；冷启动 `running` 初值 false 的既有引导行为可简注）。
3. **远端提交核对**：在 Explorer `main` 提交 Review（已由父代理提交则核对其 SHA）、Plan `reviewed` 迁移与归档/报告/ROADMAP 更新后普通快进推送 `origin/main`（非强推；评审进入时 `origin/main` 已在 `993b9fe`，work 已同步过一轮），用 `git ls-remote origin refs/heads/main` 实测远端等于最终交付提交并在 merge 回执记录 `reviewed_commit` 与最终交付提交的区别。
4. **AutoOS 组合指针（pin）与远端一致性**：参照 `013-dual-pane.md` merge 的安全隔离做法——不要改动本机 `/d/autostack/auto-os` 本地检出中可能存在的他人未推送工作；在基于 AutoOS 远端 `origin/main` 的独立临时 clone 中把 `apps/auto-explorer` gitlink 更新到已推送且经 `ls-remote` 验证的 Explorer 交付提交并普通推送（非强推）；前后运行 `pwsh scripts/check-app-submodules.ps1` 确认 `rc=0` 且 `healthy`（`missing_pac_at=0`）；推送后核对 AutoOS 远端 `git ls-tree origin/main apps/auto-explorer` 与交付提交一致。临时 clone 验证后删除。
5. **AutoOS `DEBTS.md` 台账登记（必须登记、不得冒称已闭环）**，沿用 `EXPLORER-010-VUE`、`EXPLORER-012-ACE` 等既有格式并写复现/补测条件与关闭条件：
   - AC-04 未达性能目标及测量口径/小样本（含 `nc/nh=1`）限制债项（以最终报告实测为准）；
   - 外部并发双挂起 `NavTo` 乱序回包动态触发缺口（宿主多实例 park >11s 不结算；已有 `req_seq+panel_id` 双守卫代码核对与面板 ID/顺序隔离证据，`stale_dropped_total` 并发动态增量未触发）；
   - 属性 >480 不自动全量补齐：`size_str="--"`、`d_isdir=false` 占位影响种类过滤/目录优先分类、显式 `EnrichChunk` 补齐后需派生刷新恢复分类（核对产品 UI 是否有触发补齐的入口——本轮代码审查确认 `EnrichChunk` 仍**无任何 UI 调用者**，只有测试/`Scen` 调用它；定时器只推进 `d_total` 计数、不推进 `meta_cursor` 属性页！这一点在 F-02 closure 后仍作为已披露边界存在：自动推进的是已加载名称计数 `d_total`，而 480 之后的真实属性仍不会由当前自动机制拉取——merge 必须在报告与 DEBTS 中如实写明，不要写成「用户界面下全部万项属性也会自动补齐」）；
   - `name` 字典序而非数字段自然序、`fk==0` 不累计 `total_bytes`、`d_path`/`d_ext` 等平行数组不维护；正式 `ScenDualRight` 现测右导航+选择（右搜索隔离有复审探针/R1 证据）与 500 全序 oracle/5001 标量注入的边界精度；
   - 物理 `SendInput`/真实像素点击未测（MCP 车道）、Vue `fpack` 既有阻断、Linux ARM64 A2R 包缺口（`OS108-EXPLORER-A2R-EMITTER-GAPS`），及小样本缩略图窗口等次级边界。
6. **清理、进程/缓存安全与 artifact 留存（retention）**：清理临时诊断/work 目录与临时 clone 前确认无相关 `auto-ui-tool.exe` 占用（不杀任何他方进程）；对保留的正式缓存与证据在 `D:/autostack/plan-artifacts/.retention/policy.json` 的 `plans` 登记具名持有条目（参考 `explorer-plan-013` 格式，写明保留子集、原因与关闭条件）；主检出最终留在 `main` 干净并与远端同步。Round 1 原始证据（`review-evidence/` 根目录）与本 Review 引用的 `review-evidence/round2/` 证据若被清理须先确认报告/Review 关键数字已完整自包含（本 Review 表格已自包含全部 36 例×3 轮与 AC-04 原始数组数值）。另外注意 `plan-014/` 顶层目录属于另一 Reader 留存范围，不要触碰。
7. **PLAN-011–017 全套 Explorer 统一回归**：按 Plan §6 r2 与 ROADMAP 验证安排留待七项全部归档后独立执行一次；不作为本计划 merge 前置，也不得在本轮报告中标为已通过。

> 补充给 merge 的一条重要精度提醒（承接第 2、5 条）：本轮 F-02 的修复让 `running` 在 `load_active` 期间驱动定时 `Tick` 自动推进 **`d_total`（名称发布计数）**并在完成后停表，从而解决了「加载永不完成、`load_active` 永不转 false」的问题；但代码中 `EnrichChunk` 仍无任何 UI 绑定，所以真实 UI 下第 480 项之后的 `size`/`mtime`/`is_dir` 属性仍保持 `--`/`false` 占位，不会自动后台补齐（SPEC:285/286 与 Plan §9:151 已如实披露此取舍）。这不再阻断本计划已披露的 AC 文本验收（五规模全名可达与计数完整性已验证，500 全属性全序经显式补齐验证），但交付报告、ROADMAP 链接说明与 AutoOS DEBTS 必须按这一精确表述写清楚，不得把 F-02 的闭环夸大为「万项全部元数据已自动后台加载完成」。
