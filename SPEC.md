# SPEC — 027-file-manager（Plan 440 立；PLAN-016 重写）

AutoOS 桌面文件管理器（Finder / Explorer 双栏形态）。桌面事实轨 = VM
（`auto run -r vm` / 桌面 in-process 装载）；vue 轨（`auto run`）为前端调试轨。

> PLAN-016（2026-09）现代化：mock 平行数组退役 → 真实文件系统；emoji 图标 →
> lucide（按扩展名字面量分支）；固定坐标 popover → alert-dialog + 锚定
> popover + toast()；zinc 硬编码 → 语义 token + dark_mode（桌面 SetTheme 回写
> 链即时换肤）。本节取代 Plan 440 原描述。
>
> PLAN-023（2026-09）增量：网格图片缩略图（auto.image.thumb → Plan 547 媒体
> 管线）+ 地址栏可伸缩坍缩（§1.5/§2.5）。
>
> PLAN-006（2026-10）增量：大目录复制分片传输管线（进度/取消，§4）+
> 巨树搜索扫描上限（§1.9）+ 启动引导收缩与 hover 门控（§1）。

---

## 1. 数据层（PLAN-001 三层分离 + 平行标量数组快照）

- **三层契约**：NavTo 每目录一次建快照（数据层）→ `RefreshView` 唯一
  派生入口（过滤→排序→统计→窗口物化，零 syscall）→ `render_cap` 渐进
  窗口（渲染层，T-04 哨兵扩窗；PLAN-005 首窗 300→120——首屏构建量
  -60%，`render_step` 500 与 GrowRender 语义不变）。排序/隐藏/搜索交互
  永不重读盘。
- **快照 = 8 平行标量列表**（`d_name/d_path/d_isdir/d_size/d_mtime/
  d_ext/d_type/d_hidden` + `d_total`）——B12 已证形态。**禁记录对象**：
  VM 记录创建在 ~3k-10k 间离散故障（healthy 实证：3k 导航 0ms、10k
  handler 中止）；1 万次标量 push = 0ms。派生串（size_str/date）窗口
  物化期计算（只付可见行）；name 过滤回落 `name.contains`（大小写敏感，
  v0.6 语义）。
- **SNAP_CAP=8000**：超大目录取前 8000 项 + `item_count_str` 诚实标注
  （"N 项（超大目录，已加载前 8000 项）"）；`d_real_total` 存真值。
  8k-10k 离散墙为框架侧债（债册在档，PLAN-001 探针全证据链）。
- **排序**：键预计算（目录恒先 rank int 不随 desc 反转 + pad10 定宽
  size/mtime 键 + name 次级键）+ 三平行列表归并 `sort_indices`
  （fs_util）；mtime<0 沉底；左元稳定。date 列 = mtime int 序。
- 主目录：`Env.get("USERPROFILE")` → 回落 `HOME`；快捷访问 = 主目录 +
  Desktop/Documents/Downloads/Pictures/Music（exists 门控）。
- 列表物化：`fs.read_dir` + for-in 拷入真 List（F-8：parse 结果禁
  len/索引）→ 逐条 native 三件套 + 8 标量 push。**禁 metadata JSON
  字段级读取**（D-3 实证不变）。
- 隐藏项：dot-prefix（`hidden_name`）；Windows 隐藏属性 stdlib 不可达。
- 错误态：canonical/is_dir 门控 + toast；read_dir 失败中止 handler
  （状态变更置于列目录后，失败保留原视图）。
- **性能口径（历史）**：`last_snapshot_ms/last_derive_ms` 是 handler 内
  `time.now_ms` 差值，只解释读盘/派生构成，保留历史数据及其适用范围；
  MCP fixture 墙钟在大状态为仪器噪声（~3s 级）。实测 2000-6000 项
  快照+派生均 0ms（perf_check ALL PASS），该内部计时不证明首帧可交互。
- **PLAN-011 用户等待口径（SD-01）**：导航以真实输入事件为起点，并关联
  面板标识、请求序号、目标目录。分别记录 `t_input`、首行可见、首屏可
  操作、首屏元数据齐备、枚举完成四个时间点；首屏须有真实文件/目录且
  可响应选中，加载态、占位、空目录骨架不算成功。首屏与完整枚举分开，
  超过快照上限只报实际数、可达数与缺失清单。输入到新结果可操作分别
  覆盖换列排序、隐藏切换和过滤击键。每组至少采 20 次；保留逐次原始值
  和超时，n 为有效样本数，p50/p95 取升序第 ceil(0.50×n)/ceil(0.95×n)
  项，无有效样本（n=0）不计算分位数。应用内耗时只补解释，不替代真实
  窗口结果；基线测量不修改产品阈值。见 [PLAN-011 报告](docs/reports/plan-011.md)。
- **启动引导 3-tick（PLAN-006 / SD-0063）**：Tick 延迟引导阈值
  `tick_count > 3`（≈750ms；原 8-tick/2s 为 PLAN-016 iced boot 竞态的
  保守实证值，其余路径稳定后收缩）。回归门 = 套件 ≥3 轮全绿，任何一轮
  boot 挂起/超时即回落 8。
- **hover 大目录门控（PLAN-006 / SD-0063）**：`d_total > 2000` 时
  RowHover/RowLeave 首行直接 return（mousemove 驱动的 hover 翻转引发
  全量行重渲染；小目录高亮不变）。

## 1.5 共享工具栏与面板内导航路径（PLAN-023；PLAN-012 SD-01）

- **结构分层（PLAN-012；PLAN-013 SD-01 更新）**：窗口共享工具栏（`h-12`）承载侧栏开关、新建
  （`NewFolderOpen`/`NewFileOpen`）、常用复制/剪切/粘贴、双面板开关
  （`ToggleDualPane`，默认单面板；展开态显示激活样式）、预览开关、隐藏项开关、内联星标收藏
  （`xl:flex` 以下收入更多扩展条）与「下载」入口（`ToggleDownloads` 消息
  不变，工具栏 `text` 显示「下载」，`title` 为「下载任务」）以及「更多」。
  文件面板自带两行面板头：第一行历史导航（`GoBack/GoForward/GoUp`）+ 可编辑
  路径胶囊 + 「编辑路径」按钮（`AddrEdit`）；第二行名称筛选（含 `Aa` 与
  VM 搜索范围钮）+ 列表/网格切换 + 刷新（`ReloadCurrent`）。窗口共享收藏与
  设备侧栏、一份预览与底栏（项目数/选择数/大小/传输/剪贴板/焦点说明）。
- 胶囊伸缩：路径区 `flex-1 min-w-0` 与对侧 `shrink-0` 承担伸缩，禁在带
  `flex-1` 胶囊的行上用 `justify-between`（iced SpaceBetween 会把 Fill 子件
  降级为内容宽）；两行面板头保证 800×600 同时展开侧栏与预览时路径胶囊仍保留
  充足宽度，不被压缩丢失。路径编辑除点击面包屑空白区外，另有键盘可达的
  `pencil`「编辑路径」按钮；编辑态有「跳转」「取消」钮与回车跳转。
- 深路径坍缩：全链段数 > 5 且未展开 → 首 1 段 + `...` + 末 2 段（视图三面
  crumbs_head / crumb_gap / crumbs_tail）；`...` 点击 = `CrumbsExpand` 就地
  展开全链（不导航），任何导航（NavTo 入口）重置回坍缩态。全链恒存 `crumbs`。
- 段名截断：crumb 按钮 `max-w-[6rem] md:max-w-[7rem] xl:max-w-[10rem] truncate`
  ——vue 轨真省略号；VM/ACE 为裁切无 "…" 字形。不加 `whitespace-nowrap`（实测
  nowrap 在超窄逻辑宽下会使段文字横向溢出胶囊）。
- 窄窗收纳顺序与断点（实时窗口逻辑宽 `theme::window_width()` 解析门控）：
  先收纳低频动作（星标收藏 `xl:flex` 内联，`<1280` 进更多扩展条文字项）→
  次要列（类型列 `hidden lg:flex`，日期列 `hidden xl:flex`；`list_col_*` 样式
  常量统一表头与行宽）→ 侧栏宽度分档 `w-36 md:w-40 lg:w-44 xl:w-56`（用户可用
  `ToggleSidebar` 折叠，侧栏内类型计数始终显示）→ 预览宽度 `w-52 lg:w-60 xl:w-64`
  内联保留。搜索框宽 `w-36 md:w-44 lg:w-52 xl:w-64`。三档尺寸与三种布局尺寸图、
  PLAN-013 面板最小可用宽（≥380px）与预览覆盖层阈值（L3 `<xl`）详见
  `docs/design/explorer-layout.md`。
- **双面板槽位与身份（PLAN-013 SD-01）**：默认单面板（`dual_on=false`）。左右
  位置槽位 `l_*` / `r_*` 各持一份完整面板模型字段（`current_path`、
  `history`/`history_idx`/`can_back`/`can_forward`、面包屑族、`addr`/
  `addr_editing`、`d_*` 平行快照族、`view_*`/`files_view`/`view_total`/
  `render_cap`、`sort_col`/`sort_dir`/`view_mode`、`search_q`/`match_case`/
  `filter_kind`/`filter_rows`/`filter_summary`、`show_hidden`、`search_scope`/
  `search_mode`/`search_origin`/`search_label`/`pending_refresh`、`sel_paths`/
  `sel_count`/`sel_bytes`/`sel_label`/`anchor_id`/`selected_id`/`selected_name`/
  `selected_info`/`hover_id`、`load_error` 族/`list_phase`、`panel_id`/`req_seq`/
  `dir_load_seq`/`refresh_seq`/`scroll_anchor_path`）。无前缀字段（`current_path`、
  `files_view`、`selected_id`、`panel_id`、`req_seq` 等）是**当前活动工作字段**，
  始终对应 `active_side` 所指槽位：各共享 handler（`NavTo`/`RefreshView`/`SelectItem`
  等单份定义）直接读写工作字段，入口与出口以纯赋值把工作字段保存到当前活动槽的
  `l_*` 或 `r_*` 镜像并刷新 `active_*` 展示镜像；切换活动侧（`FocusPaneLeft`/
  `FocusPaneRight`/`SwitchActivePane`/`SwitchPaneKey`/`PaneTabKey`）先保存旧侧镜像、
  再从目标槽镜像恢复工作字段并更新 `active_side` 与 `active_pane_id`。视图上的
  `Pane*` 参数化入口（如 `PaneSelectItem(side, id)`、`PaneNavTo(side, path)`）先切到
  目标 `side`（若与当前活动侧不同）再调用对应共享 handler。模态弹层与右键菜单提交
  作用于发起时已切换为活动侧的工作上下文。五个跨栏/切栏快捷键（`PaneTabKey`/
  `SwitchPaneKey`/`SwapPanesKey`/`CopyOtherKey`/`MoveOtherKey`）统一守卫 `input_focused`、
  `addr_editing`、模态/更多菜单/右键菜单标志；`DeleteSel` 自身守卫 `input_focused` 与
  `more_open`，其余模态键盘由框架 popover 捕获。
- **稳定身份与活动侧**：稳定面板身份存于各槽 `panel_id`（初始左 `"P-L"`、右
  `"P-R"`）与对应槽镜像 `l_panel_id`/`r_panel_id`，窗口持有 `active_side`（`"L"`/`"R"`，
  当前屏幕槽位）与 `active_pane_id`（活动面板身份，`active_side == "L"` 时取
  `l_panel_id`，否则取 `r_panel_id`）。首次展开双面板另一侧从当前目录开始且无选中项：
  `ToggleDualPane` 在 `!dual_initialized && current_path != ""` 时置 `sync_busy`、
  内联切到右槽并以当前路径 `NavTo(init_dir_d)` 初始化 `r_*` 后恢复原活动侧现场与
  工作字段，`dual_initialized` 置真后不再重置。收起时若活动槽在右侧（`active_side ==
  "R"`）先内联交换 `l_*`/`r_*` 并把 `active_side` 置 `"L"`，使当前活动面板留在单面板
  视图（恒绑左槽显示），另一侧槽位镜像原样保留；同一会话再次展开（`dual_initialized`
  已为真）直接恢复 `l_*`/`r_*` 现场与两侧 `panel_id`（不重新导航初始化）。交换位置
  `SwapPanes` 先把工作字段写回当前槽，再平铺交换全部 `l_*`/`r_*`（含 `panel_id`），
  翻转 `active_side` 使活动面板身份不变（`active_pane_id` 不变、只是换到另一槽位显示），
  工作字段仍是同一活动面板上下文，末尾按翻转后的 `active_side` 写回对应槽镜像。
- **窗口共享件与路由**：侧栏收藏、快捷访问、盘符、类型筛选计数与名称及下载定位
  均以活动侧工作字段/槽位为准；底栏与 chrome 状态同步读 `active_*` 镜像字段
  （`active_show_hidden`、`active_current_path`、`active_filter_rows` 等，在 handler
  末尾内联纯赋值预计算）。全窗口一份预览只反映当前活动侧焦点行：`PreviewRun` 读
  活动工作字段 `files_view`/`selected_id` 并按 `active_side` 写来源徽标
  `preview_source_label`（`预览 · 左侧面板` / `预览 · 右侧面板`）；`RefreshView` 仅在
  原焦点项消失时清空预览，Tick 对双槽做后台刷新后恢复原 `active_side` 现场，非活动槽
  后台刷新不改写预览。下载「打开目录」定位 `RunDownloadAction` 在触发时记录
  `locate_side = active_side` 与 `locate_download_parent`/`locate_download_name`；
  `LocateDownloadedFile`（由 `Tick` 在 `locate_download_name != ""` 时驱动）若
  `active_side != locate_side` 先保存当前槽工作字段、把 `locate_side` 槽镜像载入工作
  上下文并置 `active_side = locate_side`，再在原定位目录执行 `NavTo` 与 `SelectItem`，
  因此定位落到触发时所在面板并聚焦该侧，不串改另一面板路径。全选、重命名、删除只作用于当前目标活动槽；切活动侧先保存本槽
  `sel_paths` 再恢复目标槽 `sel_paths`，不清空任何一侧选择。
- **状态隔离与防串写**：目录重载（`NavTo` 换路径）按原规则仅清理本槽选择/筛选；
  完成后同目录刷新走 `ReloadActiveKeep`（保存并恢复 `render_cap` 与
  `scroll_anchor_path` 后调一次 `NavTo(.current_path)`；同路径保筛选）保留本槽筛选、
  排序、`render_cap` 与 `scroll_anchor_path` 滚动锚点（目录快照重载后选中项按原重载规则重建）。槽位镜像 `l_req_seq`/`r_req_seq` 与工作字段
  `req_seq` 同步维护：HTTP/back-proxy 导航在 `fs_list(target_path).wait` 前递增
  `req_seq` 并捕获局部 `nav_tok` 与 `nav_pid`（`panel_id`），返回时只有当前工作
  `panel_id` 与 `req_seq` 同时等于 `nav_pid`/`nav_tok` 才落模型（`dir_load_seq` 随之
  递增），否则只递增全局 `stale_dropped_total` 并丢弃写入，随后再按 `active_side`
  写回槽镜像。活动呈现：活动侧 `border-t-2 border-primary`
  外框 + 徽标 `当前面板`（非活动侧 `面板 L`/`面板 R`）+ 两侧各自计数/状态行
  （`l_status_line`/`r_status_line`）；非活动侧选中行 `bg-accent/25 +
  border-l-2 border-primary/40`（勾选框保留勾选），活动侧实色 `bg-accent +
  border-primary`。
- **分隔条比例宽度机制**：比例事实源 `left_pct`（30–70 整数）经纯函数
  `fs_util.split_ratio_pct(x)` 由 `SplitMove(x float, y float)` 映射。包面实测 `w-[N%]`
  与 `flex-[N]` 在本双栏 `mouse-area`/`row` 容器中不改变左右渲染宽，而像素类 `w-[Npx]`
  精确生效；各 handler 尾部与 `Init` 的同构内联样式块（生成器模板统一展开为纯赋值，
  `.at` 内无同名函数符号）在双栏开启时按初始逻辑窗宽 `win_w_logical` 分档：
  - `win_w_logical` 在 `Init`（于 `on_blocks` 渲染前写入 handler 体）从 `Env.get("AUTO_VM_WINDOW")`
    截取 `x` 前整数 `to_int()` 解析（`400..8000` 有效，异常回退 1200），窄屏模式阈值 `1024`。
  - 宽屏并列（`win_w_logical >= 1024`）：两槽均纯 `flex`（避免 `hidden` 类覆盖像素宽），
    `sb_w` 按 `lg`/`xl` 断点取 176/224（`sidebar_open` 为假扣 0），`side_w = sb_w + 2`，
    `avail_w = max(400, win_w_logical - side_w - 16)`，`left_px = avail_w * left_pct / 100`，
    左栏 `l_frame_style` 用 `w-[<left_px>px] ...`、右栏 `r_frame_style` 用 `w-full ...`（Fill 剩余宽度）。
  - 窄窗收纳（`win_w_logical < 1024`）：只显示当前活动侧——活动侧 `w-full ... flex`，非活动侧
    `... hidden`（实测非活动侧 `hidden` 收起、活动侧 `w-full` 独占除分隔条外全部宽度，切换活动侧即翻转单显侧）。
  单栏收起仍为左栏 `w-full`。窗口后续手动缩放时按初始 `win_w_logical` 分档与计算像素宽，
  宽屏下右栏以 `w-full` 自适应填充剩余空间；比例测试针对 `AUTO_VM_WINDOW` 固定窗口尺寸验证。
- **滚动锚点宿主边界**：每侧文件区使用各自独立的溢出滚动容器（不同树位置，原生
  滚动偏移在挂载期间随槽位视图独立保持）；ACE checked 包面 `scroll` 不绑定
  `controller` 与 `onscroll`（探针：`onscroll` 未入 `package_actions`，`scroll_to`
  返回 true 而 `scroll_state` 恒 0），故模型层以 `scroll_anchor_path`（焦点路径）
  与 `anchor_id` 作为跨收起/刷新保留的滚动锚点事实源，不伪称读取像素级滚动偏移。
- **双面板键位裁定（PLAN-013 T-02 真窗定稿）**：ACE 包面 `actions` shortcut 对
  `Ctrl+字母` 归一为小写而宿主事件为大写、`F5/F6/F7`/`Ctrl+Tab`/`Ctrl+方向键` 不在
  `component_shortcut_key` 输出集，均不绑定。改用原始键名 `bind`（真窗探针实证
  命中）：`Tab`/`Shift+Tab` → `PaneTabKey`（仅 `dual_on` 且非输入聚焦/地址编辑/
  菜单/右键菜单/模态打开时切活动侧；守卫内直接 `return` 不执行面板切换）、
  `Ctrl+U` → `SwapPanesKey` 交换、`Ctrl+J` → `SwitchPaneKey` 切换活动侧、
  `Ctrl+D` → `CopyOtherKey` 复制到另一侧、`Ctrl+M` → `MoveOtherKey` 移动到另一侧。
  原 `actions` 复制粘贴（`Ctrl+C/X/V`）与 `Alt+P` 等声明保留不动；刷新用面板刷新
  按钮 `ReloadCurrent`（不绑 F5）。上述五个面板快捷键 handler 统一带
  `input_focused`、`addr_editing` 与模态/更多菜单/右键菜单守卫；`input` 搜索框
  `onfocus` 绑 `PaneSearchFocus(side)` 先切到该侧再置 `input_focused=true`，
  `onblur` 绑 `InputBlur` 复位。双栏槽位状态各自独立保留；宽屏（`win_w_logical >= 1024`）
  两侧以纯 `flex` 并列按 `left_pct` 调比例，窄窗（`win_w_logical < 1024`）收纳为当前活动侧
  `w-full` 单显、非活动侧 `hidden`，由 Tab/`Ctrl+J`/切换按钮翻转单显侧。

## 1.7 键盘面与多选（PLAN-002/004）

- 键盘双声明面：actions（Backspace/Alt+方向/F2/Delete/Ctrl+C/X/V/A/
  Esc/Enter）+ 内容容器 onkeydown 导航族（↑↓/Home/End/PgUp/PgDn +
  Shift↑↓ 范围选择）；输入态守卫内联各 handler 首行；窗口边缘自动
  扩窗（键盘可达全表）。Ctrl+F 聚焦延后（ui.focus 接线面未证）。
- 多选：路径键集合（sel_paths）免疫 id 重编；行勾选列 + 表头全选⇄清空
  + 网格卡勾选；增量统计（sel_count/sel_bytes）；单选勾选与范围入集亦上限 5000
  （PLAN-013 起 `ToggleSel`/`SelRangeRun` 与 SelectAll 同为 ≤5000），超限明确提示；
  批量复制/剪切/粘贴与跨面板专用传输（≤500 上限，501 起明确拒绝整批且不截断 +
  逐项结果记录）。跨面板专用复制/移动绝不改写用户剪贴板字段与 `paste_queue`；
  无选中项时只允许当前槽明确焦点行（`selected_id` 有效行），无焦点则拒绝提示。
- 粘贴冲突三选模态：覆盖/跳过/保留两者（序号插扩展名前——a (2).txt）
  + 「应用到剩余」记忆；批量删除含递归警告文案。
- 递归删除：File.remove_dir_all（分级确认带项数；批量逐项 + 失败计数）。

- PLAN-010 · 全选、反选、表头全选与清除面向整个筛选结果（含窗口外行，最多 5000 项），排除当前隐藏及未匹配条目。条件变化或目录重载清理批选。排序和过滤按路径重新定位焦点，路径不在渲染窗口时清除焦点及预览。

## 1.8 预览面板（PLAN-003、010）

- 右侧 w-52/lg:w-60/xl:w-64 面板，工具栏开关与 Alt+P 动作声明；全窗口共享一份，双面板下跟随活动侧（`active_side`/`active_pane_id`）的焦点行刷新（非活动侧后台刷新恢复原活动侧现场，不抢占预览），预览头常显来源徽标 `preview_source_label`（`预览 · 左侧面板`/`预览 · 右侧面板`）。上一项、下一项和关闭按钮复用导航与预览动作。各形态均展示名称、类型、修改时间及路径，文件另有大小。关闭或失焦清理旧内容和目录统计队列。
- 代码、TXT、Markdown、日志和 CSV 读取前 8192 字节，显示分块结果中的 UTF-8 正文，分块解码或读取失败给提示。PDF 和 Word 仅展示元信息。
- 有 VM 媒体和目录能力时使用 512 图片缩略图、Tick 目录统计，其他运行环境降级为图片提示或目录信息。无焦点时提供选择提示。
- 列表行图片缩略图（16px，窗口内排队）。

## 1.9 搜索、筛选与收藏夹（PLAN-004、010）

- 当前目录文件名默认区分大小写，可用 Aa 切换。隐藏规则与名称过滤后按文件夹、文档（含表格）、图片、音视频、代码、压缩包和其他计数，再应用类型限制。类型筛选只用已有快照，列表与网格共享结果、统计与重置入口。切换目录重置本侧名称和类型筛选（不影响另一侧），原目录重载/完成后刷新保留本侧过滤条件。双面板下每侧独立持有 `search_q`/`match_case`/`filter_kind`/`show_hidden`/`filter_rows`；共享侧栏「按类型筛选」计数与选中态显示活动侧镜像（`active_filter_rows`/`active_filter_kind`），点击只改活动侧 `filter_kind`。搜索虚拟结果视图（`search_mode=true`）不得作为跨面板或粘贴目标目录。
- 清除筛选或 Esc 同时还原名称和类型，不改变隐藏项开关。递归范围仅 VM 提供，结果快照已忽略名称大小写，不再二次按本目录规则过滤。

- 搜索范围 chip（本目录 ↔ 子树）；子树搜索 = 同步 fs.walk（native
  快）+ .at 过滤 + **结果即快照**（写入 d_* 平行数组——排序/扩窗/
  多选/预览对结果免费生效）；逐词重跑；命中 cap 2000 诚实标注；
  **扫描 cap 60000（PLAN-006 / SD-0062，F-V3 收口）**：物化循环 60000
  条路径截断（60k × ~40 指令 ≈ 2.4M，距 10M 预算墙余量充足），
  `capped_scan` 标注"扫描达 60000 条上限，请缩小范围"——巨树不再
  预算中止静默无操作；结果行导航（目录直达/文件跳父）；Esc 退出回
  搜索根；真实导航退出结果态。
- 收藏夹：工具栏星标 + 右键「收藏此目录」；侧栏收藏组；storage
  0x1E/0x1F 编码持久化 + Init 解码。
- 自然排序：natural_key（数字段 6 位定宽）**缓存在快照**（d_nkey）。

## 1.10 VM 指令预算（PLAN-004 发现，架构级）

- **每 handler 调用链 10M 指令硬上限**——超限中止且回滚（事务性）。
  AddrGo→NavTo→快照+派发在 9k 目录实测超限（"3k-10k 离散墙"的最终
  解释——PLAN-001 记录的记录对象墙实为本预算墙）。
- 对策：**预算拆链**——NavTo/RunTreeSearch 只建快照并置
  pending_refresh；Tick 下一拍独立预算执行 RefreshView；重计算
  （natural_key 等）缓存在快照数组。
- **自适应内联（PLAN-005 / SD-0051）**：拆链的固定 0~250ms Tick 等待是
  用户实测导航卡顿主因。`d_total ≤ INLINE_CAP(4000)` 时 NavTo/搜索尾部
  内联 `RefreshView()`（零 Tick 延迟；预算墙实测 ~9k 链才触发，4000 内
  联合链 ≥2x 余量），仅超大目录（>4000）保留 pending_refresh 保险。
  分臂验收 = `last_snapshot_ms` 延迟哨兵（VM 臂延迟分支置 -77；
  RefreshView 不重写该字段 → 单次观测可判定）。PLAN-005 执行内发现
  （框架侧债）：VM 轨 handler 对新增 model 字段的写入不可经 state 桥
  观测（fixture 写可见、handler 写不落）——原设计 last_nav_ms 全程
  计时仪器因此退役。

## 2. 主题与图标（T-01/T-02）

- 全视图语义 token（bg-background/bg-card/border-border/text-foreground/
  text-muted-foreground/bg-accent/bg-primary/bg-destructive 族）。
- `var dark_mode bool`：宿主 SetTheme 回写 `dark_mode`（宿主策略/主题载体
  推送），`design.mode` 派生 `light`/`dark`，vue 轨按 `dark_mode` 绑根
  class。应用内不自改 `dark_mode` 作换肤按钮——PLAN-012 实测独立
  `--internal-vm-exec-ace` 车道应用内翻转 `dark_mode` 不触发原生语义 token
  重着色（且无宿主 `SetTheme` 推送脚本入口）；实窗双主题以宿主 `AUTO_UI_THEME`
  =`dark`/`light` 启动轨分别核验。不编辑 `vendor/themes` 或 `vendor/stylekit`。
- 视觉状态冗余（PLAN-012 SD-01）：默认（`border-border`/`bg-background`）、
  悬停（`bg-accent/30`）、键盘焦点/焦点归还（按钮 `border-primary bg-accent`
  焦点环，模型 `focus_owner` 驱动）、选中（`bg-accent` + `border-l-2
  border-primary` + 勾选态）、非活动侧保留选中（L2/L3 设计 `bg-accent/25` +
  `border-primary/40` + 勾选态，归 PLAN-013 实装）、禁用（`opacity-40` +
  动态原因 `title`，后退/前进/上一级 handler 二次守卫）与拖动目标（L2 P1 设计）。
  行 `border-l-2` 在未选中/hover 态以 `border-transparent` 占位使选中切换
  不位移；大小列恒 `w-20 xl:w-24 ... justify-end pr-3` 右对齐；日期列固定
  `xl:w-36 px-2 font-mono text-xs text-muted-foreground` 不随选中改变字重颜色。
- 图标：`icon (name:)` 元素 + FileIcon 组件（components/file_icon.at，按
  扩展名字面量分支——vue 轨 icon 动态名 Circle 占位规避，TreeIcon 范式）。

## 2.5 网格缩略图（PLAN-023）

- `auto.image.thumb(path, size) -> str`（stdlib 新原语）：图片文件排队
  方形 rendition，返回媒体 URI（"" = 不支持/失败）；解码走 Plan 547 媒体
  管线 worker 池 **Thumbnail 优先档**（最低优先、`MediaPin::None` 可驱逐），
  主线程零解码。
- 接线：物化循环内 `is_image_ext(ext)`（jpg/jpeg/png/webp，与管线解码器
  白名单同款——gif/bmp/svg/ico 管线不收，照旧 FileIcon）且 `kept < 120`
  （THUMB_CAP）时排队，URI 存行字段 `thumb_src`。
- 渲染：grid 卡 `thumb_src` 非空 → `image_surface (fit: "cover")` 入
  h-20 圆角容器；空 → FileIcon 原样。URI 未就绪本帧渲染为空，随 250ms
  Tick 渐进浮现；解码后 per-asset Handle 缓存稳定不闪（P547）。
- vue 轨：`image.*` 走 ts_adapter VM-only 白名单 `__vmOnly` 降级（Plan 444
  形态），thumb_src 恒空 → FileIcon 回落（与既有 fs.* 桩同口径）。
- 驱逐卫生：thumb 原语 queue 后立即 release 配平引用——条目 30s 宽限后
  可驱逐，decoded LRU 保 URI 渲染直至预算压力（重导航自愈）。
- Windows Shell 缩略图（IShellItemImageFactory/ thumbcache 复用）为后续
  可选优化臂，不在本计划（PLAN-023 §0 裁决记录）。

## 3. 弹层（T-03/T-04）

- 新建/重命名/删除确认 = alert-dialog（025-sys-monitor 形态，state 驱动
  open）。
- 操作反馈 = toast()/toast.success()/toast.error()（Plan 412 __toast 管线，
  renderer 窗口级堆叠悬浮层）。
- 右键菜单 = 逐行锚定 popover（shell dock 菜单范式：open 按 `ctx_id ==
  item.id` 匹配，placement bottom-end/bottom-start；oncontextmenu.prevent
  触发）。
- 菜单内容条件挂载（PLAN-005 / SD-0053）：popover-content 内 9 菜单钮
  整体包 `if .ctx_id == item.id`——仅该行打开态挂载，闭合行 content 空
  挂载（消 ~9 钮/行的闭合态控件爆炸，F-2「closed 态内容泄漏参与布局」
  面随之清零）；trigger 恒常驻（popover 契约 trigger/content 子结构
  不变）。行计数断言面从「打开」钮计数迁 **checkbox 口径**（每行恒一
  checkbox + 常驻 2：表头全选 1 + 关闭态粘贴冲突模态 1——closed 态内容
  仍在树，与旧 popover 泄漏同类）。
- 「更多」工具扩展条（PLAN-012 SD-02）：顶栏「更多」为普通常驻按钮
  （`MoreToggle`，不再套 `popover-trigger`/`popover`——实测独立 ACE 窗口
  该 popover 展开态内容不可见且触发钮文字不绘）。展开为顶栏下方流式行
  （`if .more_open` 的 `row`，min-h-10），内含带可见文字与提示的按钮：
  「显示隐藏项（已开/已关）」「收藏当前目录」「刷新当前目录」「下载任务」
  「显示 / 隐藏侧栏」与右侧「收起」（`MoreClose`）。退出方式：「收起」钮、
  再点「更多」、Esc 或点击任一项执行后关闭，均将 `focus_owner` 归还
  `"btn-more"`（顶栏「更多」按钮显示焦点环）；流式行占位下推不悬浮遮挡文件区。
- 内容状态机（PLAN-012 SD-02）：预计算 `list_phase`
  （`loading | ready | empty | nomatch | error`）在 `RefreshView` 尾部、
  `Tick` 与加载落地处经 `SyncListPhase` 同步（模板零函数调用）。加载中
  （`!booted || pending_refresh`）、空目录（含 `d_total>0 && !show_hidden`
  的「此目录只有隐藏项」子态）、无匹配（显示「没有匹配的项目」+ 居中
  「清除筛选」文字钮 + 顶部摘要条「清除筛选」钮，`ResetFilters` 同时清名称
  与类型）彼此可区分。失败态 `load_error != ""` 以错误面板替换文件区：
  「无法读取此位置」+ 通用原因说明 + `failed_path` + 「重试」（`RetryLoad`
  重读 `failed_path`）+ 「返回」（`ErrorBack` 清错误并回到最后成功
  `current_path`），原 `current_path` 与历史栈不被失败导航改写。当前
  `DirListing` 仅 `ok/path/entries`，原因未知时统一显示通用读取失败文案，
  权限拒绝/路径失效细分文案规格已列入设计稿待 PLAN-014 原因码联验。
- 焦点归还模型（PLAN-012 SD-02）：`focus_origin` 记录弹层/菜单来源控件，
  `focus_origin == "row-menu"` 时另记 `focus_row_path` 并在 `FocusReturn`
  中按路径找回当前行恢复 `selected_id`（免疫排序 id 漂移），`focus_owner`
  置 `main-list`；按钮来源则归还 `focus_owner = focus_origin`。覆盖路径：
  模态取消/完成、地址编辑取消、菜单项执行或关闭。
- Esc 键盘边界与 `ClearSelFilter`（PLAN-012 复审 F-01 校准）：经 Win32
  `SendInput` 真键盘实测，物理 Esc 对「更多」扩展条、地址路径编辑与行右键
  菜单（`ondismiss`/`ClearSelFilter`）有效并归还焦点；`alert-dialog` 在框架
  内部生成 `on_dismiss=None` 的 popover（`composite.rs`），其 popover 对物理
  Escape 执行空 dismiss 并 `capture_event()`（`popover.rs`），随后全局快捷键
  订阅跳过 `Captured` 事件，故**物理 Esc 在当前框架下不会触发 `Escape` action
  关闭 `alert-dialog` 模态**——模态退出走常显的「取消」按钮（`NewModalClose`/
  `CancelRename`/`CancelDelete`/`CancelDeleteSel`，均已验证焦点归还），不在
  应用中伪造物理 Esc 模态关闭承诺。`ClearSelFilter` 仍保留模态分支供程序化
  调用（脚本/测试 send 已证可用），其内部层序为：粘贴冲突（不提交默认项）→
  重命名 → 新建 → 删除确认 → 多选删除确认 → 更多扩展条 → 行右键菜单 → 地址
  编辑 → 无弹层才清筛选或清选择。`more_open` 守卫已覆盖 `GoBack`/`GoForward`/
  `GoUp`/`Nav*`/`SelectResults`/`OpenSelected`/`StartRenameSelected`/
  `PreviewToggle`/`DeleteSel`/`PasteInto` 等路径（扩展条打开时不误导航/删/贴）。
  桌面 `ui.focus` 请求槽在框架侧尚无消费者，故焦点以模型 `focus_owner` +
  可见焦点环 + 行选择归还三重承载。

## 4. 文件操作（T-06；D-4 口径）

新建文件夹 `file.create_dir`；新建文件 `file.write_text(p,"")`；重命名
`fs.rename`（同目录）；复制 `fs.copy_recursive`（`copy` 为 .at 关键字不可
点调）；剪切 = `fs.rename` 跨目录；删除：文件 `file.delete` / 空目录
`file.remove_dir`，非空目录拒绝（toast；递归删除待 stdlib 提案）。
写操作前 `file.exists` 重名门控；所有路径来自真实解析（canonical 后）。

**分片传输管线（PLAN-006 / SD-0061，v0.7 F7 收口）**：目录复制先
物化文件作业清单（`fs.read_dir` BFS——mkdir 作业随发现序前置、文件
作业随序入队，父目录天然去重单趟建成；原 walk 方案因 VM walk 只产
文件路径、父目录去重 O(n²) 超预算退役，见 DESIGN §13.8）：

- `≤ 200` 文件（快路径）与单文件：直接 `fs.copy_recursive`（同步，
  现行为）；剪切恒 `fs.rename`（单调用，不分片）。
- `> 200` 文件：展开入 **xfer 队列**（平行数组 `x_src/x_dst`，
  `x_src[i]==""` 标记 mkdir 作业）→ Tick 每拍执行 ≤20 作业（单文件
  native 拷贝）——导航/排序/滚动等交互传输期间照常响应；状态栏
  进度段（"复制中 N/M · 大小"，预计算串）+ 取消钮（`XferCancel`
  置位、下拍停臂收尾，已完成部分保留，toast 报明完成量）。
- 作业 **2 万上限**：超限回落直接 `copy_recursive` + 诚实 toast
  "目录过大（超过 2 万文件），整目录复制中…"（冻结但可达，8k cap
  同哲学）。
- 并发防护：`x_active` 期间禁再启 PasteInto（toast 指引）；
  `x_active` 时 PasteFinish 不抢报汇总（传输臂收尾 toast 统一汇报）。

**跨面板与显式源/目标传输（PLAN-013 SD-02）**：

- **显式参数与目标固定**：统一任务引擎 `StartJob` 消费 `job_queue`（元素
  `{path, name, op}`，`op` 为 `"copy"`/`"cut"`），固定目标存于全局
  `xfer_target_dir`（提交时从目标槽 `current_path` 捕获为局部 `fixed_target`
  跨 `.wait` 持有）。确认提交后切换焦点、活动侧、交换位置、导航或收起双栏均不能
  改写已提交目标。专用跨面板复制（`CopyToOtherPane`/`PaneCrossCopy`）与移动
  （`MoveToOtherPane`/`PaneCrossMove`）设 `job_from_clipboard=false`，不读写剪贴板；
  剪贴板粘贴 `PasteInto` 与右键 `CtxPaste` 也从显式源构造 `job_queue`，以活动/发起
  槽目录为固定目标。源列表提交时从源槽 `sel_paths` 快照，无选中时仅取明确焦点行；
  目标校验非空、`!search_mode`（禁止虚拟搜索结果集当目标目录）、`load_error == ""`
  且后端 canonical 目录存在。
- **上限与防截断**：批量传输上限 500 项（选中上限 5000）；`job_queue.len() > 500`
  或源槽 `sel_count > 500` 时置 `job_last_status = "rejected_over_500"`、toast 明确
  给出当前项数与 500 上限并整批拒绝（零写入、不静默截断前 500 项）。`cross_busy`/
  `x_active` 期间拒绝重入启动。
- **ACE 后端批量端点执行（前端按 80 项分块、每块单次往返）**：ACE/back-proxy
  （`Env.track() != "vm"`）对每 ≤80 项分块调用后端端点
  `POST /api/fs/transfer-batch`（`fs_transfer_batch(dst_dir, items_json) ->
  TransferBatchResult { done, failed, results: []FsOpResult }`），后端
  `impl_transfer_batch` 在每次调用的 `.wait` 内逐条处理该分块。
  后端 `impl_copy`/`impl_move` 与前端 VM 分支 `conflict_decision` 均遵循同一拦截
  顺序：名称合法 → canonical 源与目标目录 → **同路径 `same_path` 与目录自嵌
  `inside_source` 拦截（先于 `File.exists` 冲突判断和任何覆盖/重命名/删除）** →
  移动盘符根跨卷拒绝（`volume_root_of` 两侧盘符不同即拒绝，`fs.rename` 跨卷失败
  亦保源）→ 同名冲突处理。ACE 同名直接拒绝（`已存在同名项目`），逐项结果写入
  `xfer_item_results` 与预计算串 `xfer_report_text`（`ok:`/`fail:`/`skip:`），
  `paste_done`/`paste_failed` 如实计数；有失败时 `job_last_status =
  "partial_failure"` 且 `toast_kind="error"`。`FsOpResult` 路径与旧目标在冲突、
  拒写、跨卷失败与跳过时均保持不变（权限拒绝由后端 `try/catch` + 落盘存在核对）。
- **VM / A2R 命中分支（`Env.track() == "vm"`）**：`PasteLoop` 以纯函数
  `fs_util.conflict_decision(exists, all_choice, is_same, is_inside)` 路由
  `reject_same`/`reject_inside`/`direct`/`ask`/`skip`/`overwrite`/`keepboth`，
  冲突三选模态（跳过 / 保留两者 `keepboth_candidate` 序号插扩展名前 / 明确覆盖）
  与「应用到全部」读取固定 `xfer_target_dir` 与 `job_queue`，不读变化中的
  `current_path`；失败项计入 `paste_failed` 且 `PasteFinish` 如实报错。Linux
  ARM64 A2R 真窗能力边界与实测/模拟分界见 `docs/specs/spark-file-operations.md` §6。
- **ACE 批量分块执行**：非 VM `StartJob` 在固定 `fixed_target = .xfer_target_dir` 下把
  `job_queue`（≤500）按每批 80 项分块，用 `json.stringify(chunk_items)` 原生序列化请求体，
  依次调用 `fs_transfer_batch(fixed_target, chunk_js).wait`（后端 `impl_transfer_batch`
  每次 HTTP 入口默认指令步预算 1,000,000 步，80 项 `impl_copy`/`impl_move` 留出充足余量，
  避免 500 项单批超后端步数上限与前端 `items_js` 二次方字符串拼接超 60M 步上限），聚合各批
  `done`/`failed` 与逐项 `ok:`/`fail:` 行后统一写 `job_last_status`（`done` 或
  `partial_failure`）、`paste_done`/`paste_failed`、`xfer_item_results`/`xfer_report_text`
  与 `toast_msg`。专用跨栏命令全程不改 `clipboard_*`。
- **完成后精确刷新**：统一任务置 `refresh_pending_task = true`（复用原粘贴刷新
  位），`Tick` 中的 `refresh_pending_task` 块置 `sync_busy = true` 并暂存
  `orig_side_t = active_side`，仅对当前镜像 `l_current_path`/`r_current_path` 命中
  `xfer_affect_dirs`（目标目录 + `cut` 项源父目录）的可见槽执行一次切换工作上下文
  并调用 `ReloadActiveKeep`（内部只调一次 `NavTo`）；收起状态下非显示槽不刷新。
  两侧同显示目标目录时各刷新一次（`dir_load_seq` 各 +1），完成后从 `orig_side_t`
  恢复活动侧工作字段并解除 `sync_busy`，各槽保留筛选、`show_hidden`、排序、
  `render_cap` 与 `scroll_anchor_path`。

## 5. 桌面互操作（T-07/T-08/T-09；协议 v1.7）

- `__desktop_cmd` 总线（shell 同款状态面）写 `open_with	<app-id>	<path>`；
  v1.7 起 pump 对全部注册表窗联合排空（原仅特权四窗）。
- 关联解析：fs_util.app_for_ext（静态默认表，与 041/031 pac `opens:` 声明
  同源）；无关联 toast.error（"打开方式"选择器待注册表 opens 投影面）。
- 宿主执行臂：未知 app / opens 未声明扩展名拒绝（toast）；未运行 launch 后
  write_state `auto_open_path`、已运行聚焦 + 写入；目标 App Tick 消费
  （041 ConsumeOpen、031 SettleTick 臂）。

## 5.5 vue 轨降级（PLAN-680 Q1）

- 桌面事实轨 = VM；vue 轨为前端调试轨——无 FS 能力，**降级不报错**。
- 轨别信号：`var is_vm str`，Init 读 `Env.track()`（VM 运行时返 "vm"，
  vue 轨生成期折叠为 "vue" 字面量；`Env.get("字面量")` 同机制折叠为 gen 机
  env 快照——home 主目录解析在 vue 轨取 gen 机值）。
- 四点 FS 守卫：Tick bootstrap（快捷访问/盘符/首目录引导）、NavTo 单点
  （导航/排序/搜索/隐藏切换/地址跳转全汇聚）、GoUp（fs.parent 先于 NavTo）、
  CommitNew（空列表下新建仍可达）。守卫分支内 fs.*/file.*/image.* 调用
  vue 轨不执行。
- 空态文案按轨别分派：VM = "此目录为空"；vue = "vue 调试轨无文件系统
  访问 — 完整功能请使用 auto run -r vm"（列表/网格双模式）。
- 不门控：view_mode/sort_col/show_hidden 及其 storage 持久化（localStorage
  构建在 vue 轨可用）——保住样式调试价值。
- 布局注记：sidebar_provider 必须 `w-auto`（上游 SidebarProvider 默认
  `w-full`，在 row 内与 flex-1 兄弟互斥→内容区 0 宽；018 先例）。

## 6. 测试

- tests/desktop_mcp.py（VM 模式）：真实 FS 断言套件 + tests/testdata 副本
  （破坏性操作只对副本；地址栏 submit 跳转）。
- verify_p2/p3/p4/p5/p6 短探针（p6 = PLAN-006 传输管线 + 响应硬化：
  大目录复制交互活性/磁盘比对、进度单调、取消部分保留、并发防护、
  快路径、hover 门控双向、搜索回归）。
- open_with 端到端 = 桌面宿主级（acceptance bus 注入），证据
  auto-os docs/plans/evidence/016/t07-open-with-e2e.png。
- 已知残留：MCP 服务器线程偶发静默失联（框架级，mock 时代同机制）；
  Tick 延迟引导避开 iced boot 临界区竞态（原 Init 内同步 fs 调用偶发挂起）。
- `tests/measure_browse.py`（PLAN-011）：测量运动而非日常单测。`--help`
  列出实际入口、默认样本与输出；`selftest` 只校验最近秩分位数与
  零有效样本规则，保持 ≤10s。真实窗口命令需先准备样本与调试态
  `auto-ui-tool`，以真实键鼠输入和帧观察记录原始 JSON；不得以
  `autoui_fixture` 或应用内 `last_*_ms` 代替。ACE / A2R / Vue 的实测、
  未测或阻断边界分列，未知环境不标通过。
- `tests/test_dual_pane.py`（PLAN-013）：双面板与跨面板专项套件，只覆盖本计划
  新增能力及对应边界/失败路径。先显式预热（零测试体内编译）：
  `python -B tests/test_dual_pane.py --prepare`，再执行 `python -B tests/test_dual_pane.py -v`。
  每例独立隔离临时目录并断言含清理总墙钟 ≤10s 且本进程零懒编译（`--prepare` 体外预热
  93 个 handler 至整趟 `lazy_compiles=0`，测试 `setUp` 校验缓存 manifest 哈希源绑定）；
  纯路径/冲突决策/分隔条比例纯函数由 `src/front/plan013_pure_probe.at` 直接调用产品
  `fs_util` 验证；500 项全量落盘由 `src/front/plan013_batch_probe.at` 调真实后端
  `fs_transfer_batch`（80 项分块）验证并核对 `done=500 failed=0` 与磁盘文件，前端
  `CopyToOtherPane` 的 501 拒绝/500 放行边界用 `sel_count` 标量 fixture 注入触发真实
  handler 分支验证；比例宽度用 `left_pct` 标量 fixture 注入后由真实 `FocusPaneLeft`
  handler 尾部同构内联样式块重算像素宽类并做截图几何对账（`SplitMove(float,float)`
  已体外预热缓存，其比例换算由 `split_ratio_pct` 纯探针直接覆盖）；ACE 同名/同路径/自嵌/ACL 拒写/跨卷拒绝均用真实磁盘与哈希对账。
  真窗包含两条分离用例：宿主输入通道（`autoui_keyboard` Tab 走真实 `key_bindings` 查表 +
  `ActionTarget::Event`、`autoui_action` press 走 VNode 控件 `on_click` 派发，以及模态打开
  时 Tab 归属验证）和 Win32 `SendInput` 物理键鼠车道；物理车道默认由显式开关 `PLAN013_RUN_PHYSICAL_SENDINPUT=1` 门控（仅在解锁且不影响用户的空闲会话由操作员显式开启运行；默认套件或锁屏时显式 `skipTest` 记为未执行项，不抢用户前台、不冒称通过）。A2R/VM
  语义分支的纯决策覆盖与 Linux A2R 真窗缺口分列记录。
