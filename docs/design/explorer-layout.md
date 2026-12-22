# 文件浏览器布局与视觉层次（PLAN-012 · 交付 PLAN-013 的布局合同）

版本：r1 实装回填版（2026-12-22）· 关联计划：[PLAN-012](../plans/archive/012-explorer-layout.md)、[PLAN-013](../plans/archive/013-dual-pane.md)、[PLAN-014](../plans/014-large-directories.md)、[PLAN-015](../plans/015-navigation-preview.md) · 规范源：`SPEC.md` §1.5、§2、§3

本稿规定单面板（L1，PLAN-012 已实装）、双面板（L2，PLAN-013 实装）与双面板加预览（L3，PLAN-013/015 衔接）共用的一套布局、语义 token 视觉状态、窄窗收纳顺序、内容状态机与键位裁定。PLAN-013 接入真实双面板时复用本套面板头与列宽常量，不另起一套顶栏或状态样式；**双面板设计稿本身不构成 PLAN-013 的交互验收**。

## 1. 结构分层与三种布局

窗口级共享一份：工具栏、「更多」工具扩展条（展开时出现）、收藏与设备侧栏、下载任务入口与下载面板、一份预览面板、toast 与文件弹层（新建/重命名/删除确认/粘贴冲突）。文件面板自带一份：历史导航（后退/前进/上一级）、可编辑路径（面包屑 + 深路径坍缩 + 直接编辑）、筛选（名称搜索、`Aa`、搜索范围）、视图切换（列表/网格）+ 刷新、文件区域和面板状态计数。跨栏复制/移动的目标说明由发起操作或面板头承载。

尺寸记号：`w×h` 为逻辑像素（`AUTO_VM_WINDOW` 设置的逻辑客户区尺寸）；所有 `flex-1` 均带 `min-w-0`，固定对侧带 `shrink-0`（沿用 `SPEC.md` §1.5 禁 `justify-between` 压 Fill 纪律）。

### 1.1 L1 单面板（PLAN-012 实装）

```
W×H（逻辑视口，示例 1440×900 / 1024×720 / 800×600）
┌──────────────────────────────────────────────────────────────────────────┐
│ 窗口共享工具栏 h-12 (48px), px-3                                          │
│ [侧栏32][新建 ~66][新建文件32][复制28][剪切28][粘贴28][双面板~78][预览~68]  │
│   ··· flex-1 min-w-0 留白 ···        [隐藏32][星标(仅xl)] [下载~66][更多~72]│
├──────────────────────────────────────────────────────────────────────────┤
│ （仅 more_open）更多工具扩展条 min-h-10：流式行，带文字与提示的 5 项 + 收起  │
│   [显示隐藏项(已开/关)] [收藏当前目录] [刷新当前目录] [下载任务] [显示/隐藏侧栏] [收起] │
│ （可选）下载任务面板 max-h-[42vh] / toast 条（出现时流式下推，不悬浮遮挡）   │
├────────────┬───────────────────────────────────────────┬─────────────────┤
│ 共享侧栏    │ 面板头行1（h-10）：路径与历史              │ 共享预览         │
│ w-36 /     │ [←28][→28][↑28][面包屑胶囊 flex-1][铅笔28]  │ w-52 lg:w-60    │
│ md:w-40 /  ├───────────────────────────────────────────┤ xl:w-64          │
│ lg:w-44 /  │ 面板头行2（h-11）：筛选与视图              │ (208~256px)     │
│ xl:w-56    │ [🔎 w-36..w-64 含Aa] ··· flex-1 ··· [列表|网格][↻]│ 关闭钮常显   │
│ (144~224px)├───────────────────────────────────────────┤ 上一项/下一项    │
│ 收藏夹      │ 筛选摘要条 h-9（仅 filter_summary 非空且非错误态）│             │
│ 快速访问    ├───────────────────────────────────────────┤                 │
│ 按类型筛选+ │ 文件区：表头 40px + 行 h-10 或网格（flex-1） │                 │
│ 类型计数    │ 列：勾选36 | 名称 flex-1 | 大小80 | 类型? | 日期? | 更多40..48│
│ 此电脑设备  │ （load_error 非空时整区替换为错误面板）       │                 │
│ 类型计数常显│ 非错误且无项时：loading / nomatch / empty 三态面板 │            │
├────────────┴───────────────────────────────────────────┴─────────────────┤
│ 底栏 h-9 (36px)：左=项目数/渲染数/总大小/选择数与批量钮  右=传输/剪贴板/焦点项│
└──────────────────────────────────────────────────────────────────────────┘
```

关键实现事实与边界：

- 面板头固定两行（第一行路径与历史、第二行筛选与视图）：保证 800×600 同时打开侧栏（160px）与预览（208px）时面板宽仅约 432px，面包屑胶囊仍分得约 250px 以上完整宽度；该两行结构同样适配 L2 每侧最小 380px 的窄面板头。路径编辑有两个入口：面包屑 `mouse-area` 点击与独立的「编辑路径」`pencil` 按钮（真实 `button`，带提示与焦点环）；编辑态有输入框（`onenter: .AddrGo`）、「跳转」「取消」按钮。
- 更多工具扩展条使用**流式行内展开（`row`）而非 `popover`**：T-03 实窗截图实证独立 ACE 窗口中 `popover`（`placement: bottom-end` 于顶栏右缘）在 `more_open=True` 时内容不绘到画面、且 `popover-trigger` 内按钮文字/图标不显示（尽管逻辑 `package_actions` 仍含其动作）——属于“逻辑动作在、画面上不可点”的代理假象。改为流式行后实窗截图确认 1024 与 800 下全部文字项、「更多」焦点环与「收起」按钮清晰可见、无覆盖（见 §7）。流式行打开时下推主体 40px，不遮挡文件行；支持「收起」按钮、再点「更多」、Esc 或点任一项后自动关闭，焦点归还 `focus_owner="btn-more"`。
- 下载入口：共享工具栏常驻「下载」图标+文字按钮（`title: "下载任务"`，`onclick: .ToggleDownloads`），消息与行为完全不变；下载面板保留 `FpDownloadButton` / `FpDownloadList` 与既有消息（下载集成仍归 PLAN-007）。更多扩展条内另提供带全名「下载任务」的备选入口。
- 类型计数与 `Aa`：类型计数留在共享侧栏「按类型筛选」组（图标+名称+右侧计数，侧栏窄化只缩 `px-2 gap-1.5` 不隐藏计数）；`Aa` 常驻搜索框内（`title: "区分大小写"`）。隐藏项开关双通道可达：顶栏内联图标钮（`title: "显示/隐藏隐藏项"` 三档全显）+ 更多扩展条带「已开/已关」状态文字的按钮。星标收藏 `xl:flex` 在 1440 内联显示，1024/800 收入更多扩展条文字项「收藏当前目录」。
- 主题切换：遵循宿主主题（`theme-adoption.md`）。应用内**不提供**自改 `dark_mode` 的换肤按钮——实测独立 `--internal-vm-exec-ace` 车道中由 widget handler 翻转模型 `dark_mode` 不会重染原生语义 token（宿主 `SetTheme` 推送由桌面宿主 `NativeThemeCarrier` 完成，独立 ACE 脚本/环境变量无运行时宿主推送入口）；硬加自换肤按钮会造成“模型翻转了但画面没换肤”的假控件。宿主双主题经 `AUTO_UI_THEME=dark` / `light` 启动轨在真窗分别核验（§7）。Vue 轨 `dark_mode` 根 class 绑定语义不变。

### 1.2 L2 双面板（PLAN-013 实装）

```
W×H
┌──────────────────────────────────────────────────────────────────────────┐
│ 窗口共享工具栏 h-12（同 L1；双面板开关为激活态，侧栏/新建/预览/下载/更多共用）│
├──────────────────────────────────────────────────────────────────────────┤
│ 共享侧栏 w-36..w-56 │ 分隔 │ 左面板 P-L (稳定 id)       │ 右面板 P-R (稳定 id) │
│ （点击作用于活动侧） │ 条   │ 行1: ← → ↑ 路径 flex-1 [✎] │ 行1: ← → ↑ 路径…     │
│                    │ 4-8px│ 行2: [Aa 筛选] [列表|网格] │ 行2: [Aa 筛选] [视图]│
│                    │      │ 文件区（列收纳同 L1）       │ 文件区（同左）        │
│                    │      │ 活动选中高亮                │ 非活动保留选中        │
│                    │      │ 面板状态: N 项 · 选 M 项    │ 面板状态: N 项 · 选 M │
│                    │      │ 方向提示: 复制到右侧(目标名)│ ←从右侧(源名)复制到此 │
└────────────────────┴──────┴─────────────────────────────┴─────────────────────┘
```

- 最小可用宽度与收纳：单侧文件面板在「名称+大小」两列、路径可编辑、筛选框（≥128px）与历史/视图钮不重叠下最小内容宽 **≥ 380px**（本 L1 两行面板头在 380px 下已满足，L2 直接复用）。双侧 + 侧栏（144px）+ 分隔条（8px）并排硬下限约 `912px`：
  - 窗口逻辑宽 `< 960px`：双面板紧凑态，侧栏默认收起为可展开抽屉/临时展开，左/右两侧各保 ≥380px；
  - 窗口逻辑宽 `< 760px`：不强塞两栏，切为「单活动侧视图」并完整保留另一侧路径、筛选、选择与滚动现场，工具栏提供「返回双面板」入口，不销毁另一侧状态。
- 分隔条拖动范围：每侧不小于 `min_panel_px`（默认 360–380px），拖至边界不越界、不挤没对方侧；收起走显式按钮或 C 快捷键。拖动分隔时切换焦点不改变已提交文件任务的目标。
- 活动面板三重冗余表达：
  1. 面板外框/头底 2px `border-primary`（非活动侧 `border-border` 1px）；
  2. 面板头常显徽标文字：`当前面板` / `面板 L` / `面板 R`（非活动侧不显示「当前」）；
  3. 面板状态栏与跨侧命令文字同步显示活动侧与目标方向。
- 非活动侧保留选中：切换 `active_pane_id` 不调用 `ResetSelection()`、不清 `sel_paths`；非活动侧选中行用 `bg-accent/25` + `border-l-2 border-primary/40` + 勾选框勾选，活动侧选中用实色 `bg-accent` + `border-primary` + 勾选框——由「实色 vs 浅底」「竖条深浅」与勾选事实三重区分。
- 跨栏命令目标显示：跨面板复制/移动按钮、菜单项与状态提示必须同时给出方向与目标名，如 `复制到右侧（备份目录）` / `移动到左侧（下载）`，禁止只画 `→` 图标。提交时固定源路径清单与目标绝对目录；之后切活动侧、换边、导航或收起面板均不改写已提交目标（操作合同细节归 PLAN-013 §5）。

### 1.3 L3 双面板 + 预览

- 预览面板全窗口一份，跟随 `active_pane_id` 的焦点路径刷新；预览头常显来源徽标文字 `预览 · 左侧面板` / `预览 · 右侧面板`（预计算串），避免混淆预览来源。
- 内联宽度：与 L1 同源 `w-52 lg:w-60 xl:w-64`（<1024 208px，1024–1279 240px，≥1280 256px；预览内容与尺寸记忆细化归 PLAN-015）。
- 覆盖层阈值：双面板展开侧栏时，若可用宽不足以同时保留「侧栏 144px + 两侧各 380px + 分隔条 8px + 预览 256px = 1168px」，取断点 **`xl`（1280px）** 为保守阈值——`窗口逻辑宽 < 1280` 且用户打开预览时，预览转右侧可关闭覆盖层（宽 `w-80` 且 `max-w-[85%]`，锚定窗口右缘，右上角关闭钮与 Esc 关闭后焦点归还 `focus_owner = "btn-preview"`）。覆盖层打开不改变左右面板宽度，关闭后两侧尺寸、筛选、选择与滚动锚点原样恢复。

## 2. 视觉状态图与语义 token 规则

全部使用语义 token（`bg-background`、`bg-card`、`bg-accent`、`bg-primary`、`bg-primary/10`、`text-foreground`、`text-muted-foreground`、`border-border`、`border-primary`、`text-primary`、`text-destructive`）。不引入硬编码品牌色，不改 `vendor/stylekit` 或 `vendor/themes`。`bg-accent` 为 Tailwind hover/选中浅底色语义位。预览正文与路径避免 alpha 复合文本色带来的可读性差异（预览正文用 `text-foreground`）。

| 状态 | 外观（语义 token） | 非颜色冗余信号 | 实装/归属 |
|---|---|---|---|
| 默认 Default | `border-border`、`bg-background` 或透明，正文 `text-foreground` | 标准间距、图标+文字 | L1 已实装 |
| 悬停 Hover | 行 `bg-accent/30`（未选中保留 `border-l-2 border-transparent` 占位不位移）；按钮 `hover:bg-accent` | 行左缘 `border-l-2` 等宽占位；按钮 `title` 提示 | L1 已实装 |
| 键盘焦点 / 焦点归还 | 按钮焦点环 `border-primary bg-accent`（模型 `focus_owner` 驱动）；输入框 `border-primary` | 主色边框 + 底色填充双层；行焦点恢复时按 `focus_row_path` 找回并恢复 `selected_id` | L1 已实装 |
| 选中 Selected（活动面板） | 行 `bg-accent` + `border-l-2 border-primary`，名称 `font-medium text-foreground`；网格卡 `border-2 border-primary bg-accent`（非选中卡也用 `border-2 border-border` 保持 2px 等宽不跳） | 左竖条 + 勾选框勾选 + 加粗 | L1 已实装 |
| 非活动侧保留选中 Inactive-selected | `bg-accent/25` + `border-l-2 border-primary/40` | 勾选框勾选保留；竖条/底色降饱和 | L2/L3 设计给 C |
| 禁用 Disabled | `opacity-40 text-muted-foreground`，无悬停底 | 动态 `title` 说明原因（如「后退（暂无可后退历史）」）；handler 首行状态守卫 | L1 后退/前进/上一级已实装 |
| 拖动目标 Drop-target | `border-2 border-primary bg-primary/10` + 目标提示条 | 覆盖文字徽标 `复制到 <目录名>` / `移动到 <目录名>`，松手前常显，Esc 取消恢复 | L2 P1 设计给 C（C T-04） |

文件名与列对齐（表头与行共享同一组 `style` 宽度常量）：

- `list_col_check = "w-9 h-10 ..."`（勾选 36px，checkbox 计数口径不变：每行 1 + 表头 1 + 粘贴冲突模态 1）；
- 名称列：`flex-1 min-w-0`（文件名优先）；
- `list_col_size = "w-20 xl:w-24 shrink-0 justify-end pr-3"`（大小恒右对齐，`font-mono`，不随选中改 padding/字重；表头按钮同样 `w-20 xl:w-24 ... pr-3` 无 `px-0` 覆盖冲突）；
- `list_col_type = "hidden lg:flex lg:w-20 xl:w-24 shrink-0 justify-center"`（类型列 ≥1024 显示）；
- `list_col_date = "hidden xl:flex xl:w-36 shrink-0 px-2"`（日期列 ≥1280 显示，`font-mono text-xs text-muted-foreground` 恒定，不随选中改变颜色或字重——日期不随选中跳动）；
- `list_col_more = "w-10 xl:w-12 shrink-0 h-10 ..."`（行更多单元与行内条件挂载 `popover` 保持基线 SPEC §3 形态）。

## 3. 窄窗收纳策略与缩放核验口径

断点采用样式编译器实时门控（`theme::window_width()`）：`md` = 768、`lg` = 1024、`xl` = 1280。收纳顺序严格为「低频动作 → 次要列 → 侧栏宽度分档/用户折叠 →（L3）预览转覆盖层」：

| 元素 | ≥1280 (`xl`) 1440 档 | 1024–1279 (`lg`) 1024 档 | 768–1023 (`md`) 800 档 |
|---|---|---|---|
| 共享侧栏 | `xl:w-56` (224px) | `lg:w-44` (176px) | `md:w-40` (160px)，可折叠 |
| 新建文件夹 / 新建文件 | 文字钮「新建」+ 新建文件图标钮 | 同左 | 同左（全保留文字「新建」） |
| 常用操作复制/剪切/粘贴 | 3 个紧凑图标钮带提示 | 同左 | 同左（全保留） |
| 双面板 / 预览入口 | 图标+文字「双面板」「预览」 | 同左 | 同左（不丢可见名称与提示） |
| 内联星标收藏 | `xl:flex` 内联星标 + 扩展条文字项 | 扩展条文字项 | 扩展条文字项 |
| 隐藏项开关 | 内联图标钮 + 扩展条状态项双通道 | 双通道 | 双通道 |
| 下载入口 | 「下载」文字钮（提示「下载任务」）+ 扩展条「下载任务」 | 同左 | 同左 |
| 「更多」与扩展条 | 常驻「更多」钮；展开为流式 5 项文字条 + 收起 | 同左 | 同左（800 单行实测不折行不重叠） |
| 搜索框（含 `Aa`） | `xl:w-64` | `lg:w-52` | `md:w-44`（面板头第 2 行） |
| 列表列 | 名称+大小+类型+日期全显 | 名称+大小+类型（日期隐藏） | 名称+大小（类型/日期均隐藏） |
| 预览宽度 | `xl:w-64` (256px) | `lg:w-60` (240px) | `w-52` (208px) |

实测最窄组合（800×600 同时开侧栏 160 + 预览 208）：文件面板宽约 432px，名称列在扣除勾选 36、大小 80、更多 40 后仍有约 270px，路径胶囊约 250px 以上，无控件重叠或丢失。用户手动折叠侧栏（`ToggleSidebar`）只改 `sidebar_open`，不改路径、筛选、选择或预览状态。L2 双栏 `<960` 侧栏默认收起、`<760` 单活动侧视图与 L3 `<1280` 预览覆盖层为 C/015 的实装阈值，切换必须可恢复且入口常显。

缩放与字号放大核验口径（实测环境如实记录）：

- 本机物理屏 `3840×2560`，实测系统 DPI `192`（200% 缩放）；未 DPI 感知进程读到的 `96` 是系统虚拟化值。`AUTO_VM_WINDOW` 传入的是逻辑尺寸：实测三档截图 PNG 物理宽分别为 `2906`（1440 逻辑）、`2074`（1024 逻辑）、`1626`（800 逻辑），像素/逻辑比约 `2.02–2.05`（含窗口边框）。
- 150% 缩放（144 DPI）等效法：在相同物理像素预算下，150% 缩放的逻辑视口宽为物理宽 `/1.5`；本机系统 DPI 为 192 不便为测试全局改系统缩放，故用逻辑视口 `960×600`（对应 1440 物理宽 @150%）、`683×480`（对应 1024 物理宽 @150%）、`534×400`（对应 800 物理宽 @150%）跑真实 ACE 窗口核验，并同时记录实机 `GetDpiForSystem=192` 事实。这不是模拟 144 DPI 的 DWM 缩放，而是精确的逻辑宽度预算核验。
- 字号放大可访问性：行高固定 `h-10`、按钮 `h-7`/`h-8`、面板头两行固定高 `h-10`/`h-11`，文字以 `truncate` + `min-w-0` 或容器 `overflow-hidden` 约束（面包屑不用 `nowrap`，超窄下折行也裁在胶囊内不溢出压铅笔钮），在 534×400 与 683×480 逻辑小视口下核心按钮均保留可点尺寸与提示。

## 4. 内容状态机（加载 / 空目录 / 无匹配 / 失败）

`list_phase`（`loading | ready | empty | nomatch | error`）由 `SyncListPhase` 统一计算，并在 **`RefreshView` 尾部**、`Tick` 尾部与 `ResetDirectory` 处同步——保证 handler 返回当拍 `list_phase` 即与 `view_total`/`load_error` 一致，不等下一拍 Tick。模板只绑定标量字段与 `list_phase`，不做 `.len()` 或函数调用。

状态迁移：进入/加载未完成（`!booted || pending_refresh`）→ `loading` → 就绪（`view_total>0` → `ready`）；无项且无筛选 → `empty`（含 `d_total>0 && !show_hidden` 的「此目录只有隐藏项」子态）；无项且有名称或类型筛选（`filter_summary != "" || search_q != "" || filter_kind != "全部"`）→ `nomatch`；`load_error != ""` → `error`。

| 状态 | 触发 | 图标 + 标题 + 正文 | 可用动作与实测标识 |
|---|---|---|---|
| 加载中 `loading` | `!booted` 或 `pending_refresh` | `refresh-cw`（`text-primary`）+「正在加载目录…」+「正在读取文件与属性，请稍候。」 | 完成后自动迁移；`Tick` 早期日志 `list_phase="loading"` 与实窗截图均已取证 |
| 空目录 `empty` | `view_total==0` 且无筛选 | `folder-open` +「此目录为空」+ 提示；仅隐藏项子态「此目录只有隐藏项」 | 「显示隐藏项」钮（仅隐藏项子态，`ToggleHidden`）；截图标签「此目录为空」已核 |
| 无匹配 `nomatch` | `view_total==0` 且有筛选 | `search-x` +「没有匹配的项目」+「试试其他名称或类型，或清除筛选。」 | 居中「清除筛选」文字钮 + 顶部摘要条「清除筛选」（`ResetFilters`），Esc 亦可清；清除后回 `ready` |
| 读取失败 `error`（`load_error_kind="read"`） | `fs_list` `res.ok == false`（ACE/vue）或 VM 打开/canonical/非目录失败 | `alert-circle`（`text-destructive`）+「无法读取此位置」+ 通用说明（路径移动/删除或权限不足）+ `failed_path`（`break-all`） | 「重试」`RetryLoad`（`NavTo(failed_path)`）、「返回」`ErrorBack`（清错误并回最后成功 `current_path`）；进入错误时 `focus_owner="btn-retry"`，失败不改 `current_path` 与历史栈 |
| 权限拒绝（设计细分） | 待 PLAN-014 原因码 `denied` | `alert-circle` +「无权限访问此目录」+ 权限说明 | 「返回」「重试」同用上述两个 handler 与焦点路径 |
| 路径失效（设计细分） | 待 PLAN-014 原因码 `notfound` | `folder-open` +「路径已失效或不存在」+ 原目标路径 | 同上 |

错误分类诚实边界：当前 `DirListing` 仅 `ok / path / entries`（`impl_list` 对 canonical 空、非目录、`read_dir` 返回 `""` 统一回 `ok:false, path:"", entries:[]`），因此运行时按 PLAN-012 §5 在原因未知时显示通用读取失败文案（正文明确覆盖“移动/删除或权限不足”两种可能），不武断归类为权限拒绝或路径不存在；权限拒绝与路径失效专用文案与图标规格已在上表给出，PLAN-014 增补原因码后写入 `load_error_kind`（预留 `denied`/`notfound`/`io`）即可在同一 `error` 分支内联验。

## 5. 弹层退出与焦点恢复合同

桌面 ACE 未消费 `ui.focus` 请求槽（`auto-host-runtime` `ui_focus.rs` 只有写槽与 `take_ui_focus_request`，在 `auto-ui`/`auto-lang` 内无消费者），故焦点以模型 `focus_owner` + 可见按钮焦点环（`border-primary bg-accent`）+ 行选择归还三重承载（同时不阻碍后续 `ui.focus` 接线）。

字段语义：

- `focus_origin`：打开弹层/菜单/地址编辑的来源标识（`btn-new-folder`、`btn-new-file`、`btn-more`、`btn-addr-edit`、`row-menu`）。
- `focus_owner`：当前焦点归属，驱动对应按钮焦点环样式（`btn-sidebar`、`btn-new-folder`、`btn-new-file`、`btn-preview`、`btn-hidden`、`btn-fav`、`btn-more`、`btn-addr-edit`、`btn-retry`）；文件列表焦点为 `"main-list"`。
- `focus_row_path`：`row-menu` 来源对应的行路径。`FocusReturn` 对 `row-menu` 在当前 `files_view` 内按路径找回行并调用 `SelectItem` 恢复 `selected_id` 与预览/说明，随后置 `focus_owner = "main-list"`、清空 `focus_row_path`；非 `row-menu` 则置 `focus_owner = focus_origin`。

各弹层退出路径（取消按钮、完成按钮、Esc、菜单项执行、`MoreClose`）统一归还焦点：

| 弹层 / 态 | 打开时 `focus_origin` | 退出方式 | 退出后焦点位置 / `focus_owner` |
|---|---|---|---|
| 新建文件夹 / 新建文件模态 | `btn-new-folder` / `btn-new-file` | 「取消」钮（`NewModalClose`）或创建完成（物理 Esc 被框架 popover 捕获，见下） | `focus_owner` 回 `btn-new-folder` / `btn-new-file`（实测取消后 `focus_owner` 正确） |
| 重命名模态 | `row-menu` + 行路径（`StartRename`） | 「取消」钮（`CancelRename`）或提交后 `FocusReturn` | 行仍在则恢复该行 `selected_id`，`focus_owner="main-list"` |
| 删除确认 / 多选删除确认 | 行路径 / 主列表 | 「取消」钮（`CancelDelete` / `CancelDeleteSel`）或确认后清理 | 原行可找回则回该行，否则主列表 |
| 粘贴冲突模态 | 剪贴板触发源 | 三选完成 | `main-list`；Esc 在该模态直接 `return`，不自动覆盖或删除 |
| 行右键/更多菜单 | `row-menu` + `focus_row_path` | `CtxClose`（含 `ondismiss` 与 Esc）或执行菜单项 | 关闭/执行后 `focus_owner="main-list"`，选中保持原行（`CtxOpen/Copy/Cut/Paste` 与 `CtxClose` 均已置 `main-list`） |
| 「更多」工具扩展条 | `MoreToggle` 置 `focus_origin="btn-more"` | 「收起」钮 (`MoreClose`)、再点「更多」、Esc 或任一项执行后 | 全部路径 `focus_owner="btn-more"`（「更多」钮显示焦点环） |
| 地址路径编辑 | `btn-addr-edit` | 取消钮、`AddrCancel`、Esc | `addr` 还原为 `current_path`，`addr_editing=false`，`focus_owner="btn-addr-edit"`；`AddrGo` 成功回 `main-list`、失败转 `btn-retry` |

Esc 物理键位与 `ClearSelFilter` 边界（首轮独立终审 F-01 实证修正）：

- **物理键盘 Esc（Win32 `SendInput` 实测）**对三类非模态覆盖有效并归还焦点：「更多」扩展条（`more_open=False`、`focus_owner="btn-more"`）、地址路径编辑（`addr_editing=False`、`addr` 还原 `current_path`、`focus_owner="btn-addr-edit"`）与行右键菜单（复审员独立实测 `ctx_id` 归 -1、`focus_owner` 回 `main-list`、原行 `selected_id` 保持）。
- **`alert-dialog` 模态不支持物理 Esc 关闭（框架捕获原因）**：框架 `composite.rs` 将 `alert-dialog` 生成为 `on_dismiss=None` 的 popover，`popover.rs` 在收到物理 Escape 时执行空 dismiss 并 `shell.capture_event()`，全局快捷键订阅（`subscriptions.rs`）随后跳过 `Captured` 事件，`Escape` action（`ClearSelFilter`）根本不会派发（实测 `NewFolderOpen`/`StartRename`/`DeleteSel` 后物理 Esc 分发 `ClearSelFilter` 0 次、模态保持打开；同场 `send:ClearSelFilter` 正控则立即关闭并归还焦点，证明 handler 分支正常、事件被框架截获）。因此模态退出合同明确为**常显「取消」按钮或完成按钮退出并归还焦点**（与 AC-03「弹层退出后焦点回原控件」一致；AC-03 未强制模态 Esc 退出），不在应用内伪造模态物理 Esc 承诺，也不在本计划越界改框架 `popover.rs`。
- `ClearSelFilter` 保留模态分支供程序化调用（`send` 正控可用），其内部顺序为：`paste_conflict_open`（不提交默认项直接返回）→ `rename_open` → `new_modal_open` → `confirm_del_open` → `confirm_multi_open` → `more_open` → `ctx_id >= 0` → `addr_editing` → 无弹层时才 `ResetFilters` / `ClearSel`。
- `more_open` 守卫：原 11 处模态/输入守卫（含 `Nav*`、`SelectResults`、`PreviewToggle`、`StartRenameSelected`）与 `OpenSelected` 之外，另对 `GoBack`/`GoForward`/`GoUp`/`DeleteSel`/`PasteInto` 补 `if .more_open { return }`（首轮复审 N-2），防止扩展条打开时 Backspace/Alt 方向/Delete/Ctrl+V 误触发底层操作；守卫本身带永久测试验证（关闭扩展条后同名按钮恢复正常导航的正控）。`ExecuteDelete`/`PasteFinish` 亦固定清理 `focus_row_path` 与 `focus_owner="main-list"`，空目标 `RetryLoad`/`ErrorBack` 立即 `SyncListPhase`（N-3）。

## 6. 快捷键与键位冲突裁定（含 PLAN-013 候选键位）

原则：保留既有 `actions` 快捷键（`Alt+P`、`Enter`、`Backspace`、`Alt+Left/Right`、`F2`、`Delete`、`Ctrl+C/X/V/A`、`Esc`），PLAN-013 双栏专用键在 B 单面板不抢绑、不触发。`ui.focus` 桌面未接线，故本版不声明无法兑现的 `Ctrl+F`/`Alt+D` 聚焦快捷键，改用 Tab 可达的真实输入框与按钮。

| 键位 | B 现归属与守卫 | 冲突与裁定（交付 PLAN-013） |
|---|---|---|
| `Alt+P` | 预览开关（守卫含 `more_open`） | 保留 |
| `Enter` | `OpenSelected` 打开选中项（守卫补了 `!more_open`）；输入框回车 `onenter` 提交路径/名称 | 输入框 `onenter` 优先；弹层/更多扩展条打开时不打开底层文件 |
| `Esc` | `ClearSelFilter`（物理键对扩展条/地址编辑/行右键菜单有效；`alert-dialog` 被框架 popover 捕获见 §5） | 非模态覆盖一次关一层并归还焦点；模态用「取消」钮退出归还焦点 |
| `Backspace` / `Alt+Left` / `Alt+Right` | 上一级 / 后退 / 前进（输入态守卫 + `more_open` 守卫） | 输入态与扩展条打开态均不触发 |
| `F2` / `Delete` / `Ctrl+C/X/V` / `Ctrl+A` | 重命名 / 删除 / 复制剪切粘贴 / 全选（`StartRenameSelected`/`DeleteSel`/`PasteInto` 等守卫含 `more_open`） | 保留原剪贴板键位；C 的专用跨面板命令**不得覆盖剪贴板** |
| `Tab`（列表焦点时） | 本版：按钮与输入框均真实 `button`/`input` 可 Tab 到达 | 给 C 的裁定：**仅当焦点在文件列表内容区且无输入编辑/菜单/弹层时**，C 才拦截 `Tab` 切换活动面板（`Shift+Tab` 反向/循环）并保留原侧选择；输入框、按钮、菜单与弹层内 `Tab` 保持标准焦点遍历。C 实装 T-02 须真窗验证 `Tab` 事件可拦截性；若宿主不可拦截，退用 `Ctrl+Tab`/`F6` 并在 C 文档同步，不在 B 预写未证绑定 |
| `F5` / `F6` / `F7`（C 候选：复制到另一侧 / 移动到另一侧 / 新建） | 当前 `actions` 均未占用（B 提供独立刷新按钮 `ReloadCurrent` 与扩展条「刷新当前目录」） | B 不绑。给 C：可采用 TC 惯例 `F5` 复制、`F6` 移动、`F7` 新建文件夹（需加全部输入/弹层守卫，并在按钮/菜单与 README 披露刷新改用工具栏钮而非 F5）；若保留 F5 刷新的桌面直觉则改用其他组合并在 C 键位表锁定——二选一由 C T-02 真窗定稿 |
| `Ctrl+U`（C 交换两侧） | 未占用 | B 不绑；C 绑定时保持 `panel_id` 稳定（位置映射交换不改面板身份与任务目标），并加弹层守卫 |
| `Ctrl+Left` / `Ctrl+Right`（C 在另一侧打开目录） | 未占用（历史前进后退用 `Alt+方向`） | B 不绑；C 绑定且加输入态守卫，勿截输入框内光标移动 |

PLAN-013 接入直接读取的模型/组件接口约定：

- 稳定 `panel_id` 与屏幕左右位置解耦；窗口持有一份 `active_pane_id`、`sidebar_open`、`preview_on`、`downloads_open` 与一份剪贴板/任务入口。侧栏导航（`NavTo`/`FavGo`）、下载定位（`LocateDownloadedFile`）与「新建」在触发瞬间解析目标面板并固定参数。
- 每侧持有 `current_path`、`history/history_idx`、面包屑族、`d_*` 快照、`view_*`/`files_view`/`render_cap`、`search_q/match_case/filter_kind/show_hidden`、`sel_paths/sel_count/selected_id/anchor_id` 与滚动锚点；预览按 `active_pane_id` 与焦点路径刷新并显示来源徽标。
- 面板头两行结构与 `list_col_*` 列宽常量、`list_phase`/`SyncListPhase` 状态机与焦点归还模型直接复用；PLAN-013 只把单份实例参数化为两份并按 `active_pane_id` 路由。

## 7. 实测回填（T-03 · 最终源码指纹）

最终 `src/front/app.at` SHA-256（首轮修复 F-01/N-2/N-3 后）：`c531d4502ca7a7eb115e013596c9bb4e07be0689bdaf1ef5527916aabc62e0aa`。
工具：`D:/autostack/auto-ui/target/debug/auto-ui-tool.exe`（SHA-256 `13E77F3A210671B408CA428909FBA1F975E190958431BD04FD726EAAF7BDACC6`，与 PLAN-010 记录工具一致；auto-ui `9263a5d`、auto-lang `6766cd8`、Windows x64 debug、Python 3.14）。缓存预热均为测试体外显式准备阶段。

### 7.1 三档双主题与缩放等效实窗矩阵（Windows ACE 真窗）

以下矩阵在首轮修复后源码（`c531d450…`）上重跑 14/14 全部满足断言（外层总墙钟 `47.177s`）（进程 `rc=0`、`errors=[]`、非拆除 `PrintWindow` 帧方差达标、模型状态与标签断言一致）。深路径样本 `AUTO_EXPLORER_ROOT` 直接指向 6 层中文/英文混合深目录（>5 段触发 `...` 坍缩），再用真实搜索输入 `设计规范`（1 个匹配长文件名 `.md`）选中首项并开预览：

| 用例 | 逻辑尺寸（PNG 物理像素） | 主题背景像素实测 | 侧栏 / 预览宽 | 类型列 / 日期列 | 内联星标 / 更多入口 | 核心断言结果 | 场景耗时(s) |
|---|---|---|---|---|---|---|---|
| `m1440_dark` | 1440×900 (2906×1871) | `[9,14,26]` 深 | 224px (`xl:w-56`) / 256px | 显 / 显 | 显 / 「更多」钮 | `crumb_gap=True`、筛选 `view_total=1`、选中长中文名、`preview_kind="text"` | 3.09 |
| `m1440_light` | 1440×900 (2906×1871) | `[255,255,255]` 浅 | 224px / 256px | 显 / 显 | 显 / 有 | 同左，浅色下选择/筛选/预览正常 | 3.03 |
| `m1024_dark` | 1024×720 (2074×1511) | `[9,14,26]` 深 | 176px (`lg:w-44`) / 240px (`lg:w-60`) | 显 / 隐 | 隐（进扩展条）/ 有 | 同左（1024 暗） | 3.13 |
| `m1024_light` | 1024×720 (2074×1511) | `[255,255,255]` 浅 | 176px / 240px | 显 / 隐 | 隐（进扩展条）/ 有 | 同左（1024 浅） | 3.52 |
| `m800_dark` | 800×600 (1626×1271) | `[9,14,26]` 深 | 160px (`md:w-40`) / 208px (`w-52`) | 隐 / 隐 | 隐（进扩展条）/ 有 | 同左（800 深 + 侧栏 + 预览同开无覆盖） | 2.92 |
| `m800_light` | 800×600 (1626×1271) | `[255,255,255]` 浅 | 160px / 208px | 隐 / 隐 | 隐（进扩展条）/ 有 | 同左（800 浅） | 3.04 |
| `more_strip_1024_dark` | 1024×720 | 深 | 展开 `more_open=True` | — | — | 扩展条 5 个文字项+「收起」均入画面；另测浅色 800 截图亦目视确认 | 2.44 |
| `more_strip_800_dark` | 800×600 | 深 | 展开 `more_open=True` | — | — | 扩展条单行排布不折行、无覆盖（已目视核对原图） | 2.97 |
| `eq150_960x600_dark` | 960×600 (1946×1271) | 深 `[9,14,26]` | `w-36` 档 144px / 208px | 隐 / 隐 | 隐 / 有 | 1440 物理宽 150% 逻辑等效：通过 | 2.90 |
| `eq150_683x480_dark` | 683×480 (1392×1031) | 深 | `w-36` 144px / 208px | 隐 / 隐 | 隐 / 有 | 1024 物理宽 150% 逻辑等效：通过，面包屑不溢出压铅笔钮 | 2.89 |
| `eq150_534x400_more` | 534×400 (1094×871) | 深 | 极窄更多条 | — | — | `more_open=True` 且「收藏当前目录」标签可达 | 2.39 |
| `state_empty` | 1024×720 | 深 | `list_phase="empty"` | — | — | 「此目录为空」在画面标签，`view_total=0` | 6.41 |
| `state_nomatch` | 1024×720 | 深 | `list_phase="nomatch"` | — | — | 「没有匹配的项目」「清除筛选」均在画面标签 | 5.89 |
| `state_error` | 1024×720 | 深 | `list_phase="error"` | — | — | 「无法读取此位置」「重试」「返回」均在画面标签，`focus_owner="btn-retry"` | 5.02 |

加载态另有 `AUTO_UI_TICK_INTERVAL_MS=1500` 下的早期帧截图与 `Tick` 日志双重证据：前 3 次 `Tick` 在 `booted=false` 时 `list_phase="loading"`，画面显示「正在加载目录…」「正在读取文件与属性，请稍候。」（该慢节拍脚本末轮等超时进程未在 hold 内退出，仅取其中已落盘的早期真实帧与早期日志作加载态证据，不将该慢节拍脚本退出码计作套件通过）。尺寸上「双面板最小可用宽 380px、双栏 `<960` 侧栏默认收起、`<760` 单活动侧视图、L3 预览覆盖层 `<1280` 阈值」已由本稿作为 C/015 输入交付；双面板交互未在 B 实现，故不做双栏实测声明。

### 7.2 自动化测试、真实键盘与主题/焦点核验汇总

- 新增 `tests/test_explorer_layout.py`（首轮修复后共 **10 个新用例**，`await-click`/`await-type` 驱动真实按钮与输入，另含 Win32 `SendInput` 真实 Esc 用例）：最终正式运行 **10/10 通过**，测试体累计 `41.286s`、外层命令墙钟 `41.496s`；逐例含 setup/cleanup 实测墙钟：`test_controls_execute_core_flows 4.656s`、`test_empty_nomatch_loading_and_reset_button 4.008s`、`test_error_retry_and_back_buttons 3.289s`、`test_light_theme_real_window_selection 2.760s`、`test_modal_cancel_buttons_return_focus 3.455s`（F-01 新增：右键→重命名取消与右键→删除取消的真实「取消」钮归还焦点）、`test_more_strip_blocks_navigation_until_closed 4.455s`（N-2 新增：扩展条打开时 GoUp/GoBack/GoForward 不导航、关闭后 GoUp 恢复导航正控）、`test_more_strip_visible_and_closes_back_to_button 4.868s`、`test_narrow_800_controls_present_and_working 2.919s`、`test_overlay_close_restores_focus_model 4.719s`、`test_real_keyboard_esc_closes_overlays 6.157s`——全部 `<= 6.16s < 10s`。准备阶段 `test_explorer_layout.py --prepare` 实测 `86.196s`（内层 `85.964s` 一次零补漏通过；早期轮次曾有 `Overloaded` 自动补漏至零错误）。用例体内无 Cargo/编译命令，缺/旧缓存由 `cache_ready()` 前置拒绝。发现与清理未单独拆表（含于各例与套件总时间，未观测项不虚构拆时）。
- 真实键盘：`test_real_keyboard_esc_closes_overlays` 用 Win32 `SendInput` 注入两次物理键盘队列 `Esc`（脚本本身不发 `ClearSelFilter`），`dispatch_log` 恰好新增 2 条 `ClearSelFilter`：第 1 次关闭「更多」且 `focus_owner=btn-more`，第 2 次取消地址编辑、`addr` 还原 `current_path` 且 `focus_owner=btn-addr-edit`。模态取消/重命名取消/删除取消走「取消」按钮真点击测试（`test_modal_cancel_buttons_return_focus`），行右键菜单物理 Esc 关闭由首轮复审员独立实测通过。各用例的 `await-click`/`await-type` 覆盖地址输入→跳转、名称输入筛选、收藏、隐藏开关、预览、下载面板开合、模态取消钮与「收起」钮。
- 主题与选择：`AUTO_UI_THEME=dark` 与 `light` 真窗均渲染出完整浅色/深色语义 token 界面（背景像素分别为约 `[9,14,26]` 与 `[255,255,255]`）且选择/筛选/预览在各自主题内正常；早期模型层 `dark_mode` 翻转探针实测 `selected_name`、`sel_count=1` 与预览字段保持不变。限制如实记录：独立 ACE 车道无运行时宿主 `SetTheme` 推送入口，应用内改 `dark_mode` 不重染原生 token，故未交付自换肤按钮，「运行时宿主切换主题瞬间」需在带 `NativeThemeCarrier` 的 AutoOS 宿主环境联验（独立 ACE 内验证的是两套宿主启动主题下的完整功能与选择正确性）。
- 既有回归 `test_quick_filters.py`（严格 §6 命令，未改其断言、`hold_ms=8100` 或样本）：全新私有缓存 `--prepare` 通过（`62.23s`）后，第 1 跑 `2/3`（外层 `16.73s`：`test_filter_intersection_and_navigation 4.12s` ok、`test_preview_follows_path 3.40s` ok、`test_selection_over_window 8.99s` FAIL，`script_settled=false` deadline）；相同源码/条件第 2 跑 **`3/3 OK`**（`Ran 3 tests in 16.807s`，外层 `17.01s`，三例墙钟 `4.387 / 4.187 / 8.231s`）。同一固定 8.1s 超时在**未改动基线 `app.at`** 上亦复现（基线正式套件 4 跑 1 过 3 败，失败签名完全相同 `script_settled=false`）；单独 A/B 对照显示 5 个目标 handler 在基线与候选上均全部 `Ok` 完成（`InvertSel` 于 ~5.1–5.6s 结算，最终 `sel_count=122` 正确）而宿主 `script_settled` 间歇不收敛；候选在放宽到诊断 `hold_ms=16000` 的回放中逐项通过原测试全部 5 组断言。结论：`test_selection_over_window` 存在**基线同现的框架测试宿主 `script_settled` 收敛抖动**，不作为本计划功能失败隐藏，首败与复跑结果均完整保留。
- Vue 生成：`auto-ui-tool gen-vue .` 候选 `rc=1`（`18.79s`）与基线 `rc=1`（`13.90s`）报**完全相同**的已知错误 `source.module-missing: module fpack::fp_download_list: unknown module back.api`（AutoOS DEBTS `EXPLORER-010-VUE`，open）。Vue 生成与运行态验证按路线纪律**单列阻断，不标通过**；未改 AutoGet 或生成器。
- Linux A2R 实窗：未执行。`tests/a2r_window_flow.py` 走 `spark-arm64-dev` ARM64 包与固定工具链树的独立显式构建，本计划 AC-01..03 未将 A2R 列为硬门（参照 PLAN-010 边界处理）；此处如实列为未覆盖平台范围，不在未跑平台上声称通过。`tests/ace_acceptance.py` 亦未作为本计划新增通过门运行（§6 未要求，且存在已登记 `EXPLORER-010-ACE` 首回放抖动）。

补充观察边界（首轮复审 N-4）：`534×400` 逻辑宽低于本设计正式三档下限（最低 800×600），在更多扩展条同时展开时极窄压力会出现「更多」文字收窄与扩展条末端「收起」被裁的挤压；正式三档（800/1024/1440）与三档缩放等效中 800 对应的逻辑核验均通过。该 534 场景仅作为超规格压力记录，不计入 AC-02 三档通过，也不声称在 534 下扩展条完整不折行。
