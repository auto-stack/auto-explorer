# SD-01 · Spark 文件操作与失败恢复规范

- **来源计划**：[PLAN-008](../plans/archive/008-m35-spark-file-manager.md)（M3.5 S5b · C04）
- **适用平台**：Linux AArch64（`spark-805f`，X11 解锁会话）
- **来源计划（增补）**：[PLAN-009](../plans/archive/009-m3-explorer-a2r-file-flows.md)（A2R 真窗与失败保护，见 §6）
- **来源计划（增补）**：[PLAN-018](../plans/archive/018-m35-spark-window-file-operations.md)（首发文件打开与 RQ 窗内业务，§3、§6）
- **来源计划（增补）**：[PLAN-1445](../../../auto-lang/docs/plans/archive/1445-m35-spark-explorer-aac-term-repairs.md)（SD-01：AV 受限普通文件打开、拒绝反馈、独立窗与 RQ 真实输入稳定化，§3、§6）
- **来源计划（增补）**：[PLAN-016](../plans/archive/016-search-transfers.md)（流式递归搜索与后台文件任务、取消/冲突/重试/重启核验，§3、§4、§6）
- **对应源码**：`src/front/app.at`、`src/front/components/fs_util.at`、`src/back/api.at`、`src/back/downloads.at`

## 1. 运行拓扑与隔离边界

- **组件依赖**：`auto-explorer` 依赖同源组件 `../auto-get/src/front/components`（`auto-get` `0b49579e97f08d701b1271f3b40519bd17c5209c`，与 OS pin `d601ef964c70407a20e61c1855ff72984919a3d3` 零差异）。
- **环境隔离**：验收运行隔离 `HOME`、`XDG_CONFIG_HOME`、`XDG_DATA_HOME`、`XDG_STATE_HOME`、`XDG_CACHE_HOME`、`XDG_RUNTIME_DIR`、`TMPDIR` 与 `AUTO_EXPLORER_ROOT`，并清除 `USERPROFILE` 与 `AUTO_GET_DAEMON`；`AUTO_EXPLORER_ROOT` 仅作测试样本根，不构成 OS 权限边界。
- **冷缓存行为**：在全新空 `XDG_CACHE_HOME` 下，ARM64 调试态 `auto-lang/ace-widget-cache/app-fast-v1` 的首次编译会产生约 22 秒冷延迟，可能导致脚本相邻 `Tick` 与异步 `.wait` RPC 交叠；验收脚本通过隔离目录内的共享缓存预热消除该冷启动抖动，不触碰宿主 `~/.cache`。

## 2. 路径、大小写与面包屑坍缩

- Linux 文件系统下 `a.txt` 与 `A.txt` 严格区分大小写并保留独立 SHA-256（`V-01`：`甲 目录` `d_total=2`）。
- 搜索过滤（`app.at::RefreshView`）使用 `.d_name[i].contains(.search_q)`，呈区分大小写子串匹配（`V-01`：`SetSearch:A` → `view_total=1`，`SetSearch:.txt` → `view_total=2`）。
- 面包屑（`fs_util.at::build_crumbs`）按 `parent_of` 向上回走，`parent_of("/tmp") == ""`；当段数 `> 5` 且未展开时置 `crumb_gap=true`，展开后置 `crumbs_expanded=true`、`crumb_gap=false`（`ace_acceptance.py::test_01`）。

## 3. ACE 与 VM 实际命中路径分界

| 能力 | ACE 轨（`Env.track() != "vm"`，Spark AV 实测路径） | VM 轨（`Env.track() == "vm"`） |
|---|---|---|
| 目录列举 / 导航（PLAN-014 SD-01 更新） | 非 VM `NavTo` 根 handler 内联单次 `.wait` `fs_first_batch`（合并返回 `fs.read_dir` 原生字典序全名表（含 dot 全量）与首页 `480` 项三列属性（参数后端钳 `1..700`），按 `total_n` 循环预填三列后写回首窗属性并发布含前 120 个非 dot 项的前缀 `b0`，首帧窗口含真实元数据可见）；非 VM `running` 按 `load_active && !load_paused` 门控自动启用 250ms 根定时器推进，`Tick` 零 `.wait` 纯同步每次推进 `d_total` ≤2000 并于末片自动停表（`SetLoadPaused` 可暂停/恢复），`EnrichChunk(meta_limit)` 完成名称发布并按参数补一页属性（仅原地重物化窗口不跑全表 `RefreshView`，挂起期临时停表并在退出时恢复 `running`）；`req_seq` + `panel_id` 双守卫丢弃迟到回包并计 `stale_dropped_total`，错误分 `not_found`/`denied`/`not_dir`/通用 `read` 可 `RetryLoad` 重试；`fs_names_all`/`fs_meta_page`/`fs_list` 保留兼容 | `NavTo` 同步 `fs.read_dir` 首拍物化，`Tick` 从 `vm_names_buf` 分批同步物化，无 `.wait` |
| 复制 / 移动 / 重命名 / 新建 / 删除 | `api.at::impl_copy` / `impl_move` / `impl_rename` / `impl_mkdir` / `impl_new_file` / `impl_delete` | 内联 `fs.copy_recursive` / `fs.rename` / `file.create_dir` / `file.write_text` |
| 同名冲突 | `impl_copy` / `impl_move` / `impl_rename` 直接拒绝（`toast_kind="error"`，源与旧目的不变） | `PasteConflictResolve`（`overwrite` / `keepboth` / `skip` 弹窗；PLAN-013 起由 `conflict_decision` 先算路由，且同路径/自嵌在弹窗前拦截） |
| 跨面板与批量复制/移动（PLAN-016 现行覆盖） | `PasteInto`/跨侧专用/拖放统一冻结到 `task_items` 与 `job_target_dir`（引擎只读二者），后台 `JobStep` 由独立 80ms 条件定时器（`when` 为任务 `queued/running/cancelling`）分片推进，提交时同步执行首片，亦可显式 `JobStep` 消息步进（每片 ≤4 项、第 2 项起前检查片墙钟 ≥25ms 即停、至少 1 项；`Tick` 函数体不内联 `JobStep`），逐项调用后端 `POST /api/fs/transfer-item`（`fs_transfer_item` → `impl_transfer_item`，单请求 1 项）。上限 500 整批拒绝不截断；`cross_busy` 期间重入拒绝不覆盖在跑任务。右键 `CtxPaste` 保留宿主既有单项立即路径 | 同一 `task_items`/`job_target_dir` 与 `job_state` 状态机，VM 内联分支在 `JobExecItem` 内用原生 `fs.rename`/`fs.copy_recursive` 执行同一记账块；不再由 `StartJob` 驱动旧 `PasteLoop`。专用跨侧命令不写剪贴板（已写未在 VM 轨实测） |
| 大目录/批量任务进度、取消与失败重试（PLAN-016） | 状态 `job_state`：`queued/running/waiting_conflict/cancelling/cancelled/done/partial_failure/failed`（`job_last_status` 全失败兼容镜像 `partial_failure`）；`XferCancel` 立即置 `cancelling` 停派发新项，在途 `.wait` 项真实返回记账后转 `cancelled`，已完成项保留、未完成项源不动；`job_ok+job_fail+job_unexec==job_total` 恒等。`JobRetryFailed` 仅重放 `fail` 项并重查冲突，已成功项 `ji_exec_n` 不变。`task_items`/`job_target_dir` 在切目录、换侧、收起双面板下不变 | 同一状态机/取消/重试逻辑（内联 I/O 分支未在本项实测） |
| 递归搜索（PLAN-016 新增） | 非 VM 支持「当前目录」过滤（`RefreshView` 零重读）与「含子目录」流式搜索：`fs_search_page`（`/api/fs/search-page`）无状态单层 `[offset, offset+limit)` 页（limit 1..500）+ 前端 BFS `ts_dirs` 队列与游标，`SearchStep` 每片 ≤8 页/<20ms 经 `TsApplyPage` 五元守卫（tok/pid/cur_dir/off/state）写入 `d_*`；`search_mode` 行 `path` 用 `d_path` 完整路径，60000 扫描与 2000 命中上限作用于生产端 | VM 内联单层 `fs.read_dir` 切片构造同款载荷调 `TsApplyPage`（代码已写未实测）；vue 轨降级保留本目录过滤 |
| 系统打开 | **PLAN-1445（SD-01）**：AV 与 A2R 共用受限 `fs.open_default` 宿主操作（`OpenItem`/`PaneOpenItem`），仅对用户选中且存在的普通文件以单参数 `xdg-open <canonical_path>` 发起请求（禁止通用 `process.spawn`、shell 拼接与符号链接打开），成功只提示 `"已请求系统默认程序打开: <名>"`，目标消失/无打开器/非普通文件均具名报错不虚报成功；不修改关联 | `OpenItem` 先验目标存在，再以单参数 `xdg-open <路径>`（Windows `cmd /c start "" <路径>`）请求系统默认程序；`spawn` 非 0 提示 `"打开失败，找不到系统打开程序: <名>"`，成功只提示 `"已请求系统默认程序打开: <名>"` |

> 本文档严格按实际命中路径声明，不将 VM 轨分支能力记为 ACE 轨已实测。

### 3.1 PLAN-014 目录读取失败分类与恢复（ACE 轨）

- 后端 `impl_first_batch`/`impl_names_all`/`impl_meta_page` 返回结构化 `FirstBatch`/`DirNamesAll`/`MetaPage`，错误类别 `error_kind` 区分 `denied`（存在/可存在目录 ACL 拒读或读取失败）、`not_found`（路径失效/不存在）、`not_dir`（非目录）、`bad_range`（游标越界异常批次）和通用 `read`。
- ACE 前端 `NavTo`/Tick 泵失败写入 `load_error_kind`（`denied`/`not_found`/`not_dir`/`read`，`bad_range` 与未知码经 `fs_util.batch_err_fields` 归入通用 `read`）并置 `list_phase="error"`，显示专属标题、详情、目标路径、「重试」（`RetryLoad`/`PaneRetryLoad`）与「返回」按钮；`ResetDirectory` 清空本槽旧平行快照避免混目，并以 `load_error != ""` 使错误界面优先呈现，**绝不把失败显示成空目录**。错误后 `RetryLoad` 重新发起分批加载可恢复有效目录。
- 分批枚举在宿主上的边界如实声明：checked `av_backend` 单路由预算 1M 步 / 2s wall 且禁模块级 `var`，无原生异步流式句柄与 SSE 支持，因此首包采用「一次 `fs.read_dir` 全名表 + 首页 480 项属性」组合端点内联加载，后续计数发布推进由纯同步 `Tick`（≤2000/次，产品态在 `load_active` 期间由 `running` 门控的 250ms 根定时器自然触发，末片自动停表）与显式 `EnrichChunk(meta_limit)` 单页属性补齐完成，`running` 按需启停避免常驻后台 `Tick` 抢占输入帧；底层单次 `fs.read_dir` 与单批元数据 syscall 不可从外部抢占取消，取消粒度为「暂停不再推进后续批次并丢弃在途旧批次回包」，不伪称 OS 级抢占。左右槽的 `load_paused`/`d_total`/`req_seq` 按 `l_*`/`r_*` 独立保存，切槽时由 `FocusPaneLeft`/`FocusPaneRight` 保存恢复。

## 4. 冲突、拒写、符号链接守卫与恢复

- **同名冲突（`V-02`）**：复制粘贴与重命名均拒绝覆盖已有文件（`toast_kind="error"`，`已存在同名项目: 文.txt`），原件与既有 `文 (2).txt` 哈希不变；冲突后新副本 `新件.txt` 复制成功并可校验哈希。
- **同路径与自嵌先于冲突/覆盖（PLAN-013 SD-02）**：`api.at::inside_source` 与
  `fs_util.at::inside_source` 统一分隔符与尾部斜杠归一（Windows 盘符路径小写比较），
  `same_path` 判同路径。`impl_copy`/`impl_move` 在 `File.exists(dst)` 同名判断和任何
  写入/重命名/删除之前先拒绝同路径（`源与目标为同一路径，已安全拦截`）与目录自嵌
  （`不能将文件夹放入自身内部`）；VM `PasteLoop`/`PasteOne` 经 `conflict_decision`
  同样在弹出冲突三选前拒绝这两类。`impl_move` 增加盘符根 `volume_root_of` 跨卷显式
  拒绝（错误含 `跨卷移动不受支持`），保证 `fs.rename` 跨卷失败前已保源。
- **跨面板目标固定与逐项结果（PLAN-013）**：提交时固定 `job_queue` 与
  `xfer_target_dir`；确认后切活动侧、交换位置、导航目标面板到其他目录或收起双栏均
  不改写目标目录，也不会把文件写到新浏览目录 X。批量上限 500、选中上限 5000；
  501 项显式返回 `rejected_over_500` 且零落盘截断。ACE 批结果含逐项
  `xfer_item_results` / `xfer_report_text` 与 `paste_done`/`paste_failed`，部分失败
  同时给出 `ok:` 与 `fail:` 项证据。完成后由 `Tick` 的 `refresh_pending_task` 块只刷新仍显示受影响
  目录的可见槽一次（经 `ReloadActiveKeep` 单次 `NavTo`，两侧同显示目标目录则各一次），
  完成后恢复原活动侧，各自保留筛选与浏览锚点。
- **权限拒绝与恢复（`V-03`）**：同一非特权 UID 先证实 `0o555` 目录不可写（`PermissionError`），再分别执行复制与剪切粘贴均返回 `toast_kind="error"`，源件 `src/keep_src.txt` 未丢失且目的未污染；恢复目录权限后同一复制操作成功且哈希一致。
- **符号链接删除守卫（`V-03`）**：`api.at::impl_delete` 拒绝沿符号链接经 `canonical()` 递归删除目标，返回 `toast_kind="error"` 及 `"拒绝沿符号链接删除目标，请仅在宿主移除链接本身"`；相邻哨兵 `sentinel_dir/keep.txt`、有效符号链接与断链 `broken_link` 均保持原样。
- **重启持久化（`V-01`、`V-04`、`test_02`）**：新起进程回读磁盘结果，`d_total`、选中项名与文件内容哈希一致。

- **PLAN-016 后台任务冲突、拒写、取消与恢复（SD-02）**：
  - 冲突能力按宿主区分：非 VM 默认 `job_conflict_policy="host"` 有效选择为 `reject`（同名拒绝，报 `已存在同名项目: <名>`，源与旧目标哈希不变）；显式切到 `ask`（`JobSetConflictPolicy("ask")` 或任务卡冲突策略按钮循环）后冲突进入 `job_state="waiting_conflict"` 三选弹窗，未获明确决定前旧目标不变，用户 `PasteConflictResolve` 选 `overwrite`/`keepboth`/`skip` 后才执行该项并前进游标；`overwrite`/`keepboth`/`skip` 也可作为默认冲突策略。覆盖仅允许普通文件→普通文件（目录同名覆盖一律拒绝以防删目录树），移动覆盖先 `rename` 失败才删同名文件再试并以「源失+标存」双条件判成，复制覆盖核对目标大小与源一致。同路径/自嵌/跨卷拦截恒在冲突判断之前。
  - 取消保源与在途边界：底层 `fs.copy_recursive`/`fs.rename` 单次原生调用不可外部抢占；`XferCancel` 先置 `cancelling` 停止新项派发，正在执行的一项真实返回后如实计入 `ok` 或 `fail`，剩余未派发项记 `cancelled`（未执行）。已完成的移动项保留目标不搬回，未完成的移动项源文件未动（`ji_src_kept` 与 Python 磁盘哈希双重核对）。失败源消失项报 `源文件不存在` 记 `fail`，不误报成功。
  - 属性不可读与链接边界（搜索）：`fs_search_page` 用 `fs.canonical(entry)` 判可读性，失败输出 `sz=-1, mt=-1`（不采用 `fs.metadata` 出错时可能返回的 0）；目录链接/联接点不递归（`canonical` 与词法路径不同判链接，防自环），计入 `ts_link_skipped`。
  - 重启持久化与盘上核验：任务日志在提交、每个非冲突等待步进和终态同步写 `storage`（`fileman.job_journal`）。新进程 `Init` 只读串缓存到 `ts_strs[26]` 并置待核验标志 `ts_bools[6]`（启动阶段零核验）；任务卡随后显示「恢复并核验日志」按钮，点击（或显式发送 `JobRestoreVerify` 消息）触发一次核验，入口即清 `ts_bools[6]`（按钮隐藏）。恢复把未终结项记 `cancelled`（未执行）、非终态任务状态置 `cancelled`，在 `job_summary` 标注「重启核验」「重启恢复，未自动续传」；再用 `fs_verify_paths` 核对日志落点存在与未执行移动源存在（快照键 `job_disk_ok_miss`/`job_cut_src_miss` 与 `job_disk_dst_ex`/`job_disk_checked`），并强制 `refresh_pending_task=false`。已完成落盘文件保留，进程退出后不自动续传；恢复只对 `fail` 项支持手动 `JobRetryFailed` 或由用户重新选择剩余源提交。

## 5. AutoGet 无服务降级与跨仓边界

- **缺服务降级（`V-05`）**：清除 `AUTO_GET_DAEMON` 后执行 `ToggleDownloads`，`downloads_open=true` 且 `downloads_error="未配置下载服务地址"`（来自 `downloads.at::service_gate` 的 `service_unconfigured`）；再次 `ToggleDownloads` 后干净关闭，随后本地复制仍 `toast_kind="success"` 且哈希匹配。下载全链路归属在途 `PLAN-007`，不在本案范围。
- **AV 双模式**：`auto-lang` `PLAN-1411`（`dc141b387`）修复 `age_package` 懒惰组件 `Tick` 模型一致性后，`av-independent` 与 `av-rq`（`rq08`、`adopted=true`、`listener_gone=true`）均 `av_tick_status="ok"`、`tick_mismatch=null`。
- **A2R 跨仓阻断（PLAN-008 时点，已由 §6 取代）**：经 `auto-ui` `PLAN-282`（`a257c045`）修复后，`emit-aunix-a2r-app` 发射 `rc=0`（`rust-ui`，无 UTF-8 panic，无 `package::package` 语法错），但编译仍受 `PLAN-027` 显式拒绝门禁（15× `<button> prop title`、1× `<col> event onkeydown.up`、1× `<button> prop disabled`）及缺失 `fs`/`file` VM 内建函数阻断（196 个编译错误，见 `auto-ui/docs/reports/plan-282.md`）。`a2r-independent` / `a2r-rq` 保持 `blocked`，移交 `auto-ui` / `UI-278` / `OS-102`。

## 6. A2R 真实窗口与失败保护（PLAN-009）

A2R 轨取 `Env.track() == "vm"`（rust-ui 代码生成把 `Env.track()` 折叠为 `"vm"`），所以 §3 表中 VM 列就是 A2R 的实际命中路径。以下各条在 Linux ARM64 开发包 `spark-arm64-dev` 的真实窗口里用真实输入（XTEST 点击与按键，每例私有 Xvfb）得出；状态只经只读诊断服务读取，不经它输入。

- **自嵌守卫**：目录不得被复制或移动到自身内部。`fs_util.at::inside_source` 与 `api.at::inside_source` 同判据；菜单粘贴、状态栏粘贴和 ACE 后端均拒绝，提示 `不能将文件夹放入自身内部: <名>`，磁盘不变。旧包会递归自嵌 365 层并报 `已粘贴`。
- **删除如实**：VM 轨删除按落盘结果报告。指向目录的符号链接删不掉时提示 `未能删除（符号链接或权限不足，请仅在宿主移除链接本身）: <名>`，链接与其目标目录保持原样；ACE 轨仍由 `impl_delete` 在动手前拒绝（§4）。
- **粘贴如实**：复制或移动后以目标是否存在为准。写入 `0o555` 目录失败时提示 `复制失败（权限被拒绝）: <名>`，源件保留，恢复权限后同一操作成功。旧包对拒写粘贴报 `已粘贴`。
- **缺服务**：未配置 `AUTO_GET_DAEMON` 时，下载面板与提交都提示 `未配置下载服务地址`，不产生文件。
- **真实下载链**：auto-get 的托管 `downloads-service`（`downloads.fpack/1`，`DOWNLOADS_HOSTED=1`，策略文件限定目录范围与凭据）监听回环时，Explorer 以 `DOWNLOADS_FP_CRED` 提交受控的回环文件，落盘字节与源一致。面板打开期间任务列表轮询，一旦有任务结束就重读当前目录，下载的文件不经离开再进入即出现在列表中。
- **打开文件（PLAN-018，PLAN-1445 SD-01 增补）**：A2R 与 AV 轨双击及 Enter 均走受限普通文件打开（`a2r_std::fs::open_default` / AV `fs.open_default`，单参数 `xdg-open <canonical_path>`，拒绝符号链接、空/NUL 路径、缺失显示及通用 `process.spawn`）。Spark ARM64 四窗真窗（`a2r-independent`、`a2r-rq`、`av-independent`、`av-rq`）以隔离 XDG 接收方取证：中文、空格、引号路径逐字送达一次，无关联类型、目标消失、缺打开器、确认弹窗占焦、错窗、断宿主均无接收记录且文件不变。成功提示只说“已请求”，不代表接收方已打开。
- **RQ 窗业务与稳定化（PLAN-018，PLAN-1445 SD-01 增补）**：`auto-ui` 完成 RQ 输入批处理与事件驱动唤醒、空闲 `DisplayList`/`RedrawAll` 去重、`tiny-skia`/`ace-syntax-runtime` `opt-level=3`、RQ 最近帧（cap 4）`onclick`/`ondblclick`/`onkeydown.*` 重校验及显式样式 `popover` 保持浮层后，打包 A2R `a2r-rq-open` 连续 **6/6** 通过（`28.97s–29.03s`，零静默重试），AV `av-rq-open` 连续 **3/3** 通过（`32.05s–33.15s`，零静默重试），`a2r-rq-files` 与 `av-rq-files` 均通过；独立 `ace_acceptance.py` 脚本通道单列记录（3/4，`test_02` 因固定脚本 tick 竞态于异步 owner 线程，未改脚本绕行）。非 RQ 独立窗对普通 `onclick` 仍维持严格同帧校验（`av-ind-open-receiver` 曾偶发 1 次 `Tick` 竞态，复跑通过）。
- **launch-dev 契约**：无效 ELF 与错包在任何进程启动前被拒绝。发射器对缺失的 FeaturePack 包不报错（`rc=0`），只在编译期失败，产品必须与 `auto-get` 并列。
- **RQ 窗**：宿主 `rqhost` 采纳窗口、出首帧、退出后监听消失均成立；宿主在末窗关闭时自行退出，每次启动需新宿主。新建文件夹可经真实输入完成：工具栏按钮与键入到达应用，提交后目录落盘（连跑 5 次均成，8.3～9.3 s）。RQ 宿主逐帧转交输入，点击偶有丢失；文件业务见下条。
同包在 ACE 轨（`tests/ace_acceptance.py`、`v01`～`v05`、`av-independent`、`av-rq`）复跑结果与各例耗时见 [PLAN-009 §9](../plans/archive/009-m3-explorer-a2r-file-flows.md) 与 [PLAN-018 §9](../plans/archive/018-m35-spark-window-file-operations.md)。§5 的“下载全链路不在本案范围”自本节起由真实下载链一条承接。错窗、断宿主与伪造记录的拒收由 `a2r-window-negatives` 反控覆盖。


- **PLAN-016 流式搜索与后台任务在 A2R 的适用边界（未实测声明）**：A2R 轨 `Env.track()` 折叠为 `"vm"`，因此代码上命中前端 `SearchStep`/`JobExecItem` 的 VM 内联分支（单层 `fs.read_dir` 切片与内联 `fs.copy_recursive`/`fs.rename`）并复用同一 `ts_*`/`job_state` 状态机。但本计划仅实测 Windows ACE 非 VM 包面车道（`--internal-vm-exec-ace`，`Env.track()=="ace"`）：VM 内联分支、Linux A2R 真窗/RQ 窗（含 RQ 既有 `<button>`/`title` 等属性编译门禁与输入桥边界）与 Vue 生成/交互均未在本项执行，不标通过。vue 轨显式降级（不显示范围 chip、保留当前目录过滤）。跨端等价性不在本计划声称范围，相关未实测面列入交付报告边界与 AutoOS DEBTS 候选。

**PLAN-013 增补边界（2026-12-22）**：

- A2R 轨仍命中 `Env.track() == "vm"` 的 VM 语义分支；PLAN-013 将冲突路由收敛到纯函数
  `fs_util.conflict_decision`（`reject_same`/`reject_inside`/`direct`/`ask`/`skip`/
  `overwrite`/`keepboth`），并将 `keepboth_candidate`（扩展名前插 ` (n)`，含 `.env`
  等无前缀扩展名边界）作为保留两者的名称生成纯函数；两者由独立纯探针
  `tests/testdata/dual_pane_pure_probe.at` 在产品函数上直接断言（skip / 保留两者 /
  覆盖 / 同路径拒绝 / 自嵌拒绝全部命中各自分支）。
- 本机环境事实（与 PLAN-011 §6 一致）：Windows ACE 为真窗实测车道；本机 WSL 无 Linux
  `auto-ui-tool` 与 A2R 就绪包，Windows 下 `AUTO_UI_ENGINE=a2r --internal-vm-exec-ace`
  尝试 150s 无证据产出（最小复现与缓存目录见 PLAN-013 交付报告），且 legacy VM 在
  Windows 已被工具退役。因此 **Linux ARM64 A2R 真窗三选落盘未在本轮标通过**：报告中
  严格区分「`conflict_decision` 生产分支选择函数真值 + 名称生成纯函数实测通过」与
  「A2R 真窗内联 `fs.copy_recursive`/`fs.rename` 分支未实跑」两个事实，不把前者冒称
  后者。待具备 Linux A2R 发射器与就绪包后按 `tests/a2r_window_flow.py` 私有 Xvfb 真窗
  补测三选落盘、同路径/自嵌与保源哈希。

