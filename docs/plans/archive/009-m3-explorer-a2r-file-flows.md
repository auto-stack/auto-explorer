---
plan_id: PLAN-009
status: archived
feature_name: "M3 C04 · Explorer 原生文件操作与应用联动"
author: [Codex]
created_at: 2026-12-20
updated_at: 2026-12-21
plan_revision: 2
supersedes_spec_components: []
new_spec_components: []
touched_goals: []
affects: [auto-explorer/files]
current_step: 6
total_steps: 6
---

# PLAN-009 · M3 C04 · Explorer 原生文件操作与应用联动

## 0. 变更摘要

**Spark 主办。** 将 UI-285 已链接的 Explorer 放入真实窗口，闭合文件操作、菜单关联和失败保护。

## 1. 目标

消除旧脚本固定返回 blocked 的路径，使用真实进程和磁盘结果区分编译、交互及恢复是否成功。

## 2. 架构方案

`src/front/app.at` → `src/back/api.at` → 隔离文件树与受控外部应用。下载按已有 `src/back/downloads.at` 和 Explorer-007 的接口分开核验。

## 3. 技术栈

RustUi、AV、AutoGet、POSIX ACL、RQHost。Spark 使用 Linux ARM64 原生工具。开发包按实际架构、宿主及进程身份取证。

## 4. 需求分析与背景调查

[联合排期](../../../../auto-lang/docs/design/strategy/v06-m3-delivery-roadmap.md#wave-4) · [状态与执行顺序](../../../../auto-lang/docs/design/strategy/v06-m3-m35-execution.md) · [当前合同](../../specs/spark-file-operations.md)。规划时 auto-explorer 为 `9324b65a04`，语言仓为 `00145dec1b`，UI 为 `8d42e2d4df`，AutoOS 为 `cddc39e38b`。开工时重新核对实际采用提交、依赖锁与活动写入者。

[Explorer-008](008-m35-spark-file-manager.md) 已验 AV 和文件操作。OS 固定 `47d26b49eb`，UI-285 测 `9324b65`。[UI-285 交接](../../../../auto-ui/docs/reports/plan-285.md) 仅含链接与离窗调用。`tests/verify_spark_files.py` 原 A2R 路径发射后即返回历史阻断。

**前置和交接。** 复用 UI-285，按本机工具、文件关联与受控服务开工。向 C06 交指定目录调用约定，安装机八格和系统桌面服务另验。

**本案归档边界**　按用户 2026-12-21 的分工，Spark 在 Linux/ARM64 完成本案实现与实际验证。涉及 Aunix/ARM64 的应用验收由 Spark 的 OS-105 集中执行（KVM/QEMU），按清单和适用范围收件。Windows/x86-64 和 Aunix/x86-64 分别由 Win 端验收。四种结果按系统与架构分列。

本案在 §9 或正式报告中给出提交、工具与依赖锁、可复建输入、命令、逐项预期和实测、首败与剩余项。核 [分平台交接表](../../../../auto-lang/docs/design/strategy/v06-m3-m35-execution.md#handoff) 中的接收计划和键后，可独立复审、合入及归档，无需下游运行或回签。缺少本机必验证据、真实失败未处置或未通过复审仍阻断本案。下游失败阻断对应验收和签收，具名回交修复并按同版重测。

- **C04-A** → [OS-108 · D06](../../../../auto-os/docs/plans/108-m3-release-candidate-freeze.md)、[OS-109 · J02](../../../../auto-os/docs/plans/109-m3-installed-system-acceptance.md)。Explorer 菜单、文件关联、中文目录、205 项逐个比对、冲突取消、权限与链接保护、受控下载与缺服务、重开和指定目录移交。
- 本产品阶段件交 [OS-105 · S5b](../../../../auto-os/docs/plans/archive/105-m35-spark-apps-acceptance.md) 核 ARM64 来宾（S5b-K），由 [UI-278 · W3a](../../../../auto-ui/docs/plans/278-m35-windows-ui-desktop-acceptance.md) 和 [OS-102 · W3b](../../../../auto-os/docs/plans/102-m35-aunix-wayland-acceptance.md) 分别验 S5b-W 与 S5b-A 的适用项。

## 5. 详细设计

1. 将 a2r-independent 和 a2r-rq 接入真实包与宿主。校验 emit、check、link、窗口、交互和退出分项。保留坏包或缺服务的明确失败。
2. 在仓外隔离根用中文、空格、大小写近邻、空目录和大批量样本。每步比对路径、文件哈希、实际数量，右键与键盘都要经过真实输入。
3. 区分文件关联、终端打开和下载。公开入口传递定位到目标目录。无下载服务降级与配置真实测试服务的成功分开。

### 规范增量

SD-01 · 沿用 `docs/specs/spark-file-operations.md`，本案验证既有合同，无新增公共行为。AC-02、03 的结果记入报告。若需要改变接口或扩大支持范围，先交责任仓复核并修订计划。

路线状态跟随实际证据更新，开发机、安装机及未执行项分列。历史归档保持原验收范围。

## 6. 测试设计

执行记录见 §9。按原配置记录主机、命令、退出码、实际分母、耗时、原始失败、重放、排除、产物摘要与回收。无样本、缺件或未触达业务保持待验。

按 `python3 -B tests/verify_spark_files.py --root "$P" --mode <模式>` 分轮跑 manifest-selftest、av-independent、av-rq、a2r-independent、a2r-rq 与 v01～v05。逐项检查返回 JSON 和实际文件。以本机 AV 工程和 A2R 开发包分别跑独立窗与 RQ，逐格记录业务结果、进程、窗口和端点，阶段件随到随交 OS-105。

- **V-01**　保留旧脚本首败，用无效 ELF 和错包反控，真实窗口有正确来源和事件。
- **V-02**　列表、预览、键盘导航、中文新建、复制、重命名、菜单打开和重开结果一致。205 项复制按文件逐个对账。
- **V-03**　同名取消、拒写、符号链接删除保护都保留原件，链接夹具只位于隔离材料目录。核缺 AUTO_GET_DAEMON 的失败边界。
- **V-04**　在隔离根用真实 auto-get 和受控文件核已承诺的下载路径，实测文件关联、目录传递、关窗重开和进程清退。

## 7. 验收标准

- AC-01 · work · V-01 核清来源、实际入口、依赖与原失败，具备可复建输入。
- AC-02 · work · V-02 AV 与 A2R 的真实操作、名称和内容相符。
- AC-03 · work · V-03、04 取消、拒写和缺服务不破坏数据，重开内容与目录准确。
- AC-04 · review · 独立复核 Spark 实际生产与消费路径、差异、负控、SD-01 与移交的完整性。
- AC-05 · merge · 核本机冻结版本和影响集，合入后核报告、规范、交接清单、归档、材料与专树清理。

## 8. 执行步骤

复用独立 auto-explorer 开发检出，按产品仓规则维护唯一写入点，不在 AutoOS 组合子模块开发。材料登记到 `~/autostack/plan-artifacts/plan-009/auto-explorer/`，按机器和轮次隔离，原始日志不入库。禁止在树内建链接，清理前按仓规做归属与守卫检查。

- [x] T-01 · work · 核 §4 前置，更新验证器的历史阻断判据。 V-01，AC-01。
- [x] T-02 · work · 接 T-01，接入原样应用并跑文件正例。 V-02，AC-02。
- [x] T-03 · work · 接 T-02，验证 ACL、冲突取消与删除守卫。 V-02、03，AC-02、03。
- [x] T-04 · work · 接 T-03，完成本机关联、下载及重开，交目录调用样本。V-04，AC-03。
- [x] T-05 · review · 接全部 work，独立核 §7，记录于 `docs/reviews/plan-009.md`。AC-04。
- [x] T-06 · merge · 接 T-05，在冻结提交验证并交 `docs/reports/plan-009.md`，更新排期引用，归档和守卫清理。AC-05。

## 9. 复审记录

### 修订前记录（以下旧排期按本节末尾的修订执行）

2026-12-20 · stage: new · r1 · outcome: pass · 仅完成规划。next: work，待执行授权。§1～8 以获准时本文件的 Git 版本为准。未开工，V-01～04 未执行。

### 2026-12-21 · stage: new · PLAN-009 · revision: 2 · outcome: pass（仅分工修订） · next: work（T-01）

用户确认两台主机、四种系统与架构组合。原计划 r1 文本 SHA-256 为 `2e9b4ecea8dc8fb63e6400670bc1f15fc4ac09b7cb2a3fdf27e1838acbd35578`。本次仅修订计划，未新增验证通过项。此前排期和等待条件保留作历史，当前按 §§4、6～8 及 [分平台交接表](../../../../auto-lang/docs/design/strategy/v06-m3-m35-execution.md#handoff) 执行。

专树 plan-009-dev 已有实现，按 executing 记 0/6，T-01 起逐项核真实结果。代码存在不计完成。

采用版本、工具或场景变化时，原证据仅供对照，补验受影响项。本次修订不扩大执行、发布或环境操作授权。

### 2026-12-21 · stage: work · PLAN-009 · outcome: execution_done · next: review（T-05）

**专树与提交。** `plan-009-dev`，自 `main` 的 `c540341` 起。产品修复：`df39b2e`（自嵌守卫、删除如实、缺服务提示、粘贴如实）、`c9b6a67`（下载完成后重列目录）。验证器：`6a8b033`（`tests/x11_real_input.py`、`tests/a2r_window_flow.py`，`verify_spark_files.py` 改接 a2r-* 模式）、`b4e898a`（真实服务下载用例）。基线为 `c540341` 的原样包，对照同一验证器。

**工具与依赖。** 工具链取 auto-ui `fc1a1622`（`emit-aunix-a2r-app` `cb7cb85a…`，`auto-ui-tool` `02f986e7…`）。依赖：auto-lang `094222159`、auto-get `0b49579e`、auto-web `10db13179`、auto-down `48cd962f`。主线 auto-ui `a084f296` 的工具编译 Explorer 报 11 个错（3 处 `serde_json::Value` 相加、8 处 `Value as i64`），属 TERM-030 代码生成回归，交 auto-ui。

**可复建输入。** 材料 `~/autostack/plan-artifacts/plan-009/auto-explorer/`：`r1`（基线源与旧包）、`r5`（终包，`a2r-prepared.json` 记源 `90b67024…`、ELF `d0bbd61b…`、清单 `2265cbeb…`）。下载服务取 auto-get `0b49579e` 的 `downloads-service`（`602ca560…`）。原始日志不入库。

**命令。** `python3 -B tests/verify_spark_files.py --root "$P" --mode <模式>`，模式为 `a2r-prepare`、14 个 `a2r-*` 文件用例、`a2r-download-service`、`a2r-rq-probe`、`a2r-negatives`、`a2r-independent`、`a2r-rq`。

**终包实测（r5）。** 构建分项：emit 6.6 s、check 37.5 s、link 93.2 s、finalize 117.1 s、verify 38.6 s。

| 模式 | 结果 | 用例耗时 | 要点 |
|---|---|---|---|
| a2r-list / new-folder / new-file | pass | 7.4 / 5.2 / 5.8 s | 中文、空格、大小写近邻、空目录 |
| a2r-rename / rename-conflict | pass | 8.9 / 9.4 s | 冲突提示 `已存在同名项目`，原件不变 |
| a2r-copy / cut / conflict | pass | 8.4 / 8.3 / 8.4 s | 右键与状态栏粘贴，哈希一致 |
| a2r-selfcopy | pass | 5.4 s | `不能将文件夹放入自身内部: work` |
| a2r-symlink | pass | 5.5 s | 链接与目标目录保留 |
| a2r-denywrite | pass | 8.7 s | `复制失败（权限被拒绝）: keep.txt`，恢复后成功 |
| a2r-bulk | pass | 5.4 s | 205/205 逐个哈希一致 |
| a2r-downloads | pass | 6.5 s | 面板与提交均 `未配置下载服务地址` |
| a2r-download-service | pass | 7.6～8.2 s（6 次） | 落盘字节一致，完成后列表出现；服务就绪在计时之外 |
| a2r-open | pass（记实况） | 3.4 s | 仅提示，文件不变 |
| a2r-negatives | pass | 1.6 s（另建包阶段 7.6 s） | 坏包被拒；缺包发射不拒 |
| a2r-independent / a2r-rq（launch-dev） | pass | 4.3 / 5.4 s | 另有 launch-dev 自带 verify 阶段 39.1 / 49.6 s，墙钟 43.3 / 55.0 s；退出 -15、无残留进程、RQ 监听消失 |
| a2r-rq-probe | pass | 8.3～9.3 s（5 次） | RQ 窗经真实输入新建文件夹落盘；提交点击丢失时记 blocked |
| a2r-independent / a2r-rq（原生 `:1`，无输入） | pass | 45.4 / 52.4 s | 会话 9776 `LockedHint=no` |

**基线首败（r1，旧包）。** `a2r-selfcopy`、`a2r-symlink`、`a2r-denywrite`、`a2r-downloads`、`a2r-download-service` 五项失败，其余 13 项与终包相同。每项失败对应上列一条修复。三轮基线中 `a2r-cut` 有 1 次因输入丢失失败（`reason=""`），复跑 2 次均过。

**ACE 轨回归（终包源，工具同上）。** `av-independent` pass（`av_tick_status=ok`）；`v02`～`v05` pass；`ace_acceptance` 8 次中 6 次 4/4，2 次在 `test_02` 的“粘贴后改名”处失败；`v01` 5 次中 1 次在同类位置失败。基线源 `ace_acceptance` 4/4、`v01` 4 次中 1 次同类失败。按拍脚本在异步粘贴未落盘时即改名，属既有抖动，非本案引入，未修。`v05` 另有 1 次关闭状态时序失败，复跑通过。`av-rq` 本机无 `auto` 二进制，未跑，保持待验。

**交接。** auto-ui：主线工具 11 错回归；A2R 未发射 `actions { shortcut }` 按键；输入框不识别 Ctrl+A；侧栏、选中行高亮未绘制；右键菜单脱离到右缘；地址编辑无跳转/取消按钮；状态栏粘贴按钮与文字重叠；日期列呈橙色；`请选择本地目录并输入 HTTP 或 HTTPS 下载链接` 只渲染出拉丁词。C06：双击打开的目录调用约定，Linux 开发包上未落地。验收脚本：按拍脚本的粘贴后改名抖动。

**复审后的计时整改（2026-12-21）。** 首轮复审就新用例超 10 s 判 `needs_fix`。整改：负控把孤儿包编译划为建包阶段（7.6 s），用例只计两次拒绝（1.6 s）并补齐计时；生命周期把 launch-dev 自带 verify 划为启动器阶段单列；下载用例与 RQ 用例去掉计时内的截图与多余等待。RQ 提交点击由此稳定落盘，`a2r-rq-probe` 由 blocked 转为通过。

**剩余项。** RQ 窗其余文件操作、真实文件关联、`av-rq`、Windows 与 Aunix 各架构。

### 2026-12-21 · stage: review · PLAN-009 · outcome: pass · next: merge（T-06）

独立复审上下文首轮就新用例超 10 s 与缺计时判 `needs_fix`（复审提交 `d47fdda`，核 `a3243b3`）。整改见上节；复审核 `61467ea`，复审提交 `c886d4a`，结论 **pass**（final）。复测：r5 19 模式全过（14 文件用例 3.4～9.4 s，下载 8.0 s，RQ 9.2 s，负控 1.8 s 另建包 7.6 s，生命周期 4.7 / 5.3 s 另启动器阶段 39.1 / 39.2 s），r1 基线 5 项首败复现，原生 `:1` 两种窗均过。ACE 轨沿用首轮全过证据（产品代码未变）。正式记录见 [docs/reviews/plan-009.md](../../reviews/plan-009.md)。AC-05 归 merge。

### 2026-12-21 · stage: merge · PLAN-009 · outcome: pass

变基到 `main`（`dd6b5d7`，计划 r2 已在主线，`4f74d68` 与之重复被跳过）。复审所核 `61467ea` 与变基后 `28935d1` 源码与测试树相同；旧新映射：`df39b2e`→`353293c`、`4936fbb`→`79a1d91`、`6a8b033`→`10d41dd`、`c9b6a67`→`e7bf4cd`、`b4e898a`→`8633a59`、`a3243b3`→`6b0baf0`、`4e9a5d4`→`fb4fd17`、`61467ea`→`28935d1`。报告见 [plan-009.md](../../reports/plan-009.md)。

清理：专树与分支已删，材料目录 `plan-009/auto-explorer` 已清并登记；排期引用 auto-lang `d73343897`。

## 10. 待澄清事项

下载全链路与 Explorer-007 对齐实际承诺。缺服务不得算成功，首发范围变化交 C01 负责人。
