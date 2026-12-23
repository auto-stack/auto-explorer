# PLAN-014 r2 · 大目录加载与交互性能终审

- Plan / revision：`PLAN-014` / r2（`docs/plans/014-large-directories.md`，`plan_revision: 2`）
- review_scope: final
- outcome: **needs_fix**（Plan AC-05 独立终审；正式套件三轮完整 `-v` 连跑均未达到 35/35 ≤10.000s，共 4 个不同用例超 10s 预算；另独立发现并动态/代码证实非 VM 真实 UI 推进断链 F-02、加载完成后静默部分全选 F-03、跨面板过期回包令牌守卫回退 F-04 三个产品/合同级阻断缺陷）
- reviewer: 独立终审子代理（未参与 PLAN-014 的设计、实现或 Plan 编写；评审全程未修改任何产品代码、测试、SPEC、README、DESIGN、ROADMAP 或 Plan 文件，未执行任何改变 git 状态的命令（无 `add/commit/checkout/reset/stash/clean` 等），未终止或触碰任何其他会话进程；仓库内唯一写入文件为本文档 `docs/reviews/plan-014.md`，保持未提交；全部日志、脚本、探针与 JSON 证据均写入仓外 `D:/autostack/plan-artifacts/plan-014/explorer/review-evidence/`）
- reviewed_commit: `6d99e2f13a4624f4327cc511ee3836e80bd85aac`（实现提交 `a22765f75fe483d628a08a59a883c7dc107ac80f`，Plan 回执文档提交 `6d99e2f`；`git diff --name-only a22765f..6d99e2f` 实测仅 `docs/plans/014-large-directories.md`）
- base: `0b3152a91e4352aff3161cf5fb189e30bcf3e291`（Plan 启动基线；`0b3152a..HEAD` 共 2 个提交即 `a22765f` 与 `6d99e2f`；评审期间实测本地引用 `origin/main` 亦指向 `6d99e2f`）
- worktree / branch：独立检出 `D:/autostack/auto-explorer`，分支 `main`。进入时、三轮正式套件与全部探针结束后均实测 `HEAD=6d99e2f13a4624f4327cc511ee3836e80bd85aac`、`git status --short` 为空；写入本文档后仅新增未跟踪项 `?? docs/reviews/plan-014.md`（测试以 `-B` 运行，未产生未忽略的仓库文件变动）。`src/front/app.at`、`src/back/api.at`、`src/front/components/fs_util.at`、`tests/test_large_directory.py` 评审后 SHA-256 与进入时完全一致。
- 关联文档：[Plan](../plans/014-large-directories.md)（本评审未改 Plan，frontmatter 仍为 `status: execution_done`、`current_step: 4`、`total_steps: 6`，T-01..T-04 已勾、T-05/T-06 未勾，与交接给定一致）

| 文件 / 工具（评审实测，跑前跑后一致） | SHA-256 |
|---|---|
| `src/front/app.at` | `747397e0e622196910eb3cfac39a4c4a53c04834b040596bf5bac3e5b7cdb5c4` |
| `src/back/api.at` | `9b3e26814ad957604faf6b8bb21cbb896549570f4dd51346f2794cf147856ee4` |
| `src/front/components/fs_util.at` | `f980479d2f494b0d2c64f0da93f02e832baa8fd5efae2fd16b368f3ac23f3a35` |
| `tests/test_large_directory.py` | `4c55eacc8c7bb066e990669dfe78e4eef06e303c8a2e0e044cd6292e8d186c04` |
| 工具 `D:\autostack\auto-ui\target\debug\auto-ui-tool.exe`（debug，未重编） | `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b` |

> 阅读指引与证据根目录：下文 `EVID` 均指 `D:/autostack/plan-artifacts/plan-014/explorer/review-evidence/`（全部存在、未删除任何首轮失败证据）；work 既有证据目录 `D:/autostack/plan-artifacts/plan-014/explorer/work-evidence/` 全程只读未改。仓内唯一改动是本文档。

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

## 8. 结论、Plan 状态建议与后续关闭门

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
