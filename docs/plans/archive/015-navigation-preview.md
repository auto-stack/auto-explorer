---
plan_id: PLAN-015
status: archived
feature_name: "导航现场恢复与快速预览"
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

# PLAN-015 · 导航现场恢复与快速预览

## 0. 变更摘要

[浏览器优化路线 · E](../../ROADMAP.md) · 本版 P1。返回目录时找回刚才浏览的位置。预览跟随活动面板，用户主动请求时再统计整个文件夹。

## 1. 目标

用户从数千张图片中进入一层子目录后返回，能从原位置继续浏览。快速切换文件、面板和目录时，预览始终对应当前选择。

## 2. 架构方案

把面板导航历史、目录显示偏好和共享预览分开。历史项保存稳定路径锚点和相对位置，目录偏好仅存少量展示设置，预览请求绑定面板身份、导航序号、焦点路径及预览序号。

## 3. 技术栈

AutoUI、AutoLang、现有 storage、媒体缩略图与文本读取接口。Windows ACE、Linux A2R、Vue 功能分别核对，沿用现有宿主媒体能力。

## 4. 需求分析与背景调查

以 `auto-explorer@fb6e71a` 和 2026-12-22 用户确认的 A–G 范围为立项依据。[需求 F1、F6](../../REQUIREMENTS.md)、[设计 §8–9](../../DESIGN.md)、[SPEC §1.7–1.9、2.5](../../../SPEC.md) 和 [PLAN-010](010-quick-filters-preview.md) 是连续预览基线。`src/front/app.at` 的 GoBack、GoForward 取路径，PreviewRun 支持文本头和信息卡，VM 路径可启动目录统计。借鉴 [Arke 逐目录记忆](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/features.md#L41-L47)、[按需计算](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/features.md#L88-L89) 和 [快速查看](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/features.md#L115-L130)。

依赖 PLAN-013 活动侧与 PLAN-014 路径定位、窗口及失效信号。PLAN-012 给出预览覆盖层与键盘规则。 本次授权仅立项。PLAN-007 继续负责下载集成，不改其交付边界。

## 5. 详细设计

1. 离开目录前记录焦点路径、可见首项及偏移。后退、前进和返回上一级等数据到达后按路径找回位置。锚点被删时定位到相邻可见项或列表开头，明确清理旧预览。恢复浏览位置不恢复已失效的批量选择。
2. 当前会话保留各侧独立的历史。跨会话偏好仅记视图、排序、列宽和预览开合或宽度，按目录设上限并清退旧项。已打开的另一侧不因同路径偏好更新而跳动。损坏、目录消失和持久化不可用时回退默认。
3. 共享预览可调宽，提供快速查看、上一项、下一项和关闭。沿用 Alt+P，候选 F3 或空格须先查多选和输入冲突。关闭浮层后焦点回发起列表。沿用 UTF-8 前 8192 字节、二进制回退和 PDF、Word 信息卡，图片按宿主能力显示。
4. 文件夹初始只展示已知属性。点击计算大小才启动遍历，支持停止、进度与部分失败标识。切换目标或关闭后丢弃旧回包并释放工作，不沿链接重复遍历。

### 规范增量

- SD-01 · `SPEC.md` §1.5、1.7。由历史路径列表扩展为每侧的滚动和焦点锚点、目录显示偏好与回退规则。对应 AC-01、02。
- SD-02 · `SPEC.md` §1.8、2.5。由固定宽度及自动目录统计改为可调共享预览、快速查看和按需统计。对应 AC-03、04。

### 设计与路线回写

后续在 `docs/DESIGN.md` §9 记录预览状态转换和偏好迁移，README 记录最终键位、支持类型和大小计算入口。路线 E 项列明各宿主能力。

## 6. 测试设计

**本计划验证范围**　执行、复审和合并前只核验本计划新增内容。复用同一候选版本的有效证据，缺失、失效或修复后只补对应专项用例，不重跑其他计划套件。PLAN-011 至 PLAN-017 全部归档后，按[统一验证安排](../../ROADMAP.md#plan-011-至-017-验证安排)独立执行一次 Explorer 全套回归，不作为本计划复审或合并的前置条件。

仅执行新增 `python -B tests/test_navigation_preview.py -v` 中的历史锚点、目录偏好、按需统计和快速查看用例。在 5000 项目录定位到第 3200 项，进出子目录、删除锚点、变更排序、切换面板、重启并注入损坏偏好。让慢图片与左侧统计延迟返回，核对右侧内容、枚举次数、关闭后的焦点和过期回包。文本与二进制样本仅用于新增预览路径。

## 7. 验收标准

- AC-01 · work · 进入再返回恢复同一路径及可见位置，锚点消失有确定回退。两侧历史互不污染、批选不复活。
- AC-02 · work · 重启后按目录恢复显示设置，两个正在显示同一路径的面板可保留各自状态，坏偏好不影响启动。
- AC-03 · work · 预览跟随焦点，迟到内容不得覆盖新目标，快速查看关闭后焦点正确。已支持类型和不支持格式均有明确反馈。
- AC-04 · work · 仅选中文件夹时新增递归遍历次数为零。显式计算后显示进度，取消或切换目标后无过期更新，不把部分大小当总值。
- AC-05 · review · 独立复审在同一候选提交上核对跨窗口回退、同目录两侧偏好、预览竞态及无操作时的目录读取次数，记录复核证据与缺口。
- AC-06 · merge · 归档记录能追溯到复审提交、交付文件和验证范围。核对远端提交与 AutoOS 组合指针。

## 8. 执行步骤

独立检出 `D:/autostack/auto-explorer` 的 `main`。启动 work 时复核基线与依赖，按下列任务登记进度。实施与独立复审顺序使用同一检出。

- [x] T-01 · work · C、D 接口确定后在 `src/front/app.at` 的 NavTo、GoBack、GoForward、GoUp 接入历史锚点和缺失回退（AC-01）。
- [x] T-02 · work · T-01 后在 Init、SetViewMode、排序入口接入有界偏好存储并验证单侧隔离（AC-02）。
- [x] T-03 · work · T-01 后调整 PreviewToggle、PreviewRun 与 Tick，加入快速查看和按需统计（AC-03、04）。
- [x] T-04 · work · T-02、03 后新增 `tests/test_navigation_preview.py`，回放迟到事件和重启，更新 §5 规范（AC-01 至 AC-04）。
- [x] T-05 · review · T-04 后冻结候选，独立核对 §6、AC-01 至 AC-04，结论写入 §9（AC-05）。
- [x] T-06 · merge · T-05 通过后归档到 `docs/plans/archive/`，更新路线链接并按组合流程核对交付版本（AC-06）。

## 9. 复审记录

- 2026-12-23 · stage: merge · checkpoint: cleaned · outcome: merge pass（PLAN-015 交付闭环；统一全套回归按 ROADMAP 留待七项后独立执行） · `reviewed_commit` `f01356f009ad162265fb3bdb4fe07701d95ae292`、`impl` `b70429304479871c83cda67da1e01b91748fe91a` · 归档/报告 merge 提交 `5b4ecb10ce01ed856cc04711ea33faaa133d0be4` 已普通快进推送（`e20c0b5..5b4ecb1`）并经 `git ls-remote` 核对远端 `main` 等于它 · 本 `cleaned` 回执提交紧随普通快进推送，最终 SHA 见推送后 `ls-remote` 核对与交付回复（不在提交内自指哈希）；`src/` 与 `tests/` 自 `reviewed_commit` 至最终 `cleaned` 提交 diff 为 0，全部推送均为普通快进无强推 · AutoOS（在隔离临时 clone 操作，本机 `D:/autostack/auto-os` 工作区/分支/子模块检出未触碰，事后 `status` 仍为既有 5 项外部脏状态）：`apps/auto-explorer` gitlink pin 提交 `3085ce5799db95a6ef0a31e8fd26491698baac7f` 将 gitlink 固定到 Explorer 归档提交 `5b4ecb10ce01ed856cc04711ea33faaa133d0be4`（远端 `git ls-tree` 实测 `160000 commit 5b4ecb10ce01ed856cc04711ea33faaa133d0be4\tapps/auto-explorer`）；DEBTS 提交 `1af2491833661dc5dded97439520df21a9118533` 与实测 AutoOS 远端 `origin/main` 相等，`EXPLORER-015-COLWIDTH-UI-ENTRY`、`EXPLORER-015-VM-A2R-VUE-LANES`、`EXPLORER-015-PHYS-KEYS-UTF8-8KB` 三条均在远端 `docs/plans/DEBTS.md`；`check-app-submodules.ps1` 健康门共 4 次均 `rc=0`、`healthy`、`manifest_repo_entries=28 missing_pac_at=0`（首次收口脚本仅在最后 `ls-tree` 全串比较漏 `\tapps/auto-explorer` 路径列处断言笔误中断，发生在全部推送之后，随后只读核对未重复推送） · 具名清理与 retention：隔离临时 AutoOS clone 经 `git submodule deinit -f --all` 后全删，`D:/autostack` 下 `tmp-plan015-os-closeout-*` 残留 0，删除前扫描 reparse point 为 0；`plan-015/` 下仅保留 `explorer/retained/`（除本汇总外 49 个文件、`180715` 字节：round1 评审 43 文件、work post-rebase 摘要与日志 2、closeout 回执与 DEBTS 块 2、`prepare_receipt.json`、`fixture-index.json`）；测试自建拒读 ACL 目录 `ptree/locked`（deny `*S-1-1-0 RX`）首趟删除中断后用 `takeown`+`icacls /reset` 逐项恢复权限删净，末轮实测释放 `128854375` 逻辑字节（122.885 MiB，另含首趟已删临时 clone、`scratch/`、`tmp-os-closeout/`、顶层回执与部分 `formal/`），精确明细见 `retained/cleanup-summary.json`；`.retention/policy.json` 仅向 `plans` 追加一条 `id: "explorer-plan-015"`（`status: archived (named open verification/platform/UI-entry boundary hold)`，附上述 3 条 DEBTS 关联的具名保留与释放条件），其余既有计划条目零变动 · 明确保留未闭环边界（详见 [Review](../../reviews/plan-015.md) §5 与[交付报告](../../reports/plan-015.md) §4）：VM/A2R/Vue 车道未实测、物理 `SendInput` 未注入、大小列宽暂无表头 UI 手柄（仅 `SetColWidth` 模型入口）、像素滚动以模型锚点 `view_win_start`+`scroll_anchor_path` 为事实源、8192 纯 ASCII 样本未造多字节跨边界、基线 `ClearSelFilter` 8MiB 懒批次属既有框架边界 · PLAN-011–017 统一全套 Explorer 回归按 ROADMAP 待七项（含 017）全归档后独立执行，本计划未执行亦未标通过。

- 2026-12-23 · stage: merge · checkpoint: archived · outcome: prepared/archived_pending_remote_pin_and_cleaned_receipt · `reviewed_commit` `f01356f009ad162265fb3bdb4fe07701d95ae292`（独立终审 `pass` 绑定候选；`src/` 与 `tests/` 自 `reviewed_commit` 至本归档提交 diff 为 0）· 实现 `impl` `b70429304479871c83cda67da1e01b91748fe91a` · Review 文档 docs-only 提交 `92c80ef1e9a4bef1204719508f32553a78ee3c09`，`reviewed` 状态提交 `e20c0b50832a6e9043b60981227988944ee63580`（均已普通快进推送）· 已 `git mv` 至 `docs/plans/archive/015-navigation-preview.md`，frontmatter `status: archived`、`current_step: 6`、`total_steps: 6`、T-01..T-06 全部 `[x]`（6/6）· [交付报告](../../reports/plan-015.md) 已发布；`README.md`、`docs/ROADMAP.md` E 行已更新归档与复审/报告链接；SPEC 按终审 N-1/N-2/N-3 建议做 3 处纯措辞闭合并补 `fs_dir_size_page` 端点字段清单（产品/测试代码字节与 `reviewed_commit` 完全一致，Review 记录的历史 SPEC 哈希 `251bc7f...` 属修订前快照）· 归档内相对链接已按 `archive/` 深度机械改写并脚本验证全部目标文件存在 · 远端推送核对、AutoOS gitlink pin 提交/DEBTS 提交与健康门、具名清理与 retention 的实际 SHA 与回执见随后 `cleaned` 回执。

- 2026-12-23 · stage: review · review_scope: final · PLAN-015 r2 · outcome: pass（Round 1 一次通过）· status: reviewed · current_step: 5/6（T-01..T-05 `[x]`，T-06 待 merge）· `reviewed_commit` `f01356f009ad162265fb3bdb4fe07701d95ae292`（实现 `impl` `b70429304479871c83cda67da1e01b91748fe91a`，`impl..reviewed_commit` 仅 Plan 文档；立项 base `5fe3934ae86addcd37312502787aeda78bd5a3cd`，rebase 集成基线 `02d8886b3f6b41d9ef6dea77b3c30d1a276f9a9a`）· Review 文档 docs-only 提交 `92c80ef1e9a4bef1204719508f32553a78ee3c09` · 独立终审子代理（未参与本计划设计/实现/测试/计划编写，全程无 git 写命令、未杀外部进程）在同一检出冻结核对，文件与工具 SHA-256 与 work 登记一致，`cache_ready` 各轮及探针前后均 true、复用 `--prepare` 未重跑未改缓存 · 独立评审员亲跑默认完整 `python -B tests/test_navigation_preview.py -v` 三轮：R1 `Ran 24 tests in 122.825s` OK（逐例 min/median/max = 2.850780/5.386174/6.989919s，outer 123.063995s）、R2 `Ran 24 tests in 124.608s` OK（2.865663/5.407663/7.482524s，outer 124.775793s）、R3 `Ran 24 tests in 128.336s` OK（2.854041/5.461615/7.525088s，outer 128.640683s；R3 开测占用门捕获外部瞬时 rustc 后做 20.001s 单列等待再开跑），三轮 72/72 用例执行全部 `le_10s=true`、`lazy=0`、`owner_fails=0`、`ok=True`（全局 min/max 2.850780/7.525088s），机器负载采样 8–43% · AC-05 独立探针（均 `lazy=0`/`owner_fails=0`）：①跨进程/跨窗口隔离与回退（窗口 2 写偏好窗口 1 不被实时推挤、新窗口 3 恢复偏好；目录真删后外部 `NavTo` 走 `not_found` 错误态不应用坏目录偏好）；②同目录两侧 `grid/136` 与 `list/90` 往返切换各自保持；③预览竞态补充错 `path`/`preview_kind`/`preview_on=false`/错 `root`/错 `pid` 拒收且严格正控匹配包接受；④无显式计算时 `PreviewSizeStep`/双面板/切侧导航聚焦文件夹 `pv_dir_reads` 零增量；另补充前进截断与三组 `SwapPanes` 交换块镜像静态核对 · 非阻断 SPEC 文字精度备注 N-1（`PreviewToggle` 关快速查看时 `preview_on=false`/`focus_owner="btn-preview"` 描述）、N-2（`dirs_json`→`dirs_join` 笔误）、N-3（非 VM 链接 `c2==""` 入队计部分失败口径）交 merge docs-only 按代码事实精确修订并披露；VM/A2R/Vue 车道、物理 `SendInput`、像素滚动模型事实源、列宽手柄、8KB ASCII 样本、基线 `ClearSelFilter` 缓存批次边界如实保留于 Review §5 与 merge 报告/AutoOS DEBTS 台账候选 · affected: AC-01~AC-05 pass，AC-06 留 merge · next: merge（T-06：SPEC N-1..N-3 纯文档措辞闭合与产品/测试不变核对、Report、归档与相对链接修正、ROADMAP/README/Review 链接、推送 origin/main 核对、AutoOS gitlink pin 与 DEBTS/健康门、具名清理与 retention），PLAN-011–017 统一全套回归按 ROADMAP 待七项全归档后独立执行 · 详见 [plan-015 终审](../../reviews/plan-015.md)。
- 2026-12-23 · stage: work · PLAN-015 r2 · outcome: execution_done · 检出/分支 `D:/autostack/auto-explorer` `main`（按 §8 同一检出未建 worktree） · 立项起点 base `5fe3934ae86addcd37312502787aeda78bd5a3cd` · 实现交付提交 `impl` **`b70429304479871c83cda67da1e01b91748fe91a`**（前置检查点 `e062797a1adbec20f015f16ba93837211d76cef2`）；紧随其后的纯 Plan 回执提交（本文件最后一条 `execution_done` 提交）即 `reviewed_commit` 候选，`git diff impl..reviewed_commit` 仅本 Plan 文件。外部同步/rebase 追溯：work 本地提交期间外部同步曾把 `e062797` 推上远端，随后 PLAN-018 在远端 `main` 交付 5 个提交推进到 `02d8886b3f6b41d9ef6dea77b3c30d1a276f9a9a`；本地仅对**未推送**的 2 个提交 `git rebase origin/main`（`git range-diff e062797..e4632e4 02d8886..impl` 实测 `1: e4632e4 = 1: b704293` 补丁完全等价、零冲突），未强推/未改写远端已推提交；因 rebase 使 `app.at` 合入 PLAN-018 源码变更，已重新跑体外 `--prepare` 与正式全套刷新全部证据（PLAN-018 对本文件的交叉仅为 `PvCommitText` 读取段补显式 `let total int`/`let body str` 类型局部量，语义等价且已包含在 `impl` 内）。依赖身份：A=PLAN-011（归档 `docs/plans/archive/011-measurement-baseline.md`、报告 `docs/reports/plan-011.md`）、B=PLAN-012（归档 `012-explorer-layout.md`）、C=PLAN-013（归档 `013-dual-pane.md`）、D=PLAN-014（归档 `014-large-directories.md`，交付 pin `2a1dc5d` 已进入主线）；PLAN-018 交付基座为 `02d8886`。完成可执行任务 T-01..T-04（4/4，`current_step: 4`/`total_steps: 6`，T-05/T-06 留 review/merge）；AC-01~AC-04 work 证据齐备，AC-05（独立复审）/AC-06（merge 远端与 AutoOS pin）及 PLAN-011–017 七项后统一全套回归（按 ROADMAP 统一验证安排非本项前置）为待办门。
  - 实现要点（均在 `impl` 内）：①每侧会话锚点平行数组（键 `panel_id+U+001E+dir`，每侧上限 48 条）+ `view_win_start` 有界窗口物化（`RefreshView` 循环改 `view_indices[ws_f+f2]`、行 `id`/`selected_id` 仍为 `files_view` 内下标，单窗物化钳 ≤48 行；`l_/r_` 镜像与 `sw_`/`sw_cl_` 交换块全部脚本同步核对）；`ResetDirectory` 清空旧预览与递增 `pv_seq`/`pv_scan_seq`；锚点删除走相邻项 `neighbor` / 空视图 `start` 回退，批选由 `ResetDirectory→ResetSelection` 清空不复活。②跨会话逐目录偏好 `storage` 键 `fileman.dir_prefs`（全轨道读写）上限 24 条 + 总长 ≤12000 字符 LRU 清退，严格字段/数字范围校验与 `NavTo` 成功分支应用（不同步推挤同目录另一槽位）；损坏 `storage.json`/坏字段回退实测通过。③共享预览 `preview_w`（180..520px）可调、`preview_style` 像素绑定；快速查看浮层共享 `preview_*` 状态，`F3`（`bind`）+ 双按钮入口，关闭回 `focus_owner="main-list"` 且 `sel_count` 不变；文本 `PvCommitText` / 图片 `PvImgApply` 提交校验 `preview_on`+`tok(pv_seq)`+`pid`+`dir_load_seq`+`path` 五元组，图片 URI VM 生成后经 `PvImgApply` 守卫。④目录选中 `idle` 零递归读取（`pv_dir_reads=0`、`enum_calls` 增量 0），点击 `PreviewCalcSize` 才置 `running` 状态并开启宿主定时器门 `running=true`（完成/停止/取消恢复 `load_active && !load_paused` 自动停表）；非 VM `Tick`/`PreviewSizeStep` 每次一步一个后端单层 `fs_dir_size_page`（`pv_step_busy` 防并发 `.wait`，`pv_dir_reads` 精确计数），链接判定仅在 canonical 非空且与词法路径不同时跳过（ACL 拒绝目录 `canonical` 空不误判链接、如实计入部分失败），1500 项单层上限标不完整；部分/停止/取消标签明确「部分大小/非完整总值」。附带等价优化：非 VM `NavTo` 的 `d_size/d_mtime/d_isdir` 占位改局部列表收集后一次赋值（消除每 5000 项 15,000 次模型字段 `.push` 开销）。
  - 体外 `--prepare` 回执（rebase 后刷新、未在测试体内编译）：`formal/prepare_receipt.json` `prepare_wall_s=649.695`，`cache_ready=true`、`converged_lazy_zero=true`、`warmed_messages=72`，passes `lazy_compiles/owner_fail_lines` 为 `[(72, 0), (0, 0)]`，`occupancy_waits_5s_slices=4`，`tool_sha256=3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`（debug `auto-ui-tool.exe` 全程未重编、未跑 `--release`/cargo/rustc）。`ClearSelFilter` 基线 handler 懒批次 ~4.2MB 超本工具 8MiB 瞬时 CAS 双缓冲预算属既有框架边界（非本计划引入），本套件未调用它且预热列表不含它，缓存零 `cache save warning` 收敛。
  - work rebase 后亲跑正式套件（跑前 CPU 负载 `19%`、跑后 `12%`，跑前占用门等待 `1.787s` 单列不计入套件墙钟）：命令 `python -B tests/test_navigation_preview.py -v`，`rc=0`，`Ran 24 tests in 132.520s` `OK`，执行 24 / skip 0，逐例 `wall_s`（含 setUp/子进程/断言/LIFO 清理预算门）min/median/max = **3.123281 / 5.6953534999999995 / 7.367433s**，24/24 `le_10s=true`、`lazy_compiles=0`、`owner_fails=0`、`ok_before_budget=true`，`cache_ready` 跑前/后均 `true`；外层套件总墙钟 `outer_wall_s=132.708s`（Discovery 与独立 Cleanup 未在 unittest 自报中单独拆出，清理含于逐例 LIFO 预算门内）。逐例精确墙钟见仓外 `work-evidence/work_green_postrebase_summary.json` 与 `test_navigation_preview_timings.json`（仅当前 24 键）。测试纪律阶段表在 merge Report 与 Review 中同格式列示。
  - 边界与未测项（移交复审与 merge 台账候选，不冒称通过）：本次仅 Windows ACE 非 VM 包面车道实跑；VM 原生分支（`image.thumb` 512、`fs.*` 同步统计步）已写但未在 VM 轨实测，Linux A2R 真窗与 Vue 生成/交互未跑（关联既有 `EXPLORER-013-A2R`、`EXPLORER-010-VUE` 阻断债；PLAN-018 的 A2R 打开文件交付不影响本计划非 VM ACE 预览断言）；F3/Alt+P 物理 SendInput 键鼠抓帧未注入（沿用不抢前台纪律，F3 经 `bind` 静态声明与 handler 场景/外部消息车道验证）；大小列宽调节提供模型消息 `SetColWidth` 与动态样式绑定（当前未另加表头像素拖拽手柄）；`ClearSelFilter` 基线 8MiB 缓存批次边界属框架层。物理像素滚动偏移不可读（SPEC §1.5 既有宿主边界），滚动位置恢复以模型窗口偏移 `view_win_start` + `scroll_anchor_path` 为事实源。测试驱动方式已披露于 `tests/test_navigation_preview.py` 文件头（预热的 `Scen*` 场景打包多步真实入口以规避跨消息快照发布滞后，`run_scen` 只轮询 `diag_seq` 再读一次 JSON 检查点，非测试 oracle 代替断言）。
- 2026-12-23 · stage: work · PLAN-015 r2 · outcome: implementing_verifying · 进展与外部占用如实记录：产品代码与 SD-01/SD-02（`SPEC.md` §1.5/1.7/1.8/2.5）、`docs/DESIGN.md` §9、`README.md` 已落地；体外 `--prepare` 多次实测收敛到 `cache_ready=true`、预热趟 `lazy=0` 且 `owner_fail=0`（最近一次预热 72 消息 `prepare_wall_s=1231.981s`，pass 1 `lazy=72` / pass 2 `lazy=0`，debug 工具 SHA-256 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b` 未变，未跑其他计划套件）。专项套件 `tests/test_navigation_preview.py` 在机器较空闲的一轮（formal_run2）已有 16/23 通过且逐例 `lazy=0`/`owner_fails=0`/≤10s，其余暴露的问题已逐项定位并修复：真实 bug 修复含①目录大小统计在预览开启但未开启宿主定时器 `running` 时不自动推进（`PreviewCalcSize` 开启 `running=true`，`PreviewSizeFinish`/`PreviewStopSize`/`PreviewRun` 恢复 `running=(load_active && !load_paused)`）；②后端 ACL 拒绝目录因 `fs.canonical` 失败返回空串曾被误判为链接跳过，改为仅 canonical 非空且路径不同才判链接跳过（真实拒绝读取计部分失败）；测试侧拆小 5000 项单次 handler 指令量（避免超 60M 步上限）与减少跨消息状态发布往返。随后外部其他代理在 `.wt/edit-035` 的多个 `auto-ui-tool` 测试窗口及 `node` 等任务将整机 CPU 拉至 93–100%（差分实测约 9 个他方窗口持续各耗 ~1.1 核），formal_run3 在并发争抢下 19 例超时（`lazy=0`、`owner_fails=0`）。按 test-discipline 不杀他方进程、不并发抢跑，已启动后台 ≤20s 分片占用观察脚本，待连续两次整机 CPU ≤45% 后自动执行正式套件并回执耗时与结果。`ClearSelFilter` 基线懒批次约 4.2MB 超本工具 8MiB 瞬时 CAS 双缓冲预算属既有框架边界，本计划不改动该基线处理器也不在测试中调用它（快速查看关闭用 `F3` 切换与按钮入口，SPEC/README 已同步）。
- 2026-12-23 · stage: work · PLAN-015 r2 · outcome: executing_started · 检出 `D:/autostack/auto-explorer`（`main`，起点 `5fe3934ae86addcd37312502787aeda78bd5a3cd` = `origin/main`，按 §8 同一检出不建独立 worktree；启动时工作区干净）。依赖回执：C=PLAN-013 已归档（`docs/plans/archive/013-dual-pane.md`），D=PLAN-014 已归档（`docs/plans/archive/014-large-directories.md`，merge 终态 `5fe3934`）；B=PLAN-012 已归档。§10 决定：跨会话逐目录偏好上限定为 24 条（LRU 按最近写入序从队首清退，编码总长上限 12000 字符）；快速查看键位定为 `F3`（`bind` 原始键名注册，避开 `actions` 大小写归一与 `component_shortcut_key` 裸空格 `" "` 命名；空格保留给原生按钮/勾选激活与多选语义，F3 不触发文本输入或批量选择，并保留预览头「快速查看」与工具栏「快看」双按钮入口；输入聚焦/地址编辑/菜单/模态守卫统一拦截），沿用 `Alt+P` 切换侧边预览。
- 2026-12-22 · stage: new · PLAN-015 r1 · outcome: pass · next: 待启动 work，先确认 C、D 的锚点和请求接口。仅完成计划编写，尚无实施或验收结论。
- 2026-12-22 · stage: new · PLAN-015 r2 · outcome: pass · next: work。按用户要求调整 §6–8 验证范围，单项只验新增内容，移交全套回归至七项全部归档后。原进度及功能目标不变。

## 10. 待澄清事项

已定稿（2026-12-23 work）：①跨会话逐目录偏好上限 24 条、编码总长 ≤12000 字符，按单调 `seq` 从队首 LRU 清退（§9 启动回执与 SPEC §1.5 SD-01 已写）。②快速查看键位定稿 `F3`（`bind` 原始键名；裸空格在 `component_shortcut_key` 归一为 `" "` 且与按钮/勾选激活及多选冲突故不绑），保留 `Alt+P` 侧边预览开关、工具栏「快看」与预览头「快速查看」双按钮入口及「上一项/下一项/关闭」按钮；输入聚焦/地址编辑/菜单/模态守卫拦截；关闭走 `F3` 切换或关闭按钮回 `focus_owner="main-list"` 且不清批选（物理 Esc 在 ACE 框架本就不触发 `Escape` action，SPEC 既有边界已载，`ClearSelFilter` 基线懒批次超缓存存盘预算故不动它）。
