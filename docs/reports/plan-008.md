# PLAN-008 — 交付报告（M3.5 S5b · C04）

- **计划**：[PLAN-008](../plans/archive/008-m35-spark-file-manager.md)（7/7，`archived`）
- **仓库 / 分支**：`/home/zpm/autostack/auto-explorer` · `main`
- **基线提交**：`db50b88552`（草案）、`885fdfc799`（Windows 基线）
- **实施提交**：`89c66b0`（`impl_delete` 符号链接守卫、`keepboth` 溢出保护、Linux ACL 夹具与 `verify_spark_files.py` 初版）、`eca9673`（上游阻断与基线反控回执）、`ff8df60aeec985599da99a4a015116ba66a7adb4`（冷缓存预热、路径深度修正、`v01`–`v05` 实窗验证与 `SD-01` 沉淀）
- **前置上游交付**：`auto-lang` `PLAN-1411`（`dc141b387`，解除 AV `Tick` 阻断）、`auto-ui` `PLAN-282`（`a257c045`，解除 A2R emit UTF-8 panic 与 `package::package` 语法错误）、`auto-lang` `PLAN-1412`（`c1752a968`，关闭 `D-1407-01/02`）
- **独立复审**：[plan-008.md](../reviews/plan-008.md) — **`PASS`**（0 项阻断）
- **规范沉淀**：[spark-file-operations.md](../specs/spark-file-operations.md)（`SD-01`）

## 1. 交付改动

1. **`src/back/api.at` 与 `src/front/app.at`（`89c66b0`）**：
   - `impl_delete` 新增符号链接遍历守卫，拒绝沿符号链接经 `canonical()` 递归删除目标（返回 `"拒绝沿符号链接删除目标，请仅在宿主移除链接本身"`）。
   - `PasteOne` 的 `keepboth` 分支补编号耗尽拒绝与 `fs.copy_recursive`/`fs.rename` 的 `try/catch` 错误回报，防止误覆盖与虚假成功。
2. **`tests/ace_acceptance.py`（`89c66b0` + `ff8df60`）**：
   - 保留 Windows `icacls` 分支；Linux 使用 POSIX `0o555` + 同 UID 拒写验证。
   - 非 Windows 增加隔离 `$XDG_CACHE_HOME/auto-lang/ace-widget-cache/app-fast-v1` 的 `setUpClass` 预热，避免约 22 秒冷编译交叠 `CommitNew` 与后续 `NavTo`；`test_01` 测试根目录加深为 `l1/l2/l3/root` 以确定性满足 `build_crumbs` 段数 `> 5`。
3. **`tests/verify_spark_files.py`（`89c66b0` + `ff8df60`）**：
   - 覆盖 `manifest-selftest`、`av-independent`、`av-rq`、`v01`–`v05`、`a2r-independent`、`a2r-rq` 共 10 种模式，使用 `$P/_shared_cache` 共享隔离缓存，不触碰宿主 `~/.cache`。
4. **`docs/specs/spark-file-operations.md`（`SD-01`）**：
   - 沉淀 Spark 路径/大小写/面包屑坍缩、ACE vs VM 实际命中路径分界、冲突/拒写/符号链接守卫、无服务降级及 A2R 编译阻断现状。

## 2. 验证结果

### 工具链（ARM64 ELF64）

- `auto-ui-tool`：`ddc7d19fedd421184486bfb2c9ec278a3f7a9eae685a59333b23c9e2e7ec78fb`
- `emit-aunix-a2r-app`：`e458dfb070c6964492cdbef760ce60a71e45c085be04977011cf5c9017acff50`
- `auto`：`df4e2319c9b8957924dde527f405de2cab18e02b82db719576b5d1043af9064e`
- 组件核对：`auto-get` `0b49579e97f08d701b1271f3b40519bd17c5209c` 与 OS pin `d601ef964c70407a20e61c1855ff72984919a3d3` 零差异。

### 实际测试汇总（解锁 Spark X11 会话 `9776`）

| 项目 | 结果 | 关键证据 |
|---|---|---|
| `tests/ace_acceptance.py` | **4/4 PASS**（`47.898s`） | `logs/ace_acceptance_unlocked.log`（全新隔离 `HOME`/`XDG_*`/`TMPDIR`） |
| `manifest-selftest` | **PASS** | `case_sensitive_pair=true`、`uid_write_denied_verified=true`、`symlink_sentinel_preserved=true` |
| `av-independent` | **PASS** | `owner_pid=1052530`、`windows=["0x6000004"]`、`av_tick_status="ok"`、`tick_mismatch=null`、`client_rc=0`、`3542.0ms` |
| `av-rq` | **PASS** | `endpoint="rq08"`、`owner_pid=1052638`、`windows=["0x6000004"]`、`adopted=true`、`listener_gone=true`、`av_tick_status="ok"`、`tick_mismatch=null`、`5510.2ms` |
| `v01`（中文/大小写/搜索/增删改移/重开） | **PASS** | `甲 目录` `d_total=2`、`SetSearch:A` → `view_total=1`、`SetSearch:.txt` → `view_total=2`、`copied_renamed_moved_sha256=4f72f936...`、`deleted_trash=true`、`restart_d_total=1`/`demo_renamed.txt`、`OpenItem` 提示仅 VM 轨可用、`frames_s1=429` |
| `v02`（粘贴/重命名冲突与恢复） | **PASS** | 粘贴与重命名冲突均 `toast_kind="error"`（`已存在同名项目: 文.txt`），原件与 `文 (2).txt` 不变，恢复复制 `新件.txt` `sha256=7c447aa2...` |
| `v03`（`0o555` 拒写/恢复/符号链接守卫） | **PASS** | 同 UID 证实 `PermissionError`，复制与移动均 `error` 且源件未损；恢复后复制 `sha256=9c27857b...`；符号链接删除拒报 `"拒绝沿符号链接删除目标，请仅在宿主移除链接本身"`，哨兵与断链完好 |
| `v04`（205 项大目录复制与重开） | **PASS** | `source_file_count=205`、`copied_file_count=205`、`all_sha256_matched=true`、`paste_toast_kind="success"`、`restart_d_total=205` |
| `v05`（缺 `AUTO_GET_DAEMON` 降级） | **PASS** | `downloads_open_seen=true`、`downloads_error_seen="未配置下载服务地址"`、`downloads_closed_cleanly=true`、本地复制 `sha256=124f62d1...`、`final_toast_kind="success"` |
| `a2r-independent` / `a2r-rq` | **blocked（跨仓）** | `emit_status="pass"`（`emit_rc=0`、`rust-ui`、`source_sha256=6c265a88...`、`a2r_lib_rs_sha256=7b44bc33...`）；`compile_status="blocked"`（见 §3） |

## 3. 跨仓移交与未决边界

| 责任方 | 事项 | 复验入口 / 依据 |
|---|---|---|
| `auto-ui` / `UI-278` / `OS-102` | `PLAN-282`（`a257c045`）后 `auto-explorer` emit `rc=0`，但 `cargo check` 仍受 17 项 `PLAN-027` 显式拒绝门禁（15× `<button> prop title`、1× `<col> event onkeydown.up`、1× `<button> prop disabled`）及缺失 `fs`/`file` VM 内建函数阻断（196 errors） | 修复后重跑 `tests/verify_spark_files.py --mode a2r-independent/a2r-rq` |
| `auto-explorer` / `S5b` | `PasteConflictResolve` 弹窗（`overwrite`/`keepboth`/`skip`）、200 项 `Tick` 分片 `xfer`/`XferCancel` 及 B06/XDG 打开当前仅在 `Env.track() == "vm"` 分支实现 | 如需在 ACE 轨对齐，须单独立项接线 |
| `auto-explorer` `PLAN-007` | 下载全链路不在本案范围，本案仅验 `AUTO_GET_DAEMON` 缺失时的 `service_unconfigured` 降级与本地文件操作独立性 | [007-downloads-featurepack.md](../plans/007-downloads-featurepack.md) |
| `UI-278` | Windows ACL（`icacls`）与 `Env.track() == "vm"` 对照验证保留在 `tests/ace_acceptance.py` | Windows 端复跑 |

## 4. 清理与约束

- 未推送远端，未修改 `auto-os/apps/*` 子模块指针，未触碰 `PLAN-1410` 与 `plan-artifacts/plan-100`。
- 仓外目录 `/home/zpm/autostack/plan-artifacts/plan-008` 在复核无遗留权限限制与异常软链后完整清理。
