# PLAN-008 · 独立复审报告（M3.5 S5b · C04）

- **计划**：[008-m35-spark-file-manager.md](../plans/archive/008-m35-spark-file-manager.md)
- **仓库 / 分支**：`/home/zpm/autostack/auto-explorer` · `main`
- **基线提交**：`db50b88552`（草案）、`885fdfc799`（Windows 基线）、`89c66b0`（产品修复与初始夹具）、`eca9673`（blocked 留档）
- **绑定实施提交**：`ff8df60aeec985599da99a4a015116ba66a7adb4`
- **复审日期**：2026-12-20
- **复审结论**：**`PASS`**（0 项阻断；A2R 编译与 VM 专属弹窗/分片取消/B06 打开按真实边界如实列示移交）

## 1. 验收标准逐项核对

| 标准 | 判定 | 独立核验事实 |
|---|---|---|
| **AC-01**（V-01 适用格真实操作与重开） | **PASS** | 解锁 Spark X11 会话 `9776`（`LockedHint=no`，`DISPLAY=:1`）：`ace_acceptance.py` **4/4 PASS**（`47.898s`，冷隔离环境）；`av-independent`（`owner_pid=1052530`、`0x6000004`、`av_tick_status="ok"`、`tick_mismatch=null`、`3542.0ms`）；`av-rq`（`rq08`、`owner_pid=1052638`、`0x6000004`、`adopted=true`、`listener_gone=true`、`av_tick_status="ok"`、`tick_mismatch=null`、`5510.2ms`）；`v01` 实测 `甲 目录` `d_total=2`、`a.txt`/`A.txt` 独立哈希、`SetSearch:A` → `view_total=1`、`SetSearch:.txt` → `view_total=2`、复制改名移动后 `move_dst/demo_renamed.txt` 与源哈希一致、删除 `trash.txt`、新进程重开 `d_total=1`/`selected_name="demo_renamed.txt"`。`a2r-independent`/`a2r-rq` 如实记为 `blocked`（见 §3）。 |
| **AC-02**（V-02/V-03 冲突、拒写、链接守卫与恢复） | **PASS** | `manifest-selftest` 通过。`v02`：复制冲突与重命名冲突均返回 `toast_kind="error"`（`已存在同名项目: 文.txt`），原件与 `文 (2).txt` 哈希不变，恢复复制 `新件.txt` 哈希匹配。`v03`：同一非特权 UID 实证 `0o555` 目录 `PermissionError`，复制与移动均返回 `error` 且 `src/keep_src.txt` 完整未污染；恢复权限后复制成功；删除符号链接返回 `"拒绝沿符号链接删除目标，请仅在宿主移除链接本身"`，哨兵 `sentinel_dir/keep.txt` 与断链 `broken_link` 均未受损。 |
| **AC-03**（V-04 大目录对账与取消边界） | **PASS** | `v04`：205 项目录跨 200 项边界复制后全量 205/205 SHA-256 一致，重启后 `d_total=205`。报告与 SD-01 已明确注明 ACE 轨命中同步 `api.at::impl_copy`（`fs.copy_recursive`），而 200 项 `Tick` 分片 `xfer` 队列与 `XferCancel` 位于 `Env.track() == "vm"` 分支（`app.at:2544-2641`），未虚报已测。 |
| **AC-04**（V-05 无服务降级与 B06/XDG 分列） | **PASS** | `v05`：清除 `AUTO_GET_DAEMON` 后打开下载面板得 `downloads_open=true` 与 `downloads_error="未配置下载服务地址"`，关闭干净，随后本地复制 `toast_kind="success"` 且哈希匹配。`OpenItem` 在 ACE 如实提示 `"文件打开仅在 VM 轨可用 — 请使用 auto run -r vm"`；`auto-ui-tool`/`emit-aunix-a2r-app`/`auto` SHA-256 完整记录。 |
| **AC-05**（原始事实复算、007 边界与 SD-01） | **PASS** | 复核 `git show --stat ff8df60`（3 文件：`docs/specs/spark-file-operations.md`、`tests/ace_acceptance.py`、`tests/verify_spark_files.py`，`+778/-10`），未触碰 `downloads.at` 全链路（`PLAN-007` 边界清晰）；`SD-01` 准确覆盖路径/大小写/坍缩、ACE vs VM 路径分界、冲突/拒写/链接守卫、无服务降级及 A2R 现状。 |
| **AC-06**（复验、归档与清理） | **PASS** | `ace_acceptance.py` 与 `verify_spark_files.py` 全部 10 模式均针对当前工具链与 `ff8df60` 实跑取证；`PLAN-008` 归档及 `plan-artifacts/plan-008` 清理在 T-07 收口执行。 |

## 2. 关键变更与环境核对

- `tests/ace_acceptance.py`：保留 Windows `icacls` 分支与原行为；Linux 非特权端新增冷缓存 `setUpClass` 预热（仅作用于隔离 `$XDG_CACHE_HOME/auto-lang/ace-widget-cache/app-fast-v1`，不触碰宿主 `~/.cache`），并将 `test_01` 测试根目录加深为 `l1/l2/l3/root` 以保证 `build_crumbs` 段数稳定 `> 5`。
- `tests/verify_spark_files.py`：新增共享隔离缓存支持（`$P/_shared_cache`）与 `v01`–`v05` 实窗用例；修复 `v01` 脚本中 `SetSearch:` 空参数语法细节为 `SetSearch:.txt` 并补充 `search_A_view_total == 1` 与 `search_txt_view_total == 2` 断言；`a2r-*` 调用真实 `emit-aunix-a2r-app` 并如实标注 `PLAN-282` 后 `compile_status="blocked"`。
- `docs/specs/spark-file-operations.md`（`SD-01`）：与实际代码路径和回执完全一致，零夸大。

## 3. 跨仓移交与保留风险

1. **`auto-ui` / `UI-278` / `OS-102`**：`PLAN-282`（`a257c045`）已解除发射 panic 与语法错误，但 `auto-explorer` A2R 编译仍受 17 项 `PLAN-027` 显式拒绝门禁及缺失 `fs`/`file` VM 内建函数阻断（196 errors）。
2. **ACE 轨功能边界**：`PasteConflictResolve` 弹窗（`overwrite`/`keepboth`/`skip`）、200 项 `Tick` 分片 `xfer` 取消与 B06/XDG 打开当前均位于 `Env.track() == "vm"` 分支。
3. **`PLAN-007`（AutoGet）**：本案仅验 `AUTO_GET_DAEMON` 缺失降级，完整下载链路仍由在途 `PLAN-007` 复审。
4. **`auto-os/apps/*` 与远端**：未推送远端，未修改组合子模块指针。
