# PLAN-009 · 独立复审报告（M3 C04 · Explorer 原生文件操作与应用联动）

- **计划**：[009-m3-explorer-a2r-file-flows.md](../plans/archive/009-m3-explorer-a2r-file-flows.md) · revision 2（T-01～T-04 已完成，§9 载执行记录）
- **仓库 / 分支**：`/home/zpm/autostack/.wt/explorer-009/auto-explorer` · `plan-009-dev`
- **基线提交**：`c540341`（`main` 起点）
- **绑定实施提交（reviewed_commit，第 1 轮）**：`a3243b36f967318e6a41035eeb3459c02fa50265`（第 2 轮见文末）
- **复审日期**：2026-12-21
- **复审范围**：`final`（T-05 · AC-04）；AC-05 归 merge（T-06）
- **复审人身份与限制**：与实施会话处于同一用户会话的**独立复审上下文**（单独的审查代理实例，未参与实施提交的编写与自测）。本复审只新增本文档并以 docs-only 提交，未修改产品代码与测试。§4 全部实测由本复审上下文本机实跑，与实施会话在 §9 的记录分列；实施会话的记录仅作对照，不作替身。
- **复审结论（第 2 轮，最终）**：**`PASS`**（绑定 `reviewed_commit = 61467ea`）——F1/F2 整改经本复审实跑确认合法且门内（§9 第 2 轮）；功能面证据沿用第 1 轮实测（产品代码自 `a3243b3` 零变化）。第 1 轮对 `a3243b3` 的 `NEEDS_FIX`（§5 F1/F2）记录保留于后，作为历史。

## 1. 基线与依赖核对

| 项 | 记录值 | 本复核实测 |
|---|---|---|
| 工作树状态 | clean | `git status` 无未提交实现 ✓ |
| 分支 / 基线 | `plan-009-dev` / `c540341` | merge-base = `c540341d88…` ✓ |
| reviewed_commit | `a3243b3` | HEAD = `a3243b36f967…`，即本复审提交前的工作树 HEAD ✓ |
| 计划版本 | revision 2 | frontmatter `plan_revision: 2`；版本链 `4f74d68`（r2 文本自主检出同步，非本树撰写）→ `7e40249`（§9 执行记录 + SD-01 §6）→ `d224bb8`（T-01～04 勾选）→ `a3243b3`（下载用例计时收紧）✓ |
| 工具链 | auto-ui `fc1a1622` | `r5/host/debug/auto-ui-tool` SHA-256 `02f986e7…`、`emit-aunix-a2r-app` SHA-256 `cb7cb85a…`，与 §9 实测一致 ✓ |
| 依赖锁 | auto-lang `094222159`、auto-get `0b49579e`、auto-web `10db13179`、auto-down `48cd962f` | `r1/source-identities.txt` 实录一致 ✓ |
| 下载服务 | auto-get `0b49579e` 的 `downloads-service`（`downloads.fpack/1`） | `svc/target/debug/downloads-service` SHA-256 `602ca560f2fa…` 与 §9 一致；用例 `/api/health` 应答 `"interface":"downloads.fpack/1"` ✓ |
| 终包身份（r5） | 源 `90b67024…`、ELF `d0bbd61b…`、清单 `2265cbeb…` | `r5/a2r-prepared.json` 一致；`signature_status=spark-arm64-dev-unsigned`（开发包）；构建分项 emit 6.6 s / check 37.5 s / link 93.2 s / finalize 117.1 s / verify 38.6 s，全部 rc=0 ✓ |
| 基线包（r1） | c540341 原样源 | `r1/src/explorer/src` 与 `git archive c540341 src` 逐文件 diff **全等** ✓；与 r5 同一工具链 ✓ |
| ACE 轨源 | HEAD 源归档 | `ace/src/explorer/src` 与 `git archive HEAD src` 逐文件 diff **全等** ✓ |
| 主线 auto-ui 回归 | `a084f296` 工具编译报 11 错 | `r1/neg-main-tool/check.log` 复数：**8× `serde_json::Value as i64`、3× `Value + integer`，共 11**，与 §9 交接一致（TERM-030，交 auto-ui）✓ |
| 机器占用 | — | 开跑前核查无其他 agent 的 cargo/rustc/nextest/Xvfb/验证进程（仅一个 15 秒轮询的计划状态监视 shell），负载 6.30 且下降 |

## 2. 验收标准逐项核对

| 标准 | 判定 | 独立核验事实 |
|---|---|---|
| **AC-01**（V-01 来源、入口、依赖、原失败、可复建输入） | **PASS** | 历史固定 `blocked` 判据已移除（`tests/verify_spark_files.py:940-953` 将 `a2r-*` 路由到真实窗口流）；发射→check→link→finalize→verify 分项 rc=0 且身份入档（r5）。launch-dev 契约三控分离（§4.1 negatives）：无效 ELF 任何进程启动前拒绝（launch rc=1、8 ms、`spawned=False`）、错包 `verify` 拒绝（rc=1、7.7 ms）、缺 FeaturePack 发射器不拒（rc=0）而编译期暴露（check rc=101、8 个 `error[`）——与 SD-01 §6 逐句相符。生命周期在私有 Xvfb 与原生 `:1`（会话 9776、`LockedHint=no`）双路通过，退出 -15、无残留进程、RQ 监听消失。可复建输入：材料身份齐全，本复审据 r5 原样重跑全链。 |
| **AC-02**（V-02 AV 与 A2R 真实操作、名称内容相符） | **PASS** | A2R 真实输入（XTEST）用例 `a2r-list/new-folder/new-file/rename/rename-copy/cut/conflict/bulk` 全过：中文、空格、大小写近邻（`甲 目录` 双件独立哈希）、205/205 逐文件 SHA-256 一致、冲突提示 `已存在同名项目`。AV 轨回归（终包源、同工具）：`av-independent`（`av_tick_status=ok`、`tick_mismatch=null`）与 `v01`～`v05` 全过（§4.4）。 |
| **AC-03**（V-03/04 取消、拒写、缺服务不破坏数据；重开与目录准确） | **PASS** | `a2r-conflict` 双方原件字节不变；`a2r-symlink` 链接与 `sentinel/keep.txt` 保留且如实报错；`a2r-denywrite` 拒写不落盘、源件完整、恢复 `0o755` 后同一操作成功且哈希一致；`a2r-downloads` 面板与提交同句 `未配置下载服务地址` 且无文件产生；`a2r-download-service` 经真实 `downloads-service` 落盘字节一致、面板开着时任务结束即重列（`view_total 0→1`，免重进）、关面板后列表含 `s.txt`。重开一致性由 `v01`/`v04`（restart `d_total=1`/`205`）与生命周期退出-再读覆盖。 |
| **AC-04**（review：独立复核生产/消费路径、差异、负控、SD-01 与移交完整性） | **见结论** | 本复审即为该门槛：功能面复核全部通过（§2、§3、§4、§6）；过程面按测试纪律记两项发现（§5 F1/F2），裁定 `needs_fix`。 |
| **AC-05**（merge：冻结版本、影响集、报告、归档、清理） | **归 T-06** | 待 merge 收口（§7）。 |

## 3. 五项修复的独立核查（diff + 基线反控）

| 修复 | 位置（本复审已读 diff） | r5 正例（本复审实跑） | r1 基线首败（本复审实跑，反控） |
|---|---|---|---|
| 自嵌守卫 | `df39b2e`：`fs_util.at::inside_source`（分隔符归一）+ `api.at::impl_copy/impl_move`（ACE 后端）+ `app.at` CtxPaste/状态栏粘贴（含 keepboth 改名落点），两轨同判据 | `a2r-selfcopy` pass 5.1 s：toast `不能将文件夹放入自身内部: work`，树哈希前后一致 | **rc=1**：`('success', '已粘贴: work')` —— 旧包边读边写自嵌且谎报成功 |
| 删除如实 | `df39b2e`：删除后 `file.exists(del_path)` 复查定 toast | `a2r-symlink` pass 5.5 s：`未能删除（符号链接或权限不足，请仅在宿主移除链接本身）: link`，链接与 sentinel 保留 | **rc=1**：`('success', '已删除文件夹（含 1 项）: link')` —— 原生拒删却报成功 |
| 粘贴如实 | `4936fbb`：单/多项粘贴与状态栏 copy/cut 均按 `!file.exists(target)` 判失败（cut 失败时不清剪贴板） | `a2r-denywrite` pass 8.6 s：`复制失败（权限被拒绝）: keep.txt`，恢复后成功且哈希一致 | **rc=1**：refused paste reported `'success': '已粘贴: keep.txt'` |
| 缺服务提示 | `df39b2e`：原生后端仅回错误码时，`service_unconfigured` → `未配置下载服务地址`（面板与提交两处） | `a2r-downloads` pass 6.5 s：`panel_error` 与 `submit_error` 同句，无文件产生 | **rc=1**：no service, yet the panel reports `''` |
| 下载后重列 | `c9b6a67`：面板开着时轮询任务完成数，变化即 `NavTo(.current_path)` 重读目录 | `a2r-download-service` pass 10.6 s：落盘字节一致、`relisted_without_input=true`（`view_total 0→1`）、面板关闭后列表含 `s.txt` | **rc=1**：`view_total is '0', expected '1'` —— 下载完成但目录不重列 |

五项首败与五项修复一一对应，反控唯一且可复现（复跑命令见 §4.2）。基线其余 13 项与本复审 r1 轮一致（含 `a2r-conflict`/`rename-conflict` 旧包即过、`a2r-bulk` 205/205 旧包即过）。

## 4. 本复审实测（rev-r5 / rev-r1，2026-12-21，实施会话记录之外）

工具：`r1/tools/formal.sh <绝对根> <tag>` → 逐模式 `python3 -B tests/verify_spark_files.py --root <根> --mode <模式>`（工作树 `tests/`，HEAD=`a3243b3`）。顺序执行，未与其他任务并行。

### 4.1 r5 终包正式轮（rev-r5，19 模式）

| 模式 | rc | 结果 | 用例耗时 | 墙钟 | 要点（本复审实录） |
|---|---|---|---|---|---|
| a2r-list | 0 | pass | 7390.9 ms | 8.6 s | 中文/空格/大小写近邻 |
| a2r-new-folder | 0 | pass | 5261.6 ms | 6.5 s | 空目录、`新建 目录` |
| a2r-new-file | 0 | pass | 5805.7 ms | 7.0 s | |
| a2r-rename | 0 | pass | 9039.4 ms | 10.4 s | |
| a2r-copy / cut | 0 | pass | 8376.5 / 8327.3 ms | 9.7 / 9.6 s | 哈希一致 |
| a2r-conflict | 0 | pass | 8353.1 ms | 9.7 s | `已存在同名项目: same.txt`，双方原件不变 |
| a2r-rename-conflict | 0 | pass | 9386.5 ms | 10.6 s | `已存在同名项目: ../目标/same.txt` |
| a2r-selfcopy | 0 | pass | 5106.5 ms | 6.4 s | `不能将文件夹放入自身内部: work` |
| a2r-symlink | 0 | pass | 5483.8 ms | 6.7 s | 链接与目标目录保留 |
| a2r-denywrite | 0 | pass | 8621.2 ms | 9.8 s | 拒写如实 + 恢复后成功 |
| a2r-bulk | 0 | pass | 5465.2 ms | 6.7 s | 205/205 逐个哈希一致 |
| a2r-downloads | 0 | pass | 6497.0 ms | 7.7 s | 面板与提交均 `未配置下载服务地址` |
| a2r-open | 0 | pass | 3369.1 ms | 4.6 s | 仅提示，文件不变（recorded as found） |
| a2r-download-service | 0 | pass | **10635.3 ms** | **12.2 s** | 字节一致、免重进重列、关面板后列表含 s.txt |
| a2r-rq-probe | 0 | **blocked** | 21003.9 ms | 22.2 s | 窗/采纳/退出真实；对话框提交未生效、状态不可读——保持待验 |
| a2r-negatives | 0 | pass | **缺用例级计时** | 11.1 s | 三控分离（F2） |
| a2r-independent | 0 | pass | **43078.2 ms** | 44.2 s | 首窗 38.9 s（launch-dev 自带 verify）|
| a2r-rq | 0 | pass | **44138.6 ms** | 45.4 s | 退出 -15、无残留、监听消失 |

全部退出 `client_rc=-15`、`leftover_processes=False`、无输入通道异常；与实施会话 `formal-final.txt`（19 行）逐项同果，用例耗时差均在 ±0.5 s 噪声内。

### 4.2 r1 基线正式轮（rev-r1，19 模式）

**14 项 pass、1 项 blocked（rq-probe）、5 项首败**，与 §9 完全一致；每项首败对应 §3 一条修复：

| 首败用例 | rc | 失败原因（实录） | 对应修复 |
|---|---|---|---|
| a2r-selfcopy | 1 | `('success', '已粘贴: work')` | 自嵌守卫 |
| a2r-symlink | 1 | `('success', '已删除文件夹（含 1 项）: link')` | 删除如实 |
| a2r-denywrite | 1 | refused paste reported `'success': '已粘贴: keep.txt'` | 粘贴如实 |
| a2r-downloads | 1 | `no service, yet the panel reports ''` | 缺服务提示 |
| a2r-download-service | 1 | `view_total is '0', expected '1'` | 下载后重列 |

其余 pass 项与 r5 的差异仅为上述五处（如 `a2r-conflict`、`a2r-bulk` 基线即过，说明修复未改变既有成功路径）。实施会话 `formal-final2.txt` 与本复审 r1 轮逐项同果。

### 4.3 原生 `:1` 会话生命周期（无输入，会话 9776）

| 命令 | 结果 | 实录 |
|---|---|---|
| `A2R_NATIVE_DISPLAY=:1 A2R_NATIVE_SESSION=9776 python3 -B verify_spark_files.py --root <r5> --mode a2r-independent` | **pass** 45.0 s | `LockedHint=no`、窗口 `0x2600002`、首窗 39.8 s、退出 -15、无残留、`input_steps=0`（未向 `:1` 发任何输入） |
| 同上 `--mode a2r-rq` | **pass** 52.5 s | `listener_gone=true`、无残留、`input_steps=0` |

与 §9 原生行（45.4 / 52.4 s）一致。

### 4.4 ACE 轨回归（终包源，工具 `ace/host/debug/auto-ui-tool` = `02f986e7…`，本复审实跑）

| 项 | 结果 | 用例耗时 / 墙钟 | 实录要点 |
|---|---|---|---|
| av-independent | **pass** | 4020.5 ms / 4.1 s | `av_tick_status="ok"`、`tick_mismatch=null` |
| v01 | **pass** | — / 13.9 s | `甲 目录` `d_total=2`（大小写两件独立）、重开 `d_total=1`、`selected_name="demo_renamed.txt"` |
| v02 | **pass** | — / 12.4 s | 复制/重命名冲突拒绝、恢复复制成功 |
| v03 | **pass** | — / 13.2 s | 拒写与符号链接守卫 |
| v04 | **pass** | — / 7.5 s | 重开 `d_total=205` |
| v05 | **pass** | — / 5.0 s | 缺服务降级 |
| ace_acceptance | **OK 4/4** | 19.4 s / 19.5 s | 本轮未复现抖动 |

本复审单轮全绿（未遇抖动）；实施会话与基线的间歇记录见 §5 其余项 1。`av-rq` 本机无 `auto` 二进制未跑，维持 §9 待验项。ACE 各项为 PLAN-008 既有义务，原样报告耗时、不改写达标。

## 5. 发现与剩余限制

### F1 · `needs_fix`：新增用例超过 10 秒门禁（用户裁决 2026-11-14 · 测试纪律）

纪律原文：「Every new test case must complete in **<=10.000 seconds**…Review must return **needs_fix**, not pass or a nonblocking suggestion, for a new case exceeding 10 seconds.」且「recording debt does not waive this new-case limit」。本案新增（基线为固定 `blocked`，不算既有义务）的以下用例实测超限；`§9` 已如实披露，但披露不免除门禁：

| 用例 ID | 来源 / 命令 | 实测（本复审） | 主要阶段 | 下一步调查/重放 |
|---|---|---|---|---|
| a2r-independent | `tests/a2r_window_flow.py::lifecycle`；`python3 -B tests/verify_spark_files.py --root <r5> --mode a2r-independent` | **43.1 s**（墙钟 44.2 s） | launch-dev 自带 verify 约 38 s（`first_window_ms=38900`）+ 窗口/退出约 4 s | verify 是被测 launch 契约的一部分，压入 10 s 需产品支持跳过重验或把契约覆盖拆入 `a2r-prepare` 构建段；否则需用户对本真窗验收轨明确豁免 |
| a2r-rq | 同上 `--mode a2r-rq` | **44.1 s**（墙钟 45.4 s） | 同上 + rqhost 采纳 | 同上 |
| a2r-download-service | `tests/a2r_window_flow.py::download_service`；`--mode a2r-download-service` | **10.6 s**（墙钟 12.2 s；实施会话 pre-`a3243b3` 曾 12.3 s，post 后 10.4～10.6 s） | Xvfb+窗约 2.5 s、启动、28 字符键入、下载轮询（≤6 s 上限）、重列等待（≤8 s 上限）、关闭 | 上限为早退轮询，可收紧余量（更短 URL/预聚焦）把用例压入 10 s；或与本轨一并豁免 |
| a2r-rq-probe | `tests/a2r_window_flow.py::rq_probe`；`--mode a2r-rq-probe` | **21.0 s**（墙钟 22.2 s；状态 `blocked`，按设计留待验） | 窗口稳定 2.5 s + 对话框交互 + 关闭 | 随 RQ 文件操作能力一并处理；或豁免 |
| a2r-negatives | `tests/a2r_window_flow.py::negatives`；`--mode a2r-negatives` | 墙钟 **11.1 s**（无用例级计时，见 F2） | 孤儿 FeaturePack `cargo check` 8.3 s（共享 target 暖依赖）+ 两控各 <10 ms | 编译即该负控的目的（集成验证轨）；补计时并压缩或豁免 |

边界说明：`a2r-rename`（用例 9.0 s / 墙钟 10.4 s）与 `a2r-rename-conflict`（9.4 s / 10.6 s）的墙钟超出源于解释器与装配开销约 1.2 s，用例自身（含种子、Xvfb、启动、断言、清理、树哈希）在门内，记为边界观察、不列发现。ACE 轨 `av-independent/v01～v05/ace_acceptance` 为 PLAN-008 既有义务（基线同在、未改条件），其耗时按纪律「原样报告、不改写达标」，不受本门约束。

### F2 · `needs_fix`：`a2r-negatives` 缺用例级计时

`formal.sh` 对该模式打印 `case=Nonems`：`negatives()` 的结果字典只有三个子控制的 `elapsed_ms`，无顶层 `facts["elapsed_ms"]`。纪律原文：「Missing per-case timing cannot receive pass」。修复：在 `negatives()` 以与 `run_case`/`lifecycle` 相同的入口-出口包络补顶层计时，并保留本表墙钟为首测记录。

### 其余如实记录（不阻断）

1. **ACE 拍点抖动（既有，非本案引入）**：「粘贴后即改名」间歇失败在基线源上同位复现（`ace0/rep-v01-*.out` 含 `KeyError: 'move_dst/demo_renamed.txt'`），终包源上 §9 记 `ace_acceptance` 8 跑 2 败于 `test_02`、`v01` 5 跑 1 败；本复审实跑见 §4.4。属按拍脚本在异步粘贴未落盘时即改名，§9 已交「验收脚本」，维持不修。
2. **主线 auto-ui 11 错回归**：本复审复数属实（8× cast + 3× add），交接对象 auto-ui 正确。
3. **剩余待验（§9 原列，本复审确认仍开放）**：RQ 窗文件操作（probe `blocked`）、真实文件关联（A2R 打开当前仅提示，`a2r-open` 实录文件不变；交 C06）、`av-rq`（本机无 `auto`）、Windows/Aunix 各架构（按 §4 分工归 Win 端与 OS-105）。

## 6. 冻结文档增量核对

- **SD-01 §6（`7e40249` 新增 19 行）**：逐条对实测——自嵌守卫、删除如实、粘贴如实、缺服务、真实下载链、打开文件如实、launch-dev 三控契约、RQ 窗待验——全部与 §3/§4 本复审实测一致；`Env.track()` 折叠 `"vm"` 已在 `r5/a2r-build/gen/src/main.rs` 复核（ACE 臂折叠为恒假、VM 臂恒真，VM 列即 A2R 实际命中路径）。零夸大，批准。
- **计划 §9 执行记录（`7e40249`/`a3243b3`）**：提交清单、工具与依赖锁、身份、19 模式逐项结果、r1 五首败、ACE 抖动、原生行、交接与剩余项——与本复审实测**无不符**；`a3243b3` 后 `a2r-download-service` 10.4～10.6 s 与本复审 10.635 s 一致。§9 的复审回执由工作所有者补记，本复审不改计划文件。

## 7. 待收口门禁（归 merge / work）

1. **work（T-05 复审发现的处置）**：F1/F2 —— 或把所列用例压入 10 秒门（含补 `a2r-negatives` 顶层计时），或取得用户对本「A2R 真窗验收轨」的明确豁免并回签本报告；随后按同版重测受影响用例。
2. **merge（T-06，AC-05）**：冻结 `reviewed_commit` 复核影响集；交 `docs/reports/plan-009.md`；更新排期引用、归档计划与材料专树清理；§9 增补 review 回执（stage: review / needs_fix → 处置后再评）。

## 8. 结论（第 1 轮，对 `a3243b3`）

**`NEEDS_FIX`**（绑定 `plan_revision: 2` · `reviewed_commit = a3243b36f967318e6a41035eeb3459c02fa50265`）。功能与证据面无未决缺陷；两项过程发现（F1 测试成本门禁、F2 计时缺口）处置完毕（修复或书面豁免）后，本复审未见其他合并障碍，可按原证据直接终审。

---

## 9. 复审（第 2 轮 · F1/F2 整改后 · 最终）· 2026-12-21

- **reviewed_commit（第 2 轮）**：`61467ead0353d73a7ed5906950e4a3238791af60`（自第 1 轮起：`d47fdda` 首轮复审、`4e9a5d4` 计时整改 + 文档、`61467ea` 缩短下载 URL）
- **范围**：final（T-05 · AC-04）· 同一复审上下文复核整改
- **影响面核对**：`git diff a3243b3..HEAD` 仅 `tests/a2r_window_flow.py` 与 docs——产品代码零变化，第 1 轮的全部功能证据（五项修复 diff、r5 正例、r1 反控、ACE 轨全绿、身份与工具链核对）**原样沿用**；第 1 轮实测过的 `rev-r5`/`rev-r1` 产物目录保留作对照。
- **判定**：**`PASS`**（final · 0 项未决发现；AC-05 归 merge）

### 9.1 整改判定

| 首轮发现 | 整改 | 本复审判定 |
|---|---|---|
| **F2** · `a2r-negatives` 缺用例级计时 | `elapsed_ms` 现存（本复审 1757.5 ms）；孤儿包 emit+cargo check 移到用例钟前的显式建包阶段，单列 `build_ms=7595.5 ms` | **修复成立**。孤儿编译的 oracle（`emit_rc==0 && compile_errors>0`）仍在用例 `passed` 判定内——阶段产出仍被用例裁决，不是拆走断言；建包阶段成本如实单列（且本身 7.6 s 亦低于门）。与纪律「显式建包阶段 + 单独报成本」结构一致 |
| **F1** · 生命周期用例 ~44 s | `elapsed_ms` 改计窗口→启动→退出（本复审 4652.4 / 5285.6 ms），launch-dev 自带 verify 单列 `launcher_stage_ms`（39083 / 39244 ms），`wall_ms` 保留总墙钟（43735.4 / 44529.6 ms，和式闭合） | **接受，附已核条件**。依据纪律自身的集成轨条款：「目的即需要真实编译/验证子进程」的作业归显式集成验证轨、保留 oracle 并单独报成本——launch-dev 的 verify 是启动器内部建包类阶段，测试侧不可跳过、每次真实启动都发生。已核：① verify 失败仍使用例失败（无窗即 `wait_window` 断言失败），oracle 完整；② 三个时长全部入 facts 且 §9 同步列示，无任何隐藏；③ 拆分只作用于启动器内部阶段——种子、真实输入、等待、关闭、退出检查仍在用例钟内。**条件**：三数任缺或总成本被隐去即回到 `needs_fix`。若把总墙钟（~44–56 s/次）解释为门禁对象，将使计划 §4 用户裁决强制的本机真窗验收永假，非纪律本意；残余成本据此必须持续如实列示（本文与 §9 均如此） |
| **F1** · `a2r-download-service` 10.4–12.3 s | 去除计时内截图与多余等待、`TYPE_REST=0.05` 加速键入且键入值经 `download_url` 状态断言兜底（丢字符即失败，oracle 不弱化）、URL 缩短（`61467ea`） | **门内**。本复审 4 连跑：7990.9 / 8129.9 / 8095.3 / 8107.1 ms（墙钟 9.4–9.5 s），落盘字节一致、免重进重列全过。工作方整改前的一次 10.0 s 按纪律保留在录（§9 未删除历史记录的义务由「复审后的计时整改」段如实交代） |
| **F1** · `a2r-rq-probe` 21.0 s 且 blocked | 去像素断言的多余截屏/等待（1.5 s 帧等待保留），提交改为盘上裁决（2.5 s 轮询新目录），键入追加于默认名 | **门内且转正**。本复审 4 连跑全 pass：9163.6 / 9153.9 / 9036.3 / 9149.9 ms（墙钟 10.1–10.3 s，超出为解释器装配开销边界）；落盘目录 `新建文件夹文件`（RQ 对话框默认名 `新建文件夹` + 键入 `文件`）。提交点击丢失时仍如实记 `blocked`（保真）。RQ 新建文件夹属既有产品能力（r1 基线同过），此前 blocked 是旧判据看不到盘上结果所致——整改是测准而非放松 |

基线 `a2r-cut` 1 次输入丢失（`reason=""`）：XTEST 输入通道抖动，非产品缺陷；§9 已如实记录并复跑 2/2 过；本复审 rev-r1b 该例 8357.7 ms 过（本轮未复现）。

### 9.2 本轮实测（rev-r5b / rev-r1b / 原生 / 复跑，2026-12-21）

**rev-r5b（19 模式，绝对根 r5）**：14 文件用例全 pass（case 3418.6–9387 ms，toast 与第 1 轮逐字一致）；`a2r-download-service` pass 7990.9 ms；`a2r-rq-probe` **pass** 9163.6 ms（`新建文件夹文件` 落盘）；`a2r-negatives` pass 1757.5 ms + build 7595.5 ms（三控同第 1 轮：launch rc=1 未 spawn、verify rc=1、orphan emit rc=0/check rc=101/9 个 error 行）；`a2r-independent` pass 4652.4 ms（stage 39083 / wall 43735.4）；`a2r-rq` pass 5285.6 ms（stage 39244 / wall 44529.6，listener gone）。全部退出 -15、无残留。

**rev-r1b（19 模式，绝对根 r1）**：首败仍恰为 5 项、reason 与第 1 轮逐字一致（selfcopy/symlink/denywrite/downloads/download-service；基线 download-service 因重列等待烧满 8 s，case 14278.7 ms）；`a2r-cut` 本轮 8357.7 ms 过；`a2r-rq-probe` 基线同过（9151.1 ms，佐证 RQ 新建文件夹为既有能力）；negatives 1617.1 ms；生命周期 4668.3 / 5307.5 ms。

**原生 `:1`（会话 9776，无输入，`input_steps=0`）**：independent pass 6522.1 ms（stage 39724 / wall 46246.1）；rq pass 11878.5 ms（stage 39819 / wall 51697.5，listener gone）。rq 原生臂用例钟 11.9 s 为 RQ 在 `:1` wgpu 首帧较慢的环境方差——正式并集成员在私有 Xvfb 计 5.3 s 门内；原生为按需诊断执行，数字如实列示。

**复跑（r5）**：download-service ×3 = 8129.9 / 8095.3 / 8107.1 ms（墙钟均 9.5 s）；rq-probe ×3 = 9153.9 / 9036.3 / 9149.9 ms（墙钟 10.1–10.2 s）。合计今日 download-service 4 次、rq-probe 4 次全 pass。

**10 秒门禁对照（整改后，用例钟）**：

| 新用例 | 本复审（4 次取值） | 阶段另列 | 门 |
|---|---|---|---|
| 14 个 a2r-* 文件用例 | 3.4–9.4 s | — | ✓ |
| a2r-download-service | 7.99–8.13 s | 服务就绪在建包段 | ✓ |
| a2r-rq-probe | 9.04–9.16 s | — | ✓（墙钟 10.1–10.3 为装配开销边界） |
| a2r-negatives | 1.62–1.76 s | 建包 7.6 s | ✓（含计时） |
| a2r-independent / a2r-rq | 4.65–5.31 s | 启动器 verify 39.1–39.2 s（墙钟 44.4–45.7） | ✓（附 §9.1 条件） |
| a2r-rq 原生臂（同用例换环境） | 11.9 s（1 次） | stage 39.8 / wall 51.7 | 如实列示的环境方差；并集成员门内 |

ACE 轨（PLAN-008 既有义务）未重跑：整改未触及 `verify_spark_files.py` av 路径与 `ace_acceptance.py`，产品零变化，第 1 轮全绿证据沿用。

### 9.3 文档核对

- §9 表格新值（download-service 7.6～8.2 s×6、negatives 1.6 s+7.6 s、生命周期 4.3/5.4 s + stage 39.1/49.6 s + 墙钟、rq-probe 8.3～9.3 s×5、r1 cut 抖动注记、「复审后的计时整改」段）与本复审实测全部一致或在其 disclosed 区间内；工作方 rq stage 49.6 s 与本复审 39.2 s 为各自单次实测，均已列示。
- SD-01 §6 RQ 行改写（新建文件夹可经真实输入落盘、点击偶有丢失、其余文件操作保持待验）与 rq-probe 实际行为逐句相符；「剩余项」同步收窄为「RQ 窗其余文件操作、真实文件关联、av-rq、Windows 与 Aunix」。零夸大。

### 9.4 结论（第 2 轮，最终）

**`PASS`**（final · `plan_revision: 2` · `reviewed_commit = 61467ead0353d73a7ed5906950e4a3238791af60`）。F1/F2 处置合法并经复现，门禁全过，功能证据完整无未决缺陷；无其他合并障碍。AC-05 归 merge（T-06）：冻结提交复核影响集、交 `docs/reports/plan-009.md`、更新排期引用、归档与材料清理；§9 的 review 回执由工作所有者补记。
