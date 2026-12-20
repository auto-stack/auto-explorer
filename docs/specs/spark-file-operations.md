# SD-01 · Spark 文件操作与失败恢复规范

- **来源计划**：[PLAN-008](../plans/archive/008-m35-spark-file-manager.md)（M3.5 S5b · C04）
- **适用平台**：Linux AArch64（`spark-805f`，X11 解锁会话）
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
- **A2R 跨仓阻断**：经 `auto-ui` `PLAN-282`（`a257c045`）修复后，`emit-aunix-a2r-app` 发射 `rc=0`（`rust-ui`，无 UTF-8 panic，无 `package::package` 语法错），但编译仍受 `PLAN-027` 显式拒绝门禁（15× `<button> prop title`、1× `<col> event onkeydown.up`、1× `<button> prop disabled`）及缺失 `fs`/`file` VM 内建函数阻断（196 个编译错误，见 `auto-ui/docs/reports/plan-282.md`）。`a2r-independent` / `a2r-rq` 保持 `blocked`，移交 `auto-ui` / `UI-278` / `OS-102`。
