# 027-file-manager 设计文档 —— v0.7「最强·最快」竞争力重构

状态：draft（2026-10-04；随计划族 001-006 演进，每计划 review 时对本档
对应章节做 revision 绑定）。配套：[需求文档](REQUIREMENTS.md)。

---

## 1. 设计约束（框架现实，全部有据）

写在此处的是**设计时必须绕开/利用的框架事实**，来源为 2026-10-04 对
auto-lang crates 与本仓 apps 的实证摸底：

1. **无虚拟化列表**：框架无「仅渲染视口」组件；先例是 029-photo-gallery
   `render_cap=60 + 加载更多`、026-database 手动分页、027 现状 500 截断。
   `scroll` 元素有 `onscroll` 几何回调（offset_y/viewport_h/content_h），
   可自研扩窗但无先例——作为验证臂。
2. **原生排序存在**：`stdlib/auto/sort.at` 声明 `sort_by(list, cmp_fn)`、
   `sort/sorted/reverse`（#[vm] 原生实现）。比较器签名为
   `fn(a Val, b Val) int`。**闭包捕获外层变量无先例未证**——设计回避：
   用 8 个模块级具名比较器（见 §5）。
3. **流式枚举存在但无消费先例**：VM ffi `fs.entries(path) -> iterator_id`
   （后台 OS 线程 + tokio mpsc，事件 JSON 含 name/is_dir/size，**无
   mtime**；`crates/auto-lang/src/vm/ffi/stdlib.rs:1293`）。.at 侧 for-in
   消费 iterator 的形态无 app 先例——作为验证臂，回落方案 = `fs.read_dir`
   + Tick 分批物化（见 §6）。
4. **异步协程面完整**：`stdlib/auto/async.at` — `spawn(fn())`、
   `channel[T]()`（Sender.send / Receiver.recv/try_recv/has_data）、
   `sleep/yield_now/wait_all`。递归搜索的底座。
5. **递归删除 native 已注册**：`File.remove_dir_all`（ffi stdlib.rs:464，
   带 bare 别名）。.at 侧 `file.remove_dir_all(path)` 直调可达性在计划内
   首个任务验证（与 `file.remove_dir` 同命名面）。
6. **文本范围读**：`file.read_text_range(path, offset, limit)`（file.at:20）
   ——预览面板文本头来源。
7. **缩略图管线既有**：`image.thumb(path, size) -> URI`（Thumbnail 最低
   优先档 worker 池、主线程零解码、渐进浮现）；vue 轨 `__vmOnly` 恒空回落
   FileIcon。
8. **键盘事件**：DOM 事件 dot-modifier 链 `onkeydown.<key>[.mods]`（auto-term
   13 快捷键先例）+ widget `actions { action(shortcut:) }` 双轨声明面；
   修饰链支持 `shift.up` 等组合。
9. **VM 遍历/语言纪律**（在册债，不得踩）：json.parse 结果不做 `.len()`
   （F-8：`json.parse("[]").len()` 返回 20）；`.copy` 是关键字不可点调；
   无按索引删除列表（重建数组）；VM for 迭代单根元素（多子件包 row）；
   popover 不可入 mouse-area 子树；模板文本不能调 `.len()`（计数预计算
   成状态）；Init 不做重 FS 活（iced boot 竞态）。
10. **排序后重编 id**：id = 显示序（既有 R4-4 纪律，多选时代价见 §7——
    选中集改为路径键，id 漂移免疫）。

## 2. 总体架构：三层分离

现状是单层大 handler：`NavTo` 串起「读盘→过滤→物化→排序→渲染物化」，
任何交互（排序/过滤/隐藏）都全量重跑（含 syscall）。重构为：

```
┌─ 数据层（每目录一次） ─────────────────────────────┐
│ dir_entries: 目录快照（全量条目，含 metadata 派生） │
│   NavTo / 写操作后 Reload 时重建                     │
├─ 派生层（每交互一拍，纯内存） ──────────────────────┤
│ filter(快照, show_hidden, search_q)                 │
│  → sort_by(8 具名比较器)                             │
│  → 统计（item_count/total_size/sel 汇总）            │
│  → files_view 物化（含 id 重编、sel 投影、thumb 预留）│
├─ 渲染层（每拍/每扩窗） ─────────────────────────────┤
│ render_cap 窗口切片 + 扩窗触发（加载更多/onscroll 臂）│
└─────────────────────────────────────────────────────┘
```

**不变式**：
- `dir_entries` 是当前目录的唯一事实源（name/path/is_dir/size/mtime +
  预派生 ext/type_name/date/size_str/is_hidden/name_key）——派生字段在
  快照构建时**一次算好**，此后过滤/排序/统计零重复格式化。
- `RefreshView` 是派生层唯一入口；`NavTo` 只做「换目录→建快照→
  RefreshView」。排序/隐藏/过滤/多选统计类交互**永不触盘**。
- 写操作（新建/重命名/删除/粘贴）完成后调 `Reload`（同目录重建快照，
  走与 NavTo 相同的快照构建函数但**不**动历史栈与选中路径恢复逻辑）。

## 3. 状态模型与 handler 面

model 新增/改造（`fileman.*` storage 键同步扩展）：

```
// 数据层
var dir_entries = []      // 快照：全量行 schema（见 §2，含预派生字段）
// 派生层
var files_view = []       // 现有（含 id/name/path/.../thumb_src + 新 sel）
var view_total int = 0    // 过滤后总数（≠渲染数）
var render_cap int = 300  // 渲染窗口（初始档）
// 多选
var sel_paths = []        // 选中路径键集合（字符串数组，contains 判定）
var sel_count int = 0     // 预计算（模板零 .len() 纪律）
var sel_bytes int = 0
var anchor_id int = -1    // Shift 范围选择锚
// 键盘
var focus_in_input bool = false   // 输入框聚焦守卫（addr/search/模态统一门）
```

handler 面重构（msg 变更）：

| handler | 重构后职责 | 触盘 |
|---------|-----------|------|
| `NavTo(path)` | canonical 门控 → 建快照（§6）→ 历史栈/面包屑 → 选中恢复策略（清空）→ RefreshView | 一次 |
| `Reload` | 同目录重建快照 → RefreshView（不动历史/尽量保选中路径） | 一次 |
| `RefreshView` | 过滤→排序→统计→物化（sel 投影 + thumb 排队预留）→ render_cap 切片 | **零** |
| `SortByXxx / ToggleHidden / SetSearch` | 只改配置状态 + storage → RefreshView | **零** |
| `GrowRender` | render_cap += 档位 → RefreshView（只扩窗，重物化窗口切片） | 零 |
| `SelectItem / ToggleSel / SelectAll / ClearSel / SelectRange` | 多选模型维护（§7）→ 统计重算（轻量，不重物化——sel 高亮走行字段投影时才 RefreshView） | 零 |

「零触盘」是**可断言**的：desktop_mcp 用例在交互前后各做一次
`fs.read_dir` 探针计数不可行（.at 无计数面），改用行为断言——交互后
目录 mtime 不变场景下结果与触盘重读一致 + 性能计时门（P-2）。

### 3.1 PLAN-013 双面板模型与状态边界

- **位置槽位 + 稳定身份**：AutoLang model 为扁平标量/平行列表（B12 纪律，
  不用大规模记录实例），左右位置槽位分别为 `l_*` 与 `r_*`（`current_path`、
  历史栈、`d_*` 快照、`files_view`/派生配置、多选集合、`req_seq` 等完整一套，
  镜像存于 `l_*`/`r_*`）。为避免双份巨型 handler 触发编译器自调用内联膨胀导致
  ACE 缓存批次超预算，实现采用**单份工作上下文 + 槽位镜像纯赋值同步**：无前缀
  工作字段始终对应 `active_side`（`"L"`/`"R"`）所指活动槽，`NavTo`/`RefreshView`/
  `SelectItem` 等共享 handler 只维护一份定义；切换活动侧（`FocusPaneLeft`/
  `FocusPaneRight` 等）先保存当前工作字段到旧槽镜像，再把目标槽镜像载入工作字段并
  更新 `active_side`/`active_pane_id`；各 handler 出口按 `active_side` 把 `l_*` 或
  `r_*` 镜像写回并内联更新 `active_*` chrome 展示镜像（纯赋值，无额外函数调用）。
  `Pane*` 参数化视图入口带 `side` 参数，先切工作上下文到 `side` 再调用对应共享
  handler（`sync_busy` 期间拒绝并发切入）。
- **稳定面板身份与位置分离**：每槽带 `panel_id`（初始 `P-L`/`P-R`，镜像 `l_panel_id`/
  `r_panel_id`），窗口持有 `active_pane_id` 与 `active_side`（`active_pane_id` 取
  当前活动槽的 `panel_id`）。位置交换 `SwapPanes` 先保存工作字段到当前槽镜像，再
  交换全部 `l_*`/`r_*`（含 `panel_id`）并翻转 `active_side`：`active_pane_id` 不变，
  活动面板身份不变、只是换了屏幕位置，工作字段仍是该活动面板上下文。收起双面板
  （`ToggleDualPane` 在 `dual_on` 分支）若活动面板在右槽（`active_side == "R"`），
  先内联交换 `l_*`/`r_*` 并置 `active_side = "L"` 使活动面板留在单面板视图，另一侧
  槽位镜像保留供同会话恢复。首次展开由 `ToggleDualPane` 在 `!dual_initialized &&
  current_path != ""` 时置 `sync_busy`、内联切右槽执行一次 `NavTo(init_dir_d)` 初始化
  右槽后恢复原侧，再恢复 `sync_busy = false`；再次展开因 `dual_initialized` 已为真
  直接恢复两侧镜像现场。
- **共享与私有边界**：窗口共享 = 工具栏、更多扩展条、收藏/设备/类型筛选侧栏、
  下载入口与列表、剪贴板、任务引擎（`job_queue`/`StartJob`）、一份预览（`preview_*`
  + 来源徽标 `preview_source_label`）、toast 与模态弹层；模态与右键菜单操作作用于
  发起时已切为活动侧的工作上下文。`PreviewRun` 按 `active_side` 标来源并从活动工作
  字段 `files_view`/`selected_id` 取焦点项；`RefreshView` 只在焦点项消失时刷新清空
  预览，Tick 的后台双槽精确刷新结束后恢复原活动侧 `orig_side_t`，因此非活动槽
  后台刷新不抢占共享预览。搜索输入框 `onfocus` 绑 `PaneSearchFocus(side)`（切到
  `side` 并置 `input_focused = true`），`onblur` 绑 `InputBlur` 复位。下载定位在
  `RunDownloadAction(open_dir)` 记录触发时 `locate_side`，`LocateDownloadedFile`
  执行前把工作上下文切到 `locate_side` 再定位与聚焦，保持触发侧归属。
- **请求代际与防过期回包**：每槽独立 `l_req_seq`/`r_req_seq` 镜像与工作 `req_seq`
  （导航每次递增）、`dir_load_seq`（已接收目录快照次数）与 `refresh_seq`（派生次数，
  供精确刷新计数断言）。back-proxy `fs_list(target_path).wait` 挂起前捕获局部
  `nav_tok`（`req_seq`）与 `nav_pid`（`panel_id`），返回时两者仍与当前工作
  `req_seq`/`panel_id` 一致才应用，否则只递增 `stale_dropped_total` 丢弃写入，再按
  `active_side` 写回对应槽镜像。位置交换保持活动面板 `panel_id` 不变，在途导航回包
  归属同一面板身份。
  A 的能力表指出单 UI 线程同步读盘底层不可抢占/不可真并行，本方案只做应用层状态
  与路由隔离，不伪称并行 I/O；跨面板读盘重叠仅在 `.wait` 挂起点自然发生。
- **给 D/E/F 的稳定接口**：
  - PLAN-014（D）：每槽独立 `l_d_*`/`r_d_*` 平行快照镜像与共享 `RefreshView`（配合
    `ReloadActiveKeep` 单次 `NavTo` 精确刷新），定位侧用 `FocusPaneLeft`/
    `FocusPaneRight` 或 `active_side`/`active_pane_id`；大目录窗口定位按槽内
    `l_view_indices`/`r_view_indices`/`render_cap` 扩展，不需改面板身份模型。
  - PLAN-015（E）：焦点路由读 `active_pane_id` 对应槽的 `selected_id`/
    `selected_name`/`scroll_anchor_path`，预览来源读 `preview_source_label`；
    每槽 `anchor_id`/`selected_id` 与历史独立，按目录恢复位置不得跨槽共享。
  - PLAN-016（F）：提交暂存经 `job_queue`（`path/name/op` 清单）+ `xfer_target_dir`
    + `job_from_clipboard` 传入 `StartJob`，随即深拷贝冻结到不可变 `task_items`（`{path,name,op}`）
    与 `ts_strs[22]`（固定目标 `job_target`），引擎只读二者；结果汇于 `ji_state`/`ji_dst`/`ji_err`/`ji_line`、
    `job_ok`/`job_fail`/`job_unexec`（`ts_nums[35..37]`）与 `xfer_item_results`/`job_last_status`；
    后台进度与取消挂接 `job_state`（`ts_strs[19]`）与独立条件定时器，不得从当前活动路径重算目标。

## 4. 渐进渲染（去 500 截断）

> **PLAN-014 执行定稿（覆盖本节早期 8000 截断与逐次扩窗重派生口径，历史方案保留备查）**：
> - 数据层接口：主用首包合并端点 `fs_first_batch(path, req_seq, meta_limit)`（后端一次路由返回 `fs.read_dir` 原生字典序全名表 JSON 原样串与首页三列属性，前端 `meta_limit=480`、后端钳 `1..700`；带全名表 `names_json` 时 520+ 实测超后端 1M 步预算）。另提供 `fs_names_all` 与 `fs_meta_page`（独立 3 列页 `limit` 实测 ≤700 稳定），原 `fs_list` 保留兼容。`d_name` 在首包一次含全量名称；`d_total` 为已发布项数、`d_real_total` 为最终总数、`meta_ready` 为属性补齐游标、`view_total` 为派生匹配数（与 `view_indices` 等长）、`d_trunc=false`。
> - 推进模型（v14 实测修正）：非 VM `NavTo` **根 handler 内联单次 `.wait` `fs_first_batch`**：原生 `json.parse` 整列赋名表并按 `total_n` 循环 `push` 精确预填三列后原地写回前 `meta_count` 项真实属性，发布 `b0` = 含前 120 个非 dot 项的前缀（上限扫描 4000），保证默认隐藏 dot 文件时首屏即有非隐藏可见行且首 12 行窗口全部被 `480` 属性覆盖（`ms_first_row`/`ms_first_meta` 在首帧写入）。非 VM `Tick` **纯同步零 `.wait`** 每次推进 `d_total` `≤2000`（不调 `RefreshView`、不强改 `view_total`、`enum_calls` 不变）；`EnrichChunk(meta_limit)` 在 `meta_limit=0` 时零 `.wait` 完成名称发布并原地重物化 12 行窗口，`meta_limit>0` 时另做一次单页 `fs_meta_page`（≤700）拉取补齐游标，尾部均不做全表 `RefreshView`（`sort_runs`/`filter_runs` 增量 0）。非 VM `running` 按 `load_active && !load_paused` 门控：非 VM `NavTo` 首批后启用 250ms 根定时器自然推进 `Tick`，末片完成 `load_active=false` 自动停表，`SetLoadPaused` 同步停表/恢复；`EnrichChunk` 挂起期临时停表并在正常/过期返回恢复 `.running`；测量消息 `BenchDerive` 循环前置 `running=false` 防干扰。`NavTo` 与 `EnrichChunk` 的 `.wait` 回包均核 `req_seq` + `panel_id` 双守卫，过期只计 `stale_dropped_total`。`SelectResults` 在 `load_active` 时一律拒绝全选，完成后按 `view_d_total`/`view_load_active` 脏守卫先刷新再判 5000 上限与全量匹配全选。
> - size/date 派生排序在非负 `kv ≤ 510` 且 `kept ≤ 60000` 时走 `packed_dir_size_sort`（1024 桶计数排序快路径，目录优先与稳定性同原归并严格等价），越界自动回退 `sort_int_asc`/`sort_int_desc` 稳定归并 + 目录优先分区。AC-04 `BenchDerive` 冷循环对 6 个 `dc_*` 平行缓存数组整组同步清空并断言冷/热末态 `view_total` 相等且等于预期匹配数，保证热命中恢复真实全量索引。
> - 派生缓存以 §5 的缓存键复用已排序匹配索引；`render_cap` 首窗 12、步长 12（`GrowRender` 每次扩 12 行）只重新物化窗口切片，缓存命中时 `sort_runs`/`filter_runs`/`enum_calls` 增量均为 0。

- **窗口物化**：`files_view` 只物化 `render_cap` 切片（初始 300，档位
  +500）；`view_total` 全量计数恒示（「5,230 个项目 · 已显示 800」）。
- **扩窗触发**（叠加三层，逐级降险）：
  1. 列表尾部「加载更多 (N)」按钮（029 先例，保底必达）；
  2. 底部哨兵行 `onmouseenter` 自动扩窗一档（滚动到近底即触发，
     mouse-area 既有事件面，无新框架依赖）；
  3. `scroll.onscroll` 几何回调扩窗（progress_y > 0.92 时 GrowRender）
     ——验证臂：VM 轨 onscroll 事件形态若无回调面则弃，1/2 已足。
- **thumb 排队**保持 cap 120/目录（管线既有），扩窗后新窗口内图片条目
  补排队（RefreshView 物化时按「窗口内且 kept<120」判定——排队发生在
  物化循环，天然只对可见窗口付费）。
- 统计（total_size）在快照构建时全量累计（含未渲染条目），与渲染窗口
  解耦——「最快」口径：数据准确性与渲染成本无关。

## 5. 排序：原生 sort_by + 8 具名比较器

> **PLAN-014 实测修正**：ACE checked AV（debug 包面）中不存在可调用的原生列表 `sort_by` 宿主指令；实测既有 `sort_indices` 归并排序在 500 项进程内耗时约 1.1s、2000 项约 8.1s（单循环迭代约 7µs），因此不能每次交互在 `.at` 内重排。本计划改为：
> - **派生索引缓存**（窗口共享 12 项 FIFO 式淘汰，JSON 字符串保存下标避免深拷贝）+ `view_cache_key` 内存复用；缓存键包含面板身份、目录/加载代际（`dir_load_seq`）、当前已加载数 `d_total`、排序列/方向、隐藏开关、小写查询/大小写开关、类型筛选、搜索态与元数据完成位 `meta_tag`；选择集合与 `render_cap` 不进键。`sort_runs`/`filter_runs`/`enum_calls` 提供精确可断言计数（`ResetDirectory` 归零）。
> - **name 线性快路径（字典序快照）**：名称批按后端 `fs.read_dir` 字典序名表连续切片追加，维护 `lex_sorted`；`sort_col=="name" && (lex_sorted || name_sorted)` 时按 `idxs` 顺序做目录优先两遍线性扫描（`sort_runs` 不增），不预计算 `natural_key`（避免 10k 项解释器开销）。已知差异：name 主路径为字典序而非数字段自然序，已记入 SPEC §1.11 与报告边界。
> - **size/date/type 缓存未命中**：size/date 用整型数值归并 `sort_int_asc`/`sort_int_desc`（同值左元稳定，随后稳定目录优先分区）计算一次，type/非严格 name 用 `sort_indices`，随后全部命中缓存复用；size/date 在 `meta_ready < d_total` 期间缓存键固定于 `"loading"` 不逐批重排，待 `meta_ready == d_total` 一次收敛并按 `scroll_anchor_path` 保持焦点路径。失效条件仅由缓存键变化触发（元数据补齐不会使 name/type 排序缓存失效）。

fs_util 新增（替换 `sort_files` 选择排序；旧函数删除不留守卫）：

```
// 比较器族：模块级具名 fn（规避闭包捕获未证面）；目录恒先在比较器内
// 实现（rank 投影），不是两段排序。
pub fn cmp_name_asc(a, b) int   // 自然排序感知（§5.1）
pub fn cmp_name_desc(a, b) int
pub fn cmp_size_asc(a, b) int   // int 比较
pub fn cmp_size_desc(a, b) int
pub fn cmp_date_asc(a, b) int   // mtime int（快照存原始 int，弃字符串序）
pub fn cmp_date_desc(a, b) int
pub fn cmp_type_asc(a, b) int
pub fn cmp_type_desc(a, b) int

pub fn sort_entries(list List, col str, dir str) List {
    // 拷贝入 out（不动入参纪律）→ 按 (col,dir) 派发具名比较器
    // → sort_by(out, cmp_xxx) → return
}
```

- 比较器内目录恒先：`rank = is_dir ? 0 : 1`，rank 不等即返回（desc 列
  **不反转 rank**——目录恒先是产品语义不是排序方向的一部分）。
- 比较器返回 int：`a<b` 返 -1、等返 0、`a>b` 返 1（sort_by 契约）。
- **date 列改 int 序**：快照存原始 mtime（int），列显示仍 fmt_date——
  修掉现状「date 字符串字典序」的隐性脆弱（等值但格式一致的债）。

### 5.1 自然排序（P1，比较器内联实现）

`cmp_name_*` 内做数字段感知比较：逐字符推进，遇连续数字段按 int 值比
（前导零短的为小，同值前导多者为大）；非数字段按字符序。实现为
fs_util 纯函数 `natcmp(a str, b str) int`（约 60 行 while 扫描，无分配）。
万级目录每次排序全量 natcmp 成本 = 原生 sort 的 O(n log n) 次比较器调用
× 每次 ~len 字符扫描——10k×14×20 ≈ 2.8M 解释器操作，实测若超 P-4 预算
（100ms）则回落字典序并在债册登记（性能断言门把关）。

## 6. 快照构建与元数据策略

> **PLAN-014 宿主能力与预算落地（v14）**：`av_backend` 单路由 1M 步 / 2s wall / 8MiB 槽字节。前端 debug checked AV 每次 handler 提交固定执行 `session.package_view` 并由 UI 发布一帧（重负载机器上单帧外部墙钟约 1–2.5s），定时 `Tick` 若由 `running=true` 自动触发会连续占用 owner 与 UI 帧队列使交互消息排队。因此非 VM 车道以 `running` 门控自动定时 `Tick`：产品加载期间 `running=load_active && !load_paused` 启用 250ms 定时推进（每次 2000 纯同步计数、末片自动停表），`EnrichChunk` 挂起期临时置 `running=false` 并在结束时恢复；测试中除自然定时器专项会话用 `tick_ms="60"` 外，其余会话用 `AUTO_UI_TICK_INTERVAL_MS=600000` 固定外层轮询周期以保证手动 `Tick` 断言确定，`BenchDerive` 测量循环前置 `running=false`；显式 `Tick` 与 `EnrichChunk(meta_limit)`（0 元数据页时纯同步，>0 时单页 ≤700 一次 `.wait`）同样可推进；初始窗口 `render_cap=12`、`render_step=12`，`EnrichChunk` 只重物化窗口不跑全表 `RefreshView`。派生缓存键 `ck` 含 `meta_tag(M0/M1)` 与 `dtot_key`（加载期 `"loading"`、完成后 `d_total`），上限 16 项；命中只 `json.parse` 恢复索引并物化窗口，`GrowRender`/`ToggleSel` 缓存命中 `sort_runs`/`filter_runs`/`enum_calls` 增量全 0。测试会话固定 `WGPU_BACKEND=vulkan`（规避本机默认 GL 后端约 10–12.5s 窗口初始化延迟）。

**小目录（≤2000 项）**：维持现状同步路径——`fs.read_dir`（一次）+
逐条三件套 native（is_dir/size/mtime）+ 预派生。SSD 上 2000×3 syscall
≈ 数十 ms，P-1 达标。

**大目录（>2000 项）——两臂，计划内首任务裁决**：

- **臂 A（验证目标）**：`for ev in fs.entries(can)` 流式消费——后台线程
  枚举（name/is_dir/size 自带，mtime 缺）→ 快照先建（date 列 "--"）→
  mtime 分批补齐（Tick 每拍 500 条 fs.mtime，补完一拍 RefreshView）。
  验证点：.at for-in 消费 iterator_id 的形态（io.lines 同族先例在框架
  测试里找；找不到则写 10 行探针 app 实测）。
- **臂 B（回落保底）**：`fs.read_dir` 一次拿全名 → **分批物化**：首拍
  只做前 2000 条的三件套（首屏 P-1 达标），其余按 Tick 每拍 2000 条推进
  （`snapshot_progress` 状态 + 渐进 RefreshView），状态栏示「元数据加载
  中 N/M」。

两臂共同的**正确性不变式**：排序键未齐（mtime=-1）期间，date 排序把 -1
沉底（比较器内 rank 投影：mtime<0 恒大于一切）；补齐后 RefreshView 一次
性稳定（规避 Explorer 式排序抖动教训——补齐期间禁止逐条插入重排）。

## 7. 多选模型

- **键 = 路径**（`sel_paths` 字符串数组 + contains 判定），非行 id——
  id 随排序/扩窗重编漂移，路径键天然免疫（R4-4 债的多选时代价解）。
- **交互面**：
  - 行首 checkbox 列（列表/网格两模式）——无 shift/ctrl-click 事件面
    （mouse-area onclick 无修饰信息），勾选是鼠标多选唯一入口；
  - Ctrl+A 全选 / Esc 清除（键盘）；
  - Shift+↑/↓ 范围扩展（anchor_id 锚 + 当前 id 区间，路径入 sel_paths）；
  - 单击行 = 选中焦点（现有语义不变，single-select focus 与 multi-select
    集合正交：焦点驱动预览/Enter 打开，集合驱动批量操作）。
- **投影**：RefreshView 物化时行字段 `sel: sel_paths.contains(path)`
  （contains 是 O(n)，n=选中数，典型 ≤100 可接受；万级选中时统计仍准，
  渲染投影每行 O(sel)——债册登记上限提示）。
- **批量操作**：复制/剪切/删除循环 `sel_paths` 逐项执行（复制集 N≤500
  门 + 超限 toast 拒绝——防误操作万级粘贴）；结果 toast 汇总
  「已复制 12 项，跳过 3 项（同名）」。

## 8. 键盘路由

- 声明面：widget `actions { action(shortcut:) }`（进入 menubar/命令面）
  承载可披露动作（重命名 F2/删除 Delete/全选 Ctrl+A/打开 Enter/上级
  Backspace/历史 Alt+←→）；列表容器 `onkeydown.<key>` dot-modifier 承载
  导航键（↑↓/Home/End/PgUp/PgDn/shift.up/shift.down）——auto-term 双面
  先例。
- **聚焦守卫**：`focus_in_input` 状态在 addr/search/模态 input 的
  focus 事件置位（vue 轨）/ 守卫条件并集（`.addr_editing || 模态 open ||
  .search_focus`）替代（VM 轨无 focus 事件面时的等效门——两轨取交集
  保守实现）。所有全局快捷键 handler 首行守卫。
- 方向键移动 = 改 `selected_id` + 视口跟随（VM 无 scroll_to_index 命令，
  降级：移动到窗口边缘时自动 GrowRender 一档，保证键盘可达全表——
  「键盘滚动」即「扩窗」的语义化）。
- **PLAN-013 真窗键位路由实证与裁定（覆盖候选键冲突）**：在 `auto-ui-tool`
  `--internal-vm-exec-ace`（checked 包面）真窗 + Win32 `SendInput` 探针实测：
  - `frame.rs` 通用 `onkeydown` 只把 `left/right/up/down/home/end/enter/space/escape`
    收进 `control.keys`；`pageup`/`f5`/`f6`/`f7`/`tab` 均不进列表，且修饰符拼写会被
    `parts.find` 丢掉（`shift.up` 与 `up` 同注册为 `"up"`，`onkeydown.ctrl.left` 会
    误绑成裸 `left`，禁止这样绑）。
  - 窗口快捷键订阅 `component_shortcut_key` 只产出 `Ctrl+字母`（大写）、`Tab`、
    `Shift+Tab` 与少数裸导航键；`F5/F6/F7`、`Ctrl+Tab`、`Ctrl+方向键`、`Alt+字母`
    均返回 `None` 不可达。`actions` 的 `shortcut` 经 `normalize_shortcut` 把单字母
    转小写并丢 `Shift`（`"Ctrl+U"`→`"Ctrl+u"` 与事件 `"Ctrl+U"` 不匹配），而 `bind`
    成员保留原始键名——故跨栏快捷键全部用 `bind` 原始键名并真窗实测命中。
  - 输入框在带任一 `onkeydown`（此处 `onkeydown.escape`）后，`FocusTarget` 才启用
    点击焦点记账与 `onfocus`/`onblur` 回调；模型 `input_focused` 由该回调驱动。搜索
    框聚焦或地址编辑或任一菜单/弹层打开时，`PaneTabKey`、`SwapPanesKey`、
    `SwitchPaneKey`、`CopyOtherKey`、`MoveOtherKey` 首行 `return` 放行原按键用途，
    不跨栏传输也不换活动侧。
  - 最终披露键位：`Tab`/`Shift+Tab`（列表非输入/弹层态）切活动侧，`Ctrl+J` 切换
    活动侧，`Ctrl+U` 交换两侧位置，`Ctrl+D` 专用复制到另一侧，`Ctrl+M` 专用移动到
    另一侧；保留原剪贴板 `Ctrl+C/X/V` 声明与 `Alt+P` 预览声明，刷新走按钮不绑 F5。
    物理真窗键鼠仅保留在必要专项用例并逐次核对前台窗口归属（共享桌面存在并发窗口
    输入争抢，见 AutoOS 债 `EXPLORER-012-ACE`）。

## 9. 预览面板（P1，计划 003）

- 右侧 `w-80` 面板，开关按钮 + storage 持久化（`fileman.preview_on`）；
  主内容区 `flex-1` 让宽（既有 1.5 节 flex 纪律维持）。
- 选中（单击焦点）驱动，类型分派：
  - 文本族（txt/md/log/json/code，复用 type_label 分类）：`file.read_text_range(path, 0, 8192)` → 等宽 `code` 块 + 「前 8KB · 全文 N KB」注脚；
  - 图片族（is_image_ext 同表白名单）：`image.thumb(path, 512)` 大尺寸
    rendition + image_surface（contain fit）；
  - 目录：项数/总大小——**后台协程**（async.spawn + channel + Tick 消费
    递增计数，世代取消同 §10）+ 选中切换即取消上一目录的计算；
  - 其他：类型卡（type_name/size/date/path 全量 tooltip 同源字段）。
- vue 轨：api.at 新增 `GET /api/fs/text?path=`（thin 委托 impl_read_head，
  8KB 截断）；图片/目录摘要 VM 专属降级文案（既有守卫口径）。
- **PLAN-015 现行实现回写（共享预览状态机、偏好迁移与位置锚点）**：
  - **历史锚点与槽位分离**：每侧 `history`（路径栈）与 `history_idx` 仍按 `l_*`/`r_*` 槽位镜像
    隔离；离开目录前的浏览位置写入窗口级会话锚点平行数组 `sa_keys/sa_focus/sa_off/sa_pos/sa_cap`
    （键 `panel_id + U+001E + dir_path`，按面板各留 48 条），因此不依赖槽位镜像覆盖次数且跨
    `SwapPanes`/收起展开仍按稳定 `panel_id` 归属正确面板。`NavTo` 数据到达后流程为
    `PrefLoadCurrent → RefreshView → NavRestoreAnchor`：`NavRestoreAnchor` 先在当前排序/筛选
    `view_indices` 中按名称/路径匹配 `sa_focus`，找不到时按原绝对位置 `sa_pos` 取相邻项、空视图
    回退列表起点；随后设置有界 `view_win_start`（窗口容量钳在 12..48）二次 `RefreshView` 并经
    `SelectItem` 恢复焦点与预览。`view_win_start` 使 `RefreshView` 只物化
    `view_indices[ws + f2]`（行 `id` 与 `selected_id` 仍是 `files_view` 内下标），第 3200 项
    恢复不会生成数千个 VNode。批选始终由 `ResetDirectory→ResetSelection` 清空，锚点记录不含选择集。
  - **逐目录偏好存储与迁移（v1，`fileman.dir_prefs`）**：从旧的全局单值键
    `fileman.view_mode/sort_col/sort_dir/preview_on`（仅 VM 读写）扩展为全轨道共用的逐目录记录表。
    单键值为 `\u001f` 分隔记录、`\u001e` 分隔 8 字段（目录、视图、排序列、排序方向、大小列宽、
    预览开关 0/1、预览宽、单调 `seq`）。上限 24 条 + 总长 12000 字符双门，超限时从头清退最旧
    记录；每次写入重读现有合法记录并跳过当前路径旧项后追加新记录，保留最近写入序，天然跨进程
    单调（读取时同步抬升内存 `pref_seq` 高水位）。读取侧采用「严格字段白名单/纯数字范围校验 +
    `NavTo` 成功分支保证目录存在（目录消失时 `NavTo` 失败回退默认）、上限遍历前 64 条」三重防御：宿主 `storage.json` 整体损坏由宿主加载层回退空表，
    键内单条损坏仅跳过该条，绝不因坏偏好中止 `Init` 或 `NavTo`。应用时机仅在导航进入目录时；
    已打开同路径的另一槽位字段完全不被触碰（同目录两面板各自保留状态）。旧全局键在 VM 轨保留
    兼容写入，新轨按目录键覆盖，无需破坏旧键迁移。
  - **预览状态机与令牌世代**：侧边预览（`preview_on`）与快速查看浮层（`quick_view_open`）共享
    同一 `preview_*` 数据面（单一焦点事实源，无副本漂移）。`PreviewRun` 每次将 `pv_seq` 与
    `pv_scan_seq` 同时递增并清空内容字段：文本异步回包走 `PvCommitText`、图片 URI 走
    `PvImgApply`、目录统计回包走 `PreviewSizeApply`，三个提交入口统一校验 `pv_seq`（或
    `pv_scan_seq`）+ `panel_id` + `dir_load_seq`/`preview_f_path`/`preview_dir_root` 五元组，
    失配只计 `pv_stale_dropped`/`dir_stale_dropped` 丢弃。目录大小状态机为
    `idle →(PreviewCalcSize) running →(队列空且无错) done`、`running →(存在失败/截断) partial`、
    `running →(PreviewStopSize) stopped`；`running` 之外或目标失配的所有步进回包均不落模型。
    `PreviewCalcSize` 只建队列不立即遍历（同时置 `.running = true` 开启非 VM 宿主根定时器门；`Finish`/`Stop`/`PreviewRun`
    恢复 `.running = (load_active && !load_paused)` 使扫完或取消后自动停表）；非 VM 每个 `Tick` 最多发起一个单层
    `fs_dir_size_page`（`pv_step_busy` 防并发 `.wait`），后端以 canonical 比对剔除目录链接/
    联接点避免环遍历；任何手动停止、焦点切换、换目录或关闭预览都会递增 `pv_scan_seq` 并清空
    队列，使在途慢回包（含左侧旧面板统计）无法写到右侧新预览。快速查看关闭统一回到发起列表
    上下文（`focus_owner="main-list"`、`focus_return_count` 递增、`sel_count` 不变）。
  - **宿主媒体与大小入口能力差异**：VM 轨图片大图用 `image.thumb(path,512)` 真 URI，目录统计步进
    用同步 `fs.*` 原生（每步 ≤8 目录）；Windows ACE 非 VM 包面无 `image.thumb`/`fs.read_dir` 前端
    内联原语，图片显示元信息卡+能力提示，目录大小通过后端单层端点按需读取（实测链路与 VM 同字段
    状态机）。vue 轨后端接口同步在 `src/back/api.ts` 补齐类型与封装，生成/交互未在本计划 ACE
    车道实跑（沿 ROADMAP 记既有生成与宿主阻断债）。

## 10. 递归搜索（P1，计划 004；PLAN-016 流式重写）

- **入口与范围明示**：过滤框左侧范围 chip 在非 vue 轨显示「当前目录」与「含子目录」（`search_scope = "dir" | "tree"`，`storage` 键 `fileman.search_scope` 跨轨持久化）。当前目录走 `RefreshView` 纯快照过滤（名称+`match_case` 大小写+类型+隐藏，零重读盘）；含子目录在 Windows ACE 非 VM 与 VM 内联分支走同一流式引擎（vue 轨降级见 §12）。**搜索归属具体面板身份 `panel_id` 与查询代际 `ts_seq`**，写任务归属窗口任务管理器，两者互不影响。
- **有界无句柄协程形态（取代全量 `fs.walk` 协程提案）**：宿主 checked 后端禁模块级 `var`、无跨请求流式句柄/SSE 且单次 `fs.read_dir` 不可抢占，故由前端持有「BFS 待扫目录队列 `ts_dirs` + 队列游标 `ts_dcur` + 当前层游标 `ts_cur_dir`/`ts_cur_off`」，后端 `fs_search_page`（`impl_search_page`）只做无状态单层 `[offset, offset+limit)` 分页（`limit` 1..500，前端默认 200）并返回 `names/isdirs/sizes/mtimes` 四列 JSON、`next_offset`/`done`/`total` 与非链接子目录串 `dirs_join`、链接跳过数 `link_dirs`。后端不持有遍历状态，重启或取消后无句柄泄漏。
  - 非 VM 经 `fs_search_page(...).wait` 请求一页；VM 用内联单层 `fs.read_dir` 切片生成相同载荷并汇入同一 `TsApplyPage`。目录链接/联接点不递归入队（`fs.canonical` 与词法路径比对不同即判链接计入 `ts_link_skipped`，防自环；`canonical` 失败空串不误判链接而是入队后读取失败如实计拒读）。
  - **属性不可读不冒充 0**：条目 `fs.canonical` 非空才读 `fs.metadata`/`fs.mtime`（负值归一 `-1`），否则输出 `-1`；真实 0 字节文件 `canonical` 成功仍是 `0`。
- **流式查询状态机（`ts_state` 与 `ts_stop_reason`）**：

| 当前 `ts_state` | 触发事件 / 入口 | 下一 `ts_state` / `stop_reason` | 动作与守卫不变式 |
|---|---|---|---|
| `idle` 或已完成/已取消 | `SetSearch(q!="")` 且 scope=`tree`、`RunTreeSearch`、过滤条件生效 | `running` / `""` | `ts_gen` 先经 `SearchAbortCurrent` 递增（作废旧查询）再 `+1` 得新 `ts_seq`；清 `d_*` 与计数；队列 `[origin]`、`dcur=0`；`search_mode=true`、`search_origin=origin`；`SyncTimerGate` 开表；同步跑 1 次 `SearchStep` 出首批 |
| `running` | `SearchStep`（独立条件定时器 `every_ms: 80, when: ts_strs[1]=="running"` 或显式 `SearchStep` 消息；`Tick` 函数体不内联） | `running`（未完成） | 每片 ≤2 页且每页后墙钟检查 `>=20ms` 即停（至少 1 页，`ts_bools[0]` 步进锁防重入）；片内先取下一目录或下一 offset 游标，`limit=min(page_limit, 60000-ts_scanned)`；`ts_disp+1`、记录 `ts_last_disp_tok`；`ts_inflight=1` 跨 `.wait`、返回即 `0` 且 `ts_inflight_ret+1`；`TsApplyPage` 全守卫通过才追加命中并推进 `ts_scanned`/`ts_cur_off`/`ts_dcur`（视图行由 `RefreshSearchView` 物化并修正为 `d_path`） |
| `running` | 首批写入 `d_*` | `running`（不变） | 首次记录 `ts_first_ms`、`ts_first_state="running"`、`ts_first_pages`（多页语料 `ts_first_pages <` 最终 `ts_pages`） |
| `running` | 自然耗尽待扫队列 | `done` / `done` | `TsFinish("done")`：清 `ts_dirs` 与游标、`ts_queue_released+1`、`d_total=ts_hits`、`d_trunc=false`、标签含已扫/命中/跳过数与停止原因，`ts_done_ms` 记录，`TsSaveSession` 保存快照，`SyncTimerGate` 在无其他任务时关表 |
| `running` | `ts_hits>=2000` 或 `ts_scanned>=60000`（生产端限流） | `done` / `hit_cap` 或 `scan_cap` | 页 `limit` 生产端钳剩余扫描预算、页内循环命中/扫描到上限即 break、不再入队 `djoin` 新子目录；`d_trunc=true`、保留 60000/2000 上限提示文案；后续 `SearchStep` 零派发 |
| `running` | `SearchCancel`（取消搜索钮） | `cancelled` / `cancelled` | `ts_gen/ts_seq` 立即递增作废旧包，再 `TsFinish("cancelled")`；**保留** `search_mode` 与部分命中 `d_*`；迟到包被守卫丢弃只增 `ts_stale_dropped` |
| `running` | `ExitTreeSearch` / 结果态 `SetSearch("")` / 真实目录 `NavTo`（`ResetDirectory`）/ `ScopeToggle` / 新词 supersede | `cancelled`（原 running 时 `SearchAbortCurrent`）或 `idle`，或新查询 `running`；`ts_stop` 为 `exit/nav/scope/superseded` 等 | `SearchAbortCurrent` 递增代际（`ts_gen`/`ts_seq`）、`ts_inv+1`、若原 `running` 则 `ts_q_rel+1`、清当前 `panel_id` 会话槽；`ExitTreeSearch` 由 `TsRestoreOrigSnap()` 从 `ts_strs[6]` 恢复进入搜索前的原根 `d_*` 快照（`current_path` 保持原根、零重读盘，`search_mode=false`）；`RunTreeSearch` 随即以全新 `ts_seq` 重建会话 |
| `running` | 根目录不可读（首页 `dir==ts_root && off==0` 且 `ok=false`） | `done` / `root_denied` | 标签标明「根目录不可读」，不伪装正常空结果（`search_mode` 结果集为空但停止原因显式） |
| `running` | 子目录拒读/读取失败（非根 `ok=false`） | `running`（继续其余子树） | `ts_err_dirs+1`、`ts_skipped+1`、跳过该目录当前游标归零继续；完成时标签附「含 N 个目录拒读/不可读未覆盖」 |

- **回包守卫与正交计数**：`TsApplyPage` 接受条件为 `ts_strs[1]=="running" && tok==ts_nums[1] && pid==panel_id && pid==ts_strs[0] && dir_p==ts_strs[5] && off==ts_nums[3] && ts_nums[4]==dir_load_seq && search_mode`。拒绝分支只递增 `ts_nums[20]`（快照 `ts_stale_drop`）后 `return`；`ts_nums[21]`（`ts_stale_writes`）恒 0。在途调用返回（`ts_nums[24]`/`ts_inflight_ret`）与队列资源释放（`ts_nums[26]`/`ts_q_rel`）分槽计数，可直接区分「已停止派发」「物理调用已返回」「遍历缓冲已释放」。
- **大小/日期区间边界**：字节闭区间 `[min,max]`（空不限）与 UTC 日期闭区间（起日 00:00:00 至止日 23:59:59 epoch 秒），仅约束普通文件；上下限倒置结果为空集并在 `ts_filter_note` 说明，非法输入附说明不崩溃；相关筛选激活时负值未知属性不命中并计 `ts_skipped`，未激活时可命中但保留负值 `--`。
- **切侧面板会话与可见优先**：工作会话身份存于 `ts_strs[0]`（`ts_pid`）。`SearchEnsureSide` 在 `ts_strs[0] != panel_id` 时先 `TsSaveSession()`（把当前工作 `ts_*` 与 `ts_dirs` 序列化为 33 项 JSON `parts`）保存换出侧会话到独立槽位（槽 1 `ts_strs[13..15]`、槽 2 `ts_strs[16..18]`，按 `panel_id` 匹配，不随 `l_*`/`r_*` 交换块错位），随后 `TsPruneClosed()`，再 `TsLoadSession()` 恢复目标 `panel_id` 会话到 `ts_*`（空槽置 `idle`），最后对当前活动会话检查 `ts_nums[4]==dir_load_seq && search_mode`（不符才取消旧会话），避免误用新侧 `dir_load_seq` 取消换出侧运行中搜索。切出侧搜索暂停步进、代际与游标不动，切回 `ts_seq` 原值继续，`SearchStep` 定时器 `when` 重新满足后自动续跑；被收起非存活槽的会话由 `TsPruneClosed`（`SearchEnsureSide` 内调用，`!dual_on` 时清除 `pid != panel_id` 的槽）清除并递增 `ts_close_cancel` 与 `ts_gen`/`ts_inv`。

## 11. 写操作强化（P0，计划 002）

- **递归删除**：`file.remove_dir_all(path)`（§1.5 验证）——确认模态分级：
  单文件（现行文案）/ 空目录（现行）/ 非空目录（「该文件夹包含 N 个
  项，将全部永久删除」——N 由快照子目录计数协程预取或 read_dir 计数
  兜底「多个项」）。多选批量删除 = 逐项同规则 + 汇总 toast。
- **粘贴冲突解决**：目标已存在时弹三选模态（alert-dialog）：
  覆盖（copy_recursive 直覆盖 / rename 覆盖）/ 跳过 / 保留两者
  （目标名自动 `原名 (2)` 递增——exists 循环探测）。多选批量内同名
  冲突记住当次选择（「对剩余 N 项应用此选择」checkbox）。
- **PLAN-013 显式源/固定目标任务边界与失败保护**：
  - 剪贴板存储（`paste_queue`/`clipboard_*`）与执行任务队列（`job_queue`）分离；
    跨面板专用复制/移动只写 `job_queue`，剪贴板字段原封不动（`job_from_clipboard`
    区分来源，剪贴板 cut 也只在全成功后清剪贴板）。
  - 提交即固定源路径清单快照与绝对目标目录 `xfer_target_dir`（`StartJob` 非 VM 分支
    用局部 `fixed_target` 跨 `.wait` 持有）。宿主单 UI 线程在同步 `fs_copy_recursive`
    内部不可抢占（PLAN-011 能力表），后台进度/取消增强归 PLAN-016；本计划保证已提交
    任务的目标绝不随后续焦点/位置/导航/收起变化而改写，且完成只刷新仍显示受影响
    目录的可见槽各一次（纯复制不刷新未改动的源目录）。
  - 顺序红线：同路径 `same_path` 与自嵌 `inside_source` 在冲突判断和任何删除/覆盖
    前拦截（前端 `conflict_decision` 与后端 `impl_copy`/`impl_move` 双侧同判据），
    移动跨卷由 `volume_root_of` 显式拒绝并保留源与旧目标。
  - ACE 包面 `onmouseup`/`on_release` 不接入桥（`PointerEvents` 只有 enter/leave/
    motion，release 硬编码 None），`PenArea` 光标一出本元素 bounds 即派发 `PenE`
    收笔（探针实证跨元素按住拖动收到 `PenS→PenM…→PenE` 后离开元素即终止），宿主也无
    全局鼠标按键状态内建函数（`WIDGET_HOST_OPS` 闭目录）。因此跨面板拖放与分隔条
    采用宿主事件完备的等价交互：拖放为「源侧显式发起（固定源清单）→ 目标侧常显方向
    与复制/移动意图提示条（`l_drop_label`/`r_drop_label`，可切换复制/移动）→ 点击
    目标落盘按钮或行确认（走同一 `StartJob` 保护）→ Esc 或取消按钮零写盘取消」；
    分隔条为「点击抓取（`SplitToggle`）→ `mouse-area onmousemove` 实时按比例调整
    （30–70% 夹取，`SplitMove` 调纯函数 `split_ratio_pct`）→ 再点分隔条/Esc/移出区域结束」。
    栏宽样式统一由 handler 尾部/`Init` 的同构内联样式块（生成器模板展开）生成：
    `Init` 从 `AUTO_VM_WINDOW` 解析 `win_w_logical`（异常回退 1200）；因包面 `w-[N%]` 在
    本双栏行容器不产生比例变化，宽屏（`win_w_logical >= 1024`）采用左栏像素宽
    `w-[left_px px]` + 右栏 `w-full` 剩余填充（两侧纯 `flex`），窄窗（`< 1024`）采用
    活动侧 `w-full` 单显 + 非活动侧 `hidden` 收纳（避免窄屏右栏挤压）；`SplitMove` 已纳入体外预热缓存（包外 fixture 不支持浮点实参，
    正式测试以纯函数值 + `left_pct` 驱动的 handler 样式重算 + 收敛截图像素宽差验证）。该手势差异与受阻
    原生按住释放链在 SPEC、README 与交付报告中如实披露，不静默删掉拖放语义。

### 11.1 PLAN-016 窗口级后台文件任务状态机与恢复（SD-02）

- **职责边界**：搜索/目录读取等读任务归属面板 `panel_id` 与代际；文件写任务归属窗口任务管理器。提交入口把不可变源清单冻结到 `task_items` 并固定 `job_target_dir`，执行只读这两个字段；写任务与 AutoGet 下载队列彻底分离（不读写 `download_*`/`downloads_*` 或 `explorer_download_*`）。同一窗口单活动写任务（`cross_busy` 互斥），多任务队列并行维持展望。
- **任务状态转换（`job_state`）**：

| 当前 `job_state` | 触发事件 | 下一 `job_state` | 落盘与计数不变式 |
|---|---|---|---|
| `idle` / 终态（`done`/`partial_failure`/`failed`/`cancelled`） | 提交入口设 `job_queue`/`xfer_target_dir` 后 `StartJob` 校验通过 | `queued`（提交内同步首片后即可能转 `running` 或终态） | 深拷贝 `task_items` 与 `job_target_dir`；`job_total_count=len(task_items)`；全部 `ji_state="queued"`、`ji_exec_n=0`；`job_seq+1`；`cross_busy=true`；保存初始日志；首片 `JobStep` |
| `queued` | 下一次 `JobStep`（提交内首片、独立 80ms 条件定时器或显式 `JobStep` 消息；`Tick` 函数体不内联） | `running` | `JobSetState("running")` 同步 `job_last_status="running"` 与中文标签 |
| `running` | `JobStep` 小片循环（≤4 项且 <25ms，至少 1 项）逐项调 `JobExecItem` | `running`（仍有 queued 项） | 跳过非 `queued` 项游标前进；当前项 `ji_state="running"`、`ji_exec_n+1`、`job_inflight=1` 调 `fs_transfer_item`（VM 内联分支同判据）；返回 `job_inflight=0` 且 `job_inflight_returns+1`；按 `ok/skipped/fail` 写 `ji_state`/`ji_dst`/`ji_err`/`ji_line`；`JobRecount` 保证 `ok+fail+unexec==total` |
| `running` | `JobExecItem` 后端返回 `conflict=true` 且本次 `choice=="ask"`（策略 `ask` 或 `host` 下 VM） | `waiting_conflict` | 该项保持未终结（`ji_state="waiting_conflict"`），`paste_i` 不前移，`job_conflict_idx=k`；后端本次零写入，旧目标字节不变；`paste_conflict_open=true`；`cross_busy` 保持 true；重入提交被 `cross_busy` 拒绝 |
| `waiting_conflict` | `PasteConflictResolve("overwrite"/"skip"/"keepboth")`（或外部非法值归一为 `reject`） | 先回 `running`（再按结果转终态或下一 `waiting_conflict`） | 对同一 `k` 以显式 choice 执行 `JobExecItem`；`paste_all_choice` 在 `paste_conflict_apply_all` 时记忆；未再次等待冲突则 `paste_i=k+1`、状态回 `running` 并继续 `JobStep`；若期间收到取消则走取消收尾 |
| `queued`/`running`/`waiting_conflict` | `XferCancel`/`JobCancel` | `cancelling`（立即可观测） | `job_cancel_req=true`、记录 `job_inflight_at_cancel`、关冲突弹窗、toast/进度标「取消中」；已落盘 `ok` 项不清除 |
| `running`（或 `cancelling`） | `JobStep` 片尾/循环顶检测到 `job_cancel_req`（在途项已先返回并记账） | `cancelled`（经 `JobFinalize(true)`） | 所有剩余 `queued`/`running`/`waiting_conflict` 项改 `cancelled` 并计入未执行、`job_cancel_marked` 累计；`JobRecount` 三桶之和等于 `job_total_count`；`cross_busy=false`；`refresh_pending_task=(job_ok>0)`；写终态日志 |
| `running` | `paste_i` 越过全部 `task_items`（所有项终态） | `done`（`fail==0`）/`partial_failure`（`ok>0, fail>0`）/`failed`（`ok==0, fail>0`） | `JobFinalize(false)`；`job_last_status` 对 `failed` 镜像为 `"partial_failure"` 兼容 PLAN-013 谓词；toast `error` 当有失败否则 `success`；汇总 `job_summary` 含成功/失败/未执行与目标， `job_next_hint` 给原因与重试入口；写终态日志 |
| `partial_failure`/`failed` 等终态（非活动） | `JobRetryFailed` | `queued` → `running` | 仅把 `ji_state=="fail"` 项改回 `queued`（其余不动），`job_total_count`/`job_seq` 不变，`paste_i` 指向首个失败项；执行时后端重新查冲突/权限，`ji_exec_n` 只对实际重跑项 `+1`（已成功项不重跑）；零失败项纯 no-op |
| 任意状态 | `JobDismiss` | 状态不变 | 只置 `job_card_open=false`（非活动任务清空 `x_label`），不动磁盘与 `task_items` |
| 进程运行中（未承诺续传） | 进程退出/被杀后新进程：`Init` 读 `fileman.job_journal` 到 `ts_strs[26]` 并置 `ts_bools[6]=true`，任务卡显示「恢复并核验日志」按钮（或显式 `JobRestoreVerify` 消息触发）执行一次 `JobRestoreVerify`，入口自清 `ts_bools[6]=false` | 原终态保留；原未终结态 → `cancelled`（`job_summary` 注明「重启核验 · …（重启恢复，未自动续传）」） | 从 `storage` 的 `fileman.job_journal` 重建 `task_items` 与 `ji_*`，未完成项映射 `cancelled`；`fs_verify_paths` 批量核验目标落点存在（`ts_nums[49..51]`）与未执行 cut 源缺失计数（`ts_nums[52]`）；不自动派发写项、`refresh_pending_task=false`、`cross_busy=false` |

- **完成精确刷新与搜索视图保护**：`Tick` 的 `refresh_pending_task` 块沿用 `orig_side_t` 工作上下文保存/恢复，只刷新 `xfer_affect_dirs` 命中且非 `search_mode` 的可见槽各一次；离开目标目录的面板、另一侧无关目录及其选择不受影响。`task_items` 深拷贝在 `StartJob` 内一次完成，后续修改 `job_queue`/`xfer_target_dir` 不影响在跑任务。
- **写入口与后端契约**：新增 `fs_transfer_item`（单项目逐项执行）、`fs_search_page`（单层有界游标页）、`fs_verify_paths`（批量落点存在核验），均遵守 `#[api]` thin 委托普通 `impl_*` 函数（不触发 a2r 内联转译面问题）且无模块级可变状态；`src/back/api.ts` 同步声明与 fetch 客户端。`fs_transfer_batch` 保留导出兼容外部消费者但新引擎不再调用；`PasteLoop`/`PasteOne` 保留源码兼容而不再由 `StartJob` 驱动。

## 12. vue 轨降级口径（扩展）

| 能力 | vue 轨形态 |
|------|-----------|
| 读盘/导航/过滤/排序/渐进渲染 | 后端 fs_list 全量 entries → 前端快照/派生同构（本设计零差异） |
| 多选/批量复制粘贴 | 写面 VM 专属（既有守卫 toast 维持） |
| 缩略图（列表/网格） | `__vmOnly` 恒空 → FileIcon（既有） |
| 预览面板-文本 | api.at 新端点（§9） |
| 预览-图片/目录摘要 | VM 专属降级文案 |
| 递归搜索（PLAN-016） | 非 vue 轨（含 ACE 非 VM 与 VM）走流式页引擎；vue 轨不显示范围 chip、`ScopeToggle`/`RunTreeSearch` 明确提示降级并保留当前目录 `RefreshView` 过滤 |
| 键盘面 | 双轨一致（actions + onkeydown 生成面同源） |

## 13. 测试策略

- desktop_mcp.py 扩展用例族（注入式驱动，既有 T1-T14 不动语义只适配
  断言面）：
  - T15 排序/过滤/隐藏交互后快照不重建（行为等价断言：交互前后
    selected 路径保持 + 计时门 P-2）；
  - T16 渐进渲染：mkbig 3000 项目录 → 首屏 ≤300 行 vtree 计数 +
    GrowRender 后窗口扩展 + view_total 恒 3000；
  - T17 多选：fixture 注入 sel_paths → 统计/批量删除副本目录断言；
  - T18 键盘：autoui_keyboard 派发 ↑↓/Enter/F2/Delete/Ctrl+A 断言；
  - T19 冲突三选：testdata 副本构造同名 → 覆盖/跳过/保留两者三分支；
  - T20 递归删除：嵌套 testdata 副本删除后 fs 断言子文件不存；
  - T21 预览面板：文本头/图片 URI/目录摘要三态断言；
  - T22 递归搜索：nested 子树命中 + 世代取消（改 q 后旧结果不被采纳）。
- 性能断言：tests/perf_check.py（复用 McpClient）——P-1/P-2/P-4/P-5
  计时，容差 ±50%，超限 fail（软门：环境注记 waiver 机制——dev 机
  负载波动人工豁免记录）。
- 构造工具：tests/mkbig.py（N 参数生成临时目录，用后清理）。
- 双轨验证：autoui-verifier 技能 parity 对拍（新 UI 面纳入）。

## 13.5 PLAN-001 执行内裁决回写（2026-10-04，rev 2 后实测修正）

- **R2 裁决（否决）**：`fs.entries` 流式臂否决——for-in 消费
  iterator_id 得 0 事件（探针实证）；iterator_id 非 .at 可迭代物。
- **新墙登记（框架侧）**：VM **记录对象创建**在 ~3k-10k 间离散故障
  （3k 导航 0ms 健康 / 10k handler 中止：current_path 已写、快照永不
  落；1 万次标量 push = 0ms 对照）——§6 两臂均不可达，终裁 =
  **平行标量数组快照**（§2 数据层改形态，B12 已证）+ SNAP_CAP=8000。
- **§5 排序形态修正**：原生 sort_by 在 app VM 会话不可链（Undefined
  symbol: sort.sort_by）；比较器 let 绑定记录疑深拷贝（240s/10k 症，
  no-let 亦未根治记录墙）——终态 = 键预计算（rank int + pad10 键 +
  name 次级键）+ 三平行列表归并 `sort_indices`。
- **§6 两臂退役**：read_dir+parse 本身 0ms@10k（探针），墙不在解析
  在记录；分批物化不需要（平行数组快照 0ms 级）。
- **R1 规避确认**：全程零闭包；比较逻辑内联/键化。
- **R4 落地**：onscroll 臂弃（MCP 无可验证触发通道），哨兵行
  （onclick+onmouseenter）+ 加载更多按钮双保险。
- 测量学：MCP fixture 墙钟 = 仪器噪声（~3s@200 行模型）——一切性能
  断言走应用内计时。

### 13.6 002-004 执行内裁决回写（2026-10-04）

- §7 多选：sel_paths 路径键落地（checkbox onchange 事件面实证可用）；
  批量队列记录形态 ≤500（预算墙下安全档）。
- §8 键盘：actions + onkeydown 双面落地；handler 返回值不可用
  （守卫全内联）；ui.focus 未接线（Ctrl+F 延后）。
- §9 预览：spawn 闭包捕获未证 → 目录摘要 = Tick BFS 分批（世代=根
  路径）；防抖弃（点击节奏直跑）。
- §10 搜索：协程设计退役 → **同步 walk + 结果即快照**（d_* 复用，
  下游能力免费获得）；fs.walk 实测不含目录条目（文档歧义在案）。
- §5.1 自然排序：natural_key 键缓存于快照（逐次计算在 8k 耗尽
  Tick 预算——见下）。
- **§14-R9（新）：VM 每 handler 链 10M 指令硬上限**（超限事务性回滚）
  ——PLAN-001"记录对象墙"的最终解释；对策 = 预算拆链
  （pending_refresh 下一拍执行派发）+ 重计算缓存。

### 13.7 PLAN-005 执行内裁决回写（2026-10-04）

- **§1.10 自适应内联**：拆链的固定 0~250ms Tick 等待是用户实测导航卡顿
  主因 → `d_total ≤ INLINE_CAP(4000)` 导航/搜索尾部内联 RefreshView
  （零 Tick 延迟），>4000 保留 pending_refresh 保险（预算墙 ~9k 链，
  4000 内 ≥2x 余量）。分臂证据 = `last_snapshot_ms` 延迟臂哨兵 -77
  （RefreshView 不重写该字段，单次观测可判）。
- **§14-R10（新，框架侧债）：VM 轨 handler 对新增 model 字段的写入不可
  经 state 桥观测**——fixture 写入可见、handler 写不落（执行内隔离
  实证：fixture 写 nav_t0=777 可读回；handler 内裸赋值与 local 中转
  两形态均不落；老字段 handler 写恒可靠）。PLAN-005 原设计的
  nav_t0/last_nav_ms 导航全程计时仪器因此退役——诊断仪器一律用既有
  老字段承载。
- **§3 popover 条件挂载**：content 内 9 钮包 `if .ctx_id == item.id`，
  闭合行空 content——F-2「closed 态内容泄漏参与布局」面清零，闭合态
  控件爆炸（~9 钮/行）消除；vue codegen 生成 `<template v-if>` 内层
  条件（冒烟在档）。行计数断言面迁 checkbox 口径（每行 1 + 常驻 2：
  表头 + 关闭态粘贴冲突模态「应用到剩余」——closed alert-dialog 内容
  亦在树）。
- 测试通道注记：带 int 载荷的 ItemCtx 事件不可经 fixture 触发
  （PLAN-659 严格预检）；popover 打开态用 ctx_id 状态直喂等价驱动
  （open 绑定态）。

### 13.8 PLAN-006 执行内裁决回写（2026-10-05）

- **§4 分片展开 = read_dir BFS（非 fs.walk）**：VM 轨 `fs.walk`
  （auto.file.walk）walkdir 过滤只产**文件**路径（无目录、无根、分隔符
  随 OS）——父目录链与 mkdir 作业无从推导；且 walk 输出去重父目录需
  O(n²) 线性扫描（2 万文件 × 数千父目录远超 10M 预算）。改 `fs.read_dir`
  BFS：mkdir 作业随子目录发现序前置、文件作业随序入队，父目录天然去重
  单趟建成；前缀手术在归一分隔符空间做（`Str.replace("\\","/")`，两侧
  均为源路径派生，构造性无 mismatch）。≤200/超 2 万回落直接
  copy_recursive 语义不变。
- **x_* 新字段的验收观测通道（R10 债下的 verify_p6 范式）**：state 桥
  读新字段不可靠（fixture 写可见、handler 写不落，§13.7/R10）——
  verify_p6 主通道 = **渲染投影**（进度串文本/取消钮在场 ⇔ x_label
  非空 ⇔ 传输臂活跃；vtree/find 读渲染树即 VM 活状态）+ **磁盘效应**
  （目标文件计数）；x_* state 读仅旁证。判活禁用 `find(label="取消")`
  ——closed 态 alert-dialog 取消钮亦在树（§13.7 常驻 2 口径），恒真
  污染。
- **Tick 节奏实测**：`interval` 标称 250ms，实测 Tick ≈ 40-125ms/拍
  （1203 作业传输 ~2.5-4s，2403 作业 ~5-11s 波动）——boot 3-tick 实际
  ≈ 375ms；传输/引导相关的时序断言一律以状态收敛为准，不按标称拍数
  折算墙钟。
- **AC-04 启动口径**：`tick_count==3` 断言不可外部观测（tick 计数
  boot 后继续累加）——落证 = 防挂起粗门（MCP 起至 booted ≤6s，实测
  基线 ~4.4s，含窗口/VM 初始化）+ Tick 心跳 + 套件 ×3 轮全绿
  （boot 竞态回归真门）。
- **AC-05 hover 门控驱动形态**：RowHover(int) 不可经 fixture 注入
  （int 载荷限制，§13.7 同病）——用 RowLeave（无参）+ hover_id 状态
  直喂双向断言（大目录门控保持 / 小目录正常复位）；RowHover 与
  RowLeave 门控为同构首行，代码审计补 RowHover 面。

### 13.9 PLAN-011 测量边界与基线（2026-12-22）

- **绑定快照**：真实窗口基线采自 `cf8fc0d`（产品文件同授权的
  `fb6e71a`），Windows ACE checked package lane、debug 预编译
  `auto-ui-tool`（SHA-256 `13e77f3a…`）。PLAN-012 的布局在基线后合入
  `main`，所以这里的数值只属于该快照，不等同于新布局；环境、样本和
  逐次值见 [PLAN-011 报告](reports/plan-011.md) 与
  [原始记录](reports/plan-011-raw.json)。
- **输入和帧**：`tests/measure_browse.py` 用真实 Win32 `SendInput` 输入，
  用 `PrintWindow(PW_RENDERFULLCONTENT)` 抓真实窗口画面，亮墨文字掩模
  区分结果变化与行悬停。`t_input` 为鼠标释放或过滤键按下之前；首行
  可见、首屏元数据齐备、首屏可操作、枚举完成分列。抓帧返回时间是外部
  观察上界，不是 DWM 呈现时间戳；共享桌面的抓帧中位约 80 ms，测到的
  高方差原值均保留，不用于静默机的阈值判断。
- **分位数**：每组至少 20 次真实输入尝试；有效样本升序第
  `ceil(0.50×n)`/`ceil(0.95×n)` 项为 p50/p95；超时和失败单列、不删除；
  n=0 时不分位数。应用内 `last_snapshot_ms/last_derive_ms` 只解释构成
  （历史口径见 §13.5–13.8），不替代用户等待。p50/p95 必须能从原始 JSON
  重算，`tests/measure_browse.py analyze <raw>` 为复算入口。
- **首屏与枚举**：500 项基线 `d_real_total=d_total=500`、未开隐藏时
  `view_total=483`（17 个 dot-hidden 是规则过滤，不是缺失）；首行和
  元数据在同一个画面上出现。ACE 到 5000 项及以上在 `Tick` 就被
  `InstrSteps: execution exceeded 1000000 instruction steps` 拒绝，
  `booted=false`、可达 0，没有有效时延样本；8001/10000 缺失清单单列。
  0 项目录能加载但本轮测量器没有取到可确认的冷启动稳定帧，不记有效时长。
- **宿主边界**：ACE checked 的读盘是整包同步，无异步列举/底层取消/
  双面板并行；`render_cap` 只是固定窗口，滚动偏移与可见范围没有宿主
  信号。应用可先做分批元数据、固定窗口和协作取消；异步目录句柄、
  可抢占 I/O、请求代际和可见范围需要框架支持。Vue 生成在
  `source.module-missing: module fpack::fp_download_list: unknown module back.api`
  阻断（无帧信号）；Linux A2R 本轮既无 Linux 工具/就绪包也未运行，
  不得记通过。能力矩阵与复测依赖见报告 §6。

## 14. 风险与验证点登记

| # | 风险 | 缓解 |
|---|------|------|
| R1 | sort_by 比较器闭包捕获未证 | 8 具名比较器规避（§5），零捕获 |
| R2 | fs.entries for-in 消费无先例 | 臂 B 回落保底（§6），首任务探针裁决 |
| R3 | natcmp 万级超预算 | 性能断言门 → 回落字典序 + 债册 |
| R4 | onscroll 扩窗 VM 无回调面 | 三层扩窗叠加，1/2 保底（§4） |
| R5 | file.remove_dir_all 裸名解析 | 首任务 10 行探针；失败则 ffi 侧补别名属 auto-lang 变更（触发跨仓 plan，升格决策） |
| R6 | sel_paths contains 万级选中 O(n²) 投影 | 批量操作 cap 500 门（§7） |
| R7 | Tick 分批物化与用户交互竞态（翻页中排序） | snapshot_progress 期间排序/过滤可用（对已齐子集），补齐后一次性稳定重排（§6 不变式） |
| R8 | spawn 协程异常静默 | 协程内 try 面缺失（.at 无 try）——发送侧世代自弃 + 超时看门狗（Tick 计数 > N 拍无进展即标记搜索失败 toast） |
| R10 | VM 轨 handler 写新增 model 字段经 state 桥不可见 | 诊断仪器用既有老字段承载（PLAN-005 last_snapshot_ms 哨兵范式）；框架侧债（§13.7） |

## 15. 计划映射与 SPEC 演进

| 计划 | 本档章节 | SPEC.md 增量 |
|------|---------|-------------|
| 001 性能基座 | §2-§6 | §1 数据层重写（三层分离/渐进渲染/原生排序） |
| 002 键盘批量 | §7-§8、§11 | §4 文件操作扩展 + 新 §键盘面 |
| 003 预览面板 | §9 | 新 §预览 |
| 004 搜索收藏 | §10 | 新 §搜索与收藏 |
| 005 交互响应 | §1.10、§3 | §1.10 自适应内联 + §3 菜单条件挂载（SD-0051..0053） |

每计划 merge 时同步：app README 功能清单、REQUIREMENTS 状态列、
本档状态行 revision 绑定。
