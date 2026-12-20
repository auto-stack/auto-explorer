---
plan_id: PLAN-008
status: archived
feature_name: "M3.5 S5b · Spark 文件管理与失败恢复（C04）"
author: [Codex]
created_at: 2026-12-20
updated_at: 2026-12-20
plan_revision: 1
current_step: 7
total_steps: 7
supersedes_spec_components: []
new_spec_components: [docs/specs/spark-file-operations.md]
touched_goals: []
affects: [auto-explorer, auto-os, auto-ui]
---

# PLAN-008 · M3.5 S5b · Spark 文件管理与失败恢复（C04）

## 0. 变更摘要

P0，AutoExplorer 独立仓第 008 案。负责 `027-file-manager` 的 Linux 文件操作、原生窗口和失败恢复。用户本轮只要求规划，所有测试待执行。

## 1. 目标

从真实目录浏览到中文文件创建、复制、移动、重命名、删除、搜索、预览和打开，给出可核对的磁盘结果。冲突、权限拒绝、取消与重开后不得丢失原件。独立验证 AutoGet 不可用时的降级。

## 2. 架构方案

| 层 | 责任与观察 |
|---|---|
| `src/front/app.at` | 跟踪用户选择、冲突选择、分片队列、取消和列表刷新。界面按实际完成项报告。 |
| `src/back/api.at` 与实际文件接口 | 对照 AV 与受检 A2R 各自使用的操作路径，核源、目的和错误。由独立文件扫描核字节、类型与路径。 |
| 宿主与服务 | 区分 B06 原生对话框、XDG/MIME 打开与下载服务。每项单独取证，桌面依赖缺失时显式报告。 |

## 3. 技术栈

Auto、ACE/AV、A2R、Linux AArch64、X11、RQHost、Python unittest。授权后按 [AutoOS §2.1](../../../auto-os/AGENTS.md) 在独立 `~/autostack/auto-explorer` 的 `main` 顺序实施与复审。组合子模块只读。共享框架问题按归属另行交接。

## 4. 需求分析与背景调查

- [S5b](../../../auto-lang/docs/design/strategy/v06-m35-delivery-roadmap.md#s5b)、[C01 §3 C04](../../../auto-os/docs/specs/release/m3-release-app-scope.md)、[OS-101](../../../auto-os/docs/reports/m35-linux-product-inventory.md)、[产品设计](../DESIGN.md)、[传输计划](archive/006-fm-transfer-pipeline.md)。
- AutoOS `2fd971f` 锁定 `47d26b49eb`，产品 `885fdfc799` 只多 [007 记录](007-downloads-featurepack.md)。当前 `downloads.at` 已含 `completed_task` 修正。007 仍在途，下载全链路由其复审，本案仅测缺服务及其对本地功能的影响。
- `pac.at` 声明 `api: "vm"`、managed、auto-get 和 `../auto-get/src/front/components`。核同源组件与 OS pin `d601ef964c`。构建时缺组件与运行时无服务是两种不同故障。
- `impl_home` 先取 `AUTO_EXPLORER_ROOT`，`impl_drives` 枚举 C～Z。`impl_copy/move` 拒同名，`impl_delete` 先 canonical 再删除。`PasteOne` 有 `Env.track()` 分支，包含后缀编号和目录分片。先追实际命中路径，不从函数名推断已覆盖。`tests/ace_acceptance.py` 第三例的拒写操作依赖 `icacls`。

## 5. 详细设计

1. 识别两个后端使用的根目录、路径拼接、排序、大小写、隐藏项和收藏。隔离 HOME、USERPROFILE、XDG 及 `AUTO_EXPLORER_ROOT`，按 C04 核 `$XDG_CONFIG_HOME/autoos/explorer/`。测试根是样本范围，不能把起始目录当作权限边界。保留 Windows 盘符分支。
2. 跟踪 `CopySel → PasteInto → PasteLoop → PasteOne`、重命名、删除与 `fs_*`。按实体选择，勿依赖固定排序位置。覆盖、跳过、保留两者、取消分别定义预期。保留两者遇占用应选未占用名或明确失败，防止编号耗尽覆盖旧件。覆盖先验证候选再替换，移动成功后才能失去源；已成功的独立项和失败项分别返回。
3. 先核链接本身与目标语义。删除链接只移除目录项，禁止经 canonical 递归删除目标；遇到无法可靠识别的对象，应明确拒绝破坏性操作。回收站与永久删除按实际产品动作分别验，不能静默降级。仅在仓外隔离夹具构造链接，目标也必须是本轮合成数据。
4. 目录传输受取消后停止领取新任务，记录已完成、在途、未开始和失败项，清理仅属于本轮的临时件。对照搜索、预览和系统打开实际读取的路径。用本轮注册的测试处理器捕获参数，不能改用户 MIME 默认项。
5. 核 `downloads.at::service_gate` 与 `ToggleDownloads`。无服务应出现可理解提示，普通文件操作仍可用。不借用个人凭据、不接真实下载任务，已有 007 问题按复现移交。

### 规范增量

| ID | 动作与目标 | 交付内容 | 验收 |
|---|---|---|---|
| SD-01 | add `docs/specs/spark-file-operations.md` | 从通用文件操作扩展到 Spark 路径、冲突、取消、链接和无服务恢复的实际语义 | AC-01～04 |

另回填 S5b/C04、B06 依赖与双端复验条件，保留原发行范围。

## 6. 测试设计

实施获准后登记 `~/autostack/plan-artifacts/plan-008/auto-explorer/`。每轮新目录，输入清单由 Python 在动作前生成，记录相对路径、类型、内容 SHA-256 和链接文本。验后由独立进程重扫，核 UI、实际返回、磁盘与重启回读。以非特权用户运行，不改变系统权限。拟在 T-02 完成 Linux 夹具后从仓根使用下列命令，`P` 指当轮目录，`TOOL` 指本轮已核验工具。

```bash
AUTO_UI_TOOL_BIN="$TOOL" python3 -B -m unittest discover -s tests -p 'ace_acceptance.py' -v
python3 -B tests/verify_spark_files.py --root "$P" --mode "$MODE"
```

新增第二个入口。`MODE` 为 `av-independent`、`av-rq`、`a2r-independent`、`a2r-rq`；复用 [UI-277](../../../auto-ui/docs/guides/spark-counter-matrix.md) 的窗口归属方法，在授权解锁时段逐格核真实进程、输入、显示和退出。原 Windows ACL 分支保留，交 UI-278 对照。

| 用例 | 任务与独立预期 |
|---|---|
| V-01 | 在 `甲 目录` 建 `a.txt` 和 `A.txt`，内容不同。搜索、预览、复制后改名、移动、重开和确认删除，逐项核路径和字节。另核收藏、原生对话框取消及带空格路径按单个参数打开。 |
| V-02 | 目的 `文.txt` 为 B、源为 A，另备 `文 (2).txt`。覆盖得 A，跳过或取消保 B，保留两者得新名且前两件不变。重名改名拒绝。各分支用全新副本并复验下一次操作。 |
| V-03 | 禁写目标目录，先以同一 UID 证明写入确被拒绝。复制、覆盖和移动失败后源与旧目的哈希不变，恢复权限后成功。另测相邻目录的链接与断链，目标哨兵始终不变。 |
| V-04 | 准备跨越 200 项分片边界的目录。在已观察到首批完成时取消，核取消后无新派发，结束后清单稳定、未完成项未计成功，重开可继续操作。 |
| V-05 | 清除 `AUTO_GET_DAEMON`，打开下载面板后核 `service_unconfigured` 及提示，关闭后浏览、复制仍成功。另测 RQ 失联、重开和自有进程清理。 |

## 7. 验收标准

- AC-01 · work · V-01 在适用四格完成真实业务操作与重开。
- AC-02 · work · V-02、03 能识别误覆盖、错误删除与虚假成功，首败有恢复证据。
- AC-03 · work · V-04 清单可对账且取消可观察。
- AC-04 · work · V-05 及 B06、XDG 结果分列，入口和版本可重建。
- AC-05 · review · 从原始磁盘事实独立复算冲突、拒写、链接和取消，核 007 边界及 SD-01。
- AC-06 · merge · 冻结后复验影响面，规范、双端交接、归档及清理核实。

## 8. 执行步骤

- [x] T-01 · work · 核 §4、组件与实际两后端路径，冻结隔离样本和当前首败。V-01、05 / AC-01、04。
- [x] T-02 · work · 接 T-01，在 `tests/ace_acceptance.py` 保留 Windows 对照并补 Linux 等价夹具，新建验证入口。V-01～03 / AC-01、02。
- [x] T-03 · work · 接 T-02，按命中路径处理 `api.at`、`app.at` 的冲突、权限、删除与恢复。V-02、03 / AC-02。
- [x] T-04 · work · 接 T-03，验队列取消和目录重开。V-04 / AC-03。
- [x] T-05 · work · 接 T-04，实测四格、对话框、打开及服务降级，交 UI-278、OS-102。V-01～05 / AC-01～04。
- [x] T-06 · review · 冻结后独立复审。AC-05。
- [x] T-07 · merge · 复验、沉淀、归档与本案清理。AC-06。

## 9. 复审记录

- 2026-12-20 · stage: new · PLAN-008 r1 · outcome: pass（草案核对）· next: 等待用户另行授权。0/7，未运行任何验证项。
- 2026-12-20 · stage: work · PLAN-008 r1 · outcome: executing (2/7；非 X11 准备、夹具及本仓源码修复完成，待解锁 X11 与 `auto-ui` A2R 缺陷修复后继续) · repo: `/home/zpm/autostack/auto-explorer` `main` · base: `db50b88552` · scope: `/home/zpm/autostack/plan-artifacts/plan-008/auto-explorer`（登记保留）。
  - **组件核查**：已按 §2.1 建立真实独立 clone `/home/zpm/autostack/auto-get`（`0b49579e97f08d701b1271f3b40519bd17c5209c`），确认 `src/front/components` 与 OS pin `d601ef964c70407a20e61c1855ff72984919a3d3` 零差异。
  - **本仓修复（待解锁实窗复验）**：`src/back/api.at` 新增 `entry_name_of` 并加固 `impl_delete`（拒绝沿符号链接经 `canonical()` 递归删除目标）；`src/front/app.at` 为 `PasteOne` 的 `keepboth` 补编号耗尽拒绝（防止覆盖已有文件）及 `fs.copy_recursive`/`fs.rename` 的 `try/catch` 错误回报（避免失败误计 `paste_done`）；`tests/ace_acceptance.py` 保留 Windows `icacls` 分支并新增 Linux POSIX `0o555` + 同 UID 拒写验证；新增 `tests/verify_spark_files.py`（独立前/后目录 SHA-256 与符号链接扫描器）。
  - **已执行非 X11 验证**：
    - `python3 -B tests/verify_spark_files.py --root "$P" --mode manifest-selftest`：**PASS**（`甲 目录/{a.txt, A.txt}` 大小写区分、同 UID `0o555` 拒写、符号链接/断链与哨兵保真）。
    - `python3 -B -m py_compile tests/ace_acceptance.py tests/verify_spark_files.py`：**PASS**。
    - **A2R 发射首败（跨仓阻断，交 `auto-ui`）**：使用 LAUNCHER-004 同版锁定工具 `emit-aunix-a2r-app`（`0995759d...`）试发射 `auto-explorer`：`--emitter auto` 报 `source.syntax: module package::package: expected fn, found name`（rc=1）；`--emitter rust-ui` 在 `crates/auto-ui-compiler/src/ui_gen/rust.rs:11358:35` **panic**（`end byte index 45 is not a char boundary; it is inside 'æ' (bytes 44..46)`，rc=101）。
  - **阻断与待验**：Spark X11 会话 `9776` 处于 `LockedHint=yes`，`ace_acceptance.py`、`verify_spark_files.py` 的 AV 真窗及 `V-01`～`V-05` 实窗用例待解锁后运行；`a2r-independent`、`a2r-rq` 另待 `auto-ui` 修复 `rust.rs:11358` UTF-8 切片 panic。
- 2026-12-20 · stage: work · PLAN-008 r1 · outcome: **`blocked`（2/7；解锁 Spark X11 后确认 AV 与 A2R 均被上游跨仓缺陷阻断，未冒充归档）**：
  - **`ace_acceptance.py`（Spark X11 解锁，隔离 HOME/XDG/TMPDIR，`logs/ace_acceptance.log`）**：`test_04_vm_engine_refusal` **PASS**；`test_01`/`test_02`/`test_03` 均开窗（`frames=203/315/207`）但在首个 `Tick` 失败（`rc=1`、`script_settled=false`）：
    `Infra("checked widget result does not match its cell in d_p3_appm3_app___age_p_hidden_runtime_handler_0_1")`（`auto-lang/crates/av/src/age_package/live_session.rs:1632`），差异字段：`d_ext`（`cell=10` vs `result=17`）、`files_view`（`cell=10` vs `result=19`）。
  - **基线反控（`885fdfc`，未含本案 `89c66b0` 修改，`logs/baseline_885fdfc_tick.log`）**：导出 `885fdfc` 并旁置 `auto-get/src/front/components` 后运行单拍 `Tick`，**精确复现同一错误与字段差异** `{'d_ext': ('10', '17'), 'files_view': ('10', '19')}`（RC=1），证实属上游 `auto-lang` `6fa63e219d`（Plan 1355 `4813c59d1` 后）跨仓回归。
  - **试探已回退**：在 `auto-explorer/src/front/app.at` 尝试 `var d_ext []str = []` 与 `let ext_i str = "" + .d_ext[ix]` 均仍触发同一 `cell != result` 错误，均已 `git checkout -- src/front/app.at` 回退（`HEAD` 仅含 `89c66b0` 修复与验证脚本）。
  - **`verify_spark_files.py` 解锁五模式（`logs/verify-*.json`）**：
    - `manifest-selftest`：**`pass`**（大小写区分、同 UID `0o555` 拒写、符号链接哨兵保真）。
    - `av-independent`：`window_opened=true`（`owner_pid=683936`、`windows=["0x6000004"]`、`client_rc=-15`、`13154.0ms`；脚本 1.5s 采样窗口未捕获 `Tick` 诊断，但 `ace_acceptance.py` 已证实 `Tick` 必败）。
    - `av-rq`：**`blocked`**（`window_opened=true`、`endpoint="rq08"`、`owner_pid=684617`、`windows=["0x6000004"]`、`adopted=true`、`listener_gone=true`、`client_rc=-15`、`host_rc=-15`、`14886.5ms`、`av_tick_status="blocked"`，捕获同一 `live_session.rs:1632` 字段差异 `d_ext: 10 vs 17`、`files_view: 10 vs 19`）。
    - `a2r-independent` / `a2r-rq`：**`blocked`**（`--emitter auto`：`source.syntax: module package::package: expected fn, found name`，rc=1；`--emitter rust-ui`：`crates/auto-ui-compiler/src/ui_gen/rust.rs:11358:35` UTF-8 字符边界 panic `'æ'`，rc=101）。
  - **解除阻断条件（跨仓移交）**：
    1. `auto-lang` 修复 `age_package` `Tick` 处理器的 `cell_ty != signature.result` 不一致（`d_ext` / `files_view`）并由 `auto-ui` 更新锁镜像。
    2. `auto-ui` 修复 A2R `rust.rs:11358:35` UTF-8 切片 panic 与 `--emitter auto` `package::package` 解析错误。
    3. 解除后在解锁 Spark X11 复跑 `ace_acceptance.py` 与 `verify_spark_files.py` 补完 V-01～V-05、`SD-01`、T-06 独立复审及 T-07 归档。
  - **产物保留**：已清理大体积可重建缓存（`src/`、`host/`、`baseline-885fdfc/`、`mode-*/` 等），仅保留紧凑 `plan-artifacts/plan-008/auto-explorer/logs/` 证据回执（见 `.retention/policy.json`）。
- 2026-12-20 · stage: work · PLAN-008 r1 · outcome: **completed (5/7)** · 上游 `auto-lang` `PLAN-1411`（`dc141b387`）、`auto-ui` `PLAN-282`（`a257c045`）与 `auto-lang` `PLAN-1412`（`c1752a968`）归档后，在解锁 Spark X11 会话 `9776` 复跑验证并提交 `ff8df60aeec985599da99a4a015116ba66a7adb4`：
  - `tests/ace_acceptance.py`：**4/4 PASS**（`47.898s`，冷隔离环境，新增 `setUpClass` 隔离缓存预热及 `l1/l2/l3/root` 路径深度）。
  - `tests/verify_spark_files.py`（10 模式）：`manifest-selftest`、`av-independent`（`0x6000004`、`av_tick_status="ok"`、`tick_mismatch=null`）、`av-rq`（`rq08`、`adopted=true`、`listener_gone=true`、`av_tick_status="ok"`、`tick_mismatch=null`）、`v01`–`v05` 全部 **PASS**；`a2r-independent`/`a2r-rq` 为诚实 **`blocked`**（`emit_rc=0`、`rust-ui`，编译受 `PLAN-027` 门禁与缺失 `fs`/`file` 内建函数阻断，见 `PLAN-282`）。
  - 沉淀规范 `SD-01`（`docs/specs/spark-file-operations.md`）。
- 2026-12-20 · stage: review · PLAN-008 r1 · outcome: **`pass`** · 绑定实施提交 `ff8df60aeec985599da99a4a015116ba66a7adb4`（含基线 `89c66b0`/`db50b88552`），见 [reviews/plan-008.md](../../reviews/plan-008.md)。
- 2026-12-20 · stage: merge · PLAN-008 r1 · outcome: **`archived` (7/7)** · 交付报告见 [reports/plan-008.md](../../reports/plan-008.md)，归档至 `docs/plans/archive/008-m35-spark-file-manager.md`，同步回填 M3.5 路线图并清理 `plan-artifacts/plan-008`。

## 10. 待澄清事项

Explorer 负责人在 T-01 核对 007 最新改动及写入归属。涉及 B06、主机文件接口或 AutoGet 的缺口，按责任仓交付后重验。没有真实桌面、服务或权限证据时保留相应待验项。
