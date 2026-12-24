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
- **快照上限（历史 → PLAN-014 更新）**：旧 SNAP_CAP=8000 整包截断（及 v0.6 的 500
  上限）已退役；PLAN-014 SD-01 起目录快照不再截断，`d_trunc=false`，`d_total`
  为当前已加载项数、`d_real_total` 为后端批次报告的最终目录项数。旧契约与
  8k-10k 离散墙归因保留于 [PLAN-001 归档](docs/plans/archive/001-fm-performance-foundation.md)
  与本节历史记录；新契约详见 §1.11。
- **排序**：键预计算（目录恒先 rank int 不随 desc 反转 + pad10 定宽
  size/mtime 键 + name 次级键）+ 三平行列表归并 `sort_indices`
  （fs_util）；mtime<0 沉底；左元稳定。date 列 = mtime int 序。
  **PLAN-014 非 VM 现行覆盖**：非 VM 大目录派生排序以 §1.11 为准——`name` 且快照字典序成立时用目录优先两遍线性扫描；`size`/`date` 用稳定 `sort_int_asc`/`sort_int_desc` 数值归并（`kv<0` 映射 `2147483647` 沉底）后做目录优先稳定分区；`pad10` 键 + `sort_indices` 仅作 `name`/`type` 回退与旧路径保留规则。
- 主目录：`Env.get("USERPROFILE")` → 回落 `HOME`；快捷访问 = 主目录 +
  Desktop/Documents/Downloads/Pictures/Music（exists 门控）。
- 列表物化：PLAN-014 起目录导航按 §1.11 预建平行快照与原生 `json.parse` 整列赋值发布批次（补齐走下标原地写回，见 §1.11）。
  **禁 metadata JSON 字段级读取**（D-3 实证不变）。非目录的特殊快照（子树搜索
  结果、`demo://` 演示快照）仍按原路径物化但同样维护 `enum_ver`/`meta_ready`。
- 隐藏项：dot-prefix（`hidden_name`）；Windows 隐藏属性 stdlib 不可达。
- 错误态（PLAN-014 SD-01）：目录导航失败按 `load_error_kind` 细分
  `denied` / `not_found` / `not_dir` / `read`（通用/未知回落），写
  `load_error`/`load_error_title`/`load_error_detail`/`failed_path`、
  `list_phase="error"` 与 error toast，**不以空目录冒充失败**；`RetryLoad` 重新执行
  `NavTo` 重试，`NavTo(有效目录)`/`ErrorBack` 恢复。详见 §1.11。
- **性能口径（历史）**：`last_snapshot_ms/last_derive_ms` 是 handler 内时钟差值（非 VM 包面用 `Time.now_ms()`，VM 用 `time.now_ms()`），只解释读盘/派生构成，保留历史数据及其适用范围；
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
  `ToggleSidebar` 折叠，侧栏内类型计数始终显示）→ 预览宽度（PLAN-015 SD-02 起由固定类改为
  模型可调像素宽 `preview_w`/`preview_style`，默认 240px、范围 180..520px，详见 §1.8 SD-02）。搜索框宽 `w-36 md:w-44 lg:w-52 xl:w-64`。三档尺寸与三种布局尺寸图、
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
- **PLAN-015 SD-01 导航历史锚点与逐目录显示偏好（现行覆盖）**：
  - 会话内每侧历史列表（`history`/`history_idx`/`can_back`/`can_forward`）仍按槽位独立镜像；
    离开不同目录（非 `demo://`）前在窗口级会话锚点存储按 `panel_id + "\u001e" + dir_path`
    记录位置锚点（焦点路径 `sa_focus`、窗口内焦点偏移 `sa_off`、焦点在 `view_indices` 的绝对
    位置 `sa_pos`、窗口容量 `sa_cap`），平行标量数组保存、按 `panel_id` 上限 48 条清退最旧项。
    `NavTo`（含 `GoBack`/`GoForward`/`GoUp`/`OpenItem`/`PaneNavTo` 等全部经 `NavTo` 的入口）
    在数据到达后先按目录应用跨会话偏好，再按路径在当前 `view_indices` 找回焦点锚点；非 VM 深位置
    恢复直接发布已入 `d_name` 的全名表计数（零新增枚举 syscall、`enum_calls` 不增），通过
    `view_win_start` 有界滑动窗口物化（单次物化 ≤48 行，`RefreshView` 循环改为
    `view_indices[win_start + f2]` 且行 `id` 仍为 `files_view` 内下标 `f2`），不将 `render_cap`
    撑大到数千行。`view_win_start` 与 `col_w_size`/`col_size_style` 作为槽位字段在全部标准镜像块
    与 `sw_`/`sw_cl_` 交换块同步。
  - 锚点被删/不在当前筛选排序视图时按离开时的绝对位置定位相邻可见项（`restore_state =
    "neighbor"`），目录无可见项时回退列表开头/空态（`restore_state = "start"`，
    `selected_id=-1`、`scroll_anchor_path=""`）。命中为 `"anchor"`。`ResetDirectory` 立即清空
    旧预览全部内容字段并递增 `pv_seq`/`pv_scan_seq` 作废在途令牌；恢复只重建焦点不恢复批量选择
    （`ResetDirectory`→`ResetSelection` 已清空 `sel_paths`/`sel_count`，锚点恢复不写选择集）。
  - 跨会话逐目录偏好仅记 `view_mode`、`sort_col`、`sort_dir`、`col_w_size`（大小列宽 px，
    56..200）、`preview_on` 与 `preview_w`（预览宽 px，180..520），编码为
    `dir\u001eview\u001esort_col\u001esort_dir\u001ecol_w\u001epv_on(0/1)\u001epv_w\u001eseq`
    记录以 `\u001f` 连接存入 `storage` 键 `fileman.dir_prefs`（所有轨道均读写，不再仅 VM）。
    **上限 24 条**、编码总长 ≤12000 字符，按最近写入序号 `seq` 单调递增、从队首清退最久未写入项。
    仅在显式修改设置（`SetViewMode`/`SortBy*`/`SetColWidth`/`PreviewToggle`/`PreviewWider`/
    `PreviewNarrower`）时写入；仅在 `NavTo` 进入某目录时应用该目录已存合法记录，**不实时推送**给
    已打开同路径的另一面板，也不因未存过偏好的目录重置当前设置。损坏 JSON（宿主层回退空表）、
    畸形字段/非数字/越界值（纯函数严格校验跳过）、目录不存在（目录消失时 `NavTo` 失败不进入应用分支）
    或持久化不可用时回退默认/继承当前显示设置，不影响启动。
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
- PLAN-015 SD-01 · 历史后退/前进/上一级及普通导航返回已访问目录时按路径恢复焦点与窗口相对偏移（详见 §1.5 SD-01），不恢复跨目录或历史位置遗留的批量勾选（批选仅属于当前目录现场，`ResetDirectory` 清空）；锚点文件已删除时定位相邻可见项并在目录无可见项时回退列表开头，同时明确清理旧预览。
- PLAN-014 · 名称枚举未完成（`load_active=true` 且非子树搜索结果）时 `SelectResults`（含 `SelectAll`/`InvertSel`/表头 `HeaderSelToggle`）拒绝执行全选：保持原选择不变并给出包含已加载数与最终总数的明确提示；枚举完成后对全部匹配索引（非仅当前窗口）做全选并排除隐藏与未匹配项，5000 项选择上限与 500 项传输上限独立保留。焦点路径跨排序/元数据收敛由 `scroll_anchor_path` 保持（焦点在新窗口内恢复 `selected_id`，在窗口外保留 `scroll_anchor_path`，进入窗口后恢复 `selected_id` 定位）。

## 1.8 预览面板（PLAN-003、010；PLAN-015 SD-02 现行覆盖）

- **结构、宽度与入口（SD-02）**：全窗口共享一份预览，跟随活动侧（`active_side`/`active_pane_id`）
  焦点行刷新并常显来源徽标 `preview_source_label`（`预览 · 左侧面板`/`预览 · 右侧面板`）。
  宽度由固定断点类 `w-52 lg:w-60 xl:w-64` 改为模型可调像素宽度 `preview_w`（默认 240px，
  范围 `180..520px`，步进 40，经 `PreviewWider`/`PreviewNarrower` 及预览头 `-`/`+` 按钮调整，
  `preview_style` 生成 `w-[<N>px] shrink-0 border-l ...`）。保留工具栏预览开关与 `Alt+P`
  （`PreviewToggle`），提供「上一项」「下一项」（`NavUp`/`NavDown`）与「关闭」按钮。
- **快速查看浮层（Quick View）**：`QuickViewToggle`/`QuickViewOpen`/`QuickViewClose` 及
  `QuickViewPrev`/`QuickViewNext` 提供快速查看浮层（`alert-dialog` 承载，复用同一份
  `preview_*` 共享状态与来源徽标）。快捷键经 `bind { "F3" -> .QuickViewToggle }` 绑定
  （裸空格在 `component_shortcut_key` 归一为 `" "` 且与按钮/勾选激活及多选语义冲突，故不绑空格）；
  保留工具栏「快看」与预览头「快速查看」按钮入口。输入聚焦、地址编辑、右键菜单、更多菜单或
  模态打开时 F3/打开入口直接拒绝。浮层打开期间 `focus_owner = "quick-view"`；关闭按钮或 F3
  再次切换（`QuickViewClose`/`QuickViewToggle`）只关浮层并令 `focus_owner = "main-list"`、
  `focus_return_count` 递增、必要时恢复有效行焦点，**不清除批量选择**（`sel_count` 不变）。
  按 `Alt+P`/`PreviewToggle` 则同时切换 `preview_on=false` 收起预览与浮层、`focus_owner="btn-preview"`、
  `focus_return_count` 不增，同样保留 `selected_id` 与 `sel_count`（`focus_owner` 仅驱动按钮高亮样式环）。
  `Esc` 保持既有 `ClearSelFilter` 多选/筛选/弹层语义不被抢占（基线 `ClearSelFilter` 懒批次约
  4.2MB 超出本工具 8MiB 瞬时 CAS 双缓冲存盘预算、每会话必然重编译，故本计划不将其拉入
  测试/预热调用集，也不在 `ClearSelFilter` 内追加分支）。
- **预览请求令牌绑定与竞态丢弃**：每次 `PreviewRun` 递增全局单调序号 `pv_seq` 并递增
  `pv_scan_seq` 取消在跑目录统计，绑定面板身份 `panel_id`、导航序号 `dir_load_seq`、焦点路径
  `preview_f_path` 与预览序号 `pv_seq`（记录于 `pv_cur_pid/dseq/path/seq`）。文本结果统一经
  `PvCommitText(pid, tok, dseq, path, txt, total)` 提交，图片 URI 统一经 `PvImgApply(tok, pid, dseq,
  path, uri)` 提交；提交前核对全部令牌与 `preview_on`/`preview_kind`，迟到或跨面板/跨导航序号的
  回包只递增 `pv_stale_dropped` 并丢弃，不覆盖当前预览内容。切换活动面板（`FocusPaneLeft`/
  `FocusPaneRight`/`PaneTabKey` 等）末尾调用 `PreviewRun` 使预览跟随新活动侧焦点并作废旧侧在途回包。
- **支持类型、8KB 上限与明确回退**：代码、TXT、Markdown、日志、CSV 读取 UTF-8 前 8192 字节
  （VM `file.read_text_range`，非 VM `fs_text`），显示正文及「前 8 KB · 全文 N」注脚；文本含 NUL
  字节或解码/读取失败时明确回退为 `other` 文件信息卡并显示 `preview_note` 说明。PDF/DOC/DOCX
  仅展示元信息并显示 `preview_note`（`PDF/Word 文档仅展示元信息，不展开正文`）。其他二进制或不支持格式一律
  `preview_kind = "other"` 显示明确格式反馈与名称/类型/大小/修改时间/路径元信息卡。无焦点且预览
  开启时显示选择提示。关闭预览（`preview_on=false`）清空全部 `preview_*` 正文/队列字段。
- **图片按宿主能力**：VM 轨用 `image.thumb(pth, 512)` 生成大图 URI 并经 `PvImgApply` 令牌守卫
  赋给 `preview_img`；非 VM（Windows ACE 等无 `image.thumb` 包面能力宿主）显示图片类型与元信息
  及明确宿主能力提示 `preview_note`（不伪造大图 URI）。列表行 16px 缩略图规则见 §2.5。
- **目录大小按需统计（SD-02 覆盖旧「Tick 自动 BFS 目录统计」口径）**：选中文件夹初始
  `preview_kind = "dir"`、`preview_dir_state = "idle"`，只展示已知属性（名称/类型/修改时间/路径）
  与「未计算 / 点击计算大小」提示，**不启动任何递归遍历**（统计读取计数器 `pv_dir_reads` 增量
  为 0，纯选择不增加目录枚举 `enum_calls`）。仅当用户点击「计算大小」或触发 `PreviewCalcSize`
  时置 `preview_dir_state = "running"`、初始化 `preview_queue=[焦点目录]`、递增 `pv_scan_seq`
  并开启模型定时器门 `.running = true`（非 VM 宿主根定时器按 `running` 门控，不开则自然 `Tick` 不走）；
  点击本身不同步扫完，之后由 `Tick` 驱动 `PreviewSizeStep` 分片步进，并在完成（`PreviewSizeFinish`）、
  手动停止（`PreviewStopSize`）或 `PreviewRun` 取消时恢复 `.running = (load_active && !load_paused)`
  （无名称加载在跑时扫完自动停表）：
  - 非 VM（ACE/vue）每步仅对队首一个目录调用后端 `fs_dir_size_page(path, req_seq, scan_seq,
    panel_id)`（`src/back/api.at` `POST /api/fs/dir-size-page`）一次单层读取（`pv_dir_reads` 精确
    计一次；`pv_step_busy` 守卫保证同时至多一个在途大小 `.wait`，绝不并发堆叠 `.wait`）。后端
    不递归、每目录最多处理 1500 项（超出置 `trunc=true` 计入部分失败/不完整标记），仅累加当前层
    普通文件 `bytes`/`files`，返回以 `\u001e` 分隔的非链接子目录路径串 `dirs_join`；**不跟随目录符号链接或 Windows
    联接点**：非 VM 后端以 `fs.canonical(child)` 非空且与词法子路径归一不等判定为链接并计 `link_dirs` 跳过，
    `canonical` 失败（如 ACL 拒绝）的子目录仍入队读取、读取失败计入 `pv_dir_errors` 触发部分失败而不静默跳过。
  - VM 轨每步同步处理最多 8 个目录（同样经 canonical 比较跳过链接并记录 `pv_link_skipped`、
    失败目录计 `pv_dir_errors`）。
  - 步进回包统一经 `PreviewSizeApply`（面板、扫描序号、根路径与标量统计字段/分隔串子目录直传）提交：核对 `preview_on`、
    `preview_dir_state == "running"`、`tok == pv_scan_seq`、`pid == panel_id`、
    `root == preview_dir_root == preview_f_path`；不符则递增 `dir_stale_dropped` 与
    `pv_stale_dropped` 并丢弃。扫描中每次完成即更新进度标签（`preview_items_label` 已扫文件数、
    `preview_bytes_label` 当前字节与已扫目录数并带「统计中」）。队首队列清空且无异常时
    `preview_dir_state = "done"`、`preview_size_partial = false`、显示干净最终大小；只要有
    读取失败/文件 stat 失败/单层超上限则 `preview_dir_state = "partial"`、
    `preview_size_partial = true`，标签明确写「部分大小 · N 处异常，非完整总值」。
  - 手动停止（`PreviewStopSize`）、切换焦点/目录/面板或关闭预览均立即取消：清空 `preview_queue`、
    递增 `pv_scan_seq` 作废旧令牌、停止后续 Tick 步进。手动停止置 `preview_dir_state = "stopped"`、
    `preview_size_partial = true`，标签标明「已停止 · 部分大小（非完整总值）」，绝不把部分大小当总值。
  - 偏好隔离补充：`preview_on`/`preview_w` 随逐目录偏好持久化（见 §1.5 SD-01）。

## 1.9 搜索、筛选与收藏夹（PLAN-004、010；PLAN-016 SD-01 现行覆盖）

> **PLAN-016 状态存储约定**：为控制模型字段数与 ACE 懒批存盘体积（避免基线大镜像块突破预算），PLAN-016 新增标量集中放在模型末尾三个带类型数组中：`ts_nums []int`（53 槽，页大小在 `ts_nums[17]` 默认 200）、`ts_strs []str`（27 槽，`ts_strs[1]` 为搜索状态 `ts_state`、`ts_strs[19]` 为任务状态 `job_state`、`ts_strs[22]` 为固定目标目录 `job_target`）、`ts_bools []bool`（8 槽，`ts_bools[0]` 步进锁、`ts_bools[4]` 任务取消请求、`ts_bools[6]` 日志待核验标志、`ts_bools[7]` `job_restored`），另加模型列表 `ts_dirs` 与 `task_items`/`ji_*` 平行数组（基线原有字段如 `job_total_count`、`search_q`、`running` 保持原名）。下文使用语义状态名；`Scen016Snap` 导出稳定 JSON 键（如 `ts_stop`、`ts_pages`、`ts_disp`、`ts_stale_drop`、`ts_q_rel`、`ts_inv`、`job_target`、`job_ok`、`job_fail`、`job_unexec`、`job_sum_bad`、`job_disk_dst_ex`、`job_disk_ok_miss`、`job_cut_src_miss`），测试亦经 `McpAceP016.state()` 别名直读打包槽位。

- 范围 chip 明示「当前目录」（`search_scope=="dir"`）与「含子目录」（`search_scope=="tree"`），图标分别为 folder/git-branch，非 vue 轨（`is_vm != "vue"`）均显示 chip。点击经 `PaneScopeToggle` → `ScopeToggle` 切范围并持久化 `fileman.search_scope`（跨轨 `storage.set/get`，`Init` 全轨恢复并同步 `l_search_scope`）；切范围立即递增 `ts_gen` 废弃旧代际并清空待扫队列。切换目录重置本侧名称和类型筛选（`ResetDirectory`）并废弃本面板未完成搜索会话。双面板下每侧独立持有 `search_q`/`search_scope`/`match_case`/`filter_kind`/`show_hidden`/`filter_rows`；共享侧栏「按类型筛选」计数与选中态显示活动侧镜像，点击只改活动侧 `filter_kind`。搜索虚拟结果视图（`search_mode=true`）不得作为跨面板或粘贴目标目录（`PasteInto` 拒绝置 `job_last_status="rejected_target"`；跨侧复制以搜索选中结果为**源**合法）。
- **本目录过滤（零重读盘）**：`search_scope=="dir"` 时 `SetSearch` 只调 `RefreshView`（不调用 `NavTo`/`fs.read_dir`/`fs_*` 端点），按已有快照 `d_name` 做名称子串匹配（`match_case` 默认 `true` 区分大小写，`Aa`/`ToggleCase` 切换忽略大小写），隐藏规则 `show_hidden` 与类型 `filter_kind` 过滤、分组计数沿用原快照。断言口径：`enum_calls`、`d_total`、目录快照不重读。清除筛选/Esc（`ResetFilters`/`ClearSelFilter`）还原名称与类型（非搜索态），不改 `show_hidden`。
- **含子目录流式遍历（无后端句柄、生产端分页）**：支持非 vue 轨（Windows ACE 非 VM 实测；VM 内联分支同状态机已写未在本项实测）。不使用全量 `fs.walk` 后截断，前端会话持有 BFS 待扫目录队列 `ts_dirs` + 游标 `ts_dcur` 和当前层游标 `ts_cur_dir`/`ts_cur_off`：
  - 非 VM 调 `fs_search_page(path, offset, limit, req_seq, scan_seq, panel_id) -> SearchPage`（`POST /api/fs/search-page`，后端 `impl_search_page`）：`path` 经 `fs.canonical` 规范化，错误 `error_kind` 区分 `denied`/`not_found`/`not_dir`/`bad_range`/`read`；`fs.read_dir` 原生排序名表切片 `[offset, offset+min(limit,500))`（`limit` 后端钳 `1..500`，前端页大小存 `ts_nums[17]` 默认 200，经 `SetTsFilter("plim", ...)` 由 `p15_parse_int` 钳在 `50..500`），返回 `ok/path/req_seq/scan_seq/panel_id/offset/next_offset/total/done/error_kind` 及 `names_json/isdirs_json/sizes_json/mtimes_json` 与 `dirs_join`（`\u001e` 分隔的非链接/联接点子目录完整路径）和 `link_dirs`。VM 分支用内联 `fs.read_dir` 切片计算同款载荷后调用同一个 `TsApplyPage`。
  - **属性不可读不当作 0**：后端对每条目先取 `fs.canonical(entry)`（`ce`），仅当 `ce != ""` 才取 `fs.metadata`/`fs.mtime`（负值归一为 `-1`），`ce == ""`（ACL 拒读属性或条目不可访问）显式输出 `sz=-1`、`mt=-1`；真实 0 字节文件 `ce` 非空故 `sz=0` 保留。
  - **步进预算与首批早于全量**：`RunTreeSearch` 重置 `d_*` 与计数后同步调用一次 `SearchStep()` 取首批，再调 `RefreshSearchView()`（先跑基线 `RefreshView`，再以 `ts_fix_fv_paths` 把 `files_view`/`l_files_view`/`r_files_view` 行 `path` 修正为 `d_path` 完整路径）、`SyncSearchArrays()` 与 `TsSaveSession()` 后返回。后续切片由独立条件定时器驱动：`timer` 块内 `SearchStep (every_ms: 80, when: .ts_strs[1] == "running")`（无 `Tick` 行时编译器自动保留基线 `Tick (when: .running)`；`Tick` 函数体不内联 `SearchStep`/`JobStep`，以守住单 handler 缓存体积）。`SearchStep` 每片最多派发 **2 页**，每页 `.wait` 返回后检查自切片起点墙钟 `>=20ms` 即停（软预算，每片至少派发 1 页，单页 `.wait` 不外部抢占；`ts_bools[0]` 步进重入锁，`ts_inflight` 峰值 ≤1）。首批在 `ts_state` 仍 `"running"` 且本页未终结时记录 `ts_first_ms`（`ts_nums[32]`）、`ts_first_state`（`ts_strs[12]`，恒 `"running"`）、`ts_first_pages`（`ts_nums[33]`），`TsFinish` 记录 `ts_done_ms`（`ts_nums[31]`）；累计合法回包页数记为 `ts_pages`（`ts_nums[11]`，多页语料满足 `ts_first_pages < ts_pages`、`ts_first_ms <= ts_done_ms`）。
  - **结果即快照与完整路径**：命中行写入 9 平行数组 `d_name/d_path/d_isdir/d_size/d_mtime/d_ext/d_type/d_hidden/d_nkey`，`d_path` 存命中项完整路径；`search_mode` 时 `RefreshView`/`MaterializeWindow` 行 `path` 与 `SelectResults` 均取 `d_path[ix]`（不拼 `current_path` 前缀），同名不同目录文件按完整路径区分。`RefreshView` 在 `search_mode` 下不再二次按 `search_q` 或 `filter_kind` 过滤（名称大小写、类型、大小/日期区间、隐藏规则均在生产端 `TsApplyPage` 过滤完成），派生缓存键在 `search_mode` 下追加名称数组长度与 `ts_seq`/`ts_hits`/`ts_pages`（见 §1.11），流式追加命中时的瞬态派生不会被完成态同键命中；派生循环对命中行仍按同一名称/类型/隐藏规则幂等再过滤（生产端 `TsApplyPage` 已按相同规则过滤，结果集不变）；`d_size<0` 行大小显示 `--` 且 `win_meta_ok=false`，不强制改写成真实 0 大小语义。搜索结果支持排序、扩窗、多选、`SelectResults` 与预览路由（`SelectItem`/`PreviewRun` 按行完整 `path` 读预览）；`OpenItem` 在 `search_mode` 下对目录 `NavTo` 直达、对文件 `NavTo(parent_of(path))` 并退出结果态；真实根变更 `NavTo`/`ResetDirectory` 废弃搜索。`EnrichChunk` 在 `search_mode` 直接返回不触碰搜索数组。
- **递归筛选边界与单位**（筛选条 `.ts_smin/.ts_smax/.ts_dfrom/.ts_dto` 输入 + `SetTsFilter`/`ApplyTsFilters`）：
  - 名称子串遵循 `match_case`；类型 `filter_kind`（`SetKind` 在 `search_mode` 重启流式查询）；大小区间 `ts_smin`/`ts_smax` 为**字节（B）非负整数闭区间** `[min,max]`（空串=不限，非负整数经 `ts_parse_bound` 解析，上限 14 位）；修改日期 `ts_dfrom`/`ts_dto` 为 **`YYYY-MM-DD`** 字符串，按 UTC 当日 `00:00:00` 至 `23:59:59` 对应 epoch **秒闭区间**（`ts_ymd_day` 校验真实日历含闰年，日末加 `86399` 秒，空串=不限）。
  - 大小区间与日期区间只约束普通文件：启用任一区间时目录项不命中（避免目录大小语义歧义）；区间上下限倒置时结果自然为空集并置 `ts_filter_note` 明示「匹配为空集」；非法数字或日期格式不纳入区间并在 `ts_filter_note` 明示格式要求。不可读属性（`sz<0`/`mt<0`）在对应区间激活时不命中，递增 `ts_attr_miss` 与 `ts_skipped`（不当作 0）；对应区间未激活时仍可按名称命中且大小保留负值显示 `--`。拒读目录页（`ok=false` 非根层）计入 `ts_err_dirs` 与 `ts_skipped`，跳过该目录继续其余待扫队列；根目录不可读（首页 `off==0` 且 `dir==ts_root`）以 `stop_reason="root_denied"` 停止并标注根目录不可读。
- **上限作用于生产端与进度/停止原因**：扫描路径上限 **60000**（每次派发页 `limit` 先钳为 `60000 - ts_scanned` 剩余预算，不足 1 直接停止，后端不会多返回）与命中上限 **2000**（`TsApplyPage` 内层循环每迭代前先查 `ts_scanned>=60000` 或 `ts_hits>=2000`，达 2000 命中即停不再收集，达上限后不再把 `djoin` 新子目录入队）。`ts_skipped` = 拒读失败目录数 + 因激活区间属性不可读跳过项数。`TsFinish` 清空 `ts_dirs`、复位游标并递增 `ts_queue_released`，`d_total=d_real_total=ts_hits`、`d_trunc` 在 `hit_cap`/`scan_cap` 为 `true`，停止原因存 `ts_strs[2]`（快照键 `ts_stop`）∈ `done`/`hit_cap`/`scan_cap`/`cancelled`/`root_denied`（另退出/范围切换时 `SearchAbortCurrent` 可写 `nav`/`scope`/`exit` 等原因）；`search_label` 始终含「已扫描 S · 命中 H · 跳过 K」，上限文案分别含「扫描达 60000 条上限」「达 2000 命中上限」，另有拒读目录数附注与 `ts_filter_note`；`item_count_str` 同步为 `search_label`。上限或取消后 `SearchStep` 因 `ts_state!="running"` 零派发。
- **世代取消、在途返回与资源释放分别记账**：
  - 全局单调 `ts_gen` 单调递增不复用；每次 `RunTreeSearch` 新代际令 `ts_seq=ts_gen`，`SearchCancel` 先把 `ts_gen`/`ts_seq` 递增后再 `TsFinish("cancelled")`，`SearchAbortCurrent`（由 `ScopeToggle`、`RunTreeSearch` supersede、`ExitTreeSearch` 等调用）同样递增 `ts_gen`/`ts_seq` 并递增失效计数 `ts_nums[27]`（快照 `ts_inv`）及清当前 `panel_id` 的会话槽 `TsClearSessionFor`；真实目录变更 `NavTo`/`ResetDirectory` 令 `search_mode=false` 并递增 `dir_load_seq`，由 `SearchEnsureSide`/`SearchStep` 守卫把旧查询置 `cancelled` 停止派发。
  - `TsApplyPage` 守卫条件（全部同时满足才落盘）：`ts_strs[1]=="running"`、`tok==ts_nums[1]`（`ts_seq`）、`pid==panel_id`、`pid==ts_strs[0]`（`ts_pid`）、`dir_p==ts_strs[5]`（`ts_cur_dir`）、`off==ts_nums[3]`（`ts_cur_off`）、`ts_nums[4]==dir_load_seq`、`search_mode==true`；任一不符只执行 `ts_nums[20]+1`（快照 `ts_stale_drop`）并 `return`（零 `d_*`、零计数、零标签、零游标写入，`ts_nums[21]`/`ts_stale_writes` 恒 `0`）。合法包才递增 `ts_pages`（`ts_nums[11]`）、更新 `ts_last_write_tok`（`ts_nums[22]`）与进度/数组。
  - 计数分离：派发页数 `ts_disp`（`ts_nums[18]`）与最近派发 token `ts_last_disp_tok`（`ts_nums[19]`）；物理在途调用数 `ts_inflight`（`ts_nums[23]`，调用前 `+1`、`.wait` 返回后立即 `-1`）与在途返回累计 `ts_inflight_ret`（`ts_nums[24]`）；待扫队列释放累计 `ts_q_rel`（`ts_nums[26]`，`SearchAbortCurrent` 在 `running` 时清队列计 1，正常/取消完成 `TsFinish` 清队列计 1）。取消后旧 token 迟到包 `ts_stale_drop` 按包数增加、`ts_scanned`/`ts_hits`/`d_path` 完全不变，后续 `SearchStep` 的 `ts_inflight_ret` 不再增加。
- **取消、退出、切侧与关闭面板的不同语义**：
  - 取消搜索（`SearchCancel` / 筛选条「取消搜索」钮）：停止遍历、代际作废、释放队列，置 `ts_state="cancelled"`、`ts_stop_reason="cancelled"`，**保留** `search_mode=true` 与已命中部分结果供查看/选用/交给另一面板。
  - 退出搜索（`ExitTreeSearch` / 结果态 `SetSearch("")` 等）：`SearchAbortCurrent("exit")` 递增代际作废在途包（若原 `running` 则 `ts_state` 转 `cancelled`、否则置 `idle`），并由 `TsRestoreOrigSnap()` 从 `ts_strs[6]` 的 JSON 恢复进入搜索前 `TsSaveOrigSnap()` 保存的原根 `d_*` 9 平行数组、`d_total`/`d_real_total` 与排序标志——搜索期间 `current_path` 始终未离开原根，因此无需 `NavTo` 重读盘即回到原根真实快照（`search_mode=false`、`search_origin=""`、`search_label=""`、`search_q=""`）。
  - 切活动侧（`FocusPaneLeft`/`FocusPaneRight` 后由搜索入口或只读诊断快照 `Scen016Snap` 调 `SearchEnsureSide`）：会话快照按不可变 `panel_id` 存入两个独立槽位（槽 1 `ts_strs[13]`=pid、`[14]`=JSON 快照、`[15]`=state；槽 2 `ts_strs[16..18]`；快照为 33 项 `parts` 数组 `json.stringify`，含 `json.stringify(.ts_dirs)`、代际、游标、区间、计数、时间与 `search_mode`），不受 `l_*`/`r_*` 交换镜像块错位影响。`SearchEnsureSide` 顺序严格为：若 `ts_strs[0] != panel_id` 先 `TsSaveSession()` 保存换出侧会话，再 `TsPruneClosed()`，再 `TsLoadSession()` 载入目标 `panel_id` 会话（空槽重置 `ts_state="idle"` 与计数游标，结果行数组由切侧 `l_d_*`/`r_d_*` 镜像同步），最后对当前工作会话做 `dir_load_seq`/`search_mode` 一致性守卫（不符才置 `cancelled` 清队列）。切出侧搜索暂停推进且代际/队列/进度完整保留，切回后 `ts_seq` 不变并恢复 `running` 继续步进；另一侧浏览 `NavTo` 与过滤互不污染。收起双面板（`ToggleDualPane` 使 `dual_on=false`）后，`TsPruneClosed()` 在 `SearchEnsureSide` 内清除 `pid != panel_id` 的槽位，若槽内状态为 `running` 则递增 `ts_nums[28]`（快照 `ts_close_cancel`），并递增 `ts_gen`（`ts_nums[0]`）与 `ts_inv`（`ts_nums[27]`）废弃代际；存活侧搜索与所有后台写任务不受影响。
  - 独立条件定时器与宿主定时器门 `SyncTimerGate`：`timer` 块含 `SearchStep`（80ms，`ts_strs[1]=="running"`）与 `JobStep`（80ms，`job_state` ∈ `queued/running/cancelling`）两行（`Tick` 基线定时器由编译器保留），由宿主按帧求值 `when` 并派发（宿主循环唤醒周期由 `AUTO_UI_TICK_INTERVAL_MS` 控制，`http_work` 在途时宿主暂停派发定时器）。`SyncTimerGate` 仅当 `ts_strs[1]=="running"`、`preview_dir_state=="running"`、`load_active && !load_paused && load_error==""`、`job_state` ∈ `queued/running/cancelling` 或 `ts_bools[4]` 或 `x_active` 任一为真时置 `.running=true`，全部结束后恢复 `false`，使基线 `Tick` 定时器在无后台任务时自动停表。
- 收藏夹：工具栏星标 + 右键「收藏此目录」；侧栏收藏组；storage `0x1E/0x1F` 编码持久化 + Init 解码。
- 自然排序：natural_key（数字段 6 位定宽）缓存在快照（`d_nkey`）。

## 1.10 VM 指令预算（PLAN-004 发现，架构级）

- **每 handler 调用链 10M 指令硬上限**——超限中止且回滚（事务性）。
  AddrGo→NavTo→快照+派发在 9k 目录实测超限（"3k-10k 离散墙"的最终
  解释——PLAN-001 记录的记录对象墙实为本预算墙）。
- 对策：**预算拆链**——NavTo/RunTreeSearch 只建快照并置
  pending_refresh；Tick 下一拍独立预算执行 RefreshView；重计算
  （natural_key 等）缓存在快照数组。
- **自适应内联（PLAN-005 / SD-0051；目录导航已被 PLAN-014 §1.11 替代，子树搜索/演示快照仍沿用）**：拆链的固定 0~250ms Tick 等待是
  用户实测导航卡顿主因。`d_total ≤ INLINE_CAP(4000)` 时 NavTo/搜索尾部
  内联 `RefreshView()`（零 Tick 延迟；预算墙实测 ~9k 链才触发，4000 内
  联合链 ≥2x 余量），仅超大目录（>4000）保留 pending_refresh 保险。
  分臂验收 = `last_snapshot_ms` 延迟哨兵（VM 臂延迟分支置 -77；
  RefreshView 不重写该字段 → 单次观测可判定）。PLAN-005 执行内发现
  （框架侧债）：VM 轨 handler 对新增 model 字段的写入不可经 state 桥
  观测（fixture 写可见、handler 写不落）——原设计 last_nav_ms 全程
  计时仪器因此退役。

## 1.11 大目录增量枚举、派生缓存与可见区媒体（PLAN-014 SD-01/SD-02）

- **宿主接口与契约（`src/back/api.at` / `src/back/api.ts`，原 `impl_list`/`fs_list`/`DirListing` 原样保留给旧调用方）**：
  - `POST /api/fs/first-batch`（首包主用）：`fs_first_batch(path, req_seq, meta_limit) -> FirstBatch`。`FirstBatch` 字段按声明序：`ok`、`path`（后端 `fs.canonical` 规范化目录身份）、`req_seq`、`total`（全名表总数）、`meta_count`（本次实际返回的首页属性项数）、`error_kind`、`names_json`（`fs.read_dir` 原生全局字典序全名表 JSON 数组原样串，含 dot 名）、`sizes_json`/`mtimes_json`/`isdirs_json`（首页三列 JSON，长度 `meta_count`）。后端一次 `fs.read_dir` + 一次三列属性循环（`meta_limit` 后端钳 `1..700`），单次路由同包返回全名表与首窗属性，后端无模块级 `var`、无句柄表。
  - `POST /api/fs/names-all`：`fs_names_all(path, req_seq) -> DirNamesAll`（`ok/path/req_seq/total/error_kind/names_json`），后端零 `.at` 逐条循环返回全名表，保留供只读全名或调试方使用。
  - `POST /api/fs/meta-page`：`fs_meta_page(path, cursor, limit, req_seq, batch) -> MetaPage`（`ok/path/req_seq/batch/cursor/next_cursor/total/done/error_kind` 与 `sizes_json/mtimes_json/isdirs_json`），顺序区间补齐页，`limit` 钳 `1..700`（实测独立 3 列路由 `limit=700` 稳定过后端 1M 步预算、`limit=1000` 超 1M 步）。
  - `POST /api/fs/dir-size-page`：`fs_dir_size_page(path, req_seq, scan_seq, panel_id) -> DirSizePage`（`ok/req_seq/scan_seq/panel_id/files/bytes/err_kind/dirs_join/link_dirs/file_errs/trunc`）。PLAN-015 按需目录大小单层步进端点：只枚举一个目录当前层（最多处理 1500 项，超出置 `trunc=true`），不递归、不跟随目录符号链接/联接点（仅 canonical 非空且与词法路径不等才判链接跳过，canonical 失败的目录按读取失败返回 `ok=false`），`dirs_join` 为 `\u001e` 分隔的非链接子目录路径串。详见 §1.8 SD-02。
  - `src/back/api.ts` 同步提供 `FirstBatch`、`DirNamesAll`、`MetaPage`、`DirSizePage` 接口与 `fs_first_batch`、`fs_names_all`、`fs_meta_page`、`fs_dir_size_page` 函数（POST JSON 字段/参数名与 `api.at` 一致）；原 `fs_list`/`DirListing` 等导出不变。
  - **宿主选型与预算依据**：checked `av_backend` 单路由预算 1M `InstrSteps` / 2s wall / 8MiB 槽字节；带 10k 全名表 `names_json` 大字符串的 `FirstBatch` 返回在 `meta_limit=520/600/700` 实测超后端步数预算（HTTP 500，前端 `.wait` 会抛出），`meta_limit=480` 稳定通过。宿主每次 handler 提交都会执行一次 `session.package_view` 建帧并在 UI 线程发布（单帧外部墙钟在重负载机器上约 1–2.5s）；`resume_parked_event` 在多实例并发 park 且段间夹大列表操作时恢复慢。因此非 VM 车道采取：(a) 首包合并为 `NavTo` **根 handler 内联单次 `.wait`**（前端 `meta_limit=480`）；(b) 非 VM `Tick` **纯同步零 `.wait`**；(c) 初始有界窗口 `render_cap=12`、`render_step=12`；(d) 平行占位三列数组在 `NavTo` 内按 `total_n` 用局部列表收集 `-1` 后一次赋值预填（长度为 `total_n`；PLAN-015 起由模型字段逐次 `.push` 改为局部列表一次赋值，避免逐次模型字段方法调用开销且不解析 120KB 常量 JSON 字面量）；(e) 派生缓存命中零过滤/排序循环；(f) 非 VM 自动定时 `Tick` 用 `running` 门控按需启用、末片完成自动停表，避免常驻后台帧风暴（见下）。
- **前端推进、暂停与按面板隔离（非 VM ACE 轨）**：
  - **非 VM 自动定时器 `running` 按需门控（非恒定关闭）**：包模型含 `var running bool`（初值 `false`），宿主 legacy `.Tick` + `var interval int = 250` 定时器把 `timer_enabled` 绑定到 `self.running`，定时周期 250ms（外层桌面 `BridgeTick` 轮询周期由 `AUTO_UI_TICK_INTERVAL_MS` 环境变量给定，默认测试会话设 `600000` 使手动 `Tick` 测试序列完全确定）。非 VM `NavTo` 首批提交成功时写 `.running = .load_active` 自动启用根定时器后台推进 `Tick`；`Tick` 在加载中维持 `.running = (.load_active && !.load_paused)`，末片使 `load_active=false` 后自动停表；`SetLoadPaused(paused)` 写 `.running = (.load_active && !.load_paused)` 实现暂停停表、恢复续表。`EnrichChunk` 在 `.wait` 挂起期间临时置 `.running=false` 防挂起期定时重入，并在过期丢弃返回与正常结束时都恢复 `.running = (.load_active && !.load_paused)`。测量消息 `BenchDerive` 在测量循环前置 `.running=false` 防定时帧干扰。
  - 非 VM `NavTo` **根 handler 内联单次 `.wait`**（非 VM `NavTo` 恰好 1 个 `.wait`）：
    1. 递增 `req_seq`（令牌 `nav_tok`）、调 `ResetDirectory`、`load_active=true`、`load_paused=false`、`load_cursor=0`、`d_total=0`、`d_real_total=0`、`meta_ready=0`、`meta_cursor=0`、置 `booted=true`、`back_fs=true`、`render_cap=12`，维护历史与面包屑（非 VM 分支不受 `back_fs` 初始 false 拒绝）。
    2. 单次 `.wait` 调 `fs_first_batch(lp_path, lp_tok, 480).wait`；返回先核 `lp_tok != .req_seq || nav_pid != .panel_id`（`req_seq` 与 `panel_id` 双守卫，防左右面板各自恢复 `req_seq` 造成跨面板同令牌误配），过期只增 `stale_dropped_total` 并丢弃、不写数据。失败（`!fb.ok`）经 `batch_err_fields` 写 `load_error*`/`list_phase="error"`/`load_active=false`/`running=false` 与 error toast 后调一次 `RefreshView`（不伪装空目录）。
    3. 成功：`fb.names_json` 原生 `json.parse` 整列赋给 `.d_name`（全量名称一次到位，含 dot，字典序）；`d_size`/`d_mtime`/`d_isdir` 在 `d_name` 清空后按 `total_n` 循环 `push` `-1`/`-1`/`false` 精确预填（`d_name` 已重新赋 `nl`，循环前长度为 0），再对前 `meta_count`（`min(480,total)`）项原地写回真实三列并置 `meta_cursor=meta_ready=meta_count`、`meta_seq=1`、`meta_calls+1`。
    4. 首批发布计数 `b0` = **覆盖前 120 个非 dot 名称的前缀长度**（在 `nl` 上前缀扫描 `starts_with(".")` 计数至 120 或上限 4000，若 `bi0>0` 则 `b0=bi0`）。在 PLAN-011 A 语料中 dot 目录前缀最多 334 项（10k），前 120 个非隐藏项所在原始下标均 `<454<480`，因此前 12 行窗口下标全部落在首包已补齐的 `480` 项属性内：`RefreshView` 后窗口行 `size_str` 非 `--`、`win_meta_ok=true`，`NavTo` 一次提交即写 `ms_first_row`、`ms_first_meta`，且 `view_total>0` 首屏立即可见。`load_active=(b0<total)`（5 个 A 语料 `b0` 均小于 `total`，故首批提交时 `load_active=true`、`ms_enum_done=-1`，证明首批可见早于受控慢枚举完成）；`.running = .load_active`（首批后启用定时器自然推进）。
  - **计数分层与 `Tick` 非 VM 纯同步（非 VM 加载推进分支 0 `.wait`、不调 `RefreshView`）**：`d_name` 持有全量名称；`d_real_total` 是后端最终总数；`d_total` 是已发布给派生层的项数；`meta_ready` 是属性已补齐游标（可与 `d_total` 不同步）；`view_total` 是 `RefreshView` 派生的当前匹配行数（与 `view_indices` 长度一致，`Tick` 不再强改 `view_total`）。`Tick` 在 `load_active && !load_paused && load_error==""` 时先核 `load_cursor == d_total`：不一致写通用 `read` 错误（详情含「通用」）、`list_phase="error"`、`load_active=false`、`running=false` 并调一次 `RefreshView`；一致则推进 `d_total = min(d_total+2000, d_real_total)`、`load_cursor=nkey_cursor=d_total`、`load_batch+1`、`.running = (.load_active && !.load_paused)`，末片置 `load_active=false`（随之 `.running=false` 停表）并（若 `<0`）写 `ms_enum_done = Time.now_ms() - nav_t0`，更新 `item_count_str`（`已加载 X/Y 项`）、`SyncListPhase` 与当前侧少量标量，不调 `RefreshView`（派生视图由 `SelectResults` 脏守卫或下次刷新按需更新）。`d_name` 全量已在 `NavTo` 一次 `enum_calls=1` 获取，因此推进 `d_total` 或 `EnrichChunk` 都**零新增目录枚举**（`enum_calls` 不变）。`SetLoadPaused(paused)` 改 `load_paused` 并写 `.running = (.load_active && !.load_paused)`，暂停期间 `Tick`/`EnrichChunk` 均不推进、定时器停表。
  - **`EnrichChunk(meta_limit int)`（预热的显式根消息）**：
    - 守卫：`Env.track()!="vm"`，且 `!pump_busy && !load_paused && load_error==""`，且 `load_active || meta_cursor < d_real_total`（否则直接返回不改状态）。入口置 `pump_busy=true`、`running=false`、`pump_t0`。
    - 若 `load_active`：先同步完成名称发布（`d_total=load_cursor=nkey_cursor=d_real_total`、`load_active=false`、若 `ms_enum_done<0` 写 `ms_enum_done`），零 `.wait`。
    - 仅当 `meta_limit>0 && meta_cursor < d_real_total` 时（`meta_limit` 本地钳 `≤700`）做一次 `fs_meta_page(m_path, m_cur, lim_e, m_tok, m_seq).wait`：若 `m_tok != req_seq || m_pid != panel_id`（`EnrichChunk` 入口捕获局部 `m_pid = .panel_id`，双守卫）只增 `stale_dropped_total`、恢复 `.running = (.load_active && !.load_paused)` 并释放 `pump_busy` 返回；`mp.ok` 时把一页三列原地写回 `d_size`/`d_mtime`/`d_isdir` 并推进 `meta_cursor=meta_ready=m_cur+nwr`、`meta_calls+1`（`nwr` 取三列解析长度、`limit` 与剩余总数的最小值）。`meta_limit==0` 时不发 HTTP、不挂起，走纯同步完成名称发布路径。`!mp.ok` 时不写回也不伪造推进 `meta_cursor`/`meta_ready`。
    - 尾部**不调用 `RefreshView()`**：只按当前 `view_indices` 物化 `min(render_cap, view_indices.len())` 行窗口写回 `files_view`（行字段同 `RefreshView` 窗口），因此 `sort_runs`/`filter_runs`/`view_indices` 不因单页属性补齐而全表重跑；若 `ms_first_row`/`ms_first_meta` 仍 `<0` 且窗口满足条件则补写。更新 `item_count_str`（`meta_ready < d_total` 时显示「属性补齐中 m/n」进度）与 `SyncListPhase`、当前侧标量与 `files_view` 镜像。每次执行 `.meta_seq+1`（供完成等待的唯一标志），最后 `.pump_busy=false` 并恢复 `.running = (.load_active && !.load_paused)`。`item_count_str` 基于 `d_total`/`d_real_total`（`meta_ready < d_total` 时附「· 属性补齐中 meta_ready/d_total」），不显示旧 `view_total`。
  - VM 轨（`Env.track()=="vm"`）：保留 `NavTo` 同步 `fs.read_dir` 首拍物化与 `Tick` `vm_names_buf` ≤300/批物化。
- **派生缓存与排序/过滤不变式**：
  - 派生缓存键 `ck` = `panel_id | current_path | dir_load_seq | sort_col | sort_dir | show_hidden(1/0) | match_case(1/0) | lower(search_q) | filter_kind | search_mode(1/0) | meta_tag | dtot_key | d_name.len()`，且 `search_mode` 下再追加 `| ts_seq | ts_hits | ts_pages`（PLAN-016：`d_total` 先于名称数组同步的瞬态派生不再被完成态同键命中），其中 `meta_tag` 为 `M1`（`meta_ready >= d_total`）或 `M0`，`dtot_key` 在 `load_active` 时为 `"loading"`、完成后为最终 `d_total` 十进制串。选择集 `sel_paths` 与窗口 `render_cap` 不进缓存键，因此扩窗（`GrowRender`）与勾选（`ToggleSel`）命中缓存。
  - 派生缓存 `dc_*` 最多 16 项，达到 16 项时整组重置再写入。命中分支 `json.parse` 缓存下标串恢复 `view_indices` 与计数/汇总/8 项筛选行计数，不跑过滤/排序循环（`filter_runs`/`sort_runs` 增量 0，`derive_cache_hits+1`）。每次 `RefreshView` 物化 `min(render_cap, kept, view_indices.len())` 行窗口（`size<0` 展示 `--` 且 `win_meta_ok=false`，`size>=0` 用 `format_size`；`is_hidden` 由行名 `starts_with(".")` 现算）。
  - `RefreshView` 过滤（仅缓存未命中）：`filter_kind=="全部"`（`fk==0`）极简分支只做隐藏/`search_q` 判断、`idxs.push(i)` 与目录计数；其他 `fk` 走整数种类码 `kc`（`.txt` 与非目录快路径，其余 `filter_group(type_label(ext_of(nm), false))` 映射）并累加 8 类计数与文件字节合计（`total_bytes` 在 `fk!=0` 分支累计，`fk==0` 极简分支不累计字节合计、保持轻量过滤——如实记录的设计取舍）。
  - 排序规则：目录恒先。`sort_col=="name" && (lex_sorted || name_sorted)` 时按全局有序快照下标做目录优先两遍线性扫描（`sort_runs` 不增）；回退 name/type 用 `sort_indices`（`sort_runs+1`）；size/date 缓存未命中优先尝试**有界计数排序快路径**（`packed_dir_size_sort`，`fs_util.at`）：当匹配项数 `kept ≤ 60000` 且全部非负键 `km ≤ 510` 时，按「目录组在前（目录组桶段在前，升降序皆然）+ 组内键偏移（asc 原值升序、desc 反转偏移；`kv<0` 映射哨兵槽位与原 `2147483647` 在升/降序中的相对位置一致）」映射到 1024 个桶，仅做 1 趟直方图计数 + 1024 槽前缀和 + 1 趟按输入升序散射写回原下标，散射输入为已按原下标升序排列的匹配序列，故平局严格保持原相对顺序且无需排序后分区循环；若键越界（如大文件/epoch mtime）或规模超限立即回退原稳定归并 `sort_int_asc`/`sort_int_desc`（平局保持原相对顺序，`kv<0` 映射 `2147483647`）+ 目录优先稳定分区。两条路径均计 `sort_runs+1`，输出顺序严格等价（已在含并列与 `<0` 的 10k 分布上对 asc/desc 验证零差异）。元数据补齐后（如 500 项 `meta_ready==500`）大小/日期全序与完整语料排序一致（含目录优先与稳定 tie 序），焦点路径 `scroll_anchor_path` 跨排序保持（窗口内恢复 `selected_id`，窗口外保留锚点路径）。窗口行的 `file_ext`/`type_name`/`is_hidden` 由名称/`d_isdir` 现算，`d_ext`/`d_type`/`d_nkey` 大数组在普通目录补齐流中不维护内容、`d_path` 普通目录模式不维护内容（非 `search_mode` 展示行 `path` 由窗口按 `current_path` 前缀现算，`search_mode` 搜索流式快照 `d_path` 由生产端写满全量命中路径且窗口/全选直接取 `d_path[ix]`，`SelectResults` 同样按 `current_path` 前缀 + `d_name[ix]` 生成全量匹配路径）。注意 >480 未补齐属性项的 `d_isdir` 暂为占位 `false`，不仅影响 `size_str`（`--`）与目录图标，也会影响种类过滤（`filter_kind` 的目录/文件夹分类）与目录优先排序中的目录归属；经 `EnrichChunk` 补齐属性后需触发派生刷新（如 `RefreshView` 或条件变化）才按真实 `is_dir` 重分类。
  - **字典序与暂态如实声明**：名称来自 `fs.read_dir` 原生字典序，name 快路径给出**字典序目录优先**结果（非严格数字段自然序，记入差距/债项）。`d_name` 虽在 `NavTo` 一次含全量名称，但在某下标未被 `fs_first_batch`/`EnrichChunk` 属性页覆盖前，其 `size_str` 为 `"--"`、展示 `is_dir` 暂为占位 `false`；未触发后续 `EnrichChunk(meta_limit>0)` 时不会自动后台补齐全部万级属性（有意的宿主预算取舍，记入报告与 AutoOS 债务台账）。加载期间 `SelectAll`/`SelectResults`/`HeaderSelToggle` 只要 `load_active` 为真即拒绝全选（不豁免搜索态，`sel_count` 不变）并给出含已加载数/最终总数的提示 toast；`RefreshView` 公共段同步维护 `view_d_total`/`view_load_active` 快照，`SelectResults` 在完成后若检测到 `view_query`/`view_kind`/`view_hidden`/`view_case` 或 `view_d_total != d_total`/`view_load_active != load_active` 任一脏标志，先 `ResetSelection()` + `RefreshView()` 再判 `view_total > 5000` 上限（拒绝并提示「超过 5000 项」，不静默部分全选旧 120 行窗口），上限内按最新 `view_indices` 全部匹配下标生成路径全选（排除隐藏与未匹配项，500 项传输上限独立不变）。
  - `RefreshView`/`NavTo` 尾部只镜像当前侧 `l_*`/`r_*` 标量、小列表与 `files_view`（不每拍镜像 9 个万级 `d_*` 大列表；`FocusPaneLeft`/`FocusPaneRight` 面板切换块仍完整保存/恢复 `d_*` 工作数组，并把 `req_seq`/`panel_id` 等按槽独立保存在 `l_*`/`r_*`）。
- **缩略图/媒体调度边界**：`thumb_q` 由 `schedule_thumb_queue(t_cand, prev, 120)` 按当前窗口 `render_cap` 内 `r_ty=="图像"`（非目录）候选路径重算（去重、≤120、导航或窗口变化自动替换旧目录项）。`image.thumb` 解码仅 VM 轨窗口内执行，ACE 轨 `thumb_src` 空串回落 `FileIcon`。
- **计时与 AC-04 口径**：`last_derive_ms` 为 `RefreshView` 进程内墙钟（从 `RefreshView` 入口 `t0` 到窗口物化结束 `t_end` 的差，不含其后 `SyncListPhase`/`PANE_SYNC` 尾部镜像）；`ms_first_row`/`ms_first_meta` 为 `NavTo` `nav_t0` 到首个非空窗口物化、首个窗口全部行 `size>=0` 物化的进程内耗时（-1 未达）；`ms_enum_done` 为名称发布完成时刻与 `nav_t0` 差。AC-04 分列**冷/热 p50/p95**（最近秩 `ceil(p*n)`，1 基，Python 计算），由预热的专用测量消息 **`BenchDerive(spec str)`**（产品 UI 不调用，测试每例发 1 条 `spec = "<目标目录posix路径>;<group>:<nc>:<nh>:<w>"`，`group ∈ sort/hidden/filter/first`）在进程内执行：
  - `pth != "-"` 时先执行一次真实 `.NavTo(pth)`（把真实 `ms_first_row`/`ms_first_meta` 存入 `flow_i8`/`flow_i9`）；随后把 `d_total = load_cursor = d_real_total`、`load_active=false`、`running=false`（在**全量已发布计数 `d_total == n`** 上测量，不是只测首批前缀），`search_q=""`，按 `group` 固定键：`sort` 设 `sort_col="size", sort_dir="asc"`；`first` 设 `name/asc`；`hidden` 设 `name/asc` 且 `show_hidden=true`；`filter` 设 `name/asc` 且 `search_q="file-0"`。
  - **冷序列** `nc` 次：每次把 6 个平行缓存数组（`dc_keys`/`dc_idx_json`/`dc_counts`/`dc_tsize`/`dc_fsum`/`dc_fcounts`）**整组同步清空**再调用真实 `.RefreshView()`，把每次 `.last_derive_ms` 追加进 `cold_l`（整组同步清空避免只清 `dc_keys` 导致热命中按 `hit_k` 读到错位旧槽位）；累计缓存命中增量写入 `flow_i4`（测试强断言 `flow_i4 == 0`，证明全部冷样本未命中缓存）。冷循环结束后记录当时 `view_total` 到 `flow_i11`。
  - **预热与热序列**：先做 `w` 次不计入样本的 `.RefreshView()`（`flow_i3` 记录 `w`），随后热循环 `nh` 次调用 `.RefreshView()`（键与固定条件均不变 → 命中派生缓存）并把每次 `.last_derive_ms` 追加进 `hot_l`；热循环命中增量写 `flow_i6`（测试强断言 `flow_i6 == nh`，证明每次热样本均为缓存命中）。循环结束后记录最终 `view_total`（`flow_i5`）与 `meta_ready`（`flow_i7`）。测试强断言 `flow_i5 == flow_i11` 且二者等于 Python 按 manifest 计算的当前过滤/隐藏条件下预期全量匹配数（直接证明热缓存命中恢复的是完整冷派生索引集，不是错位旧槽位的 120 行子集）。
  - `diag_str1` 写 `{ cold_ms, hot_ms }` 紧凑 JSON，`.diag_seq+1`；测试 `run_scen` 等待一次 `diag_seq` 提交后用一次 `autoui_state` 读回全部原始数组与检查点，用最近秩 `ceil(p*n)` 计算 p50/p95。`targets_met` 记录 `cold_p50_le_target`/`cold_p95_le_target`/`hot_p50_le_target`/`hot_p95_le_target`（`first` 组另加 `nav_ms_first_meta_internal_le_target`）布尔值，`all_targets_met` 为其合取；**未达项明确记 `false` 绝不标为通过**，并记录 `gap_ms`（p50/p95 减目标）与 A 基线对照。样本数 `nc`/`nh` 以 Python 测试方法字面量写死（不依赖体外标定文件），按每组实测在严格 ≤10.000s 每例预算与根 handler 60M `InstrSteps` 预算内选定并逐组披露：A 的外部规程为 n=20、外部点击到截图帧观察上界（含宿主提交/截图轮询），而本计划冷 size 排序在全量 5000/10000 上每次 AV 归并排序进程内即需秒级 CPU、且单次 `RefreshView` 在万级列表上的指令步开销使单根 handler 内循环次数受限，因此冷样本 `nc` 较小（报告逐组给出实测 `nc`/`nh` 并说明差异），热缓存命中样本 `nh` 更大；A 的 500 外部基线与 10000 不可达记录同时列出对照。
- **测试观测与驱动**：`autoui_state` 只回标量（毫秒级 RPC，不触发新帧）；`DiagDump(which)`（`names`/`indices`/`sel`/`thumb`/`files`/`conv`/`all`）把内存列表原生 `json.stringify` 到 `diag_str1`（`conv` 为 `{indices,names}`，`all` 为 `{names,files,thumb,sel}`）并递增 `diag_seq`。测试会话将子 ACE 窗口进程 CPU 亲和性固定到 4 个逻辑 vCPU（默认掩码 `0xF0` 即逻辑处理器 4–7，环境变量 `PLAN014_CPU_AFFINITY_MASK` 可覆盖；降低本 VMware 客户机跨 vCPU 调度颠簸，仅作用于本测试子进程调度位置，不改时钟、预算或样本规模），默认固定 `WGPU_BACKEND=vulkan`、`AUTO_UI_TICK_INTERVAL_MS=600000`（外层 `BridgeTick` 轮询周期被拉大，后台定时器轮询不触发，保证手动 `Tick` 序列确定性）；自然定时器专项测试单独用 `tick_ms="60"` 创建会话验证 `running` 门控下真实后台定时推进与完成自动停表，发消息前后由测试预算门计时；`shared.state` 只在整帧提交后原子更新，测试完成谓词只用该消息独有改变的标量（如 `diag_seq`、`req_seq`、`refresh_seq`）。
  - **测试专用场景/测量 handler（产品 UI 不调用，均纳入体外 `--prepare` 懒缓存预热）**：本宿主非 VM `uses_http` 每次 handler 提交都执行 `session.package_view` 并发布一帧，在外部 CPU 满载环境下单帧外部墙钟约 1.5–4s、单窗口启动到首帧标量约 2.5–4s、进程清理约 0.4–0.8s；若每个场景发 3–5 条外部消息产生 3–5 帧提交，会普遍突破测试纪律「每例含 setup/子进程/断言/清理总墙钟 ≤10.000s」硬门。因此多步功能场景由一组**直线型小场景消息 `Scen*(str)`** 在**单次 handler 调用（单帧提交）**内顺序调用真实生产 handler（各 handler 代码原样执行、模型状态在同一事务内传递），把中间标量检查点写入普通标量槽 `flow_i1..16`/`flow_b1..4`/`flow_s1..6`（不使用大 map 字面量，保证懒单元编译批次远小于 8MiB 落盘预算），末尾递增 `diag_seq` 并（在需要列表对账时）写一次 `diag_str1` 列表 JSON。测试发 1 条场景消息后用零帧 `autoui_state` 一次读回全部检查点与列表。`Scen*` 不修改生产 handler 代码，主要串调生产 handler（部分用例另含明确标量推进或异常注入，如 `ScenLoad` 在名称已全量入 `d_name` 后直接写 `d_total`/`ms_enum_done` 完成计数发布，`ScenCursorErr` 注入 `load_cursor=999999` 异常游标，均非产品 UI 入口）；并发注入两条外部挂起 `NavTo`（多实例同时 `.wait`）实测第 2 条挂起事件超过 11s 不结算（宿主多实例并发 park 限制），故 A→B→A / 反复切换 / 最新导航生效等跨目录序列采用 `ScenSwitch3`/`ScenThumbSwitch` 内**顺序调用真实 `NavTo`** 在独立前缀中小语料（800/600/500 项）联验；「旧回包丢弃」`lp_tok != req_seq`（`stale_dropped_total`）令牌守卫代码已核对，外部并发双挂起触发的竞态时序列为已知验证缺口记入报告与 AutoOS 债务台账，不伪称已测并发乱序到达。
  - **测试覆盖与语料对应关系**：500/5000/8000/8001/10000 五规模全名表无缺失/无重复/无截断、10000 末项检索选择与首屏含元数据用真实 A 语料；暂停恢复推进用 5000 大目录语料（每步 `+2000` 计数推进；500/5000/8000/8001/10000 五规模全名可达性由五规模专项用例覆盖）；`SelectAll` 排除未匹配在 500 语料（匹配数 > 12 窗口行且 ≤200，证明面向全量匹配索引而非仅当前窗口）与 10000 加载中全选拒绝、`view_total>5000` 上限拒绝分支分别验证（上限拒绝为已披露的标量注入边界测试：注入 `view_total=5001` 并保持 `view_d_total=0`、`view_load_active=false` 与当前未加载模型的 `d_total=0`/`load_active=false` 一致，使脏视图守卫不误触发重算覆盖注入值，直接验证 `SelectResults` 的 `view_total>5000` 拒绝分支；真实 `SelectAll` 全量匹配与加载后全选由其他真实目录用例覆盖）；大小/日期全序收敛在 500 语料 `meta_ready=500`（`EnrichChunk(240)` 单页补齐 480→500）后对照由 `os.stat` 预计算的完整 Python oracle（目录优先 + 稳定 tie 序）及 `scroll_anchor_path` 保持。`ScenDualRight` 在 L=800/R=600 独立前缀目录上验证左暂停、切右导航并对 R 执行 `SelectItem(0)` 选中右目录项，且 `l_d_total`/`l_req_seq`/`l_load_paused` 零串写、零帧读确认 `l_panel_id != r_panel_id`（万级 `l_d_*` 列表拷贝后再挂起 `.wait` 会超 60M `InstrSteps` 根预算，已实测）；`ScenTail` 在 10000 全名表上取末尾非隐藏名做 `SetSearch` + `SelectItem(0)` 单消息完成末项检索选择；`ScenSelectAllDump` 单消息调用真实 `SelectAll` 并把 `sel_count`/`view_total`/`d_total`/`toast_msg`/`sel_paths` 一次读回。另设永久回归测试：500 目录真实 `NavTo` 后不发手动 `Tick`，靠 `running` 自然定时器推进到 `d_total==500 && !load_active && !running`（且 `tick_count>0`）再 `SelectAll`，断言选中集合精确等于 Python manifest 非隐藏全名集（同时红控 F-02 不推进与 F-03 部分全选两类回归）。
- **错误类别与恢复**：`fs_first_batch`/`fs_names_all`/`fs_meta_page` 错误码：`not_found`（空路径或 canonical 失败且不存在）、`denied`（canonical 失败但存在，或 `read_dir` 返回 `""` 且存在）、`not_dir`、`bad_range`（`fs_meta_page` `cursor<0 || cursor>total`）、其余 `read`。前端 `batch_err_fields` 映射 `denied`（没有权限读取此目录）/`not_found`（目录不存在或已移动）/`not_dir`（目标不是文件夹），其余映射 `load_error_kind="read"` 通用文案（详情含「通用」）。`RetryLoad` 清错误字段并重走 `NavTo`（可再次挂起 `.wait`），失败仍呈分类错误、成功恢复目录，不伪装为空目录。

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
  （THUMB_CAP）时排队，URI 存行字段 `thumb_src`（VM 轨旧物化口径）。
- 渲染：grid 卡 `thumb_src` 非空 → `image_surface (fit: "cover")` 入
  h-20 圆角容器；空 → FileIcon 原样。URI 未就绪本帧渲染为空，随 250ms
  Tick 渐进浮现；解码后 per-asset Handle 缓存稳定不闪（P547）。
- **PLAN-014 ACE 轨现行口径（覆盖本节早期 `kept<120` 与 250ms 自动浮现描述）**：
  非 VM `thumb_q` 由当前窗口 `render_cap` 内 `r_ty=="图像"` 候选经
  `schedule_thumb_queue(..., 120)` 去重重算（≤120，换目录/窗口变化丢弃旧队列项）；
  `image.thumb` 解码仅 VM 轨执行，ACE 轨行 `thumb_src` 恒空串并回落 `FileIcon`，
  非 VM 不存在靠 250ms `Tick` 渐进解码浮现缩略图的行为。
- vue 轨：`image.*` 走 ts_adapter VM-only 白名单 `__vmOnly` 降级（Plan 444
  形态），thumb_src 恒空 → FileIcon 回落（与既有 fs.* 桩同口径）。
- **PLAN-015 SD-02 预览大图宿主能力口径（覆盖 §1.8 旧固定图片说明）**：侧边共享预览与
  快速查看浮层的图片卡仅 VM 轨经 `image.thumb(path, 512)` 解码生成 URI（受 `PvImgApply`
  令牌守卫）；非 VM ACE 轨图片预览不调用 `image.thumb`，展示图片元信息卡与宿主能力说明。
  上述行内缩略图（列表行 `thumb_src`/`thumb_q`）规则不因预览改动而变化。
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
- **逐项后台步进与统一执行（PLAN-016 SD-02 现行覆盖）**：非 VM 原 `StartJob` 内同步 80 项分块 `fs_transfer_batch` 循环与 VM `vm_job_start → PasteLoop` 自动派发已由下方 PLAN-016 统一后台步进引擎取代（`fs_transfer_batch` 端点及 TS 声明保留兼容外部调用者，前端新任务不再消费它）。冲突路由顺序红线不变：`fs_util.conflict_decision`（VM 内联分支）与后端 `impl_transfer_item` 均先拦名称、源/目标 canonical、同路径 `same_path`、自嵌 `inside_source`、跨卷移动，再处理冲突。
- **完成后精确刷新**（原 `true` 改为条件 `job_ok_count>0`）：统一任务置 `refresh_pending_task = (job_ok_count > 0)`（仅有落盘成功的任务才请求刷新）
  位），`Tick` 中的 `refresh_pending_task` 块置 `sync_busy = true` 并暂存
  `orig_side_t = active_side`，仅对当前镜像 `l_current_path`/`r_current_path` 命中
  `xfer_affect_dirs`（目标目录 + `cut` 项源父目录）的可见槽执行一次切换工作上下文
  并调用 `ReloadActiveKeep`（内部只调一次 `NavTo`）；收起状态下非显示槽不刷新。
  两侧同显示目标目录时各刷新一次（`dir_load_seq` 各 +1），完成后从 `orig_side_t`
  恢复活动侧工作字段并解除 `sync_busy`，各槽保留筛选、`show_hidden`、排序、
  `render_cap` 与 `scroll_anchor_path`。


**后台文件任务状态机、取消、冲突与重启恢复（PLAN-016 SD-02，现行覆盖）**：

- **不可变任务快照与固定目标**：普通粘贴 `PasteInto`、两侧专用操作（`CopyToOtherPane`/`MoveToOtherPane`/`CopyOtherKey`/`MoveOtherKey`/`PaneCrossCopy`/`PaneCrossMove`）与拖放落点（`DropOnLeft`/`DropOnRight`）都把源清单深拷贝到 **`task_items`**（每项 `{path, name, op}`，`op` 规范为 `"copy"`/`"cut"`），并同时固定 **`job_target_dir`**（`ts_strs[22]`，提交时 `xfer_target_dir` 的独立拷贝，快照 `job_target`）和剪贴板来源标志 `ts_bools[3]`（即 `job_is_cb`）。执行引擎 `JobStep`/`JobExecItem`/`JobFinalize`/`JobRetryFailed`/`JobSaveJournal`/`JobRestoreVerify` 与冲突解决 `PasteConflictResolve` **只读 `task_items` 与 `job_target_dir`**，不读 `current_path`，也不读可被后续调用方改写的 `job_queue`/`xfer_target_dir`（`grep` 可核对 `task_items =` 赋值点仅在 `StartJob` 与 `JobRestoreVerify`）。`StartJob` 前置守卫为 `cross_busy || x_active || job_state ∈ {queued,running,waiting_conflict,cancelling}`：在跑或等待冲突任务期间重入提交只提示并拒绝，**绝不覆盖**在跑任务队列/目标。同一窗口同一时刻一个活动写任务（并行多写任务非本版范围，同 F7）。上限 500 项超限整批 `rejected_over_500` 拒绝不截断；空源 `rejected_source`、空目标 `rejected_target` 拒绝。任务归属窗口任务管理器：**切目录、换活动侧、交换/切换面板、收起再打开双面板均不取消写任务也不改变目标**；写任务取消只由 `XferCancel`/`JobCancel` 触发。右键 `CtxPaste` 保留既有宿主单项立即路径（兼容 PLAN-018/Spark 脚本对其即时 toast 合同的断言），不走本后台队列。
- **非阻塞分片执行与定时器门**：`StartJob` 初始化计数/游标/逐项数组后置 `job_state="queued"`、`cross_busy=true`、开启任务卡 `job_card_open=true`，写初始日志并同步执行首片 `JobStep()` 后返回。后续由独立条件定时器 `JobStep (every_ms: 80, when: .ts_strs[19] == "queued" || .ts_strs[19] == "running" || .ts_strs[19] == "cancelling")` 驱动（也可显式发 `JobStep` 消息；`JobStep` 同步 `.wait` 逐项返回，每片最多 4 项、在第 2 项起执行前检查片墙钟 `>=25ms` 即停且每片至少 1 项；片间正常响应导航/选择/过滤等消息；`Tick` 函数体不内联 `JobStep`）。非 VM 每项调用一次 `fs_transfer_item(src_path, dst_dir, name, op, choice, job_seq) -> TransferItemResult`（`POST /api/fs/transfer-item`，字段 `{ok, error, path, dst_path, skipped, renamed, conflict, src_kept, job_seq}`；后端 `impl_transfer_item` 普通函数承载实现，`#[api]` thin 委托，单请求 1 项远低于 1M 步预算）；VM 内联分支以原生 `file.exists`/`fs.canonical`/`fs.rename`/`fs.copy_recursive` 同判据计算结果，两轨汇入同一结果记账块。`job_seq` 在任务期间不变，`JobExecItem` 跨 `.wait` 持有局部 `j_tok`，返回若 `j_tok != job_seq`（`ts_nums[34]`）只增 `job_stale_drop`（`ts_nums[44]`）不写入新任务逐项数组。
- **状态覆盖与三桶恒等式**：canonical 状态字段 **`job_state`** 覆盖 `queued`（排队）/`running`（执行）/`waiting_conflict`（等待冲突决定）/`cancelling`（取消中）/`cancelled`（已取消）/`done`（完成）/`partial_failure`（部分失败）/`failed`（全部失败，`job_ok_count==0 && job_fail_count>0`）及启动前 `rejected_*`；`job_state_label` 对应中文「排队中/执行中/等待冲突决定/取消中/已取消/已完成/部分失败/全部失败」。`job_last_status` 兼容 PLAN-013 旧套件：`failed` 时镜像为 `"partial_failure"`（`job_last_status` 在有失败时仍满足旧 `in ("done","partial_failure")` 完成谓词），其余与 `job_state` 相同。逐项 `ji_state` 桶：`"ok"` 计入 `job_ok_count`（=`paste_done`/`job_done_count`），`"fail"` 计入 `job_fail_count`（=`paste_failed`），其余（`queued`/`running`/`waiting_conflict`/`skipped`/`cancelled`）计入未执行 `job_unexec_count = job_total_count - job_ok_count - job_fail_count`（显式跳过计入未执行，`paste_skipped` 单独计数 `skipped` 项）。`JobRecount` 每次经 `job_recount_core` 重算（写 `ts_nums[35/36/37]` 并同步 `paste_done`/`paste_failed`/`job_done_count`/`paste_skipped`）并校验三数之和 `== job_total_count`（不符递增 `job_sum_bad` 对应 `ts_nums[38]`，正常恒为 0）。`xfer_item_results` 与 `xfer_report_text` 按逐项非空 `ji_line` 重建，格式保留 `ok: <名> -> <落点>` / `fail: <名> — <原因>` / `skip: <名> — <原因>` / `cancel: <名> — 任务取消未执行`。
- **冲突能力与显式决定（旧目标保护）**：冲突策略 `job_conflict_policy` 取值 `host`（默认；非 VM 有效选择为 `reject` 直接拒绝，VM 为 `ask` 询问）、`ask`（所有轨冲突询问）、`reject`、`overwrite`、`keepboth`、`skip`（后四项为显式默认选择；UI 任务卡「冲突策略」按钮循环 `host→ask→reject→host`，`JobSetConflictPolicy` 可设全部六值；`PasteConflictToggleAll` + `paste_all_choice` 支持应用到后续冲突）。后端 `impl_transfer_item` 在冲突且 `choice=="ask"` 时**零写入**返回 `ok=false, conflict=true`；前端据此将当前项置 `ji_state="waiting_conflict"`（冲突项下标存 `ts_nums[46]=k`），任务经 `JobSetState("waiting_conflict")` 置 `job_state`/`job_last_status` 为 `waiting_conflict`、标签「等待冲突决定」，弹 `paste_conflict_open` 且**不前进 `paste_i`**。`PasteConflictResolve` 仅接受 `overwrite`/`keepboth`/`skip`（其余映射为安全 `reject`），先以显式 `choice` 对同一 `k`（读 `ts_nums[46]` 并置回 `-1`）调 `JobExecItem`；若未再次进入 `waiting_conflict` 则令 `paste_i=k+1`（若收到取消 `ts_bools[4]` 则直接 `JobFinalize(true)` 收尾），`JobSetState("running")`、`JobRecount()` 并同步调用 `JobStep()` 继续推进至下一个冲突或终态。`keepboth` 在后端以 `keepboth_name`（与前端 `keepboth_candidate` 同规则，` (2)` 起插扩展名前）生成未占用名并把实际落点写入 `ji_dst`/`dst_path`、`renamed=true`；`skip` 返回 `skipped=true` 记 `skipped` 桶且旧目标不变；宿主拒绝冲突报 `已存在同名项目: <名>` 旧目标字节不变。**覆盖安全限制**：仅对普通文件→普通文件允许覆盖（目标为目录或源为目录时即使 `overwrite` 也拒绝并提示选保留两者/跳过，绝不删目录树）；移动覆盖先 `try fs.rename`，仅当目标仍存在且源仍存在时删除同名目标文件再重试，最终以「源不存在且目标存在」判定成功，失败保源并记录 `src_kept`；复制覆盖后检查目标存在且普通文件大小与源 `fs.metadata` 相等（不一致报「复制后大小不一致，未确认成功」，部分副本不误报成功）。所有写入前 `same_path`/`inside_source`/跨卷红线优先于覆盖。
- **取消（停止派发与在途结果分离）**：`XferCancel`（`JobCancel` 直接委托它）对活动任务记录当前物理在途项数到 `ts_nums[43]`（快照 `job_inflight_cancel`）、置 `ts_bools[4]=true`（`job_cancel_req`）、状态立即转 **`cancelling`**（外部可读到「取消中」）并关闭冲突弹窗，但不立即谎报最终数；若项正在 `.wait` 内，该项真实返回后先按真实落盘结果记 `ji_state`/`ji_dst`（在途返回计数 `ts_nums[42]`/`job_inflight_ret` 增加），随后 `JobStep`（同片循环顶或片尾取消分支）调 `JobFinalize(true)` 经 `job_cancel_mark_core` 把所有剩余非终态项标 `cancelled` 与未执行原因并累计 `job_cancel_marked`（`ts_nums[40]`），再转入 **`cancelled`**（`cross_busy=false`、`ts_bools[4]=false`、`x_active=false`）。因底层单次 `fs.copy_recursive`/`fs.rename` syscall 不可从外部强杀，取消不抢占正在落盘的物理 I/O，已落盘完成项全部保留不清除。`job_inflight` 在调用返回后必为 0。
- **失败重试（仅失败项 + 重查冲突）**：`JobRetryFailed` 在任务非活动态可调用：只将 `ji_state[i]=="fail"` 的项重置为 `"queued"` 并重建排队行，其余 `ok`/`cancelled`/`skipped` 项保持不变；`job_total_count` 与 `job_seq` 不变，`job_retry_cnt`（`ts_nums[47]`，快照 `job_retry_cnt`）`+1`，`paste_i` 设为首个失败项下标（`JobStep` 内部游标循环跳过所有非 `queued` 项）。`ji_exec_n` 平行数组累计每个下标实际进入执行次数，因此已成功项重试期间 `ji_exec_n` 严格不变（不重复执行成功项），每次执行后端重新 `File.exists` 检查当前冲突与权限，失败原因消除则转 `ok`，仍冲突/失败则保持 `fail` 并更新 `job_ok_count`/`job_fail_count`/`job_unexec_count`（恒等式仍成立）。无失败项（或任务仍活动）时 `JobRetryFailed` 不执行任何 I/O、不递增 `job_retry_cnt`。
- **精确完成刷新与通知隔离**：`JobFinalize` 置 `refresh_pending_task=(job_ok>0)`（`.ts_nums[35]>0`）；`Tick` 中的 `refresh_pending_task` 块先清该标志并置 `sync_busy=true`，只处理 `l_current_path`/`r_current_path` 命中 `xfer_affect_dirs`（目标目录 + 所有 `cut` 项源父目录）且 `!.l_search_mode`/`!.r_search_mode`（不处于搜索虚拟结果态）且槽可见（`active_side` 匹配或 `dual_on`）的槽：把该槽 `l_*`/`r_*` 镜像载入工作字段后执行一次 `ReloadActiveKeep()`（内部 `NavTo(current_path)` + `RefreshView()`），随后按 `orig_side_t` 从镜像恢复原活动侧与面板上下文并复位 `sync_busy`。已导航离开受影响目录的面板不刷新，搜索虚拟结果槽不强制重读退出结果态，未刷新另一侧的 `r_sel_paths`/`l_sel_paths` 选择与路径保持不变（`JobRestoreVerify` 末尾亦强制 `refresh_pending_task=false`）。任务卡（`job_card_open` 即 `ts_bools[5]`）显示 `job_summary`（`ts_strs[24]`）与 `job_next_hint`（`ts_strs[25]`）及按状态条件出现的按钮：`ts_bools[6]` 为 true 时显示「恢复并核验日志」（`JobRestoreVerify`）；活动态显示「取消任务」（`XferCancel`）；`job_fail>0` 且非 `running/queued/cancelling` 显示「重试失败项」（`JobRetryFailed`）；常驻「冲突策略」（`CycleConflictPolicy` 循环 `host→ask→reject→host`）与「关闭卡片」（`JobDismiss` 仅置 `job_card_open=false`）。剪贴板 cut 只在 `ts_bools[3]`（剪贴板来源）且零失败零未执行时清空；跨侧专用与拖放任务不读写剪贴板。
- **写任务取消与搜索取消互不影响**：`XferCancel` 只作用于写任务（`job_*` 与遗留 `x_active`），不改 `ts_state`/`ts_dirs`/搜索结果；`SearchCancel`/`ExitTreeSearch` 只作用于搜索会话，不改 `job_state`/`ji_state`。收起面板只废弃被收起槽搜索，不取消写任务（§1.9）。
- **日志持久化与重启核验（不自动续传）**：`JobSaveJournal` 在 `StartJob`、非 `waiting_conflict` 的 `JobStep` 结束、`JobFinalize` 与 `JobRetryFailed` 将 `json.stringify` 任务日志（`{seq,id,state,target,total,items:[{p,n,o,s,d,e}]}`，≤500 项）写入 `storage.set("fileman.job_journal", ...)`（宿主 `shim_storage_set` 同步落盘）并缓存到 `ts_strs[26]`、递增 `job_journal_saved`（`ts_nums[48]`）。重启后 `Init` 仅读取非空串到 `ts_strs[26]` 并置待核验标志 `ts_bools[6]=true`（`Init` 内零扫描、零核验，`job_restored` 即 `ts_bools[7]` 保持 `false`）。核验由任务卡「恢复并核验日志」按钮（仅当 `ts_bools[6]` 为 true 时显示，`onclick: .JobRestoreVerify`）或显式 `JobRestoreVerify` 消息触发一次；进入 handler 即置 `ts_bools[6]=false`（按钮随之隐藏，防重复触发）。`JobRestoreVerify` 从 `storage` 读串（空则回退 `ts_strs[26]`），恢复 `task_items`/`ji_*`/`job_target_dir`（`ts_strs[22]`）：原 `ok`/`fail`/`skipped` 保留，其余统一映射为 `cancelled`（未执行）；原 `job_state` 非终态（非 `done/partial_failure/failed/cancelled`）则 `JobSetState("cancelled")`，否则恢复原终态标签；`cross_busy=false`，`job_summary` 冠以「重启核验 · 」并注明「重启恢复，未自动续传」。核验用 `fs_verify_paths(paths_json)`（`POST /api/fs/verify-paths` → `{ok, exists_json, count}`，批量 `File.exists`）一次往返核对全部项目标落点存在性（`job_disk_checked`/`job_disk_dst_ex`/`job_disk_ok_miss` 对应 `ts_nums[49/50/51]`），并对非 `ok` 的 `cut` 项源路径第二次往返核对源缺失数 `job_cut_src_miss`（`ts_nums[52]`）；`JobRecount` 重算三桶后强制 `refresh_pending_task=false`、`job_card_open=(n>0)`、`job_restored=true`。后续 `JobStep`/`Tick` 不会自动续传未完成项，用户只对 `fail` 项显式 `JobRetryFailed` 或重新选择未执行源提交新任务。
- **与 AutoGet 下载状态隔离**：文件任务引擎与日志不调用 `explorer_download_*`/`RefreshDownloads`/`ToggleDownloads`，不改 `downloads_open`/`downloads_error`/`downloads_loading`/`download_items`/`download_selected`；下载服务与队列继续归 PLAN-007。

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
- PLAN-016 SD-01 补充：vue 轨不显示搜索范围 chip（`is_vm != "vue"`），`ScopeToggle`/`RunTreeSearch`/`SearchCancel` 在 vue 轨只做明确降级提示或退出本地结果态，不调用 `fs_search_page`/`fs.walk`，保留当前目录 `RefreshView` 过滤；后台文件任务非 VM 分支在 vue 轨按 `job_state` 守卫不会启动（写面 VM/宿主后端能力守卫维持）。后端新增端点 `fs_search_page`、`fs_transfer_item`、`fs_verify_paths` 及 `src/back/api.ts` 对应 TS 客户端供非 VM HTTP 客户端与测试同步。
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
