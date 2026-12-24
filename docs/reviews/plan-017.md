# PLAN-017 r2 · 多标签工作区与目录比较可行性评估 · 独立最终复审

- **Plan ID / revision**：`PLAN-017` / r2（`docs/plans/017-workspaces-comparison.md`，`plan_revision: 2`；候选 `status: execution_done`、`current_step: 3/5`，T-01..T-03 `[x]`，T-04/T-05 `[ ]`）
- **review_scope**：final · **outcome**：**`pass`**
- **reviewer**：独立终审子代理 `reviewer-017`（无 PLAN-017 的 work、实现或文档撰写历史；由 lead 独立委托）。全程未修改产品、测试、SPEC、设计、路线图、Plan 或任何既有文件，未运行产品测试或 UI，未执行 git 写命令。仓库内唯一写入本文档（保持未提交，由父代理 docs-only 提交）；评审自用脚本、JSON 回执和标准输出只写在仓外 `D:/autostack/plan-artifacts/plan-017/explorer-workspaces/review-evidence/`。
- **worktree / branch**：`D:/autostack/auto-explorer` · `main` · 评审开始时 `git status --porcelain=v1 --untracked-files=all` 为空；写入本文档前独立检查器再次核对干净。
- **base / reviewed_commit**：base `6daf704ca6be9dd2c93e7737ac44382cd24ae27c`（本地 `origin/main` 引用仍指向它；评审未 fetch 远端）→ **`reviewed_commit = a52ca0ec18f47749ceb9065dd753abe6cafcea45`**（HEAD 实测一致，评审后固定）。`merge-base 6daf704 HEAD` = `6daf704`；范围内无 merge commit。
- **评审日期**：2026-12-25（Asia/Shanghai）。

## 1. 冻结身份、候选增量与依赖

### 1.1 候选范围（base..HEAD，3 个提交）

| 提交 | 主题 | 改动 |
|---|---|---|
| `9402e2c49a06a6f8a69fcd5ff38de92c58f51682` | docs(plan-017): start feasibility work on main | 仅 Plan：开工状态与 §9 回执 |
| `124b2c37230d0b81615de7fd81eaf93394c895a4` | docs(plan-017): deliver feasibility assessment and roadmap decisions | `docs/ROADMAP.md`、新增 `docs/design/workspaces-comparison.md` |
| `a52ca0ec18f47749ceb9065dd753abe6cafcea45` | docs(plan-017): record work completion and walkthrough evidence | 仅 Plan：work 完成回执与 T-01..T-03 |

`git diff --shortstat 6daf704..HEAD`：3 files changed, 339 insertions(+), 7 deletions(-)。`git diff --name-status` 精确为 `M docs/ROADMAP.md`、`A docs/design/workspaces-comparison.md`、`M docs/plans/017-workspaces-comparison.md`；`src`、`tests`、`SPEC.md`、`docs/specs` 均无 diff。**docs-only，无二进制/产品/测试改动。**

### 1.2 语义基线（approved r2 合同）

正文 §§0–9 的合同相对于 base 仅允许的编辑是 frontmatter 的 `status: drafting→execution_done`、`updated_at`、`current_step: 0→3`，T-01..T-03 的 `[ ]→[x]`，以及 §9 追加的两条 2026-12-25 work 回执；§§0–8 的详细设计、测试设计、AC、步骤描述均未改。评审以脚本把上述允许编辑规范化后逐字节对照 base，结果一致（base blob `04f0e37770aa5f5a79266187ba1e920d69e4f746`，HEAD blob `28a2e8ba039cb3e5574df7f80b8065fa3a4a3a12`）。**批准的是评估合同，不含 SD 增量**：frontmatter `supersedes_spec_components/new_spec_components/touched_goals` 均为 `[]`，SPEC 未改；评估文顶部也明确“未立项、未实装、不是 SPEC 增量”。

评审所见关键输入 blob / SHA-256（均取自候选 HEAD，另有注明者除外）：

| 输入 | blob | SHA-256 |
|---|---|---|
| `docs/design/workspaces-comparison.md`（新增，320 行） | `e3a783c5d326664377ea0560ade148a78e54afe6` | `74e5688bfe1db55d757ef7aac215fbd2dfa529d08ffc768e54bbb9ea5a6ef0d6` |
| `docs/plans/017-workspaces-comparison.md`（HEAD） | `28a2e8ba039cb3e5574df7f80b8065fa3a4a3a12` | `54862a63302e82fa6a5dbc8119fd78474c1e32b3bc28b2fe815852f8780d3cd1` |
| 同文件 base（approved r2） | `04f0e37770aa5f5a79266187ba1e920d69e4f746` | `39c60f74135402dd55eec2d78e33a4966e1ce12660c78512eeeced2ae9f4e1b8` |
| `docs/ROADMAP.md`（HEAD） | `f6a5660c71783da0b8121abdf64ced26a1301f38` | `11e82920b495fc1675acfb3429438f5b2c9bd28c8dcab2ac43d1c04f0e21dddb` |
| `SPEC.md`（base 与 HEAD 同） | `96c58aac050d83f60a0a809e9fc6aafbe5d70900` | `3a032725fed718ac84c6e1f3bf13fa42d3ca60543917dfe8a028f75887783a1f` |
| `docs/DESIGN.md`（base 与 HEAD 同） | `b3e3c221a58f0903e2730bb922810d4516d22289` | `bbda206d2946bf0b5496ce9b049cbee54e1f2deada6c42a497e76d901e232282` |
| `docs/design/explorer-layout.md`（base 与 HEAD 同） | `9337046c0e7fba60ea465a63107b209df52659e7` | `3c3c4174ef242eb9eee752ab081e6054f61668666d9b4f9a1e85891725355ff1` |
| `src/front/app.at`（base 与 HEAD 同，静态阅读） | `c07fb499705ec0ca56958b5b22e77a482a8b82ad` | `259281a1d30cf3b14c245841119248b9b2ebaf6c19ffeb62ddca1c48a99026dc` |
| `docs/REQUIREMENTS.md` | （只读核对旧版 F1/§5 口径） | `f6f068b93fbeb92f1440dde9b5c8cf6d71801a26b97980db15f28e0f9c39ab4b` |

### 1.3 依赖身份（均为候选 HEAD 的冻结归档/报告/复审对象）

| Plan | 归档 Plan（revision / status） | 归档 blob | 报告 blob | 复审 blob | 依赖文档最后触碰提交 |
|---|---|---|---|---|---|
| PLAN-013 | `013-dual-pane.md` r2 / archived | `180cabeae29fedf845d36e23593fca394ab936eb` | `371e6db20a14723bac8d6857ac2470230f52141b` | `622df318a1ec1c19829966a364c1f8207e009ac2` | `0b3152a91e4352aff3161cf5fb189e30bcf3e291` |
| PLAN-014 | `014-large-directories.md` r2 / archived | `765588e83418b6a7d064fa3c0d124a4120d20ee6` | `f34326b7edfc24aa19d38b27432b90d047b7d660` | `a172c509d0f233a51ab485c55ca41036f0d2ea04` | `5fe3934ae86addcd37312502787aeda78bd5a3cd` |
| PLAN-015 | `015-navigation-preview.md` r2 / archived | `c66b56141c4855dd3c7192048b413d010b5b9c0d` | `de92dbe36feac127da0b5429a956ba169c4b72f9` | `a6a2c4e9d349b00cea1ba1c2b294ae8357fc3cb8` | `43ec914d56e289c242d76f1aa524760c12eb8357` |
| PLAN-016 | `016-search-transfers.md` r4 / archived | `2cfa2d7c5c01709fc9deb2fcb45f166070cc954c` | `ff8c5bb892ad4eb43b1f90f8a6bc90c65e334e53` | `ce4127e061aac0dae950896a733c5cee743b7a2e` | `6daf704ca6be9dd2c93e7737ac44382cd24ae27c` |

四份归档的 frontmatter 均为 `status: archived`；PLAN-017 对依赖只使用其归档的布局、资源、持久化与任务边界，不改其代码/测试/SPEC，也不重跑它们的专项或统一全套回归。评审抽查了 013/014/015/016 的报告与复审关键记录（见 §5），核对依赖陈述属实。

## 2. 验收标准与 §5 详细条目的证据映射

| AC | 候选证据位置 | 评审结论 |
|---|---|---|
| **AC-01（work）** 两种标签布局与现有双面板用同样的四组任务对比，区分实测/估算/未知 | 评估文 §1.2 四级证据图例；§1.3 固定 R1–R4 起点与计步规则；§2.2 W/S 两张低保真图；§2.3 三基线任务表与逐任务算式。W/S 的 R1 9、R2 25→22/25、R3 7、R4 同基线均逐列存在 | **通过**。独立按 §1.3 规则重算与文内数值一致（§3）；操作步数/快照份数明示为估算，未冒称毫秒/内存实测；未知项（标签内存与编译、latest-wins、内容校验吞吐、启动耗时、跨文件系统语义等）单列 |
| **AC-02（work）** 恢复、关闭、焦点、失效路径、活动任务归属有明确候选规则；比较能表达未知；联动不触发写入 | §2.2 共享/私有边界表与 W/S 候选规则；§2.4 关闭标签对写任务/剪贴板/未完成搜索/另一面板的影响、误关闭可逆性；§3.2 恢复流程、§3.3 离线/失效/错误/迟到回包表、§3.4 隐私与迁移；§4.2 只读联动流程、§4.3 异常/暂停/解除规则表；§5.2 四类结果与未知原因 | **通过**。写任务属窗口且关闭标签不取消/不改目标；隐藏标签刷新需标脏被列为新增需要；联动只镜像真实目录导航、不创建目录、不产生复制/移动/删除/新建；比较把未知作为一等状态，不把属性相等当内容相等 |
| **AC-03（work）** 标签、工作区、同步浏览、目录比较各有独立建议、依据、风险与退出条件；无运行时代码/发布/本版前置变更 | §1.4 决策摘要（四项独立建议与最小后续范围/仍缺证据）；§2.5、§3.5、§4.4、§5.4 分别给出支持场景、成本/风险、负面案例、所需能力、退出或再评估条件；§6 待产品决定；顶部状态声明；CP 提交 docs-only、SPEC 无 diff | **通过**。四项建议分别是：标签不建议后续 P2 优先立项（仅保留 W 再评估、S 暂搁置）；工作区建议后续 P2 优先有界立项；同步浏览建议 P2 有条件立项且排在单窗口恢复之后；只读比较建议延期。全部未立项、未实装，不进入本版 P0/P1 |
| **AC-04（review）** 独立复审在同一候选逐项复算并检查遗漏负例/误写承诺，记录证据与缺口 | 本评审文；仓外独立检查器 `independent-review-check.py` 与 `independent-review-check.json`（106/106 项，见 §4）；评审未使用实现者上下文 | **通过（review 部分）**。T-04 勾选、Plan §9 `stage: review` 回执与状态/进度记录按本次写入边界留给父代理在复审之后补记；不改变 reviewed_commit，也不是证据缺口 |
| **AC-05（merge）** 归档可追溯、核对远端与 AutoOS 组合指针 | 不在本次 final review 取证范围；T-05 仍 `[ ]` | **未验证/待 merge**。不宣称通过 |

§5 四条详细设计的覆盖核对：

1. **四组操作序列与多成本比较**：R1–R4 的起点/输入、两种 W/S 布局与现有基线的逐任务对比见 §1.3、§2.2、§2.3；操作步数、焦点/活动侧、内存份数与关闭/恢复成本见 §2.2、§2.4、§3.3；出错后能撤回什么见 §2.4“用户点错后的可逆性”、§3.3、§4.3“能撤回什么”。已覆盖。
2. **标签与窗口职责、关闭影响、工作区恢复边界**：窗口共享/叶私有划分、关闭标签与写任务/剪贴板/未完成搜索/另一面板的关系、W/S 活动侧规则在 §2.2、§2.4；外置盘离线、路径移动/删除、权限/非目录/读错、正常退出盘离线、写任务日志与迟到回包在 §3.3；隐私清理、旧/未来版本迁移、`fileman.dir_prefs` v1 边界在 §3.4；仍须产品决定事项在 §6。已覆盖。这里“标签与窗口的职责”是按**窗口级共享件 vs 标签/叶私有状态**的口径对比的（§2.1 现状、§2.2 “共享/私有候选边界”表与 W/S 图、§2.4 关闭影响）；评估文还明确把“不做多窗口/多窗口共享任务”排除在最小范围外（§1.4、§2.5），没有把独立窗口列为第三种交互方案。批准 Plan §2 只要求比较 W/S 两种窗口内交互，故不把“未对比独立窗口替代方案”视为 §5 缺口；若产品想比较独立窗口，那属于新增范围/新决定。
3. **相对路径联动与只读比较的语义/风险**：同步浏览的锚点、相对段、单侧缺目录、非目录、拒读、暂停/解除/重锚、快速连续导航、链接越界、大小写与写任务隔离在 §4.2、§4.3；比较的仅左/仅右/属性不同/无法判断及“属性未发现差异（内容未核验）”在 §5.2；大小写、整数秒 mtime、链接/重解析点、ACL/拒读、加载未完成/对象变化、大文件/二进制/8192 字节文本头局限在 §5.3。已覆盖。
4. **逐项依据与授权边界**：四项均有支持场景、成本依据、负面案例、所需能力和决策/退出条件（§1.4、§2.5、§3.5、§4.4、§5.4）；§1.4 与 §6 明示不是绑定的大项目、仍需产品另选版本/范围/授权立项，不授权复制同步、覆盖、删除、创建镜像目录或内容比较；正文没有“已实装/已上线/本版发布”措辞。已覆盖。

## 3. 评审独立复算（不引用实现者的算式结论）

口径取自评估文 §1.3：一步为一个离散用户动作；一次地址跳转 = 点编辑入口 + 一次完整路径输入/粘贴 + 确认跳转（3）；行选择 1、`Ctrl+D` 1、新建标签 1、切换标签 1、暂停/恢复/解除/冲突决定 1；不计视线/移动/逐字符/等待/动画/传输进度。W 新标签按文内假设继承当前单/双形状、不计命名或确认；R2 不预设选择/筛选“免费恢复”。

| 场景 | 现有双面板 | W | S | 独立重算 | 判定 |
|---|---:|---:|---:|---|---|
| **R1** 单次源→备份复制（默认单面板、未访问两目录、1 个普通源文件、无同名冲突、至 `Ctrl+D` 提交成功） | 9 | 9 | 9 | 开双栏 1 + 左地址 3 + 右地址 3 + 选源 1 + `Ctrl+D` 1 = **9**，三种布局同；W 首标签已存在，S 当前左右标签组已存在 | 与文内表一致 |
| **R2 首次** 配置三组并走完 α→β→γ→α | 25 | 22 | 25 | 现有：1 + (3+3) + 2×(3+3) + (3+3) = 7+12+6 = **25**；W：1+6 + (1+3+3) + (1+3+3) + 1 = **22**；S：1+6 + 4×(1+3) + (1+1) = 7+8+8+2 = **25** | 与文内表一致 |
| **R2 已配置后每次换组**（同一任务第二轮转） | 6 | 1 | 2 | 现有：两地址 3+3=**6**；W：一次标签切换=**1**；S：左右各一次标签点击=**2** | 与文内 §2.3 正文及 ROADMAP 一致 |
| **R3** 重启恢复上次双栏路径（上次正常双栏、两普通本地目录、无在跑任务、新进程默认态） | 7 | 7（未组合持久化） | 7（未组合持久化） | 当前：开双栏 1 + 左地址 3 + 右地址 3 = **7**；W/S 本身不新增路径恢复；候选“单窗口最后一份快照”在有效且产品选自动恢复时 **0** 次动作（条件值，非现状） | 与文内一致 |
| **R4** 核对两份目录（已显示，含仅左/仅右/大小不同/同大小同整数秒 mtime 但字节不同/右侧拒读/仅大小写不同样本） | 无专用可靠步数 | 同左 | 同左 | 无专用比较器时不存在证明整目录内容相同的有限可靠步数；人工看那对同属性文件从无预聚焦起为 F3/快看 1 次 + 两侧焦点各 1 次 = 3 步，且只能看文本头（当前至多 8192 B），不能证明内容相同 | 与文内主表/正文的“无专用步数可给出”和“仍不能证明”一致 |

独立检查器的模型输出：R1 `{existing:9,W:9,S:9}`；R2 首轮 `{existing:25,W:22,S:25}`、已配置换组 `{existing:6,W:1,S:2}`；R3 `{existing:7,W:7,S:7,auto_restore_condition:0}`；R4 `None`（无可靠整目录相等步数）。W 的首次节余 3 = 多付两次新建标签（+2）与末次返回免去两地址（−5）之和，文内“只来自最后返回已配置 α”及“不夸称普遍省很多点击”的回避口径自洽；S 首次不省且每次换组比 W 多 1 次，亦一致。ROADMAP G 的摘要数字与评估文一致。

**R4 的非阻断精度注**：正文“至少 1 次快看开关 + 2 次焦点”的 3 步以两侧目标行都需要建立焦点为前提；若活动侧目标行已经预聚焦，F3 + 一次换侧即可看到两侧文本头（2 次动作）。这不是可靠比较步数，也不改变 R4 的结论（无专用可靠步数、属性相同不证明内容相同）；仅提示该“至少”是特定起点的示意下界，不应据此推导比较器的真实成本。

## 4. 实测的只读检查（实际耗时）

本评审不运行产品测试、不启动 UI、不重跑 011–016 专项或统一回归；以下是本次实际执行的只读检查。

| 检查 | 方法 | 结果与耗时 |
|---|---|---|
| 评审身份与工作区 | `git branch --show-current`、`git rev-parse HEAD`、`git status --porcelain=v1 --untracked-files=all` | `main`；`a52ca0ec…cea45`；工作区空（写入本文档前独立检查器再次确认） |
| 候选范围 | `git rev-list --reverse 6daf704..HEAD`、`git diff --name-status`、`git diff --shortstat` | 3 个提交、3 个文档、+339/−7；无 merge commit；无 `src/tests/SPEC/specs` 改动 |
| 空白与差异 | `git diff --check 6daf704..HEAD`（PowerShell `Measure-Command`） | 退出 0、无输出、**39.810 ms**；`git diff --name-only` 29.660 ms |
| 独立算术与文档覆盖检查器 | `python -B .../review-evidence/independent-review-check.py`（读只读仓库、无产品 import） | **106/106 通过、0 失败**；脚本内计时 **0.433880 s**，进程墙钟 **0.576760 s**；写出 `independent-review-check.json` |
| 链接核对 | 同检查器对评估文与 ROADMAP 的非代码 Markdown 本地链接解析 | **36 个**（评估文 6 + ROADMAP 30）全部存在；代码内 `[1+3+3](…)` 等算术括注不当作链接 |
| Plan 合同投影 | 同检查器把 base→HEAD 的允许编辑归一后逐字节比对 §§0–9 | 一致；`plan_revision 2`、`execution_done`、`current_step 3/5`；T-01..03 `[x]`、T-04/T-05 `[ ]` |
| work 回执声称的 receipt | 只读 `D:/autostack/plan-artifacts/plan-017/explorer-workspaces/walkthrough-receipt.json` | 4609 B；SHA-256 `c532ae4814f4ac849d94dc1d2738b0a5bb4d3cdffd63bd470a4d0a5476434000`，与 Plan §9 work 回执一致；评审未重跑实现者的脚本 |
| 关键输入身份 | `Get-FileHash -Algorithm SHA256` + `git rev-parse HEAD:<path>` | 见 §1.2 表；SPEC、DESIGN、layout、`src/front/app.at`、依赖说明与 base 相同 |

评审未执行 `git fetch`、未核对远端或 AutoOS 指针，也未执行 `git fsck`/全量回归。`origin/main` 仅为本地引用观察值；远端推送/组合指针仍归 T-05 merge。

## 5. 事实与证据等级核对

- **源码/合同**（按候选 HEAD 静态阅读，不修改）：实际核对 `SPEC.md` §1.5/§1.7/§1.8/§1.9/§1.10/§1.11/§4/§5.5，`docs/DESIGN.md` §3.1/§7/§8/§10/§11.1，`docs/design/explorer-layout.md` §1–§4，以及 `src/front/app.at` 的 Init/Tick 引导、`fileman.dir_prefs`、`SyncOtherPath`、`panel_id`、任务入队与快照字段。核对到的对应关系：
  - `fileman.dir_prefs` 只存 view_mode/sort_col/sort_dir/col_w_size/preview_on/preview_w（24 条 LRU、总长 ≤12000、仅显式改设置时写、仅 `NavTo` 进入目录时应用），不存路径/双栏/历史/选择/搜索队列；启动导航回到 `.home`，不恢复上次左右路径。Init 另读范围、收藏、旧全局显示键与任务日志，任务日志只在用户显式“恢复并核验”时处理、不自动续传（SPEC §1.5、§1.9、§4；app.at Init 周边；PLAN-015 报告跨进程用例）。
  - `Panel_id` 初始仅 `P-L/P-R`；锚点按 `panel_id + 路径`、搜索会话只按两槽存；交换位置保持身份；窗口共享工具栏/侧栏/预览/剪贴板/任务卡/下载/toast/模态；每叶持有路径、历史、快照、派生、筛选、选择、搜索、请求代际与滚动锚点；写任务冻结 `task_items`/`job_target_dir`。评估文 §2.1/§2.2 的现状描述与 SPEC/DESIGN 相符。
  - 当前没有持续相对路径联动：`SyncOtherPath` 单次定位另一侧后恢复活动侧，后续独立导航；`NavTo` 仍承担选择重置/偏好应用。评估文 §4.1 的说法与源一致。
  - 文本预览当前至多 8192 字节；F3 快看、`Ctrl+D`/`Ctrl+M`/`Ctrl+U`/`Tab`/`Ctrl+J` 等真实键位与 `Ctrl+Tab`/`F5/F6/F7` 不可达的记录在 SPEC §1.5/§1.8/§1.9 与评估文一致；评估文未把不可达键位写进方案。
  - 目录列表 >480 项未补齐属性占位（大小/日期 `--`、`d_isdir` 可暂占位 false）、属性不可读返回负值不冒充 0、拒读错误态；搜索扫描/命中上限 60000/2000；复制覆盖后大小核验只证明有限检查、不证明目录内容相等；`fs_search_page` 的目录过滤/上限不能直接当比较覆盖。评估文 §5.1 与 SPEC §1.9/§1.11/§4 一致。
  - `ClearSelFilter` 的懒编译/缓存预算债（4.2MB 级惰性批次、8MiB 瞬时双缓冲、PLAN-016 记录的 4,194,304 B 单 handler 落盘预算）在 PLAN-015/016 报告与复审中留有记录；评估文 §2.4 将其列为架构风险先例而非标签实测结论。**没有把评估估算冒称运行时实测**；标签内存字节、切换复制耗时、增量 handler 是否越 4MiB/10M 步、联动 latest-wins、比较扫描吞吐等均标未知。
- **复用（未重跑）**：PLAN-011..016 的实测边界（双面板任务归属、跨进程仅恢复逐目录偏好、快速切换/过滤、60k/2k 搜索、后台任务冻结目标、4.2MB 级懒批次等）只作为已归档证据引用；评审没有重跑这些测试，也没有把复用结果说成本轮新测量。
- **依赖**：013 r2、014 r2、015 r2、016 r4 均已归档，归档/报告/复审对象在 §1.3；未发现 017 对它们代码、测试或 SPEC 的修改。
- **非阻断措辞精度（不改变 verdict）**：
  - §1.2 的“跨重启只恢复逐目录偏好”应读作“就导航/显示现场而言”；同文 §3.1 已完整写出 Init 还读取范围、收藏、任务日志等，未形成事实冲突。若日后改稿，可写成“导航现场不跨重启恢复；现有跨重启恢复覆盖逐目录显示偏好等”。
  - 上节 R4 的“至少三步”是未预聚焦起点的示意下界（2 步也可能看到两份文本头），不影响 R4 主结论。

## 6. 发现、限制与未验证处

**阻断性发现：无。** 未发现违反 AC-01..AC-03、SPEC 边界、工作区/同步/比较负例、docs-only 约束或内容相等误判的实质问题；无需修复。

- **未运行**：产品测试、UI、统一全套回归、VM/A2R/Vue 或任何宿主实验；本轮没有运行时测量。真实标签内存/编译、联动 latest-wins/无回声、比较吞吐与取消、启动耗时、跨文件系统大小写语义等仍是评估文列出的未知项，未来若立项须原型/隔离实测。
- **复用限制**：归档的 013–016 报告/复审只做文档证据核对；没有重新执行其测试或验证其原始证据文件。
- **评审限制**：独立终审子代理，无实现历史；评审不足以替代产品负责人对四个建议的取舍，也不授权任何后续开发。尚未推送远端或核对 AutoOS 指针；已归档的 013–016 原证据未重算哈希清单，仅以其文档身份（blob）和记录为准。
- **未测/不声明**：AC-05 未验证，T-05 及合并门均未关闭；未声称 unified regression 已通过。

## 7. 冻结文档增量（候选与本次复审）

- **候选（已冻结，docs-only）**：新增 `docs/design/workspaces-comparison.md`（320 行）；修改 `docs/ROADMAP.md`（G 状态改为“后续 P2（仅评估交付，未立项）”，新增 G 小节的四结论与待产品决定）；修改 `docs/plans/017-workspaces-comparison.md`（仅状态/进度/T-01..03 与 §9 work 回执）。无 SPEC/SD/新规范组件、无运行时代码、无依赖或测试夹具。
- **本次复审产生**：仅新增未提交的 `docs/reviews/plan-017.md`（即本文）。按本次明确写入约束，评审未改 Plan/T-04/T-05/Plan §9；父代理应将本文档 docs-only 提交，并补记 `stage: review` 回执与 T-04 勾选。评审文档提交不改 `reviewed_commit = a52ca0ec…`。

## 8. 待关闭门（均不阻断本次 final pass 的“可行性评估”结论）

1. **复审回执/提交（父代理）**：把 `docs/reviews/plan-017.md` 以 docs-only 提交（保持 `reviewed_commit` 指向候选）；在 Plan §9 记录 final review pass 回执，将 T-04 改 `[x]`、更新 Plan 状态/进度到 reviewed（T-05 仍待 merge）。这是记录性收尾，不是新的行为证据要求。
2. **T-05 merge**：PLAN-017 归档到 `docs/plans/archive/`、更新路线链接、写 `docs/reports/plan-017.md`、核对推送与 AutoOS 组合指针/清理回执（AC-05 及其证据）。评审未执行这些步骤。
3. **统一全套回归**：PLAN-011 至 017 七项全部归档后，由独立回归负责人另做一次 Explorer 全套回归；不在本 final review / 本合并前置条件中。当前 017 尚未归档，故该回归的触发时点尚未到；评审没有运行它。
4. **后续产品决定**：是否将单窗口最后现场恢复列为后续 P2 第一优先及默认/询问、隐私清理边界；标签暂缓与 S 搁置；联动暂停/重锚/链接与大小写边界；比较“内容未核验”的最小价值是否可接受、是否先做流式字节校验。这些是产品裁决项，不是本次评估交付的验收缺口；未决定前不启动对应功能开发。

## 9. 结论

对 `PLAN-017 r2` 的批准合同、交付评估文、ROADMAP 回写、依赖归档与冻结候选 `a52ca0ec18f47749ceb9065dd753abe6cafcea45` 的独立核验表明：AC-01 至 AC-03 与 §5 的四组场景/负例/四条独立建议均获文档证据支持，R1–R4 的操作步数按同一口径独立重算与文内一致，层次（已归档实测 / 源码合同 / 估算 / 未知）标注诚实，无运行时代码或发布承诺，候选 diff 为 docs-only 且 `git diff --check` 干净。阻断性发现为零；仅有两条不改变结论的措辞精度注。

**Verdict: `pass`（review_scope: final）** · Plan `PLAN-017` / r2 · `reviewed_commit = a52ca0ec18f47749ceb9065dd753abe6cafcea45`。后续只可由 merge 关闭 §8 中明确列出的待办门，不得把本 verdict 理解为功能已立项/实装或统一回归已通过。
