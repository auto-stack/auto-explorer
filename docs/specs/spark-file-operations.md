# SD-01 · Spark 文件操作与失败恢复规范

- **来源计划**：[PLAN-008](../plans/archive/008-m35-spark-file-manager.md)（M3.5 S5b · C04）
- **适用平台**：Linux AArch64（`spark-805f`，X11 解锁会话）
- **来源计划（增补）**：[PLAN-009](../plans/archive/009-m3-explorer-a2r-file-flows.md)（A2R 真窗与失败保护，见 §6）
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
| 目录列举 / 导航 | `NavTo` → `fs_list(path).wait` → `api.at::impl_list` | 内联 `fs.canonical` / `fs.read_dir` |
| 复制 / 移动 / 重命名 / 新建 / 删除 | `api.at::impl_copy` / `impl_move` / `impl_rename` / `impl_mkdir` / `impl_new_file` / `impl_delete` | 内联 `fs.copy_recursive` / `fs.rename` / `file.create_dir` / `file.write_text` |
| 同名冲突 | `impl_copy` / `impl_move` / `impl_rename` 直接拒绝（`toast_kind="error"`，源与旧目的不变） | `PasteConflictResolve`（`overwrite` / `keepboth` / `skip` 弹窗，见 `app.at:2446,2500`） |
| 大目录传输与取消 | 经 `impl_copy` 同步递归复制完成（`V-04` 205 项全量对账一致） | 200 项 `Tick` 分片 `xfer` 队列与 `XferCancel`（见 `app.at:2544-2641`） |
| 系统打开 / B06 原生对话框 | `OpenItem` 提示 `"文件打开仅在 VM 轨可用 — 请使用 auto run -r vm"` | 宿主打开路径 |

> 本文档严格按实际命中路径声明，不将 VM 轨分支能力记为 ACE 轨已实测。

## 4. 冲突、拒写、符号链接守卫与恢复

- **同名冲突（`V-02`）**：复制粘贴与重命名均拒绝覆盖已有文件（`toast_kind="error"`，`已存在同名项目: 文.txt`），原件与既有 `文 (2).txt` 哈希不变；冲突后新副本 `新件.txt` 复制成功并可校验哈希。
- **权限拒绝与恢复（`V-03`）**：同一非特权 UID 先证实 `0o555` 目录不可写（`PermissionError`），再分别执行复制与剪切粘贴均返回 `toast_kind="error"`，源件 `src/keep_src.txt` 未丢失且目的未污染；恢复目录权限后同一复制操作成功且哈希一致。
- **符号链接删除守卫（`V-03`）**：`api.at::impl_delete` 拒绝沿符号链接经 `canonical()` 递归删除目标，返回 `toast_kind="error"` 及 `"拒绝沿符号链接删除目标，请仅在宿主移除链接本身"`；相邻哨兵 `sentinel_dir/keep.txt`、有效符号链接与断链 `broken_link` 均保持原样。
- **重启持久化（`V-01`、`V-04`、`test_02`）**：新起进程回读磁盘结果，`d_total`、选中项名与文件内容哈希一致。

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
- **打开文件**：双击文件在 A2R 轨走到宿主打开分支，当前按 Windows `cmd /c start` 调用，Linux 开发包上只留提示，文件不变。真实文件关联未验，交 C06。
- **launch-dev 契约**：无效 ELF 与错包在任何进程启动前被拒绝。发射器对缺失的 FeaturePack 包不报错（`rc=0`），只在编译期失败，产品必须与 `auto-get` 并列。
- **RQ 窗**：宿主 `rqhost` 采纳窗口、出首帧、退出后监听消失均成立。新建文件夹可经真实输入完成：工具栏按钮与键入到达应用，提交后目录落盘（连跑 5 次均成，8.3～9.3 s）。RQ 宿主逐帧转交输入，点击偶有丢失，其余文件操作在 RQ 窗保持待验。
同包在 ACE 轨（`tests/ace_acceptance.py`、`v01`～`v05`、`av-independent`）复跑结果与各例耗时见 [PLAN-009 §9](../plans/archive/009-m3-explorer-a2r-file-flows.md)。§5 的“下载全链路不在本案范围”自本节起由真实下载链一条承接；`av-rq` 本机未跑。

