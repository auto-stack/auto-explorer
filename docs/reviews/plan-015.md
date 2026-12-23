# PLAN-015 r2 · 导航现场恢复与快速预览独立终审

- Plan / revision：`PLAN-015` / r2（`docs/plans/015-navigation-preview.md`，`plan_revision: 2`）
- review_scope: final
- outcome: **pass**
- reviewer: **独立终审子代理（未参与 PLAN-015 设计、实现、测试与计划编写；全程未改产品/测试/规范/计划文件、未跑任何 git 写命令、未杀外部进程；检出内唯一写入本文档并保持未提交，交父代理做 docs-only 提交）**。具体身份：由父代理通过 Kimi Code Agent 工具新起的独立 `subagent` 上下文（无 PLAN-015 work/计划编写历史记忆），上下文内仅以只读工具核查代码与 git 对象、在仓外 `RDIR` 编写并执行探针与套件运行器。所有探针子会话均在 `try/finally` 内调用 `mc.close()`，仅结束本探针自己启动的窗口进程。
- reviewed_commit: `f01356f009ad162265fb3bdb4fe07701d95ae292`（分支上被审候选；直接子提交关系为 `b704293` → `f01356f`）
- base: 立项起点 base `5fe3934ae86addcd37312502787aeda78bd5a3cd`；外部同步与 rebase 集成基线 `02d8886b3f6b41d9ef6dea77b3c30d1a276f9a9a`（PLAN-018 交付顶端）。实现提交 `impl` = `b70429304479871c83cda67da1e01b91748fe91a`（rebase 后等价于原 `e4632e4` 的检查点 `e062797a1adbec20f015f16ba93837211d76cef2` 已在 `main` 历史中），`f01356f` 为紧随其后的纯 Plan 回执提交。
- worktree / branch：`D:/autostack/auto-explorer`，分支 `main`（Plan §8 规定同一检出不另建 worktree）。进入时实测 `HEAD = f01356f009ad162265fb3bdb4fe07701d95ae292`、`git rev-parse origin/main = f01356f009ad162265fb3bdb4fe07701d95ae292`、`git ls-remote origin main` 亦为 `f01356f009ad162265fb3bdb4fe07701d95ae292`（即远端 `main` 已从 `02d8886` 普通推进到本候选提交），`git status --short` 为空。`git diff --name-only b704293 f01356f` 实测仅 `docs/plans/015-navigation-preview.md`；`git diff --name-only f01356f origin/main` 为空。三轮正式套件与全部探针结束后、写本文档前再次实测 `HEAD` 不变、`git status --short` 为空；写入本文档后预期仅 `?? docs/reviews/plan-015.md`（未 `git add`、未提交）。
- 关联 Plan 状态：进入时 frontmatter `status: execution_done`、`plan_revision: 2`、`current_step: 4`、`total_steps: 6`、T-01..T-04 `[x]`、T-05/T-06 `[ ]`，§9 首条为 `stage: work · outcome: execution_done` 回执，与预期一致。依赖核对：PLAN-011（`011-measurement-baseline.md`）、PLAN-012（`012-explorer-layout.md`）、PLAN-013（`013-dual-pane.md`）、PLAN-014（`014-large-directories.md`）均已在 `docs/plans/archive/` 归档；PLAN-018 已在 `02d8886` 交付并对 `PvCommitText` 段加入 `let total int`/`let body str` 显式类型局部量（`src/front/app.at:8227-8228`，仅类型标注局部量，语义不变）。

| 文件 / 工具 | 终审实测 SHA-256（`f01356f`） | 与父代理 work 登记核对 |
|---|---|---|
| `src/front/app.at` | `83fdb0eefa66f831f51df713f1a962bb24f0406fe39a878a388364e4852e3d8e` | 一致 |
| `src/back/api.at` | `6def6eef31cfcdf2fcdaa983ead4ad39743efc453e8dff8a0837a25f4df1d5a0` | 一致 |
| `src/back/api.ts` | `3f6f162419783a0cd39ab995529f4666bc99fc519682015dc208b94f392d13ff` | 一致 |
| `tests/test_navigation_preview.py` | `b02e0f606ae45e72b4071ad32120a77079cc28ce995c9ce68759c51c8b630734` | 一致 |
| 工具 `D:\autostack\auto-ui\target\debug\auto-ui-tool.exe`（debug，全程未重编） | `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b` | 一致 |
| 冻结文档/Plan（参考实测） | `SPEC.md` `251bc7f1a19adba41b031ca751b1d8fb30fe91c9d8256f32f3a01bd32b9919ec`；`docs/DESIGN.md` `7a1b1a6a6d0721ef03cf54e6568eae6748706218b4736d0f24b68ffe1d383152`；`README.md` `bce3f6d6cf8839720a43d96d4a70b8b58ec6170be663d74af7754fafa6a5d3c3`；`docs/plans/015-navigation-preview.md` `72efabb9b9872e701d89695ce0e54f0225856b89489165853b62eea4ed45e8ce` | 评审前后未变 |

> 证据根目录：`RDIR = D:\autostack\plan-artifacts\plan-015\explorer\review-evidence\round1`。所有评审探针脚本、stdout 日志、计时与占用 JSON 均写入 `RDIR`；正式套件自身按既有设计写入 `ART_DIR`（仓外 `D:\autostack\plan-artifacts\plan-015\explorer\formal`）的 `case-logs/`、`case-work/`、`test_navigation_preview_timings.json`，不触碰仓库内任何文件。

## 1. 环境、机器占用与缓存/准备核验

### 1.1 工具、缓存与 `--prepare` 复用核验（复用，非复审重跑）

- **复用而非重跑准备**：本终审**全程未运行 `--prepare`**、未删除或重建缓存、未跑 `cargo`/`rustc`/`--release` 构建，正式 `CACHE_DIR` 仅由被测进程只读命中（日志均为 `[ace-lazy] CACHE-HIT`，正式三轮 `COMPILE` 为 0）。
- 正式 `CACHE_DIR = D:\autostack\plan-artifacts\plan-015\explorer\formal\p015-main-cache`。`cache_ready(APP_ENTRY, CACHE_DIR)`（`tests/test_navigation_preview.py:114-127`，遍历 manifest 的 `watched_files` 逐文件比对 SHA-256 并要求目标源码路径在表内）在**进入时、每轮正式套件前/后、每个自写探针前/后及写本文档前**实测**全部为 `True`**。
- 复用的正式 `--prepare` 回执：`formal/prepare_receipt.json`（rebase 后刷新）：
  - `prepare_wall_s=649.695`、`cache_ready=true`、`converged_lazy_zero=true`、`warmed_messages=72`、`occupancy_waits_5s_slices=4`（4 个 5s 分片内部占用等待，约 21.9s 含 CIM 查询开销）。
  - `passes`：pass 1 `lazy_compiles=72, owner_fail_lines=0, wall_s=559.17`；pass 2 `lazy_compiles=0, owner_fail_lines=0, wall_s=60.692`。
  - `tool_sha256=3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`（与终审实测工具一致）。
  - 抽查 `formal/warm-2-r0.log`：`[ace-lazy] CACHE-HIT` 共 72 行（72 个预热 `msg=` 消息），无 `COMPILE` 行。
- 远端与提交拓扑复核：`b704293` → `f01356f` 只差 Plan 文件；`git diff 5fe3934 f01356f --stat` 中包含的 PLAN-018 文件（`tests/a2r_window_flow.py`、`tests/verify_spark_files.py`、`docs/plans/archive/018-*` 等）均来自 rebase 带入的远端集成基线 `02d8886`，非 PLAN-015 对 PLAN-018 的越界改写（`git diff 02d8886 f01356f -- src/front/app.at src/back/api.at src/back/api.ts` 即 PLAN-015 自身增量；PLAN-018 在 `PvCommitText` 处的 2 行类型局部量已含于合并结果）。PLAN-007 交付边界文件 `docs/plans/007-downloads-featurepack.md` 在 `5fe3934..f01356f` 与 `02d8886..f01356f` 中均未被触碰。

### 1.2 机器占用门与三轮正式套件运行条件

- 采样方法：自写只读 PowerShell CIM 脚本（`RDIR/occ_gate.py`）采样 `Win32_Processor.LoadPercentage`（`cpu_avg`/`cpu_max`）与 `^(cargo|rustc|link|nextest)\.exe$` 进程计数及命令行，并枚举 `auto-ui-tool.exe` 进程命令行；每轮跑前连续 3 次采样（间隔 1s）作为门快照，判据 `cpu_max <= 60` 且 `comp_count == 0`。若有界等待发生，仅将 `time.sleep` 的分片等待秒数记为 `sleep_wait_s`（占用等待），**不并入套件墙钟 `outer_wall_s`**；门采样本身的查询耗时计入 `gate_wall_s` 单列，也不并入 `outer_wall_s`。全程未杀、未停、未干预任何他方进程（他方 `auto-ui-tool.exe` PID `40192`、`11400` 属 `edit-035` worktree，三轮前均存在且未被触碰）。
- 每个套件测试子进程在 `McpAceP015.start` 内由测试模块固定 CPU 亲和性掩码 `0xF0`（4 个逻辑核，`PLAN015_CPU_AFFINITY_MASK` 未由评审设置，使用默认值；探针会话亦全部实测 `affinity_mask = 0xf0`）。评审未修改时钟、`tick_ms`（正式默认 `600000`，自然定时用例内部显式 `tick_ms="60"` 为测试既定写法）、预算或断言。

| 轮次 | 跑前占用门采样时间（本地 UTC+8，最后一次采样）与 CPU LoadPercentage 三次值 | 跑前 cargo/rustc/link/nextest 计数 | 跑前占用等待 `sleep_wait_s`（单列，未入套件墙钟） | 跑后 CPU / 编译进程计数 | 外部 `auto-ui-tool` 计数（跑前） | 正式套件外层墙钟 `outer_wall_s` |
|---|---|---|---:|---|---|---:|
| R1 | 2026-12-23 22:45:38.890；采样 `9/10/8%`（三次 `cpu_max` 最大 10%） | 三次均 0 | 0.0s（门 `gate_wall_s=6.918s`） | 21% / 0 | 2（`edit-035`） | **123.063995s** |
| R2 | 2026-12-23 22:47:58.825；采样 `10/13/12%`（`cpu_max` 最大 13%） | 三次均 0 | 0.0s（门 `gate_wall_s=7.051s`） | 13% / 0 | 2（`edit-035`） | **124.775793s** |
| R3 | 首次采样 22:50:15–22:50:20 间一次捕获到 1 个外部 `rustc --edition 2021 ... dsh011-7-counter-... audit.exe`（瞬时 CPU 14–16%，但编译进程计数 1 触发门）；做 20s 有界分片睡眠后于 22:50:48.241 复采样 `cpu_max=43%`、`comp=0` 通过 | 首次采样 max 1 → 复采样 0 | **20.001s**（门总 `gate_wall_s=34.405s`） | 35% / 0 | 2（`edit-035`） | **128.640683s** |

- 自写探针的占用门（亦单列，不与正式套件混合）：`ac05_probes` 首轮前因他方 4–5 个编译进程占用等待 `sleep_wait_s=60.001s`（CPU 15–32%）；`probes23_v2_pre` 等待 `0s`（CPU 29%，该轮脚本在后续探针 3 因脚本自身笔误 `mc.msg` 参数个数抛 `NameError`/`TypeError` 提前结束，非产品失败，随后拆出单独脚本重跑通过）；`probe3_v2_pre` 因他方 4 个编译进程等待 `sleep_wait_s=60.002s`（通过时 CPU 21%）；`size_strict_pre` 等待 `0s`（CPU 17%）。探针脚本的早期脚本级失败（`ScenFindSelect` 不含 `diag_seq` 递增导致 `run_scen` 等待超时、`fm_path` 未定义、`mc.msg` 传 3 参）均非产品代码或缓存问题，已如实记录于 `RDIR/ac05_probes_stdout.txt`、`RDIR/probes23_v2_stdout.txt` 并在修正后独立重跑闭环；早期探针日志中 `[ace-lazy] COMPILE` 同样为 0（已核对留存日志）。

### 1.3 测试纪律（test-discipline）静态核查

- **无测试体内隐式构建**：`tests/test_navigation_preview.py` 中 `subprocess.Popen` 仅一处（`:270`），直接启动 `resolve_tool()`（固定 `D:\autostack\auto-ui\target\debug\auto-ui-tool.exe`）+ `["--internal-vm-exec-ace", app.at]`，不经 cargo/rustc/任何编译器；`subprocess.run` 仅出现在：①只读 `machine_occupancy()` 的 PowerShell 查询（`:143`，测试体不调用）；②`close()` 兜底对本会话 `self.proc.pid` 的 `taskkill`（`:377`）；③ACL/联接点用例的 `icacls` 权限移除恢复（`:797`，cleanup 内）与 `cmd /c mklink /J` 创建测试夹具（`:1334-1335`，非编译）。`load_mb_module()` 加载的 `tests/measure_browse.py` 顶层仅有常量/import/NT ctypes.wintypes 导入，无构建副作用；测试内仅用其 `icacls` 与 `tiny_png`（`tiny_png` 在 `--prepare` 体外语料构建中调用，测试内调用 `icacls`）。无 ensure-built、无 `--prepare` 自动回退：缓存未就绪时 `setUp` 直接断言失败（`:774`）。
- **预算门与 LIFO 清理真实**：`setUp`（`:768-781`）先记录 `_t0`，依次 `addCleanup(_budget_gate)` → `_cleanup_tmp` → `_restore_fs_links` → `_close_all_sessions`。unittest LIFO 执行顺序为：关闭全部会话 → 移除 ACL deny → 恢复联接点清理 → 删临时目录（仅测试通过时）→ 最后 `_budget_gate`。`McpAceP015.close()` 关闭日志句柄前缓存 `_closed_log_text`，故 `_budget_gate` 读到的是完整会话日志。`_budget_gate`（`:805-825`）打印 `CASE_WALL` 后硬断言 `dt <= 10.0`、`lazy == 0`、`owner_fails == 0` 且 `logs` 非空，并在 `ok` 中核对测试体无 fail/error/skip。`wall_s` 因而真实包含 setUp、全部子进程、断言与 LIFO 清理。
- **驱动方式与 oracle 独立性核查**：套件主要用预热的 `Scen*` 处理器在内部依次调用真实产品入口（已逐段阅读 `app.at:8791-9366`，内部调用确为 `.NavTo`、`.GoBack`、`.GoForward`、`.GoUp`、`.SelectItem`、`.ToggleSel`、`.SetViewMode`、`.SortBySize`、`.SetColWidth`、`.PreviewToggle`、`.PreviewCalcSize`、`.PreviewSizeStep`、`.PreviewStopSize`、`.QuickViewOpen/Next/Prev/Close/Toggle`、`.InputFocus/Blur`、`.MoreToggle` 及真实后端 `fs_dir_size_page(...).wait` 提交链），随后用 `diag_seq` 标量轮询再一次性读 `diag_str1` JSON 检查点。Python 测试断言写在测试侧，期望值（如 8192 上限、24 条 LRU 名单 `capd-6..29`、Python `os.walk` 计算的 `size-tree` 字节/文件/目录 oracle、ACL 拒绝与 junction 跳过计数）均由 Python 独立计算或显式常量给出，不存在用产品输出当期望值的循环断言。`Scen*` 处理器本身未做功能断言，只负责串接真实入口和发布状态，消除了 5000 项模型跨消息快照滞后造成的假读数（本终审在自写探针中亦实测到直接 `mc.state` 紧跟 `mc.msg` 的快照滞后，随后改用预热 `ScenSnap` 排空消息队列读原子快照得到稳定一致结果，见 §2.5）。

## 2. AC-01..AC-05 逐项映射与独立核查

### 2.1 AC-01（历史锚点、窗口物化、批选不复活、两侧隔离）

- **判据**：进入再返回恢复同一路径与可见位置；锚点消失确定回退（相邻项 `neighbor` / 空视图 `start`）；两侧历史互不污染；批选不复活；旧预览清理或跟随恢复焦点。
- **代码路径与入口**：
  - `SaveSessionAnchor`（`app.at:8519-8594`）：键 `panel_id + "\u001e" + current_path`（按稳定 `panel_id` 键控），记录 `sa_focus`（焦点路径）、`sa_off`（窗内偏移 `selected_id`）、`sa_pos`（绝对位置 `view_win_start + selected_id`）、`sa_cap`（窗口容量钳 12..48）；写入时去除同键旧项并统计同 `panel_id` 前缀条数，`skip_n = cnt_p - 47` 从头部清退后追加，保证**每 `panel_id` 上限 48 条**（平行数组同构过滤/追加，无错位）。
  - `NavTo`（`:5053`）开头在非 `same_path` 时先调 `SaveSessionAnchor`；成功分支（VM `:5203-5205`、非 VM `:5370-5372`）严格按 `PrefLoadCurrent → RefreshView → NavRestoreAnchor` 顺序执行。非 VM `NavTo` 的 `NavTo` 历史栈在 `:5250-5263` 仅当 `history[history_idx] != can_v` 时截断 `history_idx` 之后并 push 新路径；`GoBack`/`GoForward`（`:9386-9408`）先移动 `history_idx` 再调 `NavTo(prev_path)`（此时 `history[history_idx]` 已等于目标路径，不触发截断，forward 历史保留；新分支导航则截断 forward）。`GoUp`（`:9410-9424`）走 `NavTo(parent)`。
  - `NavRestoreAnchor`（`:8596-8688`）：按 `key` 找会话锚点；非 VM 若 `d_name.len() > d_total`（`fs_first_batch` 一次性下发全名表 `names_json`），把 `d_total` 直接置全名数并置 `load_active=false`（与基线 `EnrichChunk` `:6780-6786` 的同名窗口发布模式一致，元数据补齐由 `EnrichChunk` 按 `meta_cursor < d_real_total` 独立推进，不依赖 `load_active`），随后 `RefreshView` 构建全量 `view_indices`，按文件名在 `view_indices` 对应 `d_name` 中找路径锚点。命中置 `restore_state="anchor"`、`scroll_anchor_path=foc`；未命中且 `vt>0` 用原绝对位置钳到 `[0, vt-1]` 作 `neighbor`（`scroll_anchor_path=""` 后由 `SelectItem` 设置新相邻路径）；`vt<=0` 走 `start`（`view_win_start=0`、`selected_id=-1`、`scroll_anchor_path=""`、`RefreshView` 后 `PreviewRun` 清空预览）。命中/相邻分支按 `ws = pos - off_v` 钳制到 `[0, max(0, vt-cap_v)]` 设 `view_win_start` 后 `RefreshView` 并 `SelectItem(pos - view_win_start)` 恢复焦点与预览。
  - `RefreshView`（`:5915-5999`）：物化上限 `limit` 同时受 `render_cap`、`48`、`kept`、`view_indices.len()` 约束；`ws_f` 钳到 `[0, max(0, view_indices.len()-limit)]`；循环行数据取 `view_indices[ws_f + f2]`，行 `id` 仍为窗内 `f2`（`files_view` 内下标，`:5978`），`selected_id` 为 `files_view` 下标（`:5996`），因此 `view_win_start + selected_id` 恰为 `view_indices` 绝对位置。
  - `ResetDirectory`（`:4977-5051`）清空 `view_indices/files_view`、`view_win_start=0`、`ResetSelection()`（清 `sel_paths`/`sel_count`）、清空全部旧预览字段（`preview_kind/text/img/f_path/preview_queue/preview_dir_root` 等），递增 `dir_load_seq` 与 `pv_seq`/`pv_scan_seq` 作废在途令牌。
  - 槽位字段镜像脚本独立核对（脚本 `RDIR/check_mirrors.py`，结果 `RDIR/mirror_check.json`）：`.l_* = .*` 52 个保存块（≥85 字段块计数）、`.r_*` 52 个保存块、`.l_*` 37 个加载块、`.r_*` 37 个加载块中，`col_w_size`/`col_size_style`/`view_win_start` **缺失列表全部为空 `[]`**；3 组含 `let sw_...` 的交换块分别位于 `ToggleDualPane` 收起分支（`sw_cl_`，`:11637`）、`SwapPanes`（`sw_`，`:13178`）、`SwapPanesKey`（`sw_`，`:16819`），三组临时变量及 `l_`/`r_` 双向互换行对这 3 个字段全部齐全（3/3 双向赋值行计数核对）。`SwapPanes` 中 `l_panel_id`/`r_panel_id` 亦同步互换（`sw_panel_id`）并更新 `active_pane_id` 与 `active_side`，故按 `panel_id` 键控的锚点在交换后仍归属原逻辑面板（静态核对，未外部调用未预热的 `SwapPanes` 以避免懒编译）。
- **测试断言与独立探针实测**：
  - 正式用例（3 轮全过）：`test_ac01_5000_pos3200_go_back_restores_anchor_and_window` 在 `big5000`（5000 文件 + `aaa-sub`）定位绝对位置 3200（`f-03199.txt`）后 `GoBack` 断言 `b_st=="anchor"`、`b_pos==3200`、`b_ws==i_ws`、`b_sid==i_sid`、`b_foc==i_foc` 且 `endswith("f-03199.txt")`、`b_sc==0`；`GoUp` 用例断言 `u_st=="anchor"`、`u_pos==3200`、`u_foc==i_foc`；`batch_selection_not_resurrected` 断言离开前 `sel0=2`、进子目录后 `c_sel=0`、返回后 `b_sc=0`、`u_sc=0` 且预览跟随恢复焦点；`anchor_deleted_neighbor_fallback`（Python 侧真删文件 `Path(foc).unlink()`）断言 `restore_state=="neighbor"` 且落在 `min(orig_pos, view_total-1)` 的新路径、预览同步且非旧路径；`empty_dir_start_fallback`（真删唯一文件）断言 `view_total==0`、`restore_state=="start"`、`selected_id==-1`、`focus_path==""`、`pv_kind==""`、`pv_f_path==""`；`sort_change_anchor_restore_by_path`（`ScenSortAwayBack` 内 `SortByName` 切换 `sort_dir="desc"`）断言按路径找回同一焦点；`two_sides_history_isolated` 断言左 `GoBack` 不影响右 `current_path` 与右选中 `r-04.txt`。
  - 评审补充探针（`RDIR/probe1_result.json`，会话 `lazy_compiles=0`、`owner_fails=0`、`affinity_mask=0xf0`）：A 定位 `a-05.txt`（位置 6）→ `sub` → `back` 恢复 `restore_state="anchor"`、位置 6、`win_start` 与离开时一致 → 新导航到 `B` 后 `can_forward=false`、`can_back=true`、`history_idx=1`，再 `GoForward`（`ScenNavCmd("fwd")`）停留 `B`（forward 分支确被新导航截断），再 `GoBack` 回到 `A` 且仍按 `anchor` 恢复 `a-05.txt`。
- **结论**：**AC-01 通过**（实测 + 镜像脚本核对 + 补充探针）。未实测缺口：`SwapPanes` 后 `panel_id` 锚点的动态真窗交换（`SwapPanes` 根消息未在 72 预热集内，为避免懒编译只做了静态槽位/`panel_id` 互换核对；会话锚点键含 `panel_id` 前缀、交换块同时交换 `panel_id` 与 `view_win_start`/`col_w_size`，逻辑闭合）。

### 2.2 AC-02（逐目录偏好持久化、隔离、LRU 与坏数据回退）

- **判据**：重启后按目录恢复显示设置；同一路径两面板会话内各自保留状态不互推；坏偏好/坏文件/目录消失不影响启动与回退默认/继承。
- **代码路径与入口**：
  - 编码：`PrefWriteEntry`（`app.at:8690-8747`）写 `storage` 键 `fileman.dir_prefs`，记录 8 字段 `\u001e` 分隔（`dp, view_mode, sort_col, sort_dir, col_w_size, pv_on(0/1), preview_w, seq`），记录间 `\u001f` 连接。读取现有记录时逐条严格校验：字段数 `==8`、`p15_valid_vm`（`list|grid`）、`p15_valid_sc`（`name|size|date|type`）、`p15_valid_sd`（`asc|desc`）、`p15_parse_int`（`p15_parse_int` `:107-118` 拒绝空串、长度 >9、任何非 `'0'..'9'` 字符、越界值：列宽 `56..200`、预览宽 `180..520`、`seq` `1..2000000000`）、`pv0 in ("0","1")`，并排除与当前路径 `same_path` 的旧项后把新记录追加到尾部。`while kept.len() > 24` 与 `while joined.len() > 12000 && kept.len() > 1` 双门从队首驱逐最旧项后 `storage.set`。`seq` 取 `max(历史合法记录最大 seq, 内存 pref_seq) + 1` 单调递增；`PrefLoadCurrent`（`:8754-8789`）命中合法记录时抬升 `pref_seq` 高水位并最多遍历前 64 条，只读不写。
  - 写入调用点静态核对（全文件 grep `.PrefSaveCurrent()`）：仅出现在 `PreviewToggle`（`:8136`）、`PreviewWider`（`:8290`）、`PreviewNarrower`（`:8299`）、`SetColWidth`（`:8315`，内部先钳 `col_w_size` 到 `56..200` 并生成 `col_size_style`、同步 `l_/r_` 槽字段）、`SetViewMode`（`:9429`）、`SortByName/SortBySize/SortByDate/SortByType`（`:9645/9663/9681/9699`）及测试场景 `ScenPrefCap` 直接调 `PrefWriteEntry`。`NavTo` 成功分支内的 `PrefLoadCurrent` 不写回，`NavRestoreAnchor` 恢复不写回，符合「仅显式修改设置时写入」。
  - 应用隔离：`PrefLoadCurrent` 仅在 `NavTo` 成功分支（VM `:5203`、非 VM `:5370`，非 VM 在 `fb.ok == false` 失败分支 `:5296-5313` 提前分支不调用 `PrefLoadCurrent`）被调用；非 VM 失败分支保留进入前 `view_mode`/`col_w_size`（即 SPEC 允许的「回退默认/继承当前显示设置」），`ResetDirectory` 不重置 `view_mode`/`sort_col`/`col_w_size`/`preview_w`。`PrefLoadCurrent` 只改当前活动字段，不同步推送同路径另一槽位。
  - 损坏 `storage.json` 整体由宿主加载层回退空表（实测确认，见下）。
- **测试断言与独立探针实测**：
  - 正式 6 例（3 轮全过）：真实进程退出重开恢复 A/B 两目录不同偏好（`a_cw=136`、`b_cw=72`、`a_pw=280` 且 A/B `preview_on` 相反，动态样式含 `w-[Npx]`）；`ScenSameDirTwoPane` 同路径两面板 `l_vm=grid/r_vm=list`、`l_cw=136/r_cw=90`；LRU 30 次写入后 `storage.json` 精确 24 条、编码 UTF-8 长度 ≤12000、保留精确 `capd-6..capd-29` 并清退 `capd-0..5`；3 条畸形字段（坏枚举、`only2fields`、非数字 `nan`/`xyz`/越界 `99999`/`abc` seq）回退 `list`/`80`/`name`/`pv_on=False`；合法+坏记录混合只应用合法记录（`grid/size/asc/130/300/1`）；整个 `storage.json` 写成坏字节 `{corrupted-json-file-bytes` 后新进程正常启动回退 `list/80/name`。
  - 评审补充探针（`RDIR/probe2_v2_result.json`，3 个真实进程窗口共享同一 `XDG_STATE_HOME`，每次外部修改后用预热的 `ScenSnap` 排空消息队列再原子读模型；3 个会话全部 `lazy_compiles=0`、`owner_fails=0`）：
    - 窗口 1 在 `dirA` 初始 `vm=list, col_w=80, pv_w=240, pv_on=false` 保持打开；窗口 2 同 `dirA` 依次 `SetViewMode("grid")`→`SetColWidth(150)`→`PreviewWider()`→`PreviewToggle()` 后模型快照为 `grid/150/280/pv_on=true`，且**同一时刻磁盘 `storage.json` 已存在该记录**（字段 `grid,name,asc,150,1,280,4`，同步落盘）。
    - 串行读窗口 1 已打开槽位（经 `ScenSnap` 排空后）仍为 `list/80/240/pv_on=false`（`win1_live_not_pushed=true`）。关闭窗口 2 后，窗口 1 进程内先导航到 `dirB` 再回 `dirA` 仍为 `list/80/240/false`（`win1_reenter_after_win2_write`：进程内已加载的宿主 storage 视图未被另一进程的磁盘写入实时替换）。随后新启动进程窗口 3 进入 `dirA` 恢复为 `grid/150/280/true`（`fresh_win3_applied_win2=true`）——**跨进程重启持久化与已开窗口不回退/不被推挤均实测成立**。
    - 目录消失回退：先给 `dirGone` 存 `grid` 和 `col_w=188` 偏好（快照确认已写入），离开到无偏好的 `C` 并设 `list`（快照确认 `vm=list`），Python `shutil.rmtree(dirGone)` 真删目录后外部发送预热消息 `NavTo(dirGone)`，实测 `list_phase="error"`、`load_error_kind="not_found"`、`current_path` 为失败目标 `dirGone`、`focus_owner="btn-retry"`，而 **`view_mode` 保持 `list` 未被应用成 `grid`**（`missing_dir_pref_not_applied=true`），应用不崩溃。`col_w` 保持进入前的 `188`（与 SPEC「回退默认/继承当前显示设置」及「不因未存过偏好目录重置当前设置」一致）。
    - 同目录两面板状态跨焦点切换往返：`ScenSameDirTwoPane(dirA)` 后连续 `FocusPaneRight` → `FocusPaneLeft` → `FocusPaneRight`（每步 `ScenSnap` 确认），快照依次 `side=R,vm=list,col_w=90` → `side=L,vm=grid,col_w=136` → `side=R,vm=list,col_w=90`，且两侧 `l_path`/`r_path` 始终同为 `dirA`（`same_dir_roundtrip_ok=true`）。说明槽位保存/加载往返不会把一侧状态覆盖到另一侧。
- **结论**：**AC-02 通过**。补充边界说明（非缺陷）：`fileman.dir_prefs` 以目录路径为键（非 `panel_id+dir`），同目录被两个面板先后显式改设置时持久化记录是「按目录最后一次显式写入者为准」（LRU 同时刷新该目录 `seq`）；在会话内两活动槽位各自状态完全独立（`FocusPane` 往返也不互推），只有再次跨目录 `NavTo` 进入该目录时才加载该目录最后写入的合法记录，与 SPEC §1.5「跨会话逐目录偏好…仅在 `NavTo` 进入某目录时应用该目录已存合法记录」一致。

### 2.3 AC-03（预览跟随、竞态守卫、快速查看与格式/8KB 反馈）

- **判据**：预览跟随活动面板焦点；迟到/跨面板/跨序号回包不覆盖新目标；快速查看守卫与关闭焦点/批选正确；支持类型、二进制/坏编码/不支持格式有明确反馈。
- **代码路径与入口**：
  - `PreviewRun`（`app.at:8142-8244`）每次先递增 `pv_seq` 与 `pv_scan_seq`、清空全部 `preview_*` 内容字段并把模型定时器门恢复 `.running = (.load_active && !.load_paused)`；`!preview_on` 或无有效选中行时保留 `preview_kind=""` 返回；选中目录置 `preview_kind="dir"`、`preview_dir_state="idle"`、`preview_items_label="未计算"`；图片置 `preview_kind="image"` 与能力提示（VM 才调 `image.thumb(pth,512)` 并立即经 `.PvImgApply(p_seq,p_pid,p_dseq,pth,uri_v)` 提交）；文本扩展（代码/txt/md/log/csv）置 `preview_kind="text"` 读取前 8192（VM `file.read_text_range(pth,0,8192)`，非 VM `fs_text(pth).wait` 后端 `api.at:177` `File.read_text_range(can,0,8192)`），解析 `total`/`body` 后调 `PvCommitText(p_pid,p_seq,p_dseq,pth,p_txt,p_tot)`；其他置 `other`，PDF/DOC/DOCX 提示 `PDF/Word 文档仅展示元信息，不展开正文`，其他提示二进制/格式不支持说明。
  - `PvCommitText`（`:8246-8271`）守卫：`!preview_on || tok != pv_seq || pid != panel_id || dseq != dir_load_seq || path != preview_f_path || preview_kind != "text"` 任一不符只 `pv_stale_dropped + 1` 并 `return`（不写任何 `preview_*` 内容字段）；通过时若 `txt.contains("\u0000")` 置 `other`+二进制回退说明、`total < 0` 置 `other`+「无法读取 UTF-8 文本/回退文件信息卡」说明，否则写 `preview_text` 并在 `total > 8192` 时注脚 `前 8 KB · 全文 ...`。`PvImgApply`（`:8273-8282`）守卫相同令牌族加 `preview_kind != "image"`。
  - 面板跟随：`SelectItem`（`:10800` 起）末尾调 `.PreviewRun()`；`FocusPaneLeft`（`:14270`）与 `FocusPaneRight`（`:14660`）及 `PaneTabKey`（`:15834`）末尾均调 `.PreviewRun()`（脚本核对函数体尾部最后调用即 `.PreviewRun()`）；`ResetDirectory` 也递增 `pv_seq`/`pv_scan_seq`。
  - `QuickViewOpen/Close/Toggle/Prev/Next`（`:8318-8362`）：`QuickViewOpen` 在 `quick_view_open` 已开或 `input_focused || addr_editing || rename_open || new_modal_open || confirm_del_open || confirm_multi_open || paste_conflict_open || more_open || ctx_id >= 0` 时直接返回；否则 `preview_on=true`、`PreviewRun()`、记录 `quick_view_origin_path/pid`、置 `quick_view_open=true`、`focus_owner="quick-view"`。`QuickViewClose` 置 `quick_view_open=false`、`focus_owner="main-list"`、`focus_return_count+1`（必要时 `SelectItem(0)` 恢复有效行焦点后再置 `main-list`），不清选择集。键位：`F3` 仅在 `bind` 块声明一次（`:241` `"F3" -> .QuickViewToggle`），`actions` 无 `F3` 重复绑定、无裸空格 `" "` 绑定；`Alt+P` 保留在 `action`（`:219` `shortcut: "Alt+P"`）。工具栏「快看」（`:1053` `QuickViewToggle`）与预览头「快速查看」（`:2799` `QuickViewOpen`）双按钮均存在。快速查看浮层按钮绑定 `QuickViewPrev/Next/Close`（`:2985-3026`）。
- **测试断言与独立探针实测**：
  - 正式 5 例（3 轮全过）：`ScenPvRaceAll` 验证 alpha/beta 正文各自含 `ALPHA-ONE`/`BETA-TWO`、来源徽标 `预览 · 左侧面板`，迟到 `ta`、错 `pid`、错 `dseq` 三包分别令 `pv_stale_dropped` 按 `drop1=1/drop2=2/drop3=3` 精确递增且 `txt_after1..3` 保持 `txt_b`，正控当前合法包 `CONTROL-OK-TEXT` 成功写入（区分性反例 + 接受正控齐备）；`ScenPanePreviewSwitch` 验证左右面板切换后来源徽标与正文随活动侧往返切换；`ScenQuickFlow` 验证上一项/下一项、关闭回 `main-list`、`focus_return_count` 增 1、`sel_count` 保持 1、`QuickViewToggle` 开合且 `input_focused`/`more_open` 下拒绝打开；文本/二进制测试断言 `l_k=="text"`、`1000 < l_len <= 8192`、注脚含 `前 8 KB`、`blob.bin`/`nul.txt`/`badutf.txt` 均回退 `other` 且有对应说明；PDF/DOCX 回退 `other` 含 `PDF/Word`，图片竞态 `PvImgApply` 旧令牌丢弃（`d_img=1`、`img_after==""`）与宽度 `180..520` 钳制、`w-[180px]` 样式。
  - 评审补充探针（`RDIR/probe3_v2_result.json`，`lazy_compiles=0`、`owner_fails=0`，所有回包注入前后均用 `ScenSnap` 排空队列取原子快照）：
    - `PvCommitText` **仅 `path` 不匹配**（`pid`、`tok`、`dseq`、`preview_on`、`preview_kind=="text"` 全部匹配）：`pv_stale_dropped` 精确 +1，`preview_text` 不变（补齐了 `ScenPvRaceAll` 未单独覆盖的 `path` 单变量反例）。
    - `PvImgApply` **仅 `preview_kind` 不匹配**（四个标量令牌与 `preview_f_path` 全部匹配，但当前是文本预览）：`pv_stale_dropped` 精确 +1，`preview_img` 不变、`preview_kind` 仍为 `text`。
    - `preview_on=false` 且令牌全为最新：`PvCommitText` 仍被拒绝（`pv_stale_dropped` +1，`preview_text` 保持 `""`）。
- **结论**：**AC-03 通过**（核心判据全部实测达标）。SPEC §1.8 关于 `PreviewToggle` 关闭快速查看的一句描述与代码细节有出入，见 §3.2 非阻断文档精度说明 N-1（已实测记录原始模型值，不影响 `QuickViewClose`/F3 关闭路径的正确性）。8KB 口径说明见 §3.2 N-4（实现按 `8192` 字节原语截断，测试样本为纯 ASCII，字节数=字符数；8192 边界多字节 UTF-8 截断行为由宿主 `read_text_range` 原语承担）。

### 2.4 AC-04（按需目录统计、进度、部分失败、链接不跟随、取消与迟到丢弃）

- **判据**：仅选中文件夹新增递归遍历为零；显式计算才启动并显示进度；取消/切换目标后无过期更新；不把部分大小当总值；链接不跟随。
- **代码路径与入口**：
  - `PreviewRun` 选中文件夹设 `preview_kind="dir"`、`preview_dir_state="idle"`，不设 `running=true`，直接 `return`（`app.at:8194-8202`）。全文件 `.PreviewSizeStep` 调用点脚本核对仅两类：①`Tick` 内 `if .preview_dir_state == "running" { if .preview_on { .PreviewSizeStep() } else { .PreviewStopSize() } }`（`:3459-3465`）；②测试场景处理器 `ScenSizeExplicitAll`/`ScenSizeStartRun`/`ScenRunSizeSteps`/`ScenSizeSwitchClose` 内的显式调用。UI 视图区（前 3100 行）无任何按钮绑定 `PreviewSizeStep`，只绑定「计算大小」`PreviewCalcSize`（`:2859`）与「停止统计」`PreviewStopSize`（`:2855`）。
  - `PreviewCalcSize`（`:8364-8380`）守卫 `preview_on && preview_kind=="dir" && preview_f_path != ""`，递增 `pv_scan_seq`、置 `preview_dir_root=preview_f_path`、队列 `[root]`、计数归零、`preview_dir_state="running"`、标签 `（统计中）`、模型定时器门 `.running = true`，自身**不做任何目录读取**。
  - `PreviewSizeStep`（`:8411-8482`）非 VM：`preview_dir_state != "running" || !preview_on` 直接返回；`pv_step_busy` 互斥防重入；队列空则 `PreviewSizeFinish()`；取队首 `d` 出队，记录 `s_tok=pv_scan_seq`、`s_pid=panel_id`、`s_root=preview_dir_root`，置 `pv_step_busy=true`、`.pv_dir_reads += 1`，调 `fs_dir_size_page(d, s_dseq, s_tok, s_pid).wait` 一次单层读取，清 `pv_step_busy` 后调 `PreviewSizeApply(s_pid, s_tok, s_root, ...)`。注意传给 `PreviewSizeApply` 的 `root` 参数是 `preview_dir_root`（原始根）而非当前层子目录 `d`，因此校验 `root == preview_dir_root == preview_f_path` 语义自洽。
  - `PreviewSizeApply`（`:8484-8517`）守卫 `!preview_on || preview_dir_state != "running" || tok != pv_scan_seq || pid != panel_id || root != preview_dir_root || root != preview_f_path`：拒绝时 `dir_stale_dropped + 1` 且 `pv_stale_dropped + 1`（全文件 grep 确认 `dir_stale_dropped` 仅在此处递增）并 `return`；接受时累加字节/文件/已扫目录/`pv_link_skipped`，`ferrs_v > 0` 或 `tr_v`（1500 单层截断）累加 `pv_dir_errors`，展开 `dirs_join`（`\u001e` 分隔子目录串）入队；队列空且仍 `running` 时调 `PreviewSizeFinish`。
  - `PreviewSizeFinish`（`:8394-8409`）：`pv_dir_errors > 0` → `partial` + `preview_size_partial=true` + `（部分大小 · N 处异常，非完整总值）`；否则 `done` + `preview_size_partial=false` + 干净大小标签；两者均恢复 `.running = (.load_active && !.load_paused)`。`PreviewStopSize`（`:8382-8392`）置 `stopped`、`preview_size_partial=true`、清队列、递增 `pv_scan_seq`、标签含「已停止 · 部分」与「部分大小，非完整总值」、恢复 `.running`。`PreviewToggle` 关闭预览调 `PreviewRun` 递增 `pv_scan_seq` 并清队列。
  - 后端 `impl_dir_size_page`（`src/back/api.at:750-819`）：`can = fs.canonical(path)` 为空时按 `File.exists` 区分 `denied`/`not_found` 返回 `ok:false`；非目录 `not_dir`；`fs.read_dir(can)` 空串按存在性区分 `denied`/`read`；单层最多 `lim = min(total, 1500)`，超出 `tr=true`（`trunc`）；`fs.is_dir(full)` 子项计算 `c2 = fs.canonical(full)`，**仅当 `c2 != "" && dir_page_norm(c2) != dir_page_norm(full)` 时**判为链接/联接点计入 `link_dirs` 且不入 `dirs` 队列（不跟随），否则 `dirs.push(full)` 下轮读取（若子目录 canonical 失败如 ACL 拒绝，会在其自身 `fs_dir_size_page` 读取时返回 `ok:false` → `pv_dir_errors` → `partial`，不会被当作链接静默跳过而误报干净总值）；普通文件 `fs.metadata` 成功累加 `bytes/files`，失败 `file_errs += 1`。不递归（每个请求只读一层 `fs.read_dir`）。`api.ts` 补齐 `DirSizePage` 类型与 `POST /api/fs/dir-size-page` 封装。VM 分支（`app.at:8437-8481`）每步最多同步处理 8 个目录，`c2 == "" || norm(c2) != norm(pp2)` 计 `pv_link_skipped` 跳过，失败计 `pv_dir_errors`（已写未实测，见边界）。
  - 附核 `api.at` 中 `meta_page_err`/`first_batch_err` 的 `isdirs_json` 由 `"[]"` 改 `""`（`e062797` 引入的伴生改动）：`app.at` 中 `json.parse(...isdirs_json)` 仅出现在 `fb.ok` 分支内 `mc_cnt > 0`（`:5335-5338`）与 `mp.ok` 分支内（`:6799-6802`），错误返回对象 `ok:false` 且 `meta_count:0`（meta_page 调用方亦先判 `mp.ok`），空串字段不可达 `json.parse`，无行为破坏（静态核对；按范围纪律未跑 PLAN-014 套件）。
- **测试断言与独立探针实测**：
  - 正式 6 例（3 轮全过）：`ScenFolderZero` 对 5 个子文件夹依次选中、`NavDown/NavUp`、预览开关往返，断言 `r_d=0`（`pv_dir_reads` 增量精确 0）、`e_d=0`（`enum_calls` 增量 0）、无进入 `running`、`st="idle"`；`ScenSizeExplicitAll` 断言点击瞬间 `st_click="running"` 且点击本身 `r_click=0`（零枚举），第一步 `s1_reads=1`、`s1_done=1`、`s1_bytes=3000`（精确根层普通文件字节 oracle）且标签含「统计中」，最终 `done` 且 `fin_bytes/fin_files/fin_dirs/fin_reads` 全部等于 Python `os.walk` 独立 oracle（`fin_reads == dirs` 证明每目录精确读取一次），标签不含「部分」；自然定时器用例零手工 `Tick` 消息，真实宿主定时推进到 `done` 且 `tick_count` 增长、字节/文件/目录数等于 Python oracle、`running` 复位 `false`；手动停止 `stopped` + `partial` + 标签含「部分/非完整」且迟到回包 `dir_drop+1`、字节不变；切换选中与关闭预览后队列取消、`PreviewSizeStep` 不再增加 `pv_dir_reads`、迟到回包 `dir_stale_dropped` +1 且不写入；ACL 拒绝目录 + 自环/外部 junction 用例断言 `fin_dirs==3`、`partial`、`pv_dir_errors>=1`、`link_skip>=2`、字节精确 `400+600+250`、文件数 3、`pv_dir_reads<=6`、标签「部分/非完整」（`self._junctions`/`self._acls` 在 cleanup 清理，实测通过）。
  - 评审补充探针（`RDIR/probe3_v2_result.json` 与 `RDIR/size_apply_strict_result.json`，会话均 `lazy_compiles=0`、`owner_fails=0`）：
    - **无 `PreviewCalcSize` 时的显式步进与面板切换**：聚焦 `sub-1` 后 `dir_state="idle"`、`pv_dir_reads=2`（此前段落遗留累计值），在不点 `PreviewCalcSize` 下直接执行 `ScenRunSizeSteps(3)`（内部连续调 3 次 `PreviewSizeStep`），再开双面板、`PaneNavTo("R", folder-mix)` 导航右侧、选中右侧 `sub-2` 文件夹、`FocusPaneLeft`/`FocusPaneRight` 往返，5 个观测点 `pv_dir_reads` 序列为 `[2,2,2,2,2]`（增量 0），`enum_calls` 保持 `1` 不变，`dir_state` 全程 `"idle"`（`zero_reads_extra.ok=true`）。
    - **`PreviewSizeApply` 在 `running` 中的错误 `root` / 错误 `pid` 拒绝与正控**（`size-cancel` 40 子目录夹具，`ScenSizeStartRun(0)` 起步后队列 40 项、字节 0、`dir_state="running"`）：发送①正确 `pid` 和 `tok`、错误 `root`（`root+"-WRONG"`）的 `ok=true, bytes=999999` 包，②正确 `root` 和 `tok`、错误 `pid` 的包；随后 `ScenSnap` 快照仍为 `dir_state="running"`、`dir_bytes=0`、`dir_files=0`，`dir_stale_dropped` 从 `0` 精确变为 `2`、`pv_stale_dropped` 从 `0` 变为 `2`（`dir_stale_dropped` 全文件仅 `PreviewSizeApply` 拒绝分支递增，归因唯一）。正控紧接着发送完全匹配的 `bytes=77777, files=7` 包，`dir_bytes` 从 `0` 变为 `78077`（`78077 = 77777 + 300`，其中 `300` 为期间一次自然宿主 `Tick` 读取真实 300 字节目录页的增量，`dir_bytes` 增量非 300 整数倍的部分 `77` 只能来自正控载荷），证明合法包被正常接受。结束时 `PreviewStopSize` 落到 `stopped`、`dir_partial=true`、标签 `部分大小，非完整总值`。
- **结论**：**AC-04 通过**。静态 `PreviewSizeStep` 调用点核查 + 文件夹聚焦/上下导航/开关预览/双面板切换/选中切换全部实测 `pv_dir_reads` 增量 0。

### 2.5 AC-05 专项复核（同候选提交 `f01356f` 独立四项核对）

本节单独汇总 AC-05 要求的四项核对，明确区分「已实测」「静态核对」与「未覆盖缺口」。

1. **跨窗口回退 / 隔离（已实测）**：
   - 探针脚本与命令：`python -B D:/autostack/plan-artifacts/plan-015/explorer/review-evidence/round1/probes23_v2.py`（探针 2 段完整跑通并落盘 `RDIR/probe2_v2_result.json`，脚本后续探针 3 段的 `fm_path`/`msg` 脚本级笔误不影响已落盘的探针 2 结果；探针 2 全部断言数据完整）。
   - 三个真实独立进程（窗口 1、2 同时在线，分别串行做轻量 fixture 调用；窗口 2 关闭后再开窗口 3）共享隔离 `XDG_STATE_HOME`（位于 `RDIR` 下，绝不触碰用户配置目录），`AUTO_UI_APP_STORAGE` 未置 `"0"`（`McpAceP015` 在 `app_storage=True` 时从环境移除 `AUTO_UI_APP_STORAGE` 使宿主持久化开启）。结果：
     - 窗口 2 改 `dirA` 偏好并落盘 `storage.json` 后，已打开同目录的窗口 1 槽位/活动字段保持 `list/80/240/false` 完全不被推挤（`win1_live_not_pushed=true`）。
     - 窗口 1 进程内重新 `NavTo` 进出 `dirA` 仍用其进程内视图（`list/80/240/false`），未被他进程写盘实时改变；全新进程窗口 3 启动进入 `dirA` 正确恢复窗口 2 落盘的 `grid/150/280/true`（`fresh_win3_applied_win2=true`）。
     - 目录被删后 `NavTo` 失败进入 `list_phase="error"`（`not_found`），该目录已存的 `grid` 偏好不被应用，当前 `view_mode` 保持 `list`，不崩溃。
   - **结论**：跨进程持久化回退（重启恢复）、跨窗口不实时推挤、目录消失回退均实测通过。未覆盖缺口：宿主进程外对正在写入中的 `storage.json` 同一时刻做并发写冲突压力测试未做（本计划非并发存储需求）。

2. **同目录两侧偏好（已实测）**：
   - 正式测试 `test_ac02_same_dir_two_panes_keep_own_live_state`（3 轮全过）断言 `ScenSameDirTwoPane` 后 `l_vm=grid/r_vm=list`、`l_cw=136/r_cw=90`。
   - 评审补充探针在同一 `probe2_v2_result.json` 中进一步做了 `FocusPaneRight → FocusPaneLeft → FocusPaneRight` 焦点切换往返（用 `ScenSnap` 原子快照确认），两侧均保持同一路径 `dirA` 且各自 `vm/col_w` 仍为 `list/90` 与 `grid/136`（`same_dir_roundtrip_ok=true`）。
   - **结论**：会话内同目录两面板各自状态隔离实测通过。持久化记录按目录路径键控（最后写入者优先）与 SPEC 一致，已在 §2.2 说明。

3. **预览竞态（已实测 + 静态核对）**：
   - 静态核对：`PvCommitText`（`:8247`）检查全部五项——`preview_on`、`tok == pv_seq`、`pid == panel_id`、`dseq == dir_load_seq`、`path == preview_f_path` 以及 `preview_kind == "text"`；`PvImgApply`（`:8274`）检查同样五元组加 `preview_kind == "image"`；`PreviewSizeApply`（`:8485`）检查 `preview_on`、`preview_dir_state=="running"`、`tok == pv_scan_seq`、`pid == panel_id`、`root == preview_dir_root == preview_f_path`（`pv_scan_seq` 在每次 `PreviewRun`/`ResetDirectory`/`PreviewCalcSize`/`PreviewStopSize` 均递增，切换目录或焦点必然使旧 `tok` 失效）。三处拒绝分支均**只做计数递增（`pv_stale_dropped` / `dir_stale_dropped`）与 `return`**，无任何 `preview_*` 内容写入（已逐行读函数体核对）。
   - 已实测：正式用例覆盖迟到 `tok`、错 `pid`、错 `dseq`、旧图片令牌、停止/切换/关闭后的旧目录统计包与合法正控（`CONTROL-OK-TEXT`、真实大小统计完成）；评审补充探针补齐了 `PvCommitText` 单错 `path`、`PvImgApply` 单错 `preview_kind`、`preview_on=false` 拒收，以及 `PreviewSizeApply` 在 `running` 中单错 `root`、单错 `pid`（`dir_drop`/`pv_drop` 各精确 +2 且 `bytes=0` 不变）与正确包正控。全部判别计数器变化与期望一致。
   - **结论**：预览与统计竞态守卫实测与静态双重通过。

4. **无操作时的目录读取次数（静态 + 已实测）**：
   - 静态核对：`PreviewSizeStep` 的非测试场景调用点只有 `Tick` 中 `if .preview_dir_state == "running"` 分支（`:3459-3461`），而 `preview_dir_state` 初始为 `"idle"` 且只在 `PreviewCalcSize` 中置 `"running"`（grep 赋值点核对：`PreviewRun` 与 `ResetDirectory` 均重置为 `"idle"`）；UI 按钮仅绑定 `PreviewCalcSize`/`PreviewStopSize`，无自动计算入口。`PreviewSizeStep` 开头对 `preview_dir_state != "running"` 直接 `return`（在 `pv_dir_reads` 递增之前）。
   - 已实测：正式 `ScenFolderZero` 对多文件夹选中、`NavDown/NavUp`、预览开关往返断言 `pv_dir_reads` 增量精确 0、`enum_calls` 增量 0；评审补充探针覆盖未点 `PreviewCalcSize` 时的显式 `PreviewSizeStep`×3、开启双面板、`PaneNavTo` 右侧导航并聚焦文件夹、`FocusPaneLeft/Right` 切换往返，`pv_dir_reads` 序列 `[2,2,2,2,2]` 零增量且 `dir_state` 全程 `"idle"`。
   - **结论**：无显式计算时目录统计读取为零通过。注意区分：`NavTo` 目录本身的首包名称/首页属性读取（`enum_calls`）与「文件夹大小递归/单层统计读取（`pv_dir_reads`）」是不同计数器；本项核对的是目录大小统计读取为零（`pv_dir_reads`），文件夹切换时目录列表本身的正常枚举不计入目录大小扫描，SPEC 亦以 `pv_dir_reads` 增量为大小统计计数事实源。

5. **探针方法与缓存卫生总核**：
   - 所有评审自写窗口均使用 `t.McpAceP015(t.APP_ENTRY, t.CACHE_DIR, ...)`（默认亲和掩码 `0xF0`）、`log_path` 显式指向 `RDIR` 下文件（未写默认 `root` 目录日志）、隔离 `XDG_STATE_HOME` 在 `RDIR/probe-work*` 下；`try/finally: mc.close()` 全部执行。
   - 最终采用的探针会话（`probe1_ace.log`、`p2v2_win1/2/3.log`、`p3v2b_ace.log`、`size_apply_strict.log`）以及早期脚本级失败的会话日志中 `[ace-lazy] COMPILE` 全部为 **0**、`[ace-owner] failed` 全部为 **0**；每次探针后 `t.cache_ready(t.APP_ENTRY, t.CACHE_DIR)` 均为 `True`。收尾只读进程检查确认无任何命令行指向本检出 `auto-explorer` 的残留 `auto-ui-tool.exe` 窗口进程（外部 `edit-035` 进程未动）。

## 3. SD-01 / SD-02 与冻结文档增量核对

### 3.1 冻结文档增量清单与规范一致性核对

本计划对冻结/文档文件的改动清单（`git diff --name-only 02d8886 f01356f` 及 `5fe3934` 对比核对）：
- `SPEC.md`：§1.5 预览宽度口径改为模型 `preview_w`/`preview_style`（默认 240，范围 180..520）；新增 PLAN-015 SD-01 历史锚点与逐目录显示偏好条目；§1.7 新增 `PLAN-015 SD-01` 历史焦点/批选不复活条目；§1.8 整体改写为「PLAN-003、010；PLAN-015 SD-02 现行覆盖」（宽度、Quick View、令牌五元组竞态丢弃、类型与 8KB 回退、图片宿主差异、目录大小按需统计）；§2.5 新增预览大图宿主能力口径条目。
- `docs/DESIGN.md`：§9 新增「PLAN-015 现行实现回写（共享预览状态机、偏好迁移与位置锚点）」小节（历史锚点与槽位分离、偏好存储 v1、预览状态机与令牌世代、宿主媒体与大小入口能力差异）。
- `README.md`：更新预览/快速查看 F3 与 Alt+P/文本二进制/PDF/Word/图片宿主能力/文件夹大小按需计算与部分大小标识及不跟随链接/浏览现场与逐目录偏好段落（用户可读操作口径，与代码按钮文案「预览」「快看」「快速查看」「计算大小」「停止统计」一致）。
- 未新增或改动 `docs/specs/*.md` 以外的规格文件，仓内**不存在 `specs.json`**（`find . -name specs.json` 无结果，`.git` 亦查）。Plan frontmatter `supersedes_spec_components: []`、`new_spec_components: []`、`touched_goals: []` 与本仓现行惯例一致（已核对已归档 `docs/plans/archive/014-large-directories.md` 同为 `[]`；`SPEC.md` 为 canonical 文本源，merge 时可保持 `[]` 或将列表登记为非组件文本引用，不影响实质验收，建议保持现状）。

SD-01/SD-02 要点与代码一致性已逐项核验：
- `preview_w` 默认 240（`var preview_w int = 240`）、范围 `180..520`、步进 40（`PreviewWider`/`PreviewNarrower` 钳制），`preview_style` 为 `w-[Npx] shrink-0 ...` 并在视图 `:2769` 绑定 `style: .preview_style`；SPEC 写的固定断点类替换属实。
- `col_w_size` 默认 80、范围 `56..200`（`SetColWidth` 钳制、`PrefWriteEntry`/`PrefLoadCurrent` 解析范围一致），`col_size_style` 绑定在视图列表表头与行单元格（`:1477/:1546/:1980/:2049/:2480/:2549`），非只存在模型里。
- 会话锚点上限按 `panel_id` 48 条（`cnt_p - 47` 清退后加 1 = 48）、偏好 24 条 + 12000 长度双门 LRU、8 字段控制分隔编码、`F3` 在 `bind` 无双触发、`Alt+P` 保留、无裸空格绑定——均与代码实测一致。
- DESIGN §9 所述 `PrefLoadCurrent → RefreshView → NavRestoreAnchor` 顺序、`view_win_start` 窗口容量 12..48 钳制、状态机 `idle/running/done/partial/stopped`、非 VM 每步一个单层端点与 `pv_step_busy` 互斥，均与代码相符。

### 3.2 非阻断文档精度备注（SD 文字与代码的非实质细节偏差，均已实测/静态确认根因）

以下 3 处为 `SPEC.md` §1.8 括号补充文字中的措辞过度概括/字段名笔误，经核对**不构成 SD 与代码的实质矛盾、不导致任何 work-owned AC 不达标**（理由逐条写明），建议 merge 收尾做 docs-only 文字微调或在 Report 中注明，不阻断本计划复审通过：

- **N-1 · SPEC §1.8 快速查看关闭括号把 `PreviewToggle` 描述为等价「只关浮层 + `focus_owner="main-list"` + `focus_return_count` 递增」**：
  - 位置：`SPEC.md` §1.8「浮层打开期间 `focus_owner = "quick-view"`；关闭（按钮、F3 再次切换或关闭预览 `PreviewToggle`）只关浮层并令…」一句；代码 `app.at:8125-8139` `.PreviewToggle`。
  - 实测（`RDIR/probe3_v2_result.json` → `quick_view_close_via_previewtoggle`）：快速查看打开时 `preview_on=true`（`QuickViewOpen` 固定置 true），调用 `PreviewToggle` 后实际为 `qv_open=false`、`pv_on=false`（侧边预览也一并关闭）、`focus_owner="btn-preview"`、`fret`（`focus_return_count`）保持 `0`；同时 `sel_id` 保持原值不变（实测前后均为 0）、`sel_count` 不变。对照 `QuickViewClose` 按钮/F3 关闭路径实测为 `qv_open=false, pv_on=true, focus_owner="main-list", fret=1`（与 SPEC 主文和正式测试完全一致）。
  - 为何非阻断：①`focus_owner` 经全文件 grep `focus_owner ==` / `!=` 在非 `style:` 行**零命中**（仅驱动工具栏/按钮高亮样式环），`focus_return_count` 也仅作观测计数（除递增与快照输出外无消费者），不影响键盘路由或真实列表选择；②`Alt+P`/`PreviewToggle` 本职是切换预览面板开关（SPEC 同段亦写「保留工具栏预览开关与 `Alt+P`（`PreviewToggle`）」），预览开着时按 `Alt+P` 同时收起预览与浮层、高亮环落在刚操作的预览按钮上、列表 `selected_id` 保留，产品行为合理且符合 AC-03「快速查看关闭后焦点正确、批选不清」。仅是 SPEC 把 `PreviewToggle` 并列进 `QuickViewClose` 的同行为括号导致文字不精确。建议 merge docs-only 将该括号改为「关闭按钮、F3 再次切换或 `PreviewToggle` 关闭预览时均关闭浮层且不清批选；`QuickViewClose` 令 `focus_owner="main-list"` 并递增 `focus_return_count`」。
- **N-2 · SPEC §1.8 单层返回字段名写为 `dirs_json`，实际字段名为 `dirs_join`**：
  - 位置：`SPEC.md`「返回非链接子目录列表 `dirs_json`」；代码 `DirSizePage`（`api.at:731`）与前端均为 `dirs_join`（`\u001e` 分隔字符串）。SPEC 同段紧接着下一处已写「分隔串子目录直传」，实现内部自洽，仅一处字段名笔误。
- **N-3 · SPEC §1.8 链接判定括号「异常/不等则跳过并计 `link_dirs`」混合了 VM 与非 VM 口径**：
  - 位置：`SPEC.md`「（以 `fs.canonical(child)` 与词法子路径归一比较判定，异常/不等则跳过并计 `link_dirs`）」；非 VM 后端 `api.at:786` 实际是 `if c2 != "" && dir_page_norm(c2) != dir_page_norm(full)` 才计 `link_dirs` 跳过，`c2 == ""`（如 ACL 拒绝导致子目录 canonical 失败但 `is_dir` 为真）入队后在子目录自身读取时计 `pv_dir_errors` → `partial`；VM 前端 `:8458` 才是 `c2 == "" || 不等` 跳过。
  - 为何非阻断：非 VM 的处理方式刻意避免把「无权限读取的子目录」静默当成链接跳过（否则会漏计失败而把残缺大小误标为干净 `done` 总值），更严格地满足 AC-04「不把部分大小当总值」，且任何情况下都不会跟随链接递归。Plan §9 work 回执已如实写明非 VM `canonical` 非空才判链接的实现口径；仅 SPEC 括号中「异常…跳过」二字未区分 `c2==""` 的分流。建议 merge docs-only 将括号补明非 VM 仅「canonical 非空且不等」计链接跳过、canonical 失败的子目录计入部分失败。
- **N-4 · 8KB 字节/字符口径备注（非矛盾，仅测试样本边界未单独覆盖多字节跨边界）**：
  - 产品实现 VM 与后端非 VM 都调用 `read_text_range(..., 0, 8192)`（8192 字节上限），SPEC「UTF-8 前 8192 字节」与实现参数口径一致；测试 `test_ac03_types_text_binary_fallback_feedback` 断言 `l_len <= 8192` 是字符串长度口径，但样本 `long.txt` 为 `"0123456789"*2000` 纯 ASCII（20000 字节，`8192` 字节=字符），故断言有效。多字节 UTF-8 字符恰跨第 8192 字节时的边界截断/解码回退由宿主 `File.read_text_range` 原语决定（基线既有原语，本计划未改动），未在本套件单独构造跨边界多字节样本；未冒称已实测多字节跨边界情形。

## 4. 模块耗时与 3 轮 × 24 例精确 `wall_s`

### 4.1 实际命令、轮次结果与 test-discipline 阶段表

- 亲跑命令（工作目录 `D:/autostack/auto-explorer`，被审 `HEAD=f01356f009ad162265fb3bdb4fe07701d95ae292`）：`python -B tests/test_navigation_preview.py -v`（外层由 `RDIR/run_formal_round.py <n>` 以 `subprocess.run` 直接捕获 stdout/stderr 并用 `perf_counter` 计 `outer_wall_s`，原始终端文本存 `RDIR/formal_round{1,2,3}_stdout_stderr.txt`，汇总 JSON 存 `formal_round{1,2,3}_summary.json`）。
- 三轮结果（stdout/stderr 中 `Ran ...` 行位于 unittest 的 stderr）：
  - R1：`rc=0`，`Ran 24 tests in 122.825s`，`OK`（0 failures、0 errors、0 skipped）；`outer_wall_s = 123.063995s`；逐例 `wall_s` min/median/max = **2.850780 / 5.386174 / 6.989919s**；24/24 `le_10s=True`、`lazy=0`、`owner_fails=0`、`ok=True`；`cache_ready` 前/后均 `True`；`HEAD` 不变、`git status --short` 空。
  - R2：`rc=0`，`Ran 24 tests in 124.608s`，`OK`（0/0/0）；`outer_wall_s = 124.775793s`；min/median/max = **2.865663 / 5.407663 / 7.482524s**；24/24 预算/lazy/owner/ok 全过；`cache_ready` 前/后均 `True`；`HEAD` 不变、工作区干净。
  - R3：`rc=0`，`Ran 24 tests in 128.336s`，`OK`（0/0/0）；`outer_wall_s = 128.640683s`（跑前占用门 20.001s 睡眠等待单列在外，不含于该值）；min/median/max = **2.854041 / 5.461615 / 7.525088s**；24/24 预算/lazy/owner/ok 全过；`cache_ready` 前/后均 `True`；`HEAD` 不变、工作区干净。
  - 72/72 次执行的 `CASE_WALL` 行全部存在、24 个方法名集合每轮均与 AST 提取的当前 `def test_*` 集合精确相等（`case_names_exact_match=True`），三轮 72 个 `wall_s` 全局最小/最大为 **2.850780s / 7.525088s**。正式 `test_navigation_preview_timings.json` 当前键数实测为 24，且本评审逐例核对仅以各轮 stdout 的 `CASE_WALL` 为准（避免跨轮合并残留误导）。

| Test module / actual scope | Result and executed/excluded counts | Preparation/build | Discovery | Tests | Cleanup | Total wall time |
|---|---|---|---|---|---|---|
| `tests/test_navigation_preview.py` 完整默认 24 例（R1，命令 `python -B tests/test_navigation_preview.py -v`，HEAD `f01356f`，debug 工具未重编） | `Ran 24 tests` `OK`；执行 24 / 通过 24 / 失败 0 / 跳过 0；其他计划套件排除未跑（范围纪律） | 复用源绑定预热缓存（`cache_ready=True`，未重跑 `--prepare`、零构建）；跑前占用门 `sleep_wait_s=0.0s`（门 `gate_wall_s=6.918s`）单列在外 | 未单独拆出（含于 `outer_wall_s - Tests` 的 `0.238995s` 内） | 122.825s（unittest 自报 `Ran 24 tests in 122.825s`，含逐例 LIFO 清理预算门） | 未单独拆出（各例关会话/ACL 恢复/临时目录删除含于该例 `wall_s`；模块 `tearDownModule` 写 JSON 含于残余 0.239s） | **123.063995s**（外层 `perf_counter`） |
| 同模块完整 24 例（R2） | `Ran 24 tests` `OK`；执行 24 / 通过 24 / 失败 0 / 跳过 0 | 复用源绑定预热缓存，未重跑 `--prepare`；跑前占用门 `sleep_wait_s=0.0s`（`gate_wall_s=7.051s`）单列在外 | 未单独拆出（含于残余 `0.167793s` 内） | 124.608s | 未单独拆出（含于逐例 `wall_s`；模块 teardown 含于残余） | **124.775793s** |
| 同模块完整 24 例（R3） | `Ran 24 tests` `OK`；执行 24 / 通过 24 / 失败 0 / 跳过 0 | 复用源绑定预热缓存，未重跑 `--prepare`；跑前占用门因他方瞬时 `rustc` 1 个做 20s 分片等待，`sleep_wait_s=20.001s`（`gate_wall_s=34.405s`）**单列、不计入 Total wall time** | 未单独拆出（含于残余 `0.304683s` 内） | 128.336s | 未单独拆出（含于逐例 `wall_s`；模块 teardown 含于残余） | **128.640683s**（不含占用等待 20.001s） |
| 评审自写定向探针（非正式套件用例，单列透明披露，不冒称正式 24 例之一） | 最终有效 4 组探针结果覆盖：前进截断补充（`probe1_result.json`）、跨窗口/目录消失/双面板焦点往返（`probe2_v2_result.json`）、竞态单变量反例/无操作零读取/快速查看关闭路径（`probe3_v2_result.json`）、严格大小回包错误 root/pid 与正控（`size_apply_strict_result.json`）；关键核查项全部通过 | 复用同一正式 `CACHE_DIR` 只读缓存；各探针对应前次占用门 `sleep_wait_s` 分别为 `0.0s`（probe1 最终重跑轮门）、`0.0s`（`probes23_v2_pre`）、`60.002s`（`probe3_v2_pre`，他方 4 个编译进程有界等待）、`0.0s`（`size_strict_pre`），均单列在外 | 不适用（独立脚本直接驱动 `McpAceP015`） | 未按 unittest 逐例拆时（非正式 10s 用例预算对象；probe1 脚本内自报 `wall_s=8.8s`，其余各会话步骤 JSON 已留存） | 每个会话 `mc.close()` 均在 `try/finally` 内完成，已核无残留 `auto-explorer` 窗口进程 | 各最终探针会话 `lazy_compiles=0`、`owner_fails=0`，不计入正式套件墙钟 |

### 4.2 3 轮 × 24 例逐例精确 `wall_s` 完整表

下表数值逐字取自三轮 stdout `CASE_WALL` 行（6 位小数），三轮全部 `lazy=0`、`owner_fails=0`、`ok=True`，故下表不重复列 72 个全零列，统一在表后声明；「三轮均 ≤10s」按未四舍五入原值 `<= 10.0` 判定。

| 用例方法（`tests/test_navigation_preview.py`） | R1 `wall_s` | R2 `wall_s` | R3 `wall_s` | 三轮均 ≤10.0s |
|---|---:|---:|---:|:---:|
| `test_ac01_5000_pos3200_go_back_restores_anchor_and_window` | 6.293814 | 6.397975 | 6.467681 | 是 |
| `test_ac01_5000_pos3200_go_up_restores_anchor` | 6.244207 | 6.456588 | 6.528973 | 是 |
| `test_ac01_anchor_deleted_neighbor_fallback` | 6.989919 | 6.751057 | 7.242386 | 是 |
| `test_ac01_batch_selection_not_resurrected_small_dir` | 4.093112 | 4.116628 | 4.158541 | 是 |
| `test_ac01_empty_dir_start_fallback_and_old_preview_cleared` | 6.484075 | 6.461436 | 6.730493 | 是 |
| `test_ac01_sort_change_anchor_restore_by_path` | 5.432510 | 5.479254 | 5.446293 | 是 |
| `test_ac01_two_sides_history_isolated` | 3.320975 | 3.379313 | 3.611818 | 是 |
| `test_ac02_corrupt_storage_file_restart_defaults` | 6.001004 | 5.736417 | 5.973545 | 是 |
| `test_ac02_malformed_pref_fields_fallback_defaults` | 2.874729 | 3.116382 | 2.854041 | 是 |
| `test_ac02_pref_lru_cap_evicts_oldest` | 4.896652 | 5.189662 | 4.906046 | 是 |
| `test_ac02_restart_restores_per_dir_prefs` | 6.042863 | 6.016044 | 6.053352 | 是 |
| `test_ac02_same_dir_two_panes_keep_own_live_state` | 3.361573 | 3.125015 | 3.139809 | 是 |
| `test_ac02_valid_record_applied_and_malformed_sibling_ignored` | 2.850780 | 2.865663 | 2.901419 | 是 |
| `test_ac03_preview_follow_and_stale_text_packets` | 3.900720 | 3.886825 | 3.844295 | 是 |
| `test_ac03_preview_follows_active_panel_switch` | 4.655808 | 4.690826 | 4.732402 | 是 |
| `test_ac03_quick_view_focus_selection_and_guards` | 5.390292 | 5.503201 | 5.775789 | 是 |
| `test_ac03_types_pdf_word_and_image_width_race` | 6.743997 | 6.657704 | 7.014358 | 是 |
| `test_ac03_types_text_binary_fallback_feedback` | 4.600552 | 4.649209 | 4.659842 | 是 |
| `test_ac04_explicit_calc_progress_and_exact_total` | 5.382057 | 5.426777 | 5.476937 | 是 |
| `test_ac04_natural_timer_progress_and_completion` | 6.970874 | 7.482524 | 7.525088 | 是 |
| `test_ac04_partial_failure_acl_and_junction_no_follow` | 5.452416 | 5.388548 | 5.956924 | 是 |
| `test_ac04_select_folder_zero_recursive_reads` | 3.817342 | 4.421696 | 4.923487 | 是 |
| `test_ac04_stop_and_late_replies_discarded` | 6.894029 | 7.002624 | 7.284314 | 是 |
| `test_ac04_switch_and_close_cancel_work` | 4.127111 | 4.402493 | 5.124237 | 是 |
| **本轮 min / median / max（s）** | **2.850780 / 5.386174 / 6.989919** | **2.865663 / 5.407663 / 7.482524** | **2.854041 / 5.461615 / 7.525088** | **72/72 全 ≤10s** |
| **本轮 `Ran ...` 与 `OK` 原行 / `rc`** | `Ran 24 tests in 122.825s` `OK`（`rc=0`） | `Ran 24 tests in 124.608s` `OK`（`rc=0`） | `Ran 24 tests in 128.336s` `OK`（`rc=0`） | — |
| **外层 `outer_wall_s`（s）** | 123.063995 | 124.775793 | 128.640683 | 占用等待单列：R1 0s、R2 0s、R3 20.001s |
| **`lazy` / `owner_fails` / `ok=True` / `cache_ready` 前·后** | 72 行对应本轮 24/24 `0` / `0` / 全 `True` / `True·True` | 本轮 24/24 `0` / `0` / 全 `True` / `True·True` | 本轮 24/24 `0` / `0` / 全 `True` / `True·True` | 全零核对通过 |

## 5. Findings、剩余边界、验证缺口与 DEBTS 建议

### 5.1 Findings 汇总

- **阻断性 findings：无。** 无 work-owned AC 不达标，72/72 正式用例执行 `wall_s <= 10.0s`（全局最大 7.525088s），无缺失逐例计时，`lazy` 与 `owner_fails` 全 0，缓存与源码 SHA-256 全程绑定一致，工具未重编，HEAD 与工作区保持干净。
- **非阻断文档精度项**：`N-1`（`PreviewToggle` 关快速查看的 `focus_owner`/`focus_return_count`/`pv_on` 行为与 SPEC §1.8 括号描述差异）、`N-2`（`dirs_json` 字段名笔误，实为 `dirs_join`）、`N-3`（非 VM canonical 空子目录计部分失败而非链接跳过，SPEC 括号混写「异常跳过」）——位置、实测值、代码行号与非阻断理由见 §3.2。建议 merge 阶段做 docs-only 微调（若修改 SPEC 文字，按仓规确认是否影响已绑定缓存：`cache_ready` 的 `watched_files` 为源码/依赖文件而非 `SPEC.md`——本评审实测 `SPEC.md` 在 3 轮运行中未变且所有缓存比对通过；merge 若改 `SPEC.md` 可另行确认缓存 manifest 是否包含它，稳妥起见 merge 后复测 `cache_ready`）。

### 5.2 剩余边界、验证缺口与验证车道（如实披露，未冒称通过）

1. **宿主车道覆盖**：本次实测仅为 **Windows ACE 非 VM 包面车道**（`--internal-vm-exec-ace`，Windows 11 VMware 主机，工具为 debug `auto-ui-tool.exe`）。VM 原生分支（`image.thumb(path,512)` 大图 URI、`file.read_text_range` VM 原语、`fs.read_dir`/`fs.canonical` 每步最多 8 目录同步统计）已写但**未在 VM 轨实测**；**Linux A2R 真窗**与 **Vue 生成/交互**未跑（关联既有阻断债 `EXPLORER-013-A2R`、`EXPLORER-010-VUE` 及 PLAN-018 的 A2R 交付车道差异；PLAN-018 对本计划 ACE 预览断言无冲突，本套件 3 轮全绿实证）。`src/back/api.ts` 的 `fs_dir_size_page` 封装为静态核对，未在浏览器/Vue 车道实际请求。
2. **物理键鼠与 UI 手势未注入**：遵循不抢前台纪律，未用物理 `SendInput` 注入 `F3`/`Alt+P`；`F3` 经验证在 `bind` 原始键名声明（无 `action` 重复绑定），并通过场景/外部消息车道验证 `QuickViewToggle`/`Open`/`Close` handler。像素级点击「-/+」调节预览宽、表头列宽像素拖拽手柄未做（当前提供模型消息 `SetColWidth` 与动态 `col_size_style` 绑定及预览头 `-`/`+` 按钮 `PreviewNarrower`/`PreviewWider`，无表头拖拽手柄 UI）。
3. **物理像素滚动偏移不可读**：ACE 宿主列表无 `controller`/`onscroll`（SPEC §1.5 既有宿主边界），滚动位置恢复事实源为模型窗口起点 `view_win_start` 与焦点路径 `scroll_anchor_path`，不伪称恢复物理像素级 scroll offset；5000 项第 3200 项恢复实测 `view_win_start + selected_id == 3200` 与窗口起点/窗内偏移一致。
4. **8KB 多字节跨边界与 `ClearSelFilter` 框架边界**：多字节 UTF-8 字符跨 8192 字节边界的截断形态由宿主 `File.read_text_range` 原语承担，本套件未单独覆盖跨边界多字节样本（见 N-4）。基线 `ClearSelFilter` 懒批次约 4.2MB 超本工具 8MiB 瞬时 CAS 双缓冲存盘预算（每会话易重编译），属既有框架层边界，非本计划引入，本套件未将其纳入预热/调用集（SPEC/README 已披露 Esc 既有语义不抢占）。未外部调用未预热的 `SwapPanes` 根消息，故锚点跨 `SwapPanes` 的动态面板交换只做了静态键控与槽位互换核对（见 §2.1 缺口说明）。
5. **共享主机争抢敏感性**：work 曾在外部测试把整机 CPU 拉到 93–100% 时出现用例超时；本次终审在严格执行占用门（CPU ≤60%、无编译进程，实测三次跑前 CPU 最大 10%/13%/43%）下三轮全部通过且最大单例仅 7.525s，与「争抢为外部原因、低负载裕量充足」判断一致。统一全套回归（PLAN-011–017）按 ROADMAP 留待七项全部归档后独立执行，不在本终审执行。

### 5.3 建议 merge 登记的 AutoOS DEBTS 候选项（仅登记已知产品限制/技术债，供父代理 merge 判断）

- 若既有台账尚未涵盖，可建议补充或关联以下已知边界条目（非本计划新引入的阻断债，部分可并入既有债务描述）：
  - `EXPLORER-010-VUE`（既有）：PLAN-015 的 `api.ts` `fs_dir_size_page` 与 Vue 预览/快速查看交互随 Vue 生成阻断未实测，需既有债覆盖。
  - `EXPLORER-013-A2R`（或既有 A2R 宿主债）：PLAN-015 的 VM/A2R 图片大图（`image.thumb 512`）与 VM 同步目录统计步进未在 VM/A2R 真窗实测。
  - 非 VM ACE 图片预览仅信息卡（无大图 URI）为宿主能力降级口径（SPEC §1.8/§2.5 已载）；表头大小列宽暂无像素拖拽手柄（仅 `SetColWidth` 模型入口，当前 UI 未见列宽拖拽手柄——预览宽已有 `-`/`+` 按钮）；`ClearSelFilter` 懒批次约 4.2MB 超 8MiB 瞬时 CAS 双缓冲预算为工具框架层边界。是否单独开新 DEBTS 条目建议由 merge 对照 AutoOS `docs/plans/DEBTS.md` 去重后决定。

## 6. 待 merge 收尾门核对清单（T-06 / AC-06）

以下均属 merge 阶段待办，本终审未代为执行或修改：

1. **Plan 状态与复审回执**：父代理 docs-only 提交本文档后，在 `docs/plans/015-navigation-preview.md` §9 记录独立终审 `pass`（绑定 `reviewed_commit = f01356f009ad162265fb3bdb4fe07701d95ae292`、复审范围 `review_scope: final`、本 Review 文件 `docs/reviews/plan-015.md`），T-05 勾选 `[x]`；merge 收尾完成后将 `status` 改为 `archived`、`current_step: 6`、`updated_at` 更新并归档到 `docs/plans/archive/015-navigation-preview.md`（参照 `014-large-directories.md` 归档惯例；T-06 在 merge 完成时勾选）。若 merge 顺手修订 §3.2 的 3 处 SPEC §1.8 文字，建议保持纯文档措辞修订并复测 `cache_ready`。
2. **正式 Report**：撰写并提交 `docs/reports/plan-015.md`，包含交付提交（`e062797` 检查点、rebase 后 `impl=b704293`、Plan 回执 `f01356f`）、base `5fe3934` 与集成基线 `02d8886` 追溯、交付文件清单与 SHA-256、验证范围（仅 `tests/test_navigation_preview.py` 24 例 + 评审定向探针；复用 `--prepare` 明确标复用）、test-discipline 阶段表与三轮 min/median/max、宿主边界与未测项、AC-01..AC-06 状态映射（AC-05 独立复审已闭环、AC-06 在 merge 登记远端与 AutoOS pin 后闭环）。
3. **ROADMAP 与 README 链接一致性**：将 `docs/ROADMAP.md:15` E 行链接从 `plans/015-navigation-preview.md` 更新为 `plans/archive/015-navigation-preview.md`，并按 B/C/D 行惯例补复审 `reviews/plan-015.md` 与报告 `reports/plan-015.md` 链接（必要时如实简述宿主车道范围）。README 当前无直接指向 `docs/plans/015-navigation-preview.md` 的链接（grep 核对仅 PLAN-007 与 `013-dual-pane.md` 链接），Plan 归档不会破坏 README 链接；README 第 9 行「当前处于立项阶段」为既有旧描述，可在 merge 文档收尾顺带审视，但非本计划引入。
4. **远端普通快进提交核对**：当前本地 `main`、`origin/main` 与 `git ls-remote origin main` 均为 `f01356f...`（远端已包含本候选提交）。merge 后续 docs 提交后须确认 `origin/main` 仍是合并提交祖先、以普通快进 `push` 推进（无强推、不改写已推历史），再核对远端 SHA 与本地一致。
5. **AutoOS gitlink pin 与健康门**：在 AutoOS 父仓侧更新 Explorer gitlink 指向最终 merge 后的交付提交（或按 AutoOS 组合流程指定的交付提交），执行只读/规定健康门 `scripts/check-app-submodules.ps1` 验证组合健康，并在 `docs/reports/plan-015.md`（或 Plan 归档回执）记录 pin 提交与健康门输出摘要（对应 AC-06「核对远端提交与 AutoOS 组合指针」）。本终审未进入或修改 AutoOS 父仓。
6. **DEBTS 登记与文档增量确认**：按需登记 §5.3 边界债务（去重后）；确认 `supersedes_spec_components`/`new_spec_components`/`touched_goals` 保持 `[]`（与本仓 PLAN-014 归档惯例一致），不生成 `specs.json`；PLAN-007 边界文件保持未改动（已核）。
7. **仓外 scratch 清理与 retention registry**：评审证据保留在 `RDIR`（`D:\autostack\plan-artifacts\plan-015\explorer\review-evidence\round1`）供追溯，仓内无临时文件。merge 收尾时按 AutoOS retention registry 规则更新保留登记并清理正式 case-work 临时残留（`formal/case-work` 下失败用例保留目录，本次三轮全部通过已自动删除各自 tmp，可只读核查）；不删除正式缓存与 `--prepare` 证据所需目录。
8. **统一全套回归按 ROADMAP 独立执行**：PLAN-011 至 PLAN-017 七项**全部归档**后，按 `docs/ROADMAP.md#plan-011-至-017-验证安排` 独立执行一次 Explorer 全套回归（ROADMAP `:35` 明确七项全部归档是触发条件，PLAN-017 单独完成不计）；不作为本计划复审或 merge 的前置，本终审严格遵守范围纪律未执行其他计划套件。
