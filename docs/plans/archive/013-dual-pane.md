---
plan_id: PLAN-013
status: archived
feature_name: "双文件面板与跨面板操作"
author: [Codex]
created_at: 2026-12-22
updated_at: 2026-12-22
plan_revision: 2
supersedes_spec_components: []
new_spec_components: []
touched_goals: []
affects: [auto-explorer/files]
current_step: 7
total_steps: 7
---

# PLAN-013 · 双文件面板与跨面板操作

## 0. 变更摘要

[浏览器优化路线 · C](../../ROADMAP.md) · 本版 P0。用户指定本版加入双文件面板。左右独立浏览、真实跨面板复制与移动、焦点和目标安全均为本版必交。

## 1. 目标

用户在左侧筛出项目文件，右侧找到备份目录，无需往返切换路径即可完成复制或移动。操作期间可切换焦点，已经提交的任务保持原目的地。

## 2. 架构方案

同一个文件面板模型实例化两次。稳定的面板 ID 与屏幕左右位置分开。窗口持有活动 ID、可见布局、公共侧栏、剪贴板、任务入口和一份预览。每个面板持有目录状态、请求序号与焦点。对接 PLAN-014 的数据提供接口和 PLAN-016 的任务执行接口。

## 3. 技术栈

AutoLang / AutoUI、现有文件组件与文件系统端点。Windows ACE 通过 back-proxy，A2R 需验证实际命中的 VM 语义分支。Vue 保持等价交互并暴露能力边界。Python 隔离目录、真实键鼠与落盘对账。

## 4. 需求分析与背景调查

以 `auto-explorer@fb6e71a` 和 2026-12-22 用户确认的 A–G 范围为立项依据。[旧版需求 F1、§5](../../REQUIREMENTS.md) 把双面板列为展望，本次用户决定取代该范围限定。[设计 §3、7、8、11](../../DESIGN.md)、[SPEC §1.5–1.9、4](../../../SPEC.md)、[文件操作 §3–6](../../specs/spark-file-operations.md) 仍约束选择及失败保护。`src/front/app.at` 当前只有一套 current_path、history、sel_paths、pending_refresh，PasteInto 使用当前路径。参考 [Arke 独立路径、过滤与共享预览](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/features.md#L57-L60)。

依赖 PLAN-011 的面板能力调查和 PLAN-012 布局稿。C 提供实际可用的双面板及文件操作，D 负责万项联验，E 增强预览，F 补齐后台进度与取消。C 的基本操作不能推迟到 F。 本次授权仅立项。PLAN-007 继续负责下载集成，不改其交付边界。

## 5. 详细设计

### 布局与操作归属

1. 默认单面板。首次打开双面板时，保留原侧，另一侧从当前目录开始且无选中项。拖动分隔条调整宽度。关闭时保留活动侧，下次打开在同一会话恢复另一侧；原目录已失效时显示可恢复错误。
2. 每侧独立持有路径、历史栈、快照和派生索引、排序、视图、名称与类型筛选、Aa、隐藏项、滚动锚点、焦点、范围锚点和多选集合。切换活动侧不清选择。切目录按原规则仅清理发起侧。来自旧目录的事件须匹配面板 ID 和请求序号。
3. 共享收藏、设备、下载入口和单一预览。侧栏导航和下载定位以触发时的活动侧为准。全选、重命名、删除只作用于该侧。预览按活动侧及焦点路径刷新。活动边框、方向文字和两侧计数同时可见。
4. 文件列表有焦点时 Tab 切换两侧，保留可到达工具栏的键盘路径。编辑器、输入法组合输入、菜单和模态框优先处理自己的按键。候选 F5 复制、F6 移动、F7 新建、Ctrl+U 交换、Ctrl+方向键在另一侧打开目录。冲突先按 B 的键位表裁定，保留原复制粘贴及 Alt+P。
5. 本版增强项 P1 包含交换完整面板、将另一侧定位到当前路径和跨面板拖放。拖放须显示目标和复制或移动意图，取消不写盘。跨目录同步浏览及比较归 PLAN-017。

### 跨面板操作

- 提交时固定操作类别、源路径清单和目标绝对目录，明确显示目标。专用复制和移动不覆盖用户剪贴板。选中上限 5000，批量传输上限 500，超限明确提示，禁止静默截断。无选中时只允许明确的焦点项。不能把虚拟搜索结果集合当作目标目录。
- 在覆盖决定和任何删除前拦截同路径及目标位于源目录内部的操作。沿用 `src/front/components/fs_util.at` 与 `src/back/api.at` 双侧 inside_source 防护。ACE 同名拒绝，A2R 保留冲突选择。无权限、目标已消失、跨卷移动不受支持时安全拒绝。移动失败保源，逐项列明结果。
- 确认后切换焦点、换边、导航或收起面板均不能改写目标。完成后只刷新仍显示受影响目录的面板。两侧同目录时各自更新一次，保留另一侧独立的筛选和浏览锚点。

### 规范增量

- SD-01 · `SPEC.md` §1、§1.5、§1.7–1.9。由窗口共享单份目录状态扩为可恢复的两份独立状态，明确活动侧和预览路由。对应 AC-01、02。
- SD-02 · `SPEC.md` §4 与 `docs/specs/spark-file-operations.md` §3、4、6。补充跨面板目标固定、冲突、失败保护、拖放与刷新。对应 AC-03 至 AC-05。

### 设计与路线回写

执行时在 `docs/DESIGN.md` §3、8、11 记录面板状态和任务边界，在 README 补使用路径、最终键位与已验证平台。在路线 C 项区分本计划验收与 D、F 的联合验证。

## 6. 测试设计

**本计划验证范围**　执行、复审和合并前只核验本计划新增内容。复用同一候选版本的有效证据，缺失、失效或修复后只补对应专项用例，不重跑其他计划套件。PLAN-011 至 PLAN-017 全部归档后，按[统一验证安排](../../ROADMAP.md#plan-011-至-017-验证安排独立执行一次 Explorer 全套回归，不作为本计划复审或合并的前置条件。

仅执行新增 `python -B tests/test_dual_pane.py -v` 中的双面板用例。隔离目录 L、R、X 包含同名异内容、子目录和只读目标。验证独立状态、焦点与编辑态、拖动分隔、交换、拖放和双向传输。模拟提交后 R→X、A→B→A 乱序回包、移动失败及批量边界，核对磁盘与源文件哈希。只对新焦点、键鼠与拖放行为做必要的真窗验证，分别注明宿主差异和模拟范围。

## 7. 验收标准

- AC-01 · work · 两个文件区可独立导航、排序、筛选、滚动和勾选，比例可调，收起再展开恢复两侧现场，过期回包串写为零。
- AC-02 · work · 真窗 Tab 与点击切换活动侧，预览、收藏、下载定位及快捷键指向正确。输入和弹层不会触发误删或跨栏传输。
- AC-03 · work · 双向复制与移动均可落盘，专用命令不改剪贴板。任务发往 R 后，切到 X 或关闭双栏，X 不得收到文件。完成时两侧若都显示 R，各刷新一次且各自保留筛选。
- AC-04 · work · ACE 同名拒绝，A2R 分测跳过、保留两者与明确覆盖。同路径和自嵌在删除前拦截。拒写、跨卷失败、拒绝及跳过均保留源和旧目标。500/501 项分界与部分失败有逐项证据。
- AC-05 · work · P1 换边不混淆身份，单次路径同步不联动后续导航，拖放可取消、方向明确且沿用同一组保护。
- AC-06 · review · 独立复审在同一候选提交上核对焦点切换后反向传输、目标变更和失败保源的定向证据，分清 ACE 与 A2R 结果，记录复核证据与缺口。
- AC-07 · merge · 归档记录能追溯到复审提交、交付文件和验证范围。核对远端提交与 AutoOS 组合指针。

## 8. 执行步骤

独立检出 `D:/autostack/auto-explorer` 的 `main`。启动 work 时复核基线与依赖，按下列任务登记进度。实施与独立复审顺序使用同一检出。

- [x] T-01 · work · A 的能力结果和 B 的布局稿齐备后，在 `src/front/app.at` 分离 NavTo、Tick、RefreshView 与选择状态，验证双面板切换时的状态隔离（AC-01）。
- [x] T-02 · work · T-01 后接入双面板开关、拖动、焦点、独立历史及 PreviewRun、LocateDownloadedFile 的路由，验证输入隔离（AC-01、02）。
- [x] T-03 · work · T-02 后从 CopySel、CutSel、PasteInto 抽出显式源和目标，在 `src/back/api.at` 核对 impl_copy、impl_move 失败保护（AC-03、04）。
- [x] T-04 · work · T-03 后接入交换、路径定位与拖放，验证目标不变及取消无写入（AC-05）。
- [x] T-05 · work · T-04 后新增 `tests/test_dual_pane.py`，执行 §6、记录宿主差异，更新 §5 规范并交付 D、E、F 所需接口（AC-01 至 AC-05）。
- [x] T-06 · review · T-05 后冻结候选，独立核对 §6、AC-01 至 AC-05，结论写入 §9（AC-06）。
- [x] T-07 · merge · T-06 通过后归档到 `docs/plans/archive/`，更新路线链接并按组合流程核对交付版本（AC-07）。

## 9. 复审记录

- 2026-12-22 · stage: new · PLAN-013 r1 · outcome: pass · next: 待启动 work，先核对 PLAN-011、012 输入。仅完成计划编写，尚无实施或验收结论。
- 2026-12-22 · stage: new · PLAN-013 r2 · outcome: pass · next: work。按用户要求调整 §6–8 验证范围，单项只验新增内容，移交全套回归至七项全部归档后。原进度及功能目标不变。
- 2026-12-22 · stage: work · PLAN-013 r2 · outcome: executing_started · worktree `D:/autostack/auto-explorer`（`main`，起点 `c99c24677e06e34b899113e3564ba85c832dabf6` = `origin/main`，启动前工作区干净） · 依赖回执：A=PLAN-011 已归档（能力矩阵 `docs/reports/plan-011.md`、提交 `a98d855`、归档 `c99c246`），B=PLAN-012 已归档（布局合同 `docs/design/explorer-layout.md`）；AutoOS pin 起点 `8d9b170`（指 `c99c246`）。仅本计划写入者；T-01–T-07 顺序在本检出推进。宿主预探针（独立脚本与缓存，未改产品）已确认：ACE 包面 `onkeydown` 仅映射 `left/right/up/down/home/end/enter/space/escape`（`pageup/f5` 不映射）；窗口快捷键 `component_shortcut_key` 支持 `Tab`/`Shift+Tab` 与 `Ctrl+字母` 原始键名（经 `bind { "Key" -> .Handler }` 真窗实测命中，`actions` 内 `Ctrl+U` 被归一为小写不匹配，`F5/F6/F7`、`Ctrl+Tab`、`Ctrl+方向键` 均不可达）；输入框需带 `onkeydown` 时 `FocusTarget` 才跟踪点击焦点与 `onfocus`/`onblur`；`scroll`/`scroll-pane` 在包面不绑定 `controller`/`onscroll`（`scroll_to` 返回 true 但 `scroll_state` 恒 0），原生 `<scroll>` 实例按树位置独立保留挂载期偏移；包面 `mouse-area` 不支持 `onmouseup`/`on_release`，`PenArea` 出界即触发 `PenE` 收笔，故跨栏拖放与分隔条采用宿主可达的显式抓取+移动预览+落点确认/Esc 取消等价交互，并在规范与 README 如实披露手势差异。

- 2026-12-22 · stage: work · PLAN-013 r2 · outcome: execution_done · 实现提交 C1 `03a42ade6166398be947af67e71ab5b34c60ff6d`（实现基线 HEAD `f01a2310`，项目起点 `c99c246`；C1 之上本计划文档提交为复审候选 HEAD）· worktree/分支：主检出 `D:/autostack/auto-explorer` `main` · 任务 T-01–T-05 完成，AC-01–AC-05 work 自测证据齐，T-06 独立复审待办（AC-06）。
  - 实测命令（§6）：`python -B tests/test_dual_pane.py --prepare` 与 `python -B tests/test_dual_pane.py -v`（cwd=`D:\autostack\auto-explorer`）。最终收敛预热回执 `prepare_receipt.json`：本次续跑墙钟 155.945s，主缓存/纯探针缓存/批量探针缓存 `cache_ready` 全为 true，三探针最终趟懒编译全 0（主预热共 92 个唯一 handler 覆盖），`auto-ui-tool.exe`（debug）SHA-256 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`。
  - 最终 `-v` 结果：`Ran 23 tests in 105.319s` → `OK (skipped=1)`，外层墙钟 106.831s；22 例通过、1 例显式跳过（`test_ac01_ac02_real_tab_click_sendinput_physical`：Windows 会话自 18:18 锁屏，`LockApp`/`LogonUI` 持有前台，物理 `Win32 SendInput` 车道按纪律未执行且未记为通过；锁屏前 16:27–16:31 同宿主物理探针证据 `probe/real_ev.json`、`probe/real4_ev.json` 均为 `errors=[]` 且 `dispatch_log` 含物理 Tab/点击/搜索聚焦/`Ctrl+M`/`Ctrl+D`/`Ctrl+U`/`SetQ` 命中，留存于本机 plan-artifacts）。
  - 逐例墙钟（含 setUp/会话启动/断言/清理，门 ≤10.000s）：22 个执行例范围 1.295312s–6.435499s，全部 `lazy_compiles=0`；跳过例 0.002129s（未起子进程），全部 23 例 `lazy_compiles=0`、零测试体内外部编译。精确逐例 JSON 在 `D:/autostack/plan-artifacts/plan-013/test_dual_pane_timings.json`，完整日志 `formal-run-final.log`，运行前机器负载均值快照 `formal_run_final_machine.txt`。
  - 实测发现并修复的真实产品缺陷：跨栏快捷键/按钮在部分模态下未拦截（已统一补齐 `input_focused`/`addr_editing`/模态/菜单/`ctx_id` 守卫）；搜索框 `onfocus` 未置 `input_focused`（改绑 `PaneSearchFocus(side)`）；下载定位未按触发侧 `locate_side` 路由（`LocateDownloadedFile` 先切工作上下文到 `locate_side` 再定位聚焦）；`StartJob` 非 VM 一次性拼接大 JSON 与单批 500 项超后端 100 万指令步预算（改为 ≤80 项分块 + `json.stringify` 原生序列化并聚合逐项结果，`500` 项实测全落盘）。
  - 宿主与范围边界（如实披露，详见 SPEC/README/DESIGN/spark-file-operations §6）：拖放与分隔条采用点击抓取→移动预览→落点确认/Esc 取消等价手势（`mouse-area` 无 `onmouseup`/`on_release`）；滚动像素偏移无包面绑定，模型保留 `scroll_anchor_path`/`anchor_id`；A2R 跳过/保留两者/覆盖由 `plan013_pure_probe.at` 直接验证生产纯函数 `conflict_decision`/`keepboth_candidate` 覆盖，Linux ARM64 A2R 真窗三选落盘未在本项标通过（本机无 Linux A2R 工具/就绪包），Vue 受既有 `fpack` 阻断未冒称通过；全套 Explorer 回归按 ROADMAP 移交七项全部归档后统一一次执行。

- 2026-12-22 · stage: review · PLAN-013 r2 · outcome: needs_fix · reviewed_commit `9b76bcf4758ac8494de93038854a63d6b3f675d0`（代码 C1 `03a42ad`；work 基线 `f01a2310`、起点 `c99c246`）· baseline 复核一致 · affected: AC-01 / SD-01（阻断 F-01：`w-[N%]` 比例宽在 ACE 包面双栏未改变渲染宽度，30/50/65 收敛帧均 1015px，AC-01「比例可调」未兑现；`tests/test_dual_pane.py:789-793` 仅测初值与布尔开关）；非阻断记录 N-1（锁屏跳过物理例 `@rect`/`root_w` 隐患）、N-2（ABA/乱序弱断言）、N-3（ACE 同步 `StartJob` 提交后干扰窗口窄）、N-4（500/501 标量注入与批量探针直接/间接边界、VM `keepboth` 99 冲突漏计边缘）、N-5（93/92 计数、`CopyToOther` 别名、`DeleteSel` 守卫措辞、docstring 与 README Esc 措辞）· AC-06 已独立复核并分清 ACE 实测 / A2R 纯函数与真窗缺口（物理 SendInput 因 LockApp 锁屏 skipped=1 未计入通过；22 pass 执行例 2.359–7.831s 均 ≤10s、全部 lazy=0；A2R 真窗三选未测列入平台缺口，Vue fpack 既有阻断与七项后全套回归按合同保留）· next: work 在 `main` 有界修复 F-01（改用实测有效的比例宽度机制、体外预热 `SplitMove`、补比例与渲染宽变化断言并顺手处理 N-1/N-5 文档精度项）后冻结新候选，交独立复审做 F-01 收敛几何复验与正式套件重验，通过后再置 `reviewed` 进入 merge · 详见 [plan-013 终审](../../reviews/plan-013.md)。

- 2026-12-22 · stage: work · PLAN-013 r2 · outcome: execution_done（第 1 轮 needs_fix 有界修复完成，修复预算累计 1/3）· 被审旧基线 `9b76bcf`（round-1 review 文档提交 `f459b2b`）· 修复实现提交 C3 `34338617997ce0410c2431370193e406418e77c5`（C3 之上本计划文档提交为新复审候选 HEAD）· 分支/检出：主检出 `main`（`D:/autostack/auto-explorer`），工作区提交后干净，无他人 WIP 混入 · 未改 Plan r2 合同/AC 文本。
  - F-01 根因与修复：原 `w-[N%]` 与 `flex-[N]` 在本双栏行容器不产生比例宽度（实测两侧恒 1015px），且 `hidden md:flex` 中 `hidden` 类覆盖像素宽；现统一双栏纯 `flex` + 左栏像素宽 `w-[left_px px]`（`chrome_assign` 单点生成，`left_px = avail_w * left_pct / 100`，`avail_w` 由 `Init` 解析的 `win_w_logical` 扣响应式侧栏宽与间隙得到）+ 右栏 `w-full` Fill 剩余宽，单栏保持 `w-full`。正式新增用例 `test_ac01_split_ratio_rendered_width_oracle` 以真实 `FocusPaneLeft` 尾部重算样式并对拍截图做像素几何对账，实测 `left_pct` 30/50/65 对应左栏像素宽单调显著变化、比例误差 <0.005。
  - `SplitMove` 已纳入体外 `--prepare` 预热清单（宿主 fixture 参数解析仅产 bool/i32/str，预热在 admission 拒绝前完成懒单元编译落盘；真窗 `onmousemove` 原生浮点链路与纯函数 `split_ratio_pct` 保持不变）。
  - 顺手闭环 N-1（物理 SendInput 备用例坐标改为 Win32 `GetDpiForWindow`/`ClientToScreen` 逻辑坐标，不再依赖包面为空的 `@rect`；锁屏下仍显式跳过）、N-2（改名 `test_ac01_rapid_nav_and_cross_pane_no_stale_writes` 并逐次等导航落定；宿主 fixture `InFlight` 在途合并边界如实记录，不再宣称模拟并发乱序回包）、N-4 附带边缘（VM `keepboth` 2..100 全占用分支补计 `paste_failed` 与 `fail:` 项，VM-only）、N-5 全部文档精度项（`CopyToOtherPane` 名称、分块标题、`DeleteSel` 守卫措辞、测试 docstring 注入披露、README Esc 模态措辞；`93` handler 计数与新回执一致；`explorer-layout.md` 互链按复审安排留 merge 处理）。
  - 复测证据（work 本轮实测）：`--prepare` 最终收敛回执 `prepare_wall_s=612.435`，`cache_ready`/pure/batch 全 true，三探针零懒编译，`warmed_unique_messages=93`，工具 SHA-256 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`。正式 `python -B tests/test_dual_pane.py -v` 结果 `Ran 24 tests in 115.345s` → `OK (skipped=1)`（外层墙钟 116.875s）：23 例通过、1 例锁屏物理 SendInput 显式跳过（未计通过），全部 24 例 `lazy_compiles=0`，23 个执行例总墙钟范围 1.430738s–7.801342s（含 setup/子进程/断言/清理，均 ≤10.000s）。日志 `D:/autostack/plan-artifacts/plan-013/formal-run-r1fix4.log`，逐例计时 `test_dual_pane_timings.json`。
  - 移交 Round-2 独立复审：冻结新候选 HEAD，核对 F-01 收敛像素宽关闭判据、N-1..N-5 处理结果与全量 `-v` 套件；已声明边界（锁屏物理 SendInput 待测、Linux A2R 三选真窗未测 vs 生产纯函数覆盖、Vue `fpack` 阻断、手势适配、七项后全套回归）维持 §9 原记录。

- 2026-12-22 · stage: review · PLAN-013 r2 · outcome: needs_fix（Round 2，第 1 轮 needs_fix 后聚焦复验）· reviewed_commit `9370a8bc4ac62b398d999fad4d4eb995b25a762d`（修复实现 C3 `34338617997ce0410c2431370193e406418e77c5`；基线 `f01a2310`、起点 `c99c246`；`3433861..9370a8b` 仅改 Plan 文档，工作树复核干净）· 实测正式套件 `python -B tests/test_dual_pane.py -v`：`Ran 24 tests in 116.806s`、`OK (skipped=1)`（23 pass + 1 锁屏物理 `SendInput` 跳过未计通过），外层墙钟 116.997s，23 个执行例含清理墙钟 1.365126–7.558729s 全部 ≤10s，全部 24 例 `lazy_compiles=0`；三缓存 `cache_ready` 本次复测全 true，`SplitMove` 体外预热 `CACHE-HIT` 证据核实 · affected: AC-01 / SD-01（首轮 F-01 在 1200×800 测试窗已闭环：30/50/65 收敛帧 `lw/rw`=618/1428、1022/1024、1322/724，SHA 互异，单栏正控 2046px；新阻断 F-02：`win_w_logical` 声明恒 1200、全文 0 赋值、`AUTO_VM_WINDOW` 0 引用，未实现 SPEC:163 所述 `Init` 解析——1600×900 下 65% 收敛占比仅 0.4891、30% 仅 0.2372；窄窗 800×700 去掉 `hidden md:flex` 后右栏被挤压至约 136 逻辑像素；`chrome_assign` 符号在 `app.at` 0 处而实际为 48 份同构内联块）· N-1 代码坐标缺陷已闭（物理坐标命中仍待解锁实测）、N-2 收窄为 `rapid_nav` 闭环（Plan §6 旧 ABA 措辞 merge 核对）、N-3 同步执行边界保留、N-4 `keepboth` 全占用计数已补且披露一致、N-5 首轮文档项已闭而 C3 新文档失实并入 F-02 · ACE 其余 AC 与已披露边界裁定维持：物理 SendInput 按 ROADMAP 锁屏待测、锁屏前 `pane_probe.at` 仅作宿主能力探针、A2R 真窗三选未测只计纯函数覆盖并留 merge 台账、500/501 直接/间接精度、Vue `fpack` 阻断与七项后全套回归均不冒称通过 · next: work 在预算内做第 2 次有界修复 F-02（落实 `win_w_logical` 初始化、修复窄窗收纳/最小宽对齐 SPEC、校准 `chrome_assign` 命名/抽象并在不破 10s 门前提下补非默认窗宽断言）后冻结新候选，交独立复审复跑收敛几何与全量套件 · 详见 [plan-013 终审](../../reviews/plan-013.md)。

- 2026-12-22 · stage: work · PLAN-013 r2 · outcome: root_cause_diagnosis（连续两次 final review `needs_fix` 后、第 2 次修复前的强制原因诊断）
  - 为什么 F-01 首轮修复会漏掉 `Init` 初始化：生成器 `gen_v3.py` 在 `on_blocks` 字符串列表渲染（约第 1411–1424 行）之后才写 `bodies["Init"]`（约第 1547 行），而后续 `app` 组装只拼接先前生成的 `on_blocks` 列表——因此写进 `bodies["Init"]` 的 `win_w_parse` 成为从未进入 `app.at` 的死赋值；work 提交前只 grep 了模型声明与部分样式字符串，未断言 `app.at` 中 `AUTO_VM_WINDOW` 与 `.win_w_logical =` 赋值真实存在，独立复审静态计数（`AUTO_VM_WINDOW` 0 次、赋值 0 次）才暴露。修复动作：把 `Init` 补丁移到 `on_blocks` 循环之前并删除渲染后死块，提交前在 `app.at` 上断言 `AUTO_VM_WINDOW` 计数 ≥1、`.win_w_logical =` 赋值数 ≥2 且全部内联样式块文本一致（distinct=1）。
  - 为什么出现窄窗挤压：首轮为规避 `hidden` 覆盖 `w-[Npx]` 宽度类，一刀切去掉所有 `hidden md:flex`，把「宽屏双栏比例像素宽」错误地套用到窄窗，未按窗宽分档。实测隔离探针证明：窄窗下活动侧 `w-full` + 非活动侧 `hidden`（不带像素宽冲突）可让活动侧稳定占满除分隔条外全部宽度，且左右互换均成立。修复动作：按 `win_w_logical < 1024`（对齐 Tailwind `lg` 断点与侧栏 `lg:w-44` 起点）分档——窄窗单活动侧（活动侧 `w-full flex`、非活动侧 `hidden`），宽屏才走 `w-[left_px px]` + `w-full` 并列；`sb_w` 只在宽屏分支使用且按 `lg`/`xl` 精确取 176/224。
  - 为什么文档出现符号/行为失实：把生成器 Python 模板函数名 `chrome_assign` 当成 `.at` 内具名函数写进 SPEC/DESIGN，又在未落盘 `Init` 代码前先行写入文档承诺。修复纪律：本轮文档一律对照已生成 `app.at` 的实际内容核对后定稿（描述为「各 handler 尾部与 `Init` 的同构内联样式块（生成器模板统一展开）」，不写不存在的 `.at` 函数符号；宽屏/窄屏行为按实测几何写准）。
  - 测试 10s 门保护：比例几何用例不追加第二个会话，改为直接用非默认窗宽 `1400x900` 单会话同时验证 `win_w_logical == 1400` 标量解析与三档收敛/稳定截图比例几何；窄屏收纳用两次标量 `win_w_logical` fixture + 样式断言低成本覆盖（约 +0.4s），并预留 >2s 预算余量。

- 2026-12-22 · stage: work · PLAN-013 r2 · outcome: execution_done（第 2 次有界修复 F-02 完成，修复预算累计 2/3）· 修复实现提交 C5 `a4eef469f185bfff6128a5a87c5e125fef4d7366`（C5 之上本计划文档提交为 Round-3 复审候选 HEAD）· 重要基线沿革记录：21:47 外部在共享 `main` 执行 `git pull --rebase --autostash`，将此前本地 6 个提交重放到新 `origin/main` `33bdf18296315be3d0d2a1b2cd06fae21ba5a5a9`（PLAN-018 立项文档等）上，旧提交 `9370a8b`/`3433861`/`9b76bcf` 变为重写前历史（reflog 可追溯）；rebase 重新签出导致 `plan013_pure_probe.at` 行尾哈希变化已重新 `--prepare` 收敛。此后至本候选冻结未再发生外部改写，分支 `main`（领先 `origin/main` 6+2 个本计划提交）。
  - F-02 修复与根因闭环：① `win_w_parse`（`Env.get("AUTO_VM_WINDOW")` 解析 `x` 前整数赋 `.win_w_logical`，异常回退 1200）连同尾部内联样式初始化块移到 `gen_v3.py` 的 `on_blocks` 渲染**之前**并删除渲染后死块——已静态验证 `app.at` 中 `AUTO_VM_WINDOW` 计数 1、`.win_w_logical =` 赋值 2 处、全部 49 份内联样式块文本 `distinct=1`；② 按 `win_w_logical` 分档：`< 1024` 窄窗活动侧 `w-full flex` + 非活动侧 `hidden` 单显收纳（隔离探针实测活动侧占满 `1568/1600` 物理 px、仅余 32px 分隔条），`>= 1024` 宽屏纯 `flex` + 左栏像素 `w-[left_px px]` + 右栏 `w-full`；③ SPEC/DESIGN/README 全部改为「handler 尾部/`Init` 同构内联样式块（生成器模板展开）」，不再把 `chrome_assign` 写成 `.at` 具名函数，窄屏与比例机制描述已与代码和实测对齐。
  - 物理 `SendInput` 用例改为确定性显式开关门控：默认套件始终显式跳过（记为未测项，不记通过），仅操作员在解锁空闲会话设 `PLAN013_RUN_PHYSICAL_SENDINPUT=1` 时运行（ROADMAP 空闲时段规则——本机期间观察到用户解锁并在前台使用 `ZCode`，默认套件不得抢用户前台或产生解锁切换期的不稳定注入结果）。
  - 热缓存定向冒烟（work 实测，`f02-smoke.log`，`lazy=0` 两会话均 0 懒编译）：`1600x900` `win_w_logical=1600`，`left_pct` 30/65 实测左占比 `0.3131`/`0.6530`（左内容栏 `w-[407px]`/`w-[882px]` 精确像素宽）；`800x700` `win_w_logical=800`，活动侧 `l_frame_style=w-full...flex`、非活动侧 `r_frame_style=...hidden`。
  - 正式 `-v` 实测（work 本轮）：`Ran 24 tests in 127.279s` → `OK (skipped=1)`（23 通过 + 1 显式 opt-in 跳过，外层墙钟 128.782s），全部 24 例 `lazy_compiles=0`，23 个执行例含清理墙钟 1.324605s–7.228147s（全部 ≤10.000s，比例几何用例 7.118s）。`--prepare` 最终回执 `prepare_wall_s=938.308`（含跨行尾变更全量重编），`cache_ready`/pure/batch 全 true、收敛零懒编译、`warmed_unique_messages=93`，工具 SHA-256 `3b63eeaca156948cd772c581750c369ff3216fb68a6c835c46598ec1d8a7df4b`。完整日志 `formal-run-f02e.log`，逐例计时 `test_dual_pane_timings.json`。
  - 移交 Round-3 独立终审：冻结新候选 HEAD（`reviewed_commit` 取最终候选提交 SHA），复验 F-02（非默认窗比例与 `win_w_logical`、窄窗收纳几何与最小宽、内联块一致性/文档符号准确）与全量套件；既有平台/环境/范围边界裁定沿用前两轮复审结论。

- 2026-12-22 · stage: review · PLAN-013 r2 · review_scope: final · outcome: pass（Round 3，第 2 轮 needs_fix 后聚焦复验通过）· status: reviewed · current_step: 6/7 · reviewed_commit `7df0f69929df8c46096d8f7f296ff5310ff7d038`（post-rebase 绑定候选；F-02 修复实现 C5 `a4eef469f185bfff6128a5a87c5e125fef4d7366`；上游基点 `33bdf18`/`origin/main`）· rebase 说明：21:47 外部 `git pull --rebase --autostash` 将此前本地提交重写至 `33bdf18` 之上，`33bdf18..7df0f69` 8 个提交均为 PLAN-013；历史 `reviewed_commit` `9b76bcf`（Round 1 `needs_fix`）与 `9370a8b`（Round 2 `needs_fix`）及旧 C1/C3 为 pre-rebase 历史提交（对象仍在，且重写前后 PLAN-013 代码/测试/规范树内容核对一致），正式绑定统一取 post-rebase `7df0f69` · baseline/哈希：进入、测试前后 HEAD 均为 `7df0f69`、工作树干净；`app.at` SHA-256 `309f12ae7e423b5ad3b63930884fcf0f7bf9be8ce15f99b0dde43ddeef7abef2`，`test_dual_pane.py` `18f74a8d68a89a26b1746eee4b6db36f0fafc923dd5fcf2e921b9a6a590ba6f7`，debug 工具 `3b63eeac…7df4b` 未变；三缓存 `cache_ready` 评审员自测跑前跑后均 true（未重跑 `--prepare`）· 本次评审员亲跑正式套件 `python -B tests/test_dual_pane.py -v`：`Ran 24 tests in 127.838s`、`OK (skipped=1)`（23 pass + 1 默认物理 opt-in 关闭跳过，未计通过），外层墙钟 127.972s；23 个执行例含清理墙钟 1.372598–7.203977s 全部 ≤10.000s，全部 24 例 `lazy_compiles=0` · F-02 closure（收敛帧 SHA 相等后测量，当前 DPI 1.25x 按 PNG 实尺寸换算，三会话 lazy=0）：`Init` 实解析 `AUTO_VM_WINDOW`（`win_w_logical` 启动实测等于 1600/1200/800），49 个内联样式块全文本一致（distinct=1，含 Init）；1600×900 下 30/50/65 样式精确为 `w-[407px]`/`w-[679px]`/`w-[882px]`，收敛 `lw/(lw+rw)`=0.3127/0.5074/0.6529（纯内容列占比 0.2978/0.4968/0.6454）且 SHA 互异；1200×800 回归占比 0.3020/0.4992/0.6463；窄窗 800×700 活动侧连续面板段宽 789 物理 px（约 631 逻辑 px）直达右缘、非活动侧完全隐藏，经目视核查按钮/提示条完整且切活动侧单显翻转；`chrome_assign` 文档残留清零、窄窗与 opt-in 文档与代码一致 · 边界如实保留：物理 `SendInput` 默认 opt-in 关闭且本轮用户桌面活跃（DPI 125%），按 ROADMAP 空闲规则留待操作员在解锁空闲会话设 `PLAN013_RUN_PHYSICAL_SENDINPUT=1` 补测（本轮跳过未计通过）；锁屏前探针仅为 `pane_probe.at` 宿主能力证据；Linux ARM64 A2R 真窗三选未测只计纯函数与静态代码核对；Plan §6 旧 ABA 措辞按实际 `rapid_nav` 口径理解；500/501 直接/间接精度、N-3 同步执行边界、窗口跨 1024 手动缩放按初始 `win_w_logical` 分档、Vue `fpack` 阻断、手势适配与七项后全套 Explorer 回归均如实披露 · next: merge（T-07 / AC-07），归档并修正链接、核对远端与 AutoOS 组合指针（用 post-rebase SHA）并在 AutoOS 台账登记上述未测/边界项 · 正式 Review：[plan-013.md](../../reviews/plan-013.md)（评审员本文档作为独立文档提交于 `7df0f69` 之后，`reviewed_commit` 不变）。

- 2026-12-22 · stage: merge · PLAN-013 r2 · checkpoint: prepared / landed / canonical_verified / archived（第一轮账本提交；T-07 远端 pin 与清理核对未完前 `current_step` 保持 6/7、T-07 未勾）· reviewed 与复审绑定：`reviewed_commit` `7df0f69929df8c46096d8f7f296ff5310ff7d038`（Round 3 独立终审 `pass`，正式 Review 文档在 `docs/reviews/plan-013.md`）· `landed` 与 `canonical_verified` 实测：`git rebase origin/main` 无需变基（`origin/main` `33bdf18296315be3d0d2a1b2cd06fae21ba5a5a9` 已为本地祖先，`reviewed_commit` SHA 未被重写），主检出 `main` 经 `git push origin main` 从 `33bdf18` 快进到已审后序 docs 提交 `e3be99fb3b3f129e589368d98c40e0b8f02a70fb`（`git ls-remote origin refs/heads/main` 实测一致）；`7df0f69..HEAD` 实现/测试/规范 diff 为 0 行（已核对 `src`/`tests`/`SPEC.md`/`README.md`/`docs/DESIGN.md`/`docs/specs/spark-file-operations.md`），规范增量 SD-01/SD-02 与被审版本一致（canonical 文档已在被审提交内更新）。
  - `archived`：报告 [plan-013.md](../../reports/plan-013.md) 已发布，`docs/ROADMAP.md` C 项更新为归档链接与复审/报告链接并区分 D/F 联合范围，`README.md`/`docs/REQUIREMENTS.md`/`docs/design/explorer-layout.md`（含 `PLAN-012` 归档链接修复）与 Review 的 Plan 链接同步指向 `docs/plans/archive/`；Plan 经 `git mv` 移至 `docs/plans/archive/013-dual-pane.md`，`status: archived`，归档后相对链接与链接存在性脚本核验通过。

- 2026-12-22 · stage: merge · PLAN-013 r2 · checkpoint: archived / cleaned · outcome: pass · status: archived · current_step: 7/7（T-01..T-07 全部勾选）· AC-07 追溯链：独立终审绑定 `reviewed_commit` `7df0f69929df8c46096d8f7f296ff5310ff7d038`（Round 3 `pass`）→ Review 文档与状态 docs-only 提交 `e3be99fb3b3f129e589368d98c40e0b8f02a70fb`（`reviewed_commit` 不变）→ 归档与报告提交 **`4ba66f4c827f09533b6d9b68c3025933aa05451d`**（`4ba66f4`，已推 Explorer 远端 `main` 并经 `git ls-remote origin refs/heads/main` 实测等于该提交）→ AutoOS pin 指向该交付提交 → 本条最终清理收据为 `4ba66f4` 之后的纯文档子提交（不改变已 pin 代码/测试/规范）。
  - AutoOS 组合指针与远端核对（AC-07 实测证据）：通过**独立临时 clone** 基于远端 `origin/main`（`66ba243`）提交并推送，非强推 ff 落地。pin 提交 **`2ca8661ae099e66e90c827deb0a270c35da86b47`** 将 `apps/auto-explorer` gitlink 更新为 `4ba66f4c827f09533b6d9b68c3025933aa05451d`；DEBTS 台账提交 **`0ca87a5e86bc5c7e133353d5f246758383398f72`** 新增 `EXPLORER-013-SENDINPUT`、`EXPLORER-013-A2R`、`EXPLORER-013-BATCH-E2E` 三条边界债项（复现/补测与关闭条件齐全）。推送前后 `pwsh scripts/check-app-submodules.ps1` 均 `rc=0` 输出 `healthy`（`missing_pac_at=0`）。推送后经 `git fetch origin main` 实测 AutoOS `origin/main` 为 `0ca87a5`、`git ls-tree origin/main apps/auto-explorer` 与 `git ls-tree <pin提交>` 均为 `4ba66f4`，pin 时子模块本地 HEAD == `4ba66f4` 且 clean/detached；三方（远端 gitlink、pin 提交、被验收子模块 HEAD）一致，Explorer 远端 `main` 亦包含 `4ba66f4`。
  - 非侵入说明（保护他人未推送工作）：本机 `/d/autostack/auto-os` 本地 `main` 当时有他人（Plan OS-108）8 个本地未推送提交（含「archive held until explorer handoff」语义）。因此 pin 与 DEBTS 在未触碰该检出的隔离临时 clone 中基于 `origin/main` 提交并推送；脚本已逐条验证这 8 个本地提交均**未**出现在 AutoOS 远端 `origin/main`，原 `/d/autostack/auto-os` 本地 HEAD `aa3e6de` 与本地子模块工作树状态未改动（其本地分支与远端暂差 2 个我们刚推的远端提交，留 OS-108 owner 按自身节奏 pull/rebase）。临时 clone 已全部验证后删除。
  - `cleaned` 与留存：未创建独立开发 worktree（按规约全程在主检出 `D:/autostack/auto-explorer` `main` 开发，worktree 移除 guard 不适用；主检出最终留在 `main` 且干净、与远端同步）。`D:/autostack/plan-artifacts/plan-013/` 中全部大缓存命名空间（含满预算备份命名空间）、临时探针/样式实验目录、一次性诊断脚本与临时工作目录已删除（删除前核查无相关 `auto-ui-tool` 进程占用）；按 artifact 留存政策在 `D:/autostack/plan-artifacts/.retention/policy.json` 的 `plans` 登记具名持有条目 `explorer-plan-013`（owner=`Auto Explorer maintainer (PLAN-013 closeout)`，写明保留子集、原因与关闭条件，不影响 `auto-scape` 同名 id 条目），与开放物理 SendInput 补测、A2R/500 边界证据及 Review/Plan/DEBTS 引用对应。
  - 其余已披露开放项入口：见 [交付报告](../../reports/plan-013.md) §4 与 AutoOS `DEBTS.md`（含既有 `EXPLORER-010-VUE`、 `EXPLORER-012-ACE`）；全套 Explorer 回归按 ROADMAP 待 PLAN-011..017 全部归档后统一执行一次。

## 10. 待澄清事项

C 执行人与 B 在 T-02 前用真窗核实 Tab 可达性和功能键冲突，在 T-04 前核实跨面板拖放事件。若宿主缺能力，列出最小复现与受阻验收项，提交具体范围决定，不静默删除双面板功能。
