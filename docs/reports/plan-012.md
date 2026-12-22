# PLAN-012 · 文件浏览器布局与视觉层次交付报告

[归档计划与完整记录](../plans/archive/012-explorer-layout.md) · [独立复审](../reviews/plan-012.md) · [布局设计稿](../design/explorer-layout.md) · [现行规范](../../SPEC.md)

## 1. 交付范围与提交

PLAN-012 r1 交付窗口共享工具栏与「更多」工具扩展条、文件面板自带的两行路径/筛选/视图面板头、共享侧栏与单一预览的响应宽度、列表列宽与选中态统一、加载/空目录/无匹配/失败四态内容状态机（含重试 `RetryLoad` 与返回 `ErrorBack`）、弹层退出焦点归还模型（`focus_owner`/`focus_origin`/`focus_row_path` 与可见焦点环）及窄窗收纳断点策略。`SPEC.md` §1.5、§2（SD-01）与 §3（SD-02）同步更新；`docs/design/explorer-layout.md` 给出 L1 单面板（本计划实装）、L2 双面板与 L3 双面板+预览（归 PLAN-013/015 实装）的尺寸图、最小可用宽（单侧 ≥380px）与覆盖层/折叠阈值、PLAN-013 焦点/方向/键位合同。

关键提交：

- 基线 `cf8fc0d`；work 候选链 `aa9e293`（设计）→ `6d7526e`（实现）→ `c5408bb`（测试与 SPEC/设计回填）。
- 独立最终复审首轮对 `c5408bb` 判 `needs_fix`（F-01：物理 Esc 被框架 `alert-dialog` popover 捕获），Review 提交 `04a515c`。
- 有界修复第 1 轮提交 `41500b7468cd11a6dfc36e446e5ff606f88854a9`（本计划最终 `reviewed_commit`）：采用复审方案 B 将 SPEC/设计 Esc 合同对齐真实键位与 AC-03，并收口 N-2（`more_open` 下导航/删除/粘贴守卫）与 N-3（焦点/瞬时状态小边界），新增 2 个永久回归测试（共 10 例）。
- 独立聚焦复验通过（Round 2 `pass`），Review 文档提交 `84f4b36468397ad96aa0a64a3f80414acd0e16f8`。
- 主检出 `main` 先 `--only` 提交计划账本至 `18ef698`；分支并入账本后合并提交 `bd4f6bb7bb6e5a4d2e8ef8d6810e222f2c625fa1` 经 **`git merge --ff-only`** 落地到 `main`（`Updating 18ef698..bd4f6bb`）。树内 `src/front/app.at` git blob 为 `84dc871952b2fe77b2c326989ae158c7c25e8bba`，与被审提交 `41500b7` 中的 blob 完全一致（`git diff 41500b7 HEAD -- src tests SPEC.md docs/design README.md` 为空）。

## 2. 验证环境、测试纪律与实测计时

- 环境：Windows x64（物理屏 3840×2560，系统 DPI 192/200%），Python 3.14，debug `auto-ui-tool.exe`（SHA-256 `13E77F3A210671B408CA428909FBA1F975E190958431BD04FD726EAAF7BDACC6`，与 PLAN-010 同工具），`auto-ui` `9263a5d`、`auto-lang` `6766cd8`。私有缓存目录均在测试体外以显式 `--prepare` 预热，`cache_ready()` 校验 16 个源文件哈希。测试体内无 Cargo/rustc/项目编译，复审追踪了 `run_ace_explorer` 与包桥源码可达路径确认无隐式构建；测试不读取预置暂存输入（临时目录自造语料，`PLAN012_EVIDENCE_DIR` 仅作输出）。
- 机器占用门：work 与 review 统一运行前均用 CIM 检查 cargo/rustc/nextest/linker 与测试进程；多数运行占用为 0，CPU 约 25–32%。work 准备 `layout` 曾遇首轮 `Overloaded` 丢弃并自动补漏至零错误（保留历史）；`QF` 预热 `rc=0`（其 `cache_ready` 校验通过）。

| 测试模块 / 实际范围 | 结果与计数 | 准备(s) | 发现(s) | 测试(s) | 清理 | 总墙钟(s) |
|---|---|---|---|---|---|---|
| `test_explorer_layout.py` 最终修复版（10 例） | 10/10 通过，0 跳过 | 86.196（内层 85.964 一次零补漏） | 含于套件未拆 | 41.286 | 含于用例内 | 41.496 |
| 同上 · 独立复审 Round 2 第 1 跑 | 9/10（真实 Esc 第 2 次外部投递偶发丢失，1 失败保留） | 复用预热 | 未拆 | 见 §3 与 Review | 含于用例 | 未单列（单例 6.365） |
| 同上 · 独立复审 Round 2 第 2 跑（及该例单跑 3/3） | 10/10 通过 | 复用预热 | 未拆 | 41.432 | 含于用例 | 41.684 |
| `test_quick_filters.py`（§6 原命令，条件未改）work 修复前 | 第 1 跑 2/3；第 2 跑 **3/3 通过** | 62.233（新缓存 `cache-qf2`） | 未拆 | 16.511 / 16.807 | 未拆 | 16.729 / 17.011 |
| `test_quick_filters.py` work 修复后（新缓存 `cache-qf3`） | 2 跑均 2/3（已知 `script_settled` 抖动） | 55.101 | 未拆 | 16.394 / 16.485 | 未拆 | 16.582 / 16.684 |
| 复审员复跑 `test_quick_filters.py` 与基线 A/B | 候选 2 跑 2/3；基线同脚本 `hold_ms=8100` 3 跑 2 败 1 过；放宽诊断回放两边功能断言全过 | 复用各自预热 | — | 见 Review | — | 见 Review |
| 实窗矩阵 `matrix_v3`（14 场景，最终修复源码重跑） | 14/14 断言通过，`rc=0`、`errors=[]` | 复用预热缓存 | — | 各场景 2.34–6.41s | 自动临时目录清理 | 47.177 |

未观测的阶段拆分（发现、清理）按纪律标为未拆，不从总时间虚构拆出。`test_quick_filters` 的 3 例为 PLAN-010 既有用例，保留原样本与 `hold_ms=8100` 条件，不套用新例 10s 门改写其配置；其中第 2 跑 3/3 与多轮 2/3 全部如实并列保留，**不得概括为正式稳定 3/3**。

### 新增 10 个用例逐例门（含 setup/子进程/清理，上限 10.000s）

| 新用例 ID（`test_explorer_layout.ExplorerLayout.`） | 行为与断言 oracle | Profile | 实测秒数（修复版 work 跑 / 复审 R2 通过跑） | 结果与 ≤10s 门 |
|---|---|---|---|---|
| `test_controls_execute_core_flows` | 真实输入/按钮执行搜索、`Aa`、预览、行选中、清筛选、更多收藏、隐藏项开关、下载开合；`ToggleDownloads` 两态切换与收藏 toast 等 | debug | 4.656 / 4.703 | Pass / Pass |
| `test_empty_nomatch_loading_and_reset_button` | 早期 Tick `loading`、空目录 `empty`、无匹配 `nomatch` 与「清除筛选」钮恢复 `ready` | debug | 4.008 / 4.079 | Pass / Pass |
| `test_error_retry_and_back_buttons` | 失败不改 `current_path`、`RetryLoad` 与 `ErrorBack` 真钮点击恢复 | debug | 3.289 / 3.256 | Pass / Pass |
| `test_light_theme_real_window_selection` | 浅色真窗背景像素均亮度 >230 且非空白、选中与文本预览正常 | debug | 2.760 / 2.849 | Pass / Pass |
| `test_modal_cancel_buttons_return_focus`（修复新增） | 右键打开重命名/删除模态（证真开）后点「取消」钮：模态关闭、原行恢复选中、`focus_owner=main-list` | debug | 3.455 / 3.498 | Pass / Pass |
| `test_more_strip_blocks_navigation_until_closed`（修复新增） | 扩展条打开时 `GoUp/GoBack/GoForward` 不改路径；收起后 `GoUp` 正常回上级（正反控） | debug | 4.455 / 4.284 | Pass / Pass |
| `test_more_strip_visible_and_closes_back_to_button` | 扩展条文字项可见，「收起」按钮关闭并置 `focus_owner="btn-more"` | debug | 4.868 / 4.886 | Pass / Pass |
| `test_narrow_800_controls_present_and_working` | 800×600 侧栏+预览同开暗色像素与关键入口消息齐全 | debug | 2.919 / 2.917 | Pass / Pass |
| `test_overlay_close_restores_focus_model` | 新建/新建文件取消、地址取消、扩展条与右键复制后的焦点归属 | debug | 4.719 / 4.721 | Pass / Pass |
| `test_real_keyboard_esc_closes_overlays` | Win32 `SendInput` 两次真实 Esc 恰好触发 2 次 `ClearSelFilter` 并分别归还焦点 | debug | 6.157 / 6.239（复审首跑 6.365 亦 <10s） | Pass / Pass |

## 3. 实窗与视觉核验要点（含模型断言漏掉的缺陷修正）

- `matrix_v3` 14 场景（三档 1440×900、1024×720、800×600 各配深/浅主题 + 150% 逻辑预算等效 960×600、683×480、534×400 + 扩展条打开 + 空/无匹配/错误）在最终源码上 14/14 通过。深色背景实测 `[9,14,26]`、浅色 `[255,255,255]`；深路径 `crumb_gap=True`、长中文文件名筛选至 1 项后 `preview_kind="text"` 正常预览。加载态另有 `tick_ms=1500` 早期真实帧截图（「正在加载目录…」）与早期 `list_phase="loading"` Tick 日志双证。
- Work 与复审均用 `ReadMediaFile` 直接检查实窗原图，发现并修正了两处模型/动作表通过但画面有问题的缺陷：
  1. 顶栏「更多」原 `popover` 在 ACE 截图中内容不绘、触发钮文字消失（逻辑 `package_actions` 却仍列出动作）→ 改为顶栏下方流式「更多」工具扩展条，截图确认 1024/800 全部文字项与焦点环清晰可见且不遮挡文件区。
  2. 面包屑 `whitespace-nowrap` 在 683 逻辑宽使长段文字横向溢出胶囊压铅笔钮 → 改为 `max-w-[6rem] md:max-w-[7rem] xl:max-w-[10rem] truncate`（去 nowrap），683/534 截图无溢出。
- 复审还独立实测了下载面板+预览同开 800 深路径截图、更多扩展条点「下载任务」文字项打开下载面板且焦点回 `btn-more`、行右键菜单物理 `SendInput` Esc 关闭且焦点回原行。

## 4. 已知限制与未标通过项（如实保留）

1. **主题换肤车道边界**：浅色与深色均沿用宿主 `theme="Auto"` 与 `dark_mode` 派生（未改 `vendor/themes` / `vendor/stylekit`）。独立 `--internal-vm-exec-ace` 车道无运行时宿主 `SetTheme` 推送脚本入口，应用内 handler 翻转模型 `dark_mode` 不重染原生 token，因此未交付自换肤假按钮。两套宿主主题经 `AUTO_UI_THEME=light/dark` 启动轨在真窗核验完整界面与选择/筛选/预览正常；AutoOS 宿主 `NativeThemeCarrier` 运行时 `SetTheme` 推送瞬间的选择保持需在 AutoOS 桌面宿主中联验（已列入下方 AutoOS 台账核对/条目）。模型层 `dark_mode` 翻转探针实测选择字段保持。
2. **框架 `alert-dialog` 物理 Esc 捕获**：框架 `composite.rs` 生成的 `alert-dialog` popover `on_dismiss=None` 并在 `popover.rs` 捕获 Escape，全局 `Escape` action 不派发（首轮 Review F-01 与复验 replay 双重实证）。SPEC §3 已如实写明物理 Esc 覆盖范围（扩展条、地址编辑、行右键菜单）与模态「取消」按钮退出归还焦点合同。`ui.focus` 桌面无消费者故未伪造自动输入框焦点调用。
3. **Vue 生成阻断（未标通过）**：`auto-ui-tool gen-vue .` 候选与基线均 `rc=1`，报同一已知错误 `source.module-missing: module fpack::fp_download_list: unknown module back.api`（候选实测 18.79s / 修复前 18.45s 隔离副本亦同，基线 13.90s），对应 AutoOS 台账 `EXPLORER-010-VUE`（open）。Vue 运行态未验证，未改 AutoGet 或生成器。
4. **`test_quick_filters` `test_selection_over_window` `script_settled` 抖动**：固定 `hold_ms=8100` 下间歇报 `script_settled=false` 截止，但 5 个目标 handler 均 `Ok` 完成且功能断言值（`view_total=123`、各步 `sel_count`/`sel_bytes`）在保留证据中全部正确；基线 `app.at` 在同工具同条件下正式套件 4 跑 3 败、复审基线对照 3 跑 2 败 1 过。放宽诊断 `hold_ms=16000` 回放原断言全过。结论为基线同现的测试宿主收敛抖动（单列保留全部失败运行，未改写正式测试或声称稳定全绿）。
5. **Linux A2R 实窗未执行**：A2R 车道需 `spark-arm64-dev` ARM64 交叉包与固定工具链树的独立显式构建，AC-01..04 未列 A2R 硬门（参照 PLAN-010 边界如实记录）。
6. **共享桌面输入敏感性**：复审 R2 第 1 跑 `test_real_keyboard_esc_closes_overlays` 第 2 次 `SendInput` 物理 Esc 被 OS 收下但未进入应用分发（同场后续单跑 3/3 与全套第 2 跑均过），共享桌面/IME 焦点环境下偶发外部投递丢失，证据保留。
7. 超规格压力尺寸 `534×400`（低于正式 800×600 下限）下更多扩展条末端存在挤压，设计稿 §7.2 已明确不计入 AC-02 三档通过。非阻断微注记：`PasteFinish`/`ExecuteDelete` 尾部在原地 `NavTo` 同时失败的极罕见瞬时会置 `focus_owner="main-list"`（覆盖 `btn-retry` 环），复审已确认为非阻断注记。

## 5. 归档、远端与 AutoOS 组合核对（merge / AC-05 回填）

已验证的落地事实：

- 主检出 `main` 以 `--ff-only` 落地至 `bd4f6bb7bb6e5a4d2e8ef8d6810e222f2c625fa1`；`git diff 41500b7 bd4f6bb -- src tests SPEC.md docs/design README.md` 为空，`src/front/app.at` 在 git 树中的 blob `84dc871952b2fe77b2c326989ae158c7c25e8bba` 与独立复审 `reviewed_commit` 完全一致。Review 文档为 `docs/reviews/plan-012.md`（来源提交 `84f4b36`）。
- Plan 已 `git mv` 至 `docs/plans/archive/012-explorer-layout.md`（`status: archived`），Review 中 Plan 链接指向归档位置、设计稿链接修正为 `../design/explorer-layout.md`，归档 Plan 内的相对链接已全部加深一级目录并经存在性脚本核验。ROADMAP B 项已指向归档计划、设计稿、复审与报告。
- 归档检查点 Plan `current_step` 为 `4/5`（T-05 未勾选），原因是远端推送、AutoOS 组合指针核对与隔离 clone/暂存区清理在下一节完成后才闭合。远端提交与 AutoOS gitlink/子模块 HEAD 的最终核对值和清理收据记录在 Plan §9 的最终 merge/cleaned 收据与本报告 §5 续表中。

### 5.1 最终远端、组合指针与清理核验值（已实测）

- **App 远端提交**：`origin` = `https://github.com/auto-stack/auto-explorer.git`；归档与报告提交 `920a8d1bdc996839f742e82ccbe11697456e62bb` 已推送，`git ls-remote origin refs/heads/main` 实测返回 `920a8d1`（包含全部已审代码与 Review 历史；`41500b7` 为其祖先）。本节与清理收据的最终收尾子提交亦已推送，远端 `main` tip 为该子提交且以 `920a8d1` 为直接祖先，AutoOS pin 指向 `920a8d1` 保持不变（gitlink 固定到确切已验收交付提交，后续纯账本收据不改变产品代码，blob `84dc8719…` 不变）。
- **AutoOS 组合指针**：在 `apps/auto-explorer` 子模块原本干净且无写入者的条件下执行，gitlink 从 `cf8fc0d` 前进到 `920a8d1bdc996839f742e82ccbe11697456e62bb`；提交 `0057e2c0f3881c6b3cf7e83b2765f2c188455887`（仅 `apps/auto-explorer` 单路径，`check-app-submodules.ps1` `rc=0` healthy）。DEBTS 债项提交 `5cf39b4418a32ef727c148a96e2e9fa1f953e077`（`EXPLORER-012-ACE`，链接见 [AutoOS DEBTS](https://github.com/auto-stack/auto-os/blob/5cf39b4418a32ef727c148a96e2e9fa1f953e077/docs/plans/DEBTS.md)）。两者非强推至 `auto-os` 远端成功（`e4ed9e4..5cf39b4`），实测远端 AutoOS `origin/main` = `5cf39b4418a32ef727c148a96e2e9fa1f953e077`、远端 gitlink = `920a8d1`、本地子模块 HEAD = `920a8d1`（clean、detached），三方一致。AutoOS 内其他未提交 WIP 均原样保留。
- **清理与具名持有**：`wt-guard.ps1 D:/autostack/auto-explorer-p012` 返回 `clean`（exit 0），确认 `41500b7`、`84f4b36` 均在 `main` 祖先链且 clone 工作树干净后已删除临时 clone（含分支 `plan-012-dev`）；scratch 所有预热缓存与多余探针副本已删除。因本报告与 Review、AutoOS `EXPLORER-012-ACE` 引用了外部原始重跑脚本和 evidence JSON，保留 `D:/autostack/plan-artifacts/explorer-plan-012` 下的证据/重跑子集并在 `policy.json` 以 `explorer-plan-012` 条目登记具名未解决问题持有（含 owner、原因与释放条件）。
