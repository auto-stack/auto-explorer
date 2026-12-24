# PLAN-016 r4 · 独立最终复审

- **Plan ID / revision**：PLAN-016（`docs/plans/016-search-transfers.md`，`plan_revision: 4`）
- **review_scope**：final · **outcome**：`pass`
- **reviewer**：独立终审子代理（未参与本计划的设计、实现、测试编写与计划撰写；全程未修改产品代码与测试，仅新增本文档、回填 Plan §9 回执与 T-05 勾选，并做 docs-only 提交）
- **worktree / branch**：`D:/autostack/auto-explorer`（§8 约定的同一检出，无 worktree）· `main` · 工作树干净（`git status` 复核）
- **reviewed_commit**：`b232b6b11ac1f91d6c44fa7d31dd585f97c16b75`（HEAD 实测一致）。实现承载提交：`24dbefd`（流式搜索、后台任务、SD-01/02）、`70ea272`（操作码驱动、三个产品修复）、`795717d`（ResetFilters 拆链）、`b232b6b`（计时裁决落地，仅测试/文档）。`main` 相对 `origin/main` 领先 3 个提交，`24dbefd` 即 `origin/main` 暂顶（merge 时注意推送）
- **证据与提交内容的身份绑定**：`formal_run_final.log`（21:55:19）与 `b232b6b`（21:56:14）间隔约 1 分钟，属「脏树＝提交内容」形态；本复审核验：①`git diff 795717d..b232b6b -- src/` 为空，产品代码在正式跑时与 HEAD 逐字节一致；②最终日志 `CASE_WALL … le_10s=… watchdog=…s` 行格式、`test_search_transfers_timings.json` 的 `watchdog_s` 字段与 HEAD 版套件代码的输出格式完全一致（该格式仅存在于 b232b6b 之后的套件中），测试文件亦为 HEAD 内容；③本复审独立重算 `app.at` sha256 `259281a1d30cf3b14c245841119248b9b2ebaf6c19ffeb62ddca1c48a99026dc`、`api.at` sha256 `1a1ae96ae87b8e3bdf34e3bdc7b52979797c2c4bd51a249740d0c93e70aaa7c8`（留存备查）
- **依赖**：§9 记录核对属实——PLAN-013（`docs/plans/archive/013-dual-pane.md`）、PLAN-014（`014-large-directories.md`）、PLAN-015（`015-navigation-preview.md`）均已归档
- **用户裁决（按裁决执行，不计发现）**：①`tests/test_search_transfers.py` 豁免单例 10 秒上限（2026-12-24，PLAN-018 F-1 先例），套件改为逐例记录墙钟与 `le_10s` 并设分级看门狗；②PLAN-013 `ClearSelFilter` 预热回归（闭包 4,289,250 字节 > 宿主单 handler 缓存落盘预算 4,194,304，`test_dual_pane.py` 24 例 12 败 1 跳）登记为 011–017 统一回归债务，非本计划合并门槛。两项裁决的登记（Plan §9/§10、ROADMAP 统一回归章节第 5 条）与证据一致、准确
- **Reviewer limits**：见「本复审实跑」一节。未实跑完整 28 例全套（复用 work 冻结的默认设置全量跑证据 + 本复审三个定向单例），未实测 VM 内联分支、Linux A2R、Vue 轨（计划本身亦声明未实测，支持矩阵如实分轨）；未验证宿主 `auto-ui-tool` 工具自身行为（工具 sha256 `cb40a6d4…9f18` 与 §9 记录一致，未重算——复用）；未独立复现 PLAN-013 `test_dual_pane.py` 的 12 败（按裁决登记为债务，只核对了登记文本与字节数一致性）

## 两项用户裁决的披露诚实性核验（裁决 1 的强制复核项）

- **逐例计时真实记录、无隐藏超限**：`formal/test_search_transfers_timings.json` 28 项逐例 `wall_s`（6 位小数实测值）+ `le_10s` 布尔；`le_10s=false` 的 17 例均如实标注（含 10.009870s、10.101312s 这类 10 秒边界刚过者——未发生把 10.001 舍成 10 的情形）；11 例 `le_10s=true` 与 Plan §9 逐例列举一致；`formal_run_final.log` 的 `Ran 28 tests in 542.300s` `OK` 与逐例 `CASE_WALL` 行、JSON 三者互相吻合
- **看门狗真实生效**：`CASE_WATCHDOG`（普通 30s，名称含 `hit_cap`/`natural_timer`/`restart` 120s，`scan_cap` 300s）在 `case_watchdog()` 实现，`_budget_gate` 末尾 `assertLessEqual(dt, budget)` 强制执行；`run_scen`/`wait_until`/`step_job_until_idle` 等超时以同一 budget 截断；`make_session` 把该例的 watchdog 挂到会话上。诊断覆盖 `PLAN016_CASE_BUDGET_S` 仅在显式设置环境变量时生效，且 `budget_s`/`watchdog_s` 双字段留痕，覆盖跑无法伪装成默认跑（本复审未使用该覆盖）
- **豁免理由与实测数字一致**：§10 的固定开销论证（进程启动约 2s＋首帧 Tick 约 1.5s＋3~5 个域驱动首触 0.9~1.3s ≈ 6.5~8s）与实测最短例 7.309s 吻合（最短例只剩 <1s 净测试空间）；2000 命中上限 44.3s、60000 扫描上限 194.1s、自然定时器 45.5s 与 §10「天然需要 50s/210s/53s」同量级（§10 为 work 先前诊断轮的数字，本轮为 44.3/194.1/45.5，方向一致）
- **零懒编译/零 owner 失败断言不变**：`_budget_gate` 断言 `lazy − pointer_derived == 0`、`owner_fails == 0`；最终 28 例全部 `lazy=0 owner_fails=0 pointer_derived_compiles=0`
- **`SplitMove`/`SplitLeave` 豁免范围诚实**：正则 `\[ace-lazy\] COMPILE \S+ msg=(?:SplitMove|SplitLeave) ` 只豁免这两个消息名的编译，任何其他入口的懒编译都会令用例失败；豁免依据成立——`SplitMove(float, float)`（app.at:624）带浮点参数，夹具驱动 `msg_args` 只能格式化 int/str/bool，无法预热；本轮正式跑中 `pointer_derived_compiles` 全为 0（指针未停在分隔条），豁免实际未被消费。披露不隐藏、不计入失败、单独上报，范围判定为诚实且窄

## AC 逐条证据映射（AC-05 即本复审）

### AC-01（work）· 本目录过滤不重读目录；递归首批早于全量；边界/同名异路径/拒读/截断提示准确

| 断言点 | 测试与断言 | 产品路径 |
|---|---|---|
| 本目录过滤零重读 | `test_ac01_dir_filter_no_reread_case_and_kind_and_labels`：类型筛选与名称筛选（`alpha` 40 项、切大小写 55 项）后 `enum_calls` 与基线相等、`d_total` 不变 | dir 范围 `SetSearch`→`SearchQuerySettled`→`RefreshView` 纯快照派生（app.at:9115-9140），不触 `NavTo`/fs 端点 |
| 首批早于全量 | `test_ac01_stream_first_batch_multipath_same_name_and_preview`：`ts_state=running` 且 `ts_first_pages>=1`、`ts_done_ms=-1` 时 `d_total>=1`（首批可见而遍历未完）；完成后 `ts_first_pages < ts_pages`、`ts_done_ms >= ts_first_ms` | `RunTreeSearch` 同步首片（app.at:8733）+ `TsApplyPage` 首包哨兵 `ts_nums[32]/[33]`（8953-8963）+ `TsFinish` 记 `ts_nums[31]` |
| 同名异路径按完整路径区分 | 同例：`dup.txt`（根 + s1/）两命中 `view_total=2`，`d_path` 集合精确等于两完整路径，窗口行 path 逐一核对 | 命中行写 `d_path=ts_join_path(dir,name)`（8926）；`search_mode` 行 path 取 `d_path[ix]`、`ts_fix_fv_paths` 修正视图行 |
| 大小/日期闭区间边界与单位 | `test_ac01_size_and_date_inclusive_bounds_and_unreadable_not_zero`：`[1000,1000]` 仅中 `sz-1000.bin`、`[0,0]` 中 0 字节文件、倒置区间空集提示、`2026-03-10` 单日闭区间中 3 文件（含边界时刻） | `ts_parse_bound`/`ts_ymd_day`（8674-8685）+ 生产端过滤 `ts_filter_page_compute` |
| 不可读属性不当作 0（含正控） | `test_ac01_unreadable_attr_oracle_probe_and_positive_control`：伪造 `sz=-1` 包不计命中、计 skipped；真实 0 字节正控命中且 size=0 | `impl_search_page`：`fs.canonical` 非空才取属性、负值显式 −1（api.at:946-954）；VM 分支同构（8838-8845） |
| 拒读目录跳过并报告 | `test_ac01_acl_denied_subdir_skipped_and_partial_reported`（真 ACL deny）：secret 不可见、命中其余、`ts_skipped>=1`、`ts_err_dirs>=1`、标签含「跳过」「不可读」 | `TsApplyPage` 失败分支计 skipped/err_dirs（8894-8902）；根拒读 `root_denied` 单独停止原因 |
| 60000 扫描/2000 命中上限作用于生产端 | `test_ac01_hit_cap_2000_producer_side_exact` / `test_ac01_scan_cap_60000_producer_side_exact_60001_corpus`：与 Python BFS 生产端 oracle 逐页数、逐扫描数、逐路径集合对账；`ts_dirs_sc<41`（未走完 41 个 BFS 目录即停）；上限后 `SearchStep` 零派发（`ts_disp` 不变）；标签含上限文案 | `SearchStep` 页 limit 钳剩余预算（8776-8784）、`TsApplyPage` 循环内命中/扫描即停、达限不入队子目录（8937-8945）、`TsFinish(hit_cap/scan_cap)` |

### AC-02（work）· 改词/换根/取消后旧结果回写为零；一个调度周期内停派发；在途返回与资源释放分别记录；搜索不阻塞另一侧浏览

| 断言点 | 测试与断言 | 产品路径 |
|---|---|---|
| 三连改词+换根零回写 | `test_ac02_triple_change_then_root_change_zero_stale_writeback`：代际严格递增；对三个被废弃代际伪造 `TsApplyPage`（含换根后对旧 token）全部拒收（`STALE-HACK-*` 零出现、`ts_stale_drop` 按包递增、`ts_stale_writes` 恒 0）；导航后旧会话下一步收掉（`ts_stop=nav`、`ts_dirs_len=0`、`ts_inflight=0`） | `TsApplyPage` 八重守卫（8887-8890：state/tok/pid 双查/dir/off/dir_load_seq/search_mode）；`NavTo→ResetDirectory` 递增 `dir_load_seq`（5421），`SearchStep`/`SearchEnsureSide` 守卫把旧会话置 `cancelled/nav`（8742-8748、8538-8546） |
| 取消保留部分结果、丢弃迟到包、释放资源 | `test_ac02_search_cancel_keeps_partial_drops_late_and_releases`：取消后 `cancelled`、`search_mode` 保留、`ts_dirs_len=0`、`ts_q_rel` +1（队列释放）；若在途 ≤1 则轮询其真实返回并计 `ts_inflight_ret`；此后三个伪造迟到包零写入、`ts_inflight_ret` 不再增加 | `SearchCancel` 递增代际→`TsFinish("cancelled")`（9022-9037）；`SearchStep` 入口 `ts_state!="running"` 零派发（8741） |
| 单字段变异逐项守卫+正控 | `test_ac02_stale_packet_single_field_mutations_and_positive_control`：tok−1/错 pid/错目录/错 offset 四包各计一次 stale_drop 且零写入；与 live 游标严格匹配的包（经 `ScFTsPage` 产品入口）被接受且 stale_drop 不增 | 同上八重守卫，逐字段各测其一 |
| 换侧保留搜索、另一侧自由浏览 | `test_ac02_switch_side_preserves_search_and_browse_other_pane`：切 R 后 R `idle` 且 pid 不同；R 导航浏览不受阻；切回 L 恢复同一 `ts_seq`/pid，进度只允许前进「切出时已在途的一页」（`lb_sc` ∈ `[s0, s0+50]`），继续步进仍同一代际；R 侧无搜索污染 | `SearchEnsureSide` 三步（存槽→清死槽→载槽，8530-8547）；会话按 `panel_id` 双槽存取（TsSaveSession/TsLoadSession） |
| 收起面板只废弃其搜索 | `test_ac02_close_collapsed_pane_abandons_its_search_only`：收起 R（R 有 running 搜索）后 `ts_close_cancel+1`、存活侧 L 不受影响、重开双面板 `ts_stale_writes=0` | `TsPruneClosed`（8549-8563）在 `SearchEnsureSide` 内清除 `pid != panel_id` 槽位并递增代际 |
| 自然定时器流式与自动停表 | `test_ac02_natural_timer_streaming_finishes_and_timer_auto_stops`（tick_ms=50，全程零手动 Tick）：完成、`ts_first_pages<ts_pages`、完成后 `running=false` 且 tick_count 停涨（<4 次/0.35s 窗口） | `timer { SearchStep (80ms, when ts_state==running) }`（567）+ `SyncTimerGate`（8306-8314） |

### AC-03（work）· 任务可见、可取消、导航后目标不变；成功+失败+未执行==提交总数且磁盘逐项相符

| 断言点 | 测试与断言 | 产品路径 |
|---|---|---|
| 可见、目标固定、跨导航/换侧/收起 | `test_ac03_inflight_cancel_199_copy_via_cross_pane` / `_200_move_via_move_entry` / `_201_copy_via_drag_drop`（§6 规定的 199/200/201 三入口）：提交即 `job_card_open`、`job_total=n`、`job_target=dst`、`running`、`cross_busy`；R 导航第三方目录+收起双面板后 `job_target` 不变、任务继续；取消后 `cancelling`→`cancelled`、`cross_busy=false` | `StartJob` 冻结 `task_items`/`ts_strs[22]`（9229-9293）；任务为窗口级状态不随面板镜像切换；`XferCancel` 立即置 `cancelling`（8158-8174） |
| 取消停止派发一个调度周期、在途真实记账 | 同上三例：`cancelling` 即时可见（`job_cancel_req`）；`step_job_until_idle` 后 `cancelled`、`job_cancel_marked==job_unexec`；逐项对账：`ok` 项落盘文件存在且逐字节等于预期体，非 ok 项源文件仍在且逐字节等于预期体；cut 模式 ok 项源已不在；磁盘集合精确等于 `ji_dst` of ok 项；此后再 `JobStep` 无变化 | `JobStep` 循环顶 `!ts_bools[4]` 停派发（9483）；`JobExecItem` 在途 `.wait` 返回如实记账（9296-9462）；`JobFinalize(true)` 未终项→cancelled（9544-9567）；`job_cancel_marked_core` |
| 恒等式与磁盘对账 | 三例均 `assert_sum_ok`（`job_sum_bad==0` 且 ok+fail+unexec==total）；`JobRecount` 每次重算（9181-9202），违例计数 `ts_nums[38]` | `job_recount_core`（fs_util） |
| 目标固定跨两侧导航 | `test_ac03_paste_into_fixed_target_survives_nav_and_switch`：两侧各自导航后任务仍 24/24 done 到原 dst；第三方/另一目录零写入；离开目标目录的面板 `dseq` 不变（完成不重载离开者） | `Tick` `refresh_pending_task` 块只刷新 `xfer_affect_dirs` 命中且非 search_mode 的可见槽各一次（4074-4085） |
| 完成刷新正范围与选择隔离 | `test_ac03_completion_refresh_positive_scope_and_selection_isolation`：显示目标目录的 L `dseq+1`（刷新一次），无关 R 目录 `dseq` 不变、`r_sel_paths` 逐项不变 | 同上 |
| 搜索结果交接与搜索视图保护 | `test_ac03_search_results_handoff_and_search_view_not_clobbered`：搜索视图选中 4 项→跨侧提交→done 4/4、目标盘内容逐文件一致、剪贴板不变、源侧搜索视图（`l_sm`）与 `d_path` 完整保留；`test_ac03_paste_into_search_virtual_view_rejected`：搜索虚拟视图作粘贴目标→`rejected_target` | 跨侧以选中为源合法；`PasteInto` 对 `search_mode` 目标拒绝（7880-7885） |
| 重启后日志核验 | `test_ac03_restart_completed_task_journal_verified_on_disk`：真进程关闭+新进程共享 XDG；`Init` 零核验（`job_restored=false`）；显式 `JobRestoreVerify` 后 `done`/24 项、`job_disk_checked=24`、`job_disk_dst_ex=24`、`ok_miss=0`、盘上 24 文件逐字节核对 | `JobRestoreVerify`（9676-9814）：`fs_verify_paths` 批量核验落点与未执行 cut 源存在性，`ts_nums[49..52]` 计数 |

### AC-04（work）· 移动失败保源；旧目标未获明确覆盖决定不变；重试仅重放失败项；不影响下载状态与另一侧无关选择

| 断言点 | 测试与断言 | 产品路径 |
|---|---|---|
| 拒绝冲突旧目标不变、全失败态 | `test_ac04_host_reject_conflict_old_target_and_all_failed_state`：旧目标 sha256 不变；`partial_failure`（1 ok/1 fail）与 `failed`（0 ok）标签区分、`job_last_status` 兼容镜像；逐项报告与下一步提示（「重试失败项」） | 非 VM 默认 `reject`（JobStep 9509-9515）；`JobSetState` 镜像规则（9175-9179） |
| ask 策略三选与等待守卫 | `test_ac04_ask_policy_overwrite_keepboth_skip_and_waiting_guard`：`waiting_conflict` 即时、弹窗开、`cross_busy`；等待期间导航/换侧任务与目标不变、旧目标字节不变；`overwrite` 后 `NEW-0`、再遇下一冲突继续弹（不死锁）；`keepboth` 旧目标不变+` (2)` 落盘；`skip` 计未执行且旧目标不变；收尾 `done (2,0,1)` | `JobExecItem` ask 冲突分支（9433-9442）；`PasteConflictResolve` 按逐项态续派（修复③，8136-8145） |
| 移动失败保源+修复后重试 | `test_ac04_move_acl_denied_preserves_source_and_retry_after_fix`（真 ACL 写拒绝）：4/4 全失败、`ji_src_kept` 全 true、四个源文件逐哈希保留、旧目标 `keep-old.txt` 哈希不变且目录仅 1 项；解除 deny 后 `JobRetryFailed` → done 4/4、`ji_exec_n==[2,2,2,2]`、源全部移走、逐字节核对 | VM 内联 cut 失败保源记账（9401-9407）；后端 `impl_transfer_item` 同判据（api.at:1025+） |
| 源消失失败 | `test_ac04_vanished_source_retry_rechecks_conflict`：未派发项删源→该项 `fail`「源文件不存在」、目标零写入、其余 5 ok | `JobExecItem` 源存在性检查（9350-9352） |
| 重试仅失败项且重查冲突 | `test_ac04_retry_only_failed_rechecks_conflict`：`ji_exec_n[ok]==1`、ok 项 mtime+sha256 不变（未重放）；`job_total` 不变 3；失败项重试逐轮收敛（2→1→0），第二轮后再 retry 为 no-op（exec_n 不变） | `JobRetryFailed` 只把 `fail` 改 `queued`（9598-9636），执行时重新检查冲突/权限 |
| 下载状态与另一侧选择不受影响 | `test_ac04_task_does_not_affect_download_state_or_clipboard`：下载面板五字段前后相等、clipboard_op/label 不变 | 写任务与 AutoGet 队列零共享状态（§11.1 职责边界） |

**覆盖弱点（如实记录，不构成缺口）**：①「零重读」以 `enum_calls` 计数器为口径（§1.9 明示的断言口径）——若存在绕过该计数器的直接读盘路径则测不到，本复审核对 `RefreshView`/dir 范围 `SetSearch` 确无任何 fs 调用；②「任务可见」以 `job_card_open`/`x_label`/`job_summary` 状态断言，未做像素级 UI 断言（与套件既有车道一致）；③`ts_inflight` 峰值恒 ≤1 由代码保证（8793-8804 前后自增自减 + 步进锁），测试按「≤1 且返回计数」断言，未压并发多在途（宿主 `.wait` 语义下单线程本就至多 1）。

## 三个产品修复的独立核验（各附先红后绿与同族路径排查）

1. **`RefreshView` 派生缓存键**（app.at:6083-6089）：键在原 12 段后追加 `| d_name.len()`，且 `search_mode` 下再追加 `ts_seq`/`ts_hits`/`ts_pages`。修复机制成立——流式追加命中时 `d_total` 先于名称数组同步的瞬态派生，其键此后必然变化（名称数组长度与三个搜索计数都会变），完成态同键误命中不再可能；非搜索目录导航的派生同样受益（增量物化期间键随数组长度变化）。**最小且正确**。同族排查：派生缓存唯一入口为 `RefreshView`（`dc_*` 只在此读写；`l/r_view_cache_key` 是面板切换时的键值保存/恢复，非独立派生路径；`GrowRender`/`MaterializeWindow` 只消费 `view_indices` 不缓存派生）——无未修复的同族路径。
2. **`TsSaveSession` 记录归属侧 `search_mode`**（app.at:8400-8412）：保存时若会话属主 `ts_strs[0] != panel_id`，取 `l_search_mode`/`r_search_mode`（按属主 pid 匹配）而非恒为当前活动侧的 `.search_mode`；`TsLoadSession` 恢复 `arr[32]`→`search_mode`。修复机制成立——换侧保存时快照不再把 false 写进属主会话，切回加载不再误判导航取消。**最小且正确**。同族排查：会话槽只有 `TsSaveSession` 一个写者、`TsLoadSession` 一个读者；`RunTreeSearch`/`SearchCancel` 保存时属主即活动侧，`sm_own` 退化原值，行为不变——无未修复同族。
3. **`PasteConflictResolve` 按逐项状态续派**（app.at:8134-8145）：以 `.ji_state[k] != "waiting_conflict"` 判断本项是否再遇冲突（修复前以任务态判断，而任务态只有该分支内才离开 `waiting_conflict`，条件恒假→后续项永不派发、任务停在无待决项的等待态——死锁机理与代码事实吻合）；本项终结则 `paste_i=k+1` 续派，若期间有取消请求走 `JobFinalize(true)`。**最小且正确**。同族排查：冲突解决的唯一入口即 `PasteConflictResolve`（三按钮 3536/3542/3548 均指向它）；`JobStep` 对 `waiting_conflict` 的 break 与本修复互补；显式策略（非 ask）不走该项——无未修复同族。
   - 备注：三修复各自的「先红」单例失败记录未在留存日志中逐例标注（中间轮 `formal_run4-6`/`diag_run4-6` 的失败被懒编译/超时主导），work 在 §9 r3 的先红后绿主张以过程记录为据；本复审以代码机理核验 + 最终 28/28 全绿 + 下述三个定向单例复跑替代对该过程主张的完全采信。

### `ResetFilters` 重构等价性核验（795717d）

新路径逐语句等于旧 `SetSearch("")`：旧路径为 `sel_paths=[]`、`sel_count=0`、`sel_bytes=0`、`sel_label=""`、`anchor_id=-1`、`SearchEnsureSide()`、`search_q=""`、（`q==""` 恒不进 `RunTreeSearch`）→`SearchQuerySettled()`；新 `ResetFilters` 在保留原有 `filter_kind="全部"` 后内联完全相同的七步。`SetSearch` 本身仅把尾部抽成 `SearchQuerySettled` 调用，自身行为不变。逐状态核对：树搜索范围+空查询（空查询恒不进 RunTreeSearch，等价）；运行中遍历（`SearchQuerySettled` 判 `running`→`ExitTreeSearch`，与旧路径同一行）；双面板（`SearchEnsureSide` 同在 `search_q` 赋值前调用，等价）；非搜索态（同样落 `RefreshView`+`SyncTimerGate`）。**行为等价成立**；动机（把 `ClearSelFilter→RunTreeSearch/SearchStep/TsApplyPage` 静态链拉出该入口惰性闭包，5.73MB→4.29MB）属实但仍超 4MiB 预算，剩余增量在 `ExitTreeSearch→SearchEnsureSide→TsLoadSession/TsSaveSession`，已按裁决登记债务。

## SD-01 / SD-02 规范增量与文档回写核验

- **SPEC §1.9（SD-01 现行覆盖）**：范围 chip、零重读断言口径、无句柄生产端分页（`fs_search_page` 参数/钳制/错误类别/返回字段逐项与 `impl_search_page` 一致）、属性 −1 不冒充 0、步进预算（每片 ≤2 页、20ms 软预算、独立条件定时器、`Tick` 不内联）、五元/八重守卫与计数分离、取消/退出/切侧/收起四语义、上限生产端与停止原因——逐项与代码核对**相符**。
- **SPEC §4/§5.5（SD-02 与 vue 降级）**：后台任务状态机、`job_last_status` 兼容镜像、取消/重试/恢复语义、`fs_transfer_batch` 退役保留、vue 轨降级与 `ScopeToggle` 提示（app.at:8586-8589 实证）、新端点与 api.ts 同步声明——**相符**。
- **`docs/specs/spark-file-operations.md` §3/4/6**：统一 `task_items`/`job_target_dir`、80ms 条件定时器分片参数（≤4 项/≥25ms/至少 1 项）、500 上限整批拒绝、`job_state` 全集与恒等式、A2R 未实测边界声明——与代码及测试一致。
- **`docs/DESIGN.md` §10/§11.1**：搜索状态机表（含 `root_denied`/子目录拒读行）与任务状态机表（含重启恢复行）逐格与代码行为对得上。
- **README PLAN-016 两节**：支持矩阵分轨声明（VM「已写未实测」、A2R「未实测」、Vue「降级」）与恢复方式（`JobRestoreVerify` 一次性核验、不自动续传）如实。
- **`src/back/api.ts` 同步（§5 要求）**：`fs_search_page`/`fs_transfer_item`/`fs_verify_paths` 三端点及 `SearchPage`（16 字段）/`TransferItemResult`（9 字段）/`VerifyPathsResult`（3 字段）与 `api.at` 逐字段一致（本复审逐一比对）。

## 本复审实测（区分复用与本轮亲跑）

- **复用（不重跑）**：work 默认设置全量终证 `python -B tests/test_search_transfers.py -v` → `Ran 28 tests in 542.300s` `OK`（`formal_run_final.log`，逐例 28 行 `CASE_WALL`、11 例 ≤10s、`lazy=0 owner_fails=0` 全例）；`--prepare` 收敛接收（`formal/prepare_receipt.json`：两趟 21→0、`cache_ready=true`、工具 sha256 `cb40a6d4…9f18`）；占用门记录（`formal/occupancy_before_formal.json`）。身份绑定核验见上。
- **本轮亲跑（定向单例，覆盖三个产品修复路径；默认设置，未设 `PLAN016_CASE_BUDGET_S`）**：
  - 占用门：开跑前整机核查发现另一 agent 的 plan-108 `cargo test`（rustc 大量编译）、pacs-006 `cargo build` 与多个 `auto-ui-tool.exe` 在跑，按纪律等待至无任何非本评审的编译/测试作业且 CPU ≤45% 两次连续采样通过方开跑（首轮发现约 22:00，CLEAR 于 22:29:53，等待约 30 分钟，15–20s 间隔多次轮询记录；三个单例入口各自的 `wait_for_machine_idle` 门再各等 7.0s 通过）。
  - `python -B tests/test_search_transfers.py Ac01SearchScopeAndStreamTests.test_ac01_stream_first_batch_multipath_same_name_and_preview -v`（env 仅 `PLAN016_ART_DIR`/`PLAN016_CACHE_DIR` 指向 review-scratch 隔离区，**未设** `PLAN016_CASE_BUDGET_S`）→ `Ran 1 test in 13.502s` `OK`；`CASE_WALL wall=13.501271s le_10s=False watchdog=30s lazy=0 owner_fails=0 ok=True`。覆盖修复①路径（同名异路径流式命中、完成态派生缓存重键、预览完整路径路由）与 AC-01 首批早于全量断言。
  - `python -B tests/test_search_transfers.py Ac02StaleCancelAndSchedulingTests.test_ac02_switch_side_preserves_search_and_browse_other_pane -v`（同上隔离）→ `Ran 1 test in 11.181s` `OK`；`CASE_WALL wall=11.180329s le_10s=False watchdog=30s lazy=0 owner_fails=0 ok=True`。覆盖修复②路径（切侧会话按属主侧保存/恢复 `search_mode`、另一侧浏览不受阻、切回同代际续跑）。
  - `python -B tests/test_search_transfers.py Ac04ConflictRetryMoveTests.test_ac04_ask_policy_overwrite_keepboth_skip_and_waiting_guard -v`（同上隔离）→ `Ran 1 test in 8.142s` `OK`；`CASE_WALL wall=8.141237s le_10s=True watchdog=30s lazy=0 owner_fails=0 ok=True`。覆盖修复③路径（ask 冲突解决后按逐项态续派不死锁、覆盖/保留两者/跳过落盘与旧目标不变）。
  - 三个单例实测与 work 冻结终证的对应值（11.703/11.184/8.097s）同量级吻合（≤1.8s 差异，均在 30s 看门狗内），零懒编译、零 owner 失败独立复现；三例计时与逐例快照写入 review-scratch 隔离区 `formal/test_search_transfers_timings.json`（冻结的 `formal/test_search_transfers_timings.json` 与 `formal_run_final.log` mtime 21:55:19 未被本评审触碰，实测核对）。

## 发现（均为非阻断；不改变 verdict）

- **N-1（S3 · 文档精度 · merge docs-only 闭合）**：README PLAN-016 专项测试段写「实测 28 例中 10 例 ≤10 秒」，而冻结终证为 **11 例** ≤10s（`formal_run_final.log`/timings JSON 可数），b232b6b 提交信息本身亦写 11——README 句子取自先前诊断轮数字未随终证更新。最小跟进：merge 时改「10」为「11」（或去掉具体计数只引用 timings JSON）。
- **N-2（S3 · 文档精度 · merge docs-only 闭合）**：SPEC §1.11「派生缓存键 ck = …」的枚举未包含 b232b6b 前实际已存在的追加段（`d_name.len()`；`search_mode` 下另加 `ts_hits`/`ts_pages`）；§1.9「派生缓存键追加 `ts_seq`」为真但不完整。代码行为比文档更严格（多键段→更少误命中），无行为风险。最小跟进：merge 时在 §1.11 键枚举尾部补记这两段追加。
- **O-1（S3 · 既有观察 · 非 PLAN-016 引入，留给统一回归）**：非 VM 大目录加载中（`load_active`，键的 `dtot_key="loading"` 恒定、`d_name` 一次到位长度不变而 `d_total` 递增）同键两次用户触发的 `RefreshView` 理论上可命中较旧 `d_total` 的瞬态派生；既有缓解为 `SelectResults` 脏守卫（`view_d_total`）与完成后 `dtot_key` 翻转，且本套件以 `wait_listed` 先等列表收敛再交互。该窗口早于 PLAN-016（PLAN-014 键设计），本次 `d_name.len()` 键段未覆盖它也无需覆盖；登记给 011–017 统一回归观察，不构成本计划缺口。

## 冻结文档增量（本复审产生）

- 新增本文档 `docs/reviews/plan-016.md`（docs-only 提交）。
- `docs/plans/016-search-transfers.md`：§9 顶部追加本复审回执一行；frontmatter `status: executing → reviewed`；T-05 勾选。无其他文档改动，无 SD 变更需 merge 发布（SD-01/02 已随 `24dbefd`/`70ea272` 发布；N-1/N-2 两处措辞修正留 merge docs-only）。

## 遗留合并门（T-06 所有，非本复审范围）

- origin/main 推送与 AutoOS 组合指针核对（AC-06）；N-1/N-2 文档措辞闭合；归档到 `docs/plans/archive/` 与路线链接更新；PLAN-013 `test_dual_pane.py` 预热债务并入 011–017 统一回归（ROADMAP 第 5 条已登记）；统一回归本身（路线既定，七项全归档后独立执行）。

## 结论

四个 work AC 的断言级证据、三个产品修复的机理与同族排查、规范增量与 api.ts 同步、测试纪律（占用门/逐例计时/看门狗/无体内构建/豁免范围）、两项用户裁决的登记与披露诚实性均经独立核验成立；发现的 N-1/N-2 为文档精度项，留 merge 闭合。**verdict：pass**（绑定 `plan_revision: 4` · `reviewed_commit = b232b6b11ac1f91d6c44fa7d31dd585f97c16b75`）。合并只拥有上述显式遗留门。
