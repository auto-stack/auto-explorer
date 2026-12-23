# PLAN-015 · 导航现场恢复与快速预览交付报告

## 1. 交付范围、提交追溯与远端/组合指针索引

- **Plan**：`PLAN-015`（`plan_revision: 2`），本版路线图 **E** 项（[ROADMAP](../ROADMAP.md)，归档 Plan [015-navigation-preview.md](../plans/archive/015-navigation-preview.md)）。验证范围严格按 Plan §6 与 [ROADMAP 统一验证安排](../ROADMAP.md#plan-011-至-017-验证安排)：**执行、复审与合并只验证本计划新增的导航历史锚点、逐目录显示偏好、预览竞态/快速查看与按需目录大小统计专项**；未跑其他计划套件，**PLAN-011–017 统一全套 Explorer 回归留待七项（含 017）全部归档后独立执行一次，不作为本计划合并前置，本报告不将其标为通过**。下载集成仍归 PLAN-007（`docs/plans/007-downloads-featurepack.md` 未被本计划触碰），未写 `specs.json`。
- **交付内容**：
  - **历史与位置锚点（AC-01 / SD-01）**：窗口级会话锚点平行数组按 `panel_id + "\u001e" + dir_path` 键控（左右侧互不污染，每侧上限 48 条清退最旧），离开目录记录焦点路径、窗内偏移 `sa_off` 与绝对视图位置 `sa_pos`；`NavTo`（含 `GoBack`/`GoForward`/`GoUp`/`OpenItem`/`PaneNavTo` 等全部汇聚入口）在数据到达后按 `PrefLoadCurrent → RefreshView → NavRestoreAnchor` 恢复。`RefreshView` 支持 `view_win_start` 有界滑动窗口物化（循环 `view_indices[ws_f+f2]`，行 `id` 与 `selected_id` 仍为 `files_view` 内下标，单窗物化钳 ≤48 行），5000 项第 3200 项恢复不膨胀 VNode；非 VM 深位置恢复发布已入 `d_name` 的全名表计数（不新增枚举 `enum_calls`）。锚点删除/不在当前视图时按原位置定位相邻可见项（`neighbor`），无可见项回退列表起点（`start`）并清空旧预览。批选由 `ResetDirectory→ResetSelection` 清空不复活。`col_w_size`/`col_size_style`/`view_win_start` 三个新槽位字段已同步到全部 52+52 标准镜像保存块、37+37 加载块与 3 组 `sw_`/`sw_cl_` 交换块（复审静态脚本零缺失）。
  - **跨会话逐目录偏好（AC-02）**：`storage` 键 `fileman.dir_prefs`（全轨道读写）仅存 `view_mode`、`sort_col`、`sort_dir`、`col_w_size`（56..200px，默认 80）、`preview_on`、`preview_w`（180..520px，默认 240）；上限 **24 条**、编码总长 ≤12000 字符，单调 `seq` 从队首 LRU 清退最久未写入项。只在显式改设置时写入，只在 `NavTo` 成功进入目录时应用，**不实时推挤**同目录另一已开面板，也不重置未存过偏好的目录设置。字段白名单/纯数字范围严格校验；损坏 `storage.json`（宿主回退空表）、坏字段、坏 JSON 文件或持久化不可用均回退默认/继承当前设置；目录消失时 `NavTo` 失败不进入应用分支。大小列宽当前提供模型消息 `SetColWidth` 与动态样式绑定（表头拖拽手柄缺口如实登记 DEBTS）。
  - **共享预览、快速查看与竞态（AC-03 / SD-02）**：共享预览宽度可调（`preview_w` 180..520px、步进 40、预览头 `-`/`+` 按钮、`preview_style` `w-[Npx]`），保留 `Alt+P` 侧边开关与上一项/下一项/关闭。快速查看浮层（`QuickViewToggle/Open/Close/Prev/Next`）与侧边共享 `preview_*` 状态，快捷键 `F3`（`bind` 单声明，避开裸空格 `" "` 与多选/按钮激活冲突；`actions` 无重复 F3），保留工具栏「快看」与预览头「快速查看」按钮；输入聚焦、地址编辑、菜单/模态打开时守卫拒绝；关闭（`QuickViewClose`/F3）回 `focus_owner="main-list"`、`focus_return_count` 增 1 且不清批选。每次 `PreviewRun` 递增 `pv_seq` 与 `pv_scan_seq`，文本 `PvCommitText(pid, tok, dseq, path, txt, total)`、图片 `PvImgApply(tok, pid, dseq, path, uri)`、大小回包 `PreviewSizeApply` 提交前核对完整令牌及 `preview_on`/`preview_kind`/根路径，失配只计 `pv_stale_dropped`/`dir_stale_dropped` 丢弃；切换活动面板末尾 `PreviewRun` 跟随新活动侧焦点。支持文本 UTF-8 前 8192 字节（宿主原语截断）、NUL/非 UTF-8/读取失败回退 `other` 信息卡并给说明、PDF/DOC/DOCX 元信息卡带 `PDF/Word` 提示、其他格式明确不支持反馈、图片 VM 512 `image.thumb`（经令牌守卫）/非 VM 图片元信息卡与宿主提示。
  - **按需目录大小统计（AC-04）**：选中文件夹 `idle` 只显示已知属性，`pv_dir_reads` 与 `enum_calls` 增量均为 0。点击「计算大小」（`PreviewCalcSize`）才置 `preview_dir_state="running"` 并开启模型定时器门 `.running=true`（修复了不开 `running` 时宿主根定时器不触发导致自然计时停在 0 的真实缺陷）；完成/手动停止/取消恢复 `.running = (load_active && !load_paused)` 自动停表。非 VM 每步仅一个单层后端 `fs_dir_size_page`（`pv_step_busy` 互斥防并发 `.wait`），VM 每步最多 8 目录同步 `fs.*`（未实测）。后端 `src/back/api.at` 与 `src/back/api.ts` 新增 `fs_dir_size_page`/`DirSizePage`（`dirs_join` 为 `\u001e` 分隔子目录路径串）：单层最多 1500 项（超出 `trunc=true` 计不完整）、只累加当前层普通文件、目录链接仅在 canonical 非空且与词法路径不等时跳过计 `link_dirs`（junction 防环），`canonical` 失败（如 ACL 拒绝）子目录入队读失败计入 `pv_dir_errors` → `partial`；部分/停止/截断均置 `preview_size_partial=true` 并在标签写明「部分大小（非完整总值）」，绝不把部分大小当总值。附带等价优化：非 VM `NavTo` 的 `d_size/d_mtime/d_isdir` 占位改局部列表收集后一次赋值（消除每 5000 项 15,000 次模型字段 `.push`）。

- **提交与复审追溯链**（均在 `D:/autostack/auto-explorer` `main`，按 Plan §8 未建独立 worktree；远端推送均为普通快进，无强推、未改写远端已推送提交）：
  - 立项起点 base：`5fe3934ae86addcd37312502787aeda78bd5a3cd`。本地首检查点 `e062797a1adbec20f015f16ba93837211d76cef2` 与后续提交 `e4632e4`/`8420ff7` 期间，外部同步把 `e062797` 推上远端且 PLAN-018 在远端 `main` 交付 5 个提交推进至 `02d8886b3f6b41d9ef6dea77b3c30d1a276f9a9a`；父代理仅对**未推送**的 2 个本地提交执行 `git rebase origin/main`（零冲突；`git range-diff e062797..e4632e4 02d8886..b704293` 实测 `1: e4632e4 = 1: b704293` 补丁完全等价），随后重跑 `--prepare` 与全套测试刷新证据并推送。
  - `impl`（rebase 后实现/测试/规范提交）：**`b70429304479871c83cda67da1e01b91748fe91a`**；其后的纯 Plan 回执提交即 Round 1 独立终审 `reviewed_commit`：**`f01356f009ad162265fb3bdb4fe07701d95ae292`**（实测 `git diff --name-only b704293 f01356f` 仅 `docs/plans/015-navigation-preview.md`）。`reviewed_commit` 已普通快进推送并经 `git ls-remote origin main` 核对等于该 SHA。
  - 独立终审 `pass` Review 文档 docs-only 提交：`92c80ef1e9a4bef1204719508f32553a78ee3c09`（[Review](../reviews/plan-015.md)）；Plan `reviewed` 状态与 §9 回执提交：`e20c0b50832a6e9043b60981227988944ee63580`（`git diff --name-only f01356f e20c0b5` 仅 Review/Plan 文档，产品代码/测试 `src/`、`tests/` diff 为 0）。`reviewed` 提交亦已普通快进推送。
  - 归档/报告 merge 提交 **`5b4ecb10ce01ed856cc04711ea33faaa133d0be4`**（`git mv` 归档、报告、ROADMAP/README 链接与 SPEC N-1/N-2/N-3 纯措辞闭合）已普通快进推送（`e20c0b5..5b4ecb1`），推送后 `git ls-remote` 核对 Explorer 远端 `main` 等于该 SHA。最终 `cleaned` 回执提交在其之上仅改本报告与归档 Plan §9（不含 `src/`、`tests/`），其 SHA 见归档 Plan §9 回执说明与推送后远端核对/交付回复（不在提交内自指哈希）；自 `reviewed_commit`（`f01356f`）至最终 `cleaned` 提交 `src/` 与 `tests/` diff 均为 0。
  - AutoOS 指针与 DEBTS（全部在隔离临时 clone 完成，本机 `D:/autostack/auto-os` 工作区未触碰）：gitlink pin 提交 **`3085ce5799db95a6ef0a31e8fd26491698baac7f`** 将 `apps/auto-explorer` 固定到 `5b4ecb10ce01ed856cc04711ea33faaa133d0be4`（远端 `git ls-tree` 实测 `160000 commit 5b4ecb10ce01ed856cc04711ea33faaa133d0be4\tapps/auto-explorer`）；DEBTS 提交 **`1af2491833661dc5dded97439520df21a9118533`** 已普通快进推送，实测 AutoOS 远端 `main` 等于该 SHA；`check-app-submodules.ps1` 健康门 4 次均 `rc=0`、`healthy`、`manifest_repo_entries=28 missing_pac_at=0`。临时 clone 已在 `git submodule deinit -f --all` 后删除，`D:/autostack` 下 `tmp-plan015-os-closeout-*` 为 0。

## 2. 验证范围、复用准备回执与 test-discipline 计时

### 2.1 范围与复用准备（未在测试体内构建、未重编工具、未重跑 prepare）

- 只执行 `tests/test_navigation_preview.py`（24 个 `test_*` 方法，0 skip）及独立评审针对 AC-05 编写的仓外定向探针；未执行其他计划套件。正式运行命令：`python -B tests/test_navigation_preview.py -v`。
- **复用体外 `--prepare` 证据（rebase 后刷新回执，非 work 提交后重跑）**：`formal/prepare_receipt.json`：`prepare_wall_s=649.695`、`cache_ready=true`、`converged_lazy_zero=true`、`warmed_messages=72`；passes `lazy_compiles/owner_fail_lines/wall_s` = `[(72, 0, 559.17), (0, 0, 60.692)]`（pass 1 `wall_s=559.17`、pass 2 `wall_s=60.692`）；内部占用门 `occupancy_waits_5s_slices=4`（约 21.9s 分片等待，与测试墙钟分开）；`tool_sha256=3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`（debug `D:/autostack/auto-ui/target/debug/auto-ui-tool.exe`，全程未重编、未跑 cargo/rustc/`--release`）。
- **测试驱动披露（非 oracle 代替断言）**：为规避本宿主 MCP fixture 跨消息状态快照发布滞后（5000 元素平行数组每次发布约 0.4–1.2s 滞后，直接串发十几条消息会人为拖超 10s 预算），套件采用与 PLAN-014 `Scen*` 同型的场景架构：预热的 `Scen*` handler 内部顺序调用**真实产品入口与真实提交处理器**（`NavTo`/`GoBack`/`GoForward`/`GoUp`/`SelectItem`/`ToggleSel`/`SetViewMode`/`SortBy*`/`SetColWidth`/`PreviewToggle`/`QuickView*`/`PreviewCalcSize`/`PreviewStopSize`/`PreviewSizeStep`（含真实 `fs_dir_size_page(...).wait`）/`PvCommitText`/`PvImgApply`/`PreviewSizeApply` 等），末尾一次性写原子 JSON 检查点 `diag_str1` 并递增 `diag_seq`；Python 只轮询极小 `diag_seq` 再读一次 JSON 后用 Python 精确断言（含 Python `os.walk`/文件删除/`storage.json` 磁盘解析 oracle）。外部真实消息入口（`PreviewToggle` 开关、`PreviewCalcSize` 自然定时器触发、以及评审补充外部 `NavTo` 目录不存在探针）另直接经 MCP 驱动验证。**全部正式用例零非 `dark_mode` 标量注入**；自然定时器用例零手动 `Tick` 且断言 `tick_count` 增长与扫完 `running=false` 自动停表。测试进程默认绑 4 核亲和 `0xF0`（仅调度位置设置，不改时钟/预算/断言；与 PLAN-014 同口径）。
- 测试过程中发现并修复的真实产品缺陷（均已包含在 `impl` 并经独立复审核实）：①按需统计未开启模型 `running` 导致非 VM 宿主根定时器不触发、点计算后停在 0 进度（已补 `running=true` 开启与完成/停止/取消恢复停表，并由自然定时器用例实测自动完成）；②后端目录链接判定把 ACL 拒绝导致 `canonical` 为空的子目录误判为链接跳过从而漏报失败成 `done`（已改为仅 canonical 非空且路径不等才跳链接，失败目录如实计 `pv_dir_errors` → `partial`）。另有 `NavTo` 局部占位列表等价性能优化。

### 2.2 test-discipline 模块/阶段耗时表

| Test module / actual scope | Result and executed/excluded counts | Preparation/build | Discovery | Tests | Cleanup | Total wall time |
|---|---|---|---|---|---|---|
| `tests/test_navigation_preview.py` work 正式全量单轮（post-rebase `impl` 上） | `Ran 24 tests in 132.520s` `OK`，执行 24 / 通过 24 / skip 0；逐例 min/median/max = 3.123281/5.6953535/7.367433s | 复用源绑定体外 `--prepare` 缓存（跑前 `cache_ready=true`、未重跑 prepare）；跑前占用门等待 `1.787s` **单列在外**（CPU 前/后 19%/12%） | 未单独拆出 | 132.520s（24 例合计 unittest 自报） | 含于逐例 LIFO 清理预算门（未单独拆出；预算门计入口径含清理） | 外层子进程总墙钟 `outer_wall_s=132.708s` |
| 同模块完整 24 例（独立复审员 R1） | `Ran 24 tests` `OK`；执行 24 / 通过 24 / 失败 0 / skip 0；min/median/max = 2.850780/5.386174/6.989919s | 复用源绑定预热缓存，未重跑 `--prepare`；跑前占用门 `sleep_wait_s=0.0s`（`gate_wall_s=6.918s`）单列在外，采样 CPU 最大 10%、编译进程 0 | 未单独拆出（含于残余 `0.238995s` 内） | 122.825s | 含于逐例 `wall_s`（LIFO 预算门），模块 teardown 未单独拆出 | **123.063995s** |
| 同模块完整 24 例（独立复审员 R2） | `Ran 24 tests` `OK`；执行 24 / 通过 24 / 失败 0 / skip 0；min/median/max = 2.865663/5.407663/7.482524s | 复用源绑定预热缓存，未重跑 `--prepare`；跑前占用门 `sleep_wait_s=0.0s`（`gate_wall_s=7.051s`）单列在外，采样 CPU 最大 13%、编译进程 0 | 未单独拆出（含于残余 `0.167793s` 内） | 124.608s | 含于逐例 `wall_s`，模块 teardown 未单独拆出 | **124.775793s** |
| 同模块完整 24 例（独立复审员 R3） | `Ran 24 tests` `OK`；执行 24 / 通过 24 / 失败 0 / skip 0；min/median/max = 2.854041/5.461615/7.525088s | 复用源绑定预热缓存，未重跑 `--prepare`；跑前占用门捕获外部瞬时 `rustc` 1 个，做 20s 分片等待后复采样 43%/0，资源等待 `sleep_wait_s=20.001s` **单列在外、不计入 Total**（门 `gate_wall_s=34.405s`） | 未单独拆出（含于残余 `0.304683s` 内） | 128.336s | 含于逐例 `wall_s`，模块 teardown 未单独拆出 | **128.640683s**（不含占用等待 20.001s） |
| 独立评审自写 AC-05 定向探针（非正式 10s 预算用例，单列披露） | 4 组最终探针 JSON 核查项全部通过（前进截断、跨窗口/目录消失/两侧焦点往返、单变量竞态反例与正控、无操作零读取、大小回包错 root/pid 拒收） | 复用同一正式 `CACHE_DIR` 只读缓存，全部探针会话 `lazy_compiles=0`；各探针跑前占用门 `sleep_wait_s` 分别 0/0/60.002/0s（另有一组 0s）单列在外 | 不适用（独立 Python 脚本驱动 `McpAceP015`） | 未按 unittest 逐例拆时（非正式 10s 用例预算对象；`probe1` 自报 `wall_s=8.8s`，各会话步骤 JSON 留存仓外证据） | 所有会话 `mc.close()` 均在 `try/finally` 内执行，收尾无本检出残留窗口进程 | 不计入正式套件墙钟；各最终探针 `owner_fails=0` |

说明：模块残余时间 `outer_wall_s - unittest 自报 tests 秒数` 分别为 R1 `0.238995s`、R2 `0.167793s`、R3 `0.304683s`（由 Review §4 表精确值相减）；Discovery 未单独拆出，按要求写明「含于残余」或「未单独拆出」，不编造拆分秒数。

### 2.3 独立复审员亲跑 3 轮默认完整套件逐例精确计时（与 Review §4.2 原表逐字一致）

三轮 `CASE_WALL` 均 `lazy=0`、`owner_fails=0`、`ok=True`，72/72 次执行 `wall_s` 未四舍五入原值均 `<= 10.0`；全局最小/最大 `2.850780s / 7.525088s`。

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

## 3. AC/SD 核对摘要与 AC-05 独立探针结论

- **AC-01（work，独立复审核实通过）**：5000 项第 3200 项（`f-03199.txt`）`GoBack` 与 `GoUp` 恢复同路径与可见窗口偏移（`view_win_start + selected_id == 3200`、窗口起点与窗内偏移与离开前一致，`restore_state="anchor"`）；锚点删除 `neighbor` 相邻回退、空目录 `start` 回退并清空旧预览；批选不复活、前进/历史栈截断正确、排序变更后按路径找回、两侧历史互不污染；`view_win_start`/`col_w_size`/`col_size_style` 全镜像块与三组交换块同步零缺失。
- **AC-02（work，独立复审核实通过）**：跨进程重启按目录恢复显示设置（视图/排序/列宽/预览开关与宽度全字段一致、样式串同步），两个正在显示同一路径的面板各自保留 `grid/136` 与 `list/90` 不被对方写偏好推挤；24 条上限 LRU 精确保留 `capd-6..29` 并驱逐 `0..5`、总长 ≤12000；坏字段/非数字/坏字段数回退默认，合法+坏兄弟记录正确应用合法忽略坏；损坏 `storage.json` 重启启动不受影响回退默认。
- **AC-03（work，独立复审核实通过）**：预览跟随焦点与活动面板切换（来源徽标与内容同步），迟到 `tok`、错 `pid`、错 `dseq`、错 `path`、错 `preview_kind`、`preview_on=false` 包均丢弃且只增丢弃计数，`CONTROL-OK-TEXT` 正控与大小完全匹配正控证明不误拒；快速查看上一项/下一项/关闭、`F3` 切换、输入与 `more_open` 模态守卫、关闭回 `main-list` 焦点与 `sel_count` 保留均实测达标；文本/二进制回退/PDF/Word 提示/图片宿主提示与宽度 180..520 边界及样式绑定达标。
- **AC-04（work，独立复审核实通过）**：仅选中/聚焦文件夹（含切面板与显式步进尝试）递归大小读取 `pv_dir_reads` 增量为 0；显式计算后首步进度标签含「统计中」且字节/文件/目录数与 Python `os.walk` 精确 oracle 相等（自然宿主定时器亦实测自动推进至 `done` 并停表）；手动停止置 `stopped` 标部分且迟到包不改大小；切换目标与关闭预览取消队列与后续工作；ACL 拒绝目录触发 `partial` 且拒绝子目录内容不计入、两枚 Windows junction（含回指父目录的环与指向外部大文件目录）均跳过不跟随、防环终止。
- **AC-05（review，pass）**：独立终审子代理（未参与实现）在同一候选 `f01356f` 冻结复核；三轮默认完整套件 24/24 OK、72/72 ≤10s、`lazy=0`、`owner_fails=0`；AC-05 四项（跨窗口回退/隔离、同目录两侧偏好、预览竞态、无操作目录读取次数）均做了代码路径核查 + 独立探针实测。`reviewed_commit` 到本归档报告提交的 `src/`、`tests/` diff 为 0，SPEC 仅 3 处终审建议的措辞闭合（N-1 区分 `QuickViewClose`/F3 与 `PreviewToggle` 焦点和计数行为；N-2 `dirs_json`→`\u001e` 分隔 `dirs_join`；N-3 区分非 VM `canonical` 非空才判链接与 `c2==""` 入队计部分失败口径，并区分 VM 分支），另补 `fs_dir_size_page` 端点字段清单行（纯说明文档，不属于导入源码 `watched_files`）。
- **SD-01 / SD-02**：已写入 `SPEC.md` §1.5、§1.7、§1.8、§2.5（并补 `fs_dir_size_page` 端点契约行），同步 `docs/DESIGN.md` §9（预览状态机、令牌世代、偏好 v1 编码/LRU/迁移回退、锚点与槽位分离）与 `README.md`（最终键位、支持类型与回退、大小计算入口与宿主能力、偏好/位置恢复）。Plan frontmatter 三个组件/目标列表 `[]` 保持与 PLAN-014 归档惯例一致（本仓以 `SPEC.md` 文本章节为 canonical 源）。
- **AC-06（merge，已闭环交付动作）**：本报告、归档 Plan（`status: archived`、`current_step: 6`、`total_steps: 6`、6/6 勾选）、ROADMAP E 行与 README 链接已更新并机械校验链接存在；归档提交 `5b4ecb1` 与最终 `cleaned` 回执提交均普通快进推送并核对远端（最终 SHA 见归档 Plan §9 回执与推送核对），`src/`、`tests/` 自 `reviewed_commit` 起 diff 为 0；AutoOS gitlink pin（`3085ce5` → 固定到 `5b4ecb1`）、DEBTS（`1af2491` = AutoOS 远端 `main`）与健康门（`healthy`）均已实测通过；具名清理与 retention `policy.json`（`explorer-plan-015`）已登记完成。PLAN-011–017 统一全套 Explorer 回归**未执行**，按 ROADMAP 留待七项全部归档后独立执行（本项不将其标为通过）。

## 4. 验证范围之外的剩余边界、未测项（移交 AutoOS DEBTS）

以下各项未在本计划冒称闭环；**已登记** AutoOS `docs/plans/DEBTS.md` 的对应条目共 3 条（DEBTS 提交 `1af2491833661dc5dded97439520df21a9118533` 已实测等于 AutoOS 远端 `main`，3 个 ID 均在远端文件中）：

1. **`EXPLORER-015-COLWIDTH-UI-ENTRY`（open）**：大小列宽偏好字段 `col_w_size`（56..200px）与动态 `col_size_style` 样式已持久化并经 `SetColWidth` 消息与恢复测试验证，但列表表头当前没有可见的列宽增减按钮或像素拖拽手柄（预览宽度有 `-`/`+` 按钮，大小列宽暂无 UI 控件）；像素级水平滚动偏移在 ACE 包面也不可读（SPEC §1.5 既有宿主边界），浏览位置恢复以模型 `view_win_start` 窗口偏移与 `scroll_anchor_path` 为事实源。关闭条件：提供可见表头列宽调节控件或明确的产品键盘入口绑定活动侧 `SetColWidth` 并补真实 UI 入口测试，或正式裁决仅保留模型接口并修订 SPEC/README 口径；像素滚动如需像素级恢复须宿主开放 `scroll` 控制器绑定。
2. **`EXPLORER-015-VM-A2R-VUE-LANES`（open）**：本计划只在 Windows ACE 非 VM 包面车道实测。VM 轨原生 `image.thumb(pth, 512)` 大图与 VM 同步 `fs.*` 统计步进代码分支已写但未在 VM 轨运行验证；Linux A2R 真窗与 Vue 生成/交互未跑（关联既有 `EXPLORER-013-A2R`、`EXPLORER-010-VUE` 阻断/平台债，不以其未测分支替代本项通过结论）。关闭条件：在对应宿主可用车道分别运行本专项场景的 VM/A2R/Vue 等价验证并记录真实媒体/统计结果与链接回退（不得让 A2R/Vue 路径误触发未支持原生内联调用）。
3. **`EXPLORER-015-PHYS-KEYS-UTF8-8KB`（open）**：快速查看 `F3`（`bind`）与 `Alt+P` 未做物理 Win32 `SendInput` 前台键注入（沿用不抢前台纪律，已验证 `bind` 静态声明与 handler/消息路径）；`F3` 真实键鼠按下到浮层打开/关闭与像素布局未抓帧实测。8192 字节文本截断测试样本 `long.txt` 为纯 ASCII（字节数=字符数），多字节 UTF-8 字符跨第 8192 字节边界的宿主截断/解码行为由既有 `read_text_range` 原语承担、未单独造跨边界多字节样本实测。关闭条件：在不影响用户的空闲会话以受控前台窗口补测 F3/Alt+P 物理按键打开/关闭与焦点返回，并新增含跨 8192 字节边界多字节 UTF-8 样本验证回退或完整解码无乱码承诺。

另外记录两项**非独立缺陷/既有边界**供一并知悉（不单列新债或归入上述复现说明）：
- 基线 `ClearSelFilter`（`Esc` action 处理器）的懒编译批次 `staged` 约 4.2MB，触发 `auto-ui-tool` 懒缓存 8MiB 瞬时双缓冲（`staged + CAS tmp`）预算上限导致存盘告警、每次会话调用都会重编译（约 12–19s）；这是**本计划前就存在的框架批次限制**，本计划未改动 `ClearSelFilter`、未将其纳入测试/预热调用集。若后续要补程序化 `Esc`/`ClearSelFilter` 对浮层的关闭路径，需先由框架放宽懒批次瞬时预算或拆分该处理器。产品 `F3` 与关闭按钮路径已完整验证。
- 同目录持久化偏好按目录路径键控：两侧同时显示同一目录时各自 live 字段互不推挤（已测）；若先后显式改写该目录设置，持久化记录为该目录**最后一次写入值**，下次重新进入该目录时按该最新记录恢复（与 SPEC「进入时才应用」一致，属设计语义而非缺陷）。预览 `PvCommitText` 8KB 截断参数为字节（8192），多字节边界处理依赖宿主原语。

## 5. 证据索引

- 正式 Review：`docs/reviews/plan-015.md`（Round 1 一次 `pass`，272 行，含自包含 3 轮 24 例精确计时表与 AC-05 探针证据；评审时冻结文档哈希表记录的是 SPEC 三处措辞微调前的 `251bc7f...`）。
- 归档 Plan：`docs/plans/archive/015-navigation-preview.md`（§9 含 work `execution_done`、review `pass`、merge `archived` 与最终 `cleaned` 回执）。
- 仓外具名保留证据子集（merge 清理已完成）：`D:/autostack/plan-artifacts/plan-015/explorer/retained/`（含根级 `prepare_receipt.json`、`fixture-index.json` 与 `cleanup-summary.json`；`review-evidence/round1/` 43 个评审探针脚本/结果 JSON/三轮正式摘要与 stdout/占用快照；`work-evidence/` 的 `work_green_postrebase_summary.json` 与 `.log`；`closeout/` 的 `autoos-closeout.json` 与 `debts_block.md`）。除汇总外共 49 个文件、`180715` 字节；`plan-015/` 下其余全部内容（含测试自建拒读 ACL 目录，经 `takeown`/`icacls /reset` 恢复后删除）与隔离 AutoOS 临时 clone 均已删除，末轮实测释放 `128854375` 逻辑字节（122.885 MiB，首趟已删项另计），删除前扫描 reparse point 为 0，`D:/autostack` 下 `tmp-plan015-os-closeout-*` 为 0；`.retention/policy.json` 的 `plans` 仅新增一条 `id: "explorer-plan-015"`（附 3 条 DEBTS 关联的保留与释放条件），既有条目零变动，本机 `D:/autostack/auto-os` 工作区未触碰。
