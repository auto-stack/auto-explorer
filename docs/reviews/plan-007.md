# PLAN-007 r1 · 独立最终复审

- **review_scope**：final · **outcome**：**`needs_fix`**（唯一阻断为新用例 10 秒门禁；其余各项实质结论均通过，详见下文）
- **reviewer**：独立只读评审 `reviewer-007-r3`（separate subagent，未参与本计划任何实施、修复或文档撰写；实施会话的证据目录对其只读）
- **reviewed_commit**：`4d6372dfd0442b5daa0e8d48407a5540e18b68ef`（main；父提交 `483b008`；评审全程工作树干净，评审后复核 HEAD 与 status 不变）。工作提交 `4d6372d` 仅改 `tests/ace_acceptance.py`（+61 行）与本计划文档；`git diff 483b008..4d6372d -- src/ pac.at vendor/` 为空——产品代码零改动，属实。
- **测量基线**：`483b0083a2f6060bf710438ac3e5e68ecc29bce0`（main，干净）。F-01 的产品修复 `47d26b4`（PLAN-1324 名下）已在 main；`src/back/downloads.at` 在 `422a53e` 之后仅于 `47d26b4` 变更一次（`task`→`completed_task` 改名），`src/front/app.at` 最后一次产品变更为 `795717d`（PLAN-016）。
- **依赖身份**：auto-get `0b49579e`（本仓 `pac.at` `dep downloadsfp` 的同级检出，`src/front/components` 提供 `FpDownloadButton/FpDownloadList/FpTaskView`；本评审重算属实）。工具二个，SHA-256 均由本评审重算相符：
  - 12-12 复审钉定版 `D:/autostack/plan-artifacts/plan-1324/windows-1324-install-v12/install/auto-ui-tool.exe` = `d207573581e5a15a6bf58710e4475a8dd95be113dd5f88f17beb679d345960a5`（与 12-12 记录一致，即同一二进制）；
  - 12-24 新版 `D:/autostack/auto-ui/target/debug/auto-ui-tool.exe` = `cb40a6d4b6237c8efd2f090a2db2421ff1c53ed021be2c9ef2cec8a95c559f18`（auto-ui 主检出的 debug 构建，非可复现构建——lane 限制已登记）。两工具均只读使用；`tests/ace_acceptance.py` 的 `DEFAULT_TOOL`（plan-064 路径）确不存在，未经 `AUTO_UI_TOOL_BIN` 指定时报 `FileNotFoundError`（本评审实测复现）。
- **Reviewer limits**：本评审实跑了六项（见「独立复跑」表）：新版工具整套 1 遍、`test_05` 单跑、`test_02` 单跑、钉定版工具对 main 工作树的有界探针（200 s 封顶）、钉定版工具对导出 `47d26b4` 组合布局的有界探针、两个工具哈希与 auto-get 提交重算。其余全部为只读核对：实施证据 `D:/autostack/plan-artifacts/plan-007/auto-explorer/r2/` 全部日志与证据 JSON（replay/controls/bisect/套件/重复失败/probe_test02）、`src/back/downloads.at`、`src/back/api.at` 下载路由、`src/front/app.at` 下载处理链、`auto-get` 组件、OS-082 归档、二分脚本。未实跑：新版工具对 `e0a4c2b` 的启动（采信实施留存 `bisect-e0a4c2b-newtool.log`，其状态字典完整）、真实下载服务连接（本计划边界内本就未连，见 C8）、Linux 轨（计划已如实标注未测）。评审自用探针脚本与临时目录已按约定清除，未修改仓库任何文件（本文档除外），未提交，未触碰其他仓，未杀死任何进程（含另一会话的遗留桌面进程）。
- **占用检查**：统一复跑前按纪律核查整机。02:21 起发现 `D:\autostack\.wt\edit-036`（PLAN-036，另一会话）的 auto-ui-tool 进程 6-7 个，其中 2-3 个活跃（6 秒窗口内累计 +2.3～+4.3 CPU 秒，约 3-4 核），02:23、02:30 仍在新起进程；按纪律等待并周期采样，未与之并行。02:31:38 复查活跃增量归零（其余为空闲遗留桌面进程，同 plan-018 先例）后才开始本评审的实跑；各次启动严格串行。机器 20 逻辑核。等待时间未计入任何用例耗时。

## 逐项结论

| 项 | 结论 | 依据 |
|---|---|---|
| C1 · F-01 重放（main 冷启动 + `ToggleDownloads`） | **pass（本评审复跑）** | 实施留存 `replay-HEAD-toggled-newtool.log` 及其证据 JSON（`booted=True`、`downloads_open=True`、`downloads_error='未配置下载服务地址'`、`downloads_loading=False`、`errors=[]`）经只读核对相符；本评审在 `4d6372d` 工作树上以新版工具经 `test_05` 首子例独立复现（冷启动、未设 `AUTO_GET_DAEMON`，三断言全过）。F-01 的 12-12 语法错误确已随 `47d26b4` 在 main 上消除。 |
| C2 · 「钉定版工具陈旧，非产品回归」归因 | **pass（本评审独立证实两端）** | 本评审实跑：钉定版（`d2075735…`）对 main 工作树按套件同等启动环境 200 s 有界探针 → rc=124、无证据文件（复现「不出证据」）；同一钉定版对导出 `47d26b4` 组合布局冷启动 → rc=0、26 s、`booted=True`、`errors=[]`。加上本评审整套实跑证实新版工具（`cb40a6d4…`）能启动 main 四例，三端齐备：同一 main 提交换工具即过、同一钉定版换提交即过——归因「工具陈旧」成立，不是本计划或产品回归。二分程序复核正确（对 21 个改 `pac.at/src/vendor` 的提交按 rc 0/124 二分，idx 10→4→7→8→9，首坏 `e0a4c2b`=PLAN-013 双面板，与提交主题相符）。结论「12-12 复审的工具身份已失效」获支持：12-12 所记哈希与现钉定版二进制一致，而它已带不动现行 main。附注（非阻断 N-3）：逐提交「坏」判定以 170 s 为界，大树冷编译可能越界（`e0a4c2b` 钉定 173 s vs 新版 56 s），精确首坏边界对此敏感；但归因不依赖该边界（HEAD 钉定 433 s 仍不出证据，新版 160 s 通过）。 |
| C3 · 反控两例（回环空端口 / 非回环地址） | **pass（本评审复跑）** | 本评审 `test_05` 单跑内两反控均过：`http://127.0.0.1:<临时空端口>` → `无法连接到下载服务`；`http://192.0.2.1:9` → `下载服务地址须为本机回环地址`。与实施留存 `control-HEAD-*-newtool.log` 及证据 JSON 相符。 |
| C4 · `test_05` 真实区分性 | **pass（静态破析）** | 用例三次冷启动分别断言：`booted`、`downloads_open`（面板未开或 `ToggleDownloads` 未送达即失败）、`downloads_loading=False`（刷新悬挂即失败）、`downloads_error` 逐字等于三种**互不相同**的门控消息（任何硬编码单一消息必被其余两控击破）；并断言目录内容不变（`keep.txt` 独存）。消息来源链核实为真实链路：`.ToggleDownloads → .RefreshDownloads → explorer_download_list()（api.at `/api/explorer-downloads/list`）→ downloads.list_tasks → request_service → service_gate`；前端兜底（PLAN-009 原生轨空 message 补句）仅在后端 `error=service_unconfigured` 且 message 为空时生效，ACE 轨上 `err_json` 恒带 message。若后端 `service_gate` 被短路过，则落到 `missing_credential`（「文件管理器未获得下载凭据」）≠ 期望，用例必败。断言的是 evidence 状态而非渲染文本——渲染路径已核实（`downloads_error` → `FpDownloadList.error_msg` → destructive 文本）。未做变异实跑（不改仓库文件约束下以链路阅读代之），三条失效路径均为静态可达。 |
| C5 · `env_set`/`unset_env` 对既有用例无操作 | **pass（静态＋实证）** | 新参数 keyword-only、默认 `None`/`()`，循环体为空操作；`tests/ace_acceptance.py` 全部 8 处既有调用与 `tests/test_explorer_layout.py:305` 调用均未传新参。本评审整套实跑中 `test_01/03/04` 行为与改动前一致（ok）。 |
| C6 · `test_02` 既有失败与下载无关 | **pass（本评审复跑证实）** | 本评审单跑 `test_02`：FAIL、9.1 s，断言位置与实施留存完全一致（line 286，`dst_dir/note_renamed.txt` 不存在）。工作提交未触及 `test_02` 与产品代码（diff 为空），故父提交 `483b008` 行为等同。实施方 7 跑 7 败（含改动前基线）＋本评审 2 跑 2 败，确定性成立；`probe_test02.log` 实录机制（复制步把 `created_dir` 粘进 `dst_dir` 而非 `note.txt`，其后重命名无对象，移动步正常）与「导航后 `ItemCtx:0` 选中对象不符」的定性相符。计划将其登记为 lane 限制（EXPLORER-007-WIN-TEST02）并未计入通过，处置诚实；该缺陷属文件操作负责人，不在本计划修复范围。 |
| C7 · 新用例 10 秒门禁 | **needs_fix（本评审独立测量）** | 本评审单跑 `test_05` = **21.5 s**（墙钟 21.7 s；实施留存 27.749 s），三次冷启动，远超纪律「新用例 ≤10.000 s」。实施记录已如实披露且本评审不能代授豁免，按纪律与 plan-018 先例必须记 `needs_fix`。详见 F-1。 |
| C8 · 验收边界与 OS-082 沿用证据 | **基本诚实，附记录更正（非阻断 N-1）** | 计划两处明写「未连接真实下载服务，提交、定位与哈希沿用 11-30 的 OS-082 回执」，未冒称本轮实测。本评审核对本地 `auto-os` 归档 `docs/plans/archive/082-auto-get-explorer-desktop-integration.md`：其中确有等价证据链（提交→关窗→下载中心同 ID→重开定位→SHA-256 复核→另一主体任务与越权目录 `permission_denied`），含归档后主干复验（Explorer `e58488df`，即 12-12 复审核对过的实现提交之一）。但 PLAN-007 11-30 段引用的任务号 `tsk_37122640598f53a2d5917145` 在 OS-082 归档、auto-os/auto-get 全部 docs 中**均无踪迹**——归档实录用的是另三个任务号（`tsk_18661e8f…`、`tsk_b7997b8d…`、`tsk_381ce934…`）。引用不可溯源，须更正（见 N-1）；证据实质存在，不阻断。另注意 OS-082 验收在 ACE 迁移前的 Vue/VM 轨，与 12-12 复审的表述一致。 |

## 安全相关不变式核对（12-12 复审项，现行代码逐条复读）

全部仍然成立（`src/back/downloads.at` + `src/back/api.at` 现行内容直接核对）：

1. 服务地址仅本机回环：`svc_base_invalid` 要求 URL 逐字等于 `http://127.0.0.1:` 前缀加 1–5 位数字，其余一律拒绝（`下载服务地址须为本机回环地址`）。✔
2. 每次请求前先过 `service_gate`：`request_service` 先调 `service_gate()`，未配置/非法地址直接短路；配置合法再 GET `/api/health` 且必须 `status=="ok"` 且 `interface=="downloads.fpack/1"`，否则 `service_mismatch`。✔
3. 文件名拒绝：`submit` 对 `url_filename` 结果拒绝空串、`.`、`..`、含 `\`、含 `:`。✔
4. `open_dir` 仅对完成且在盘的任务：`task_action` 要求 `state=="completed"`、`File.exists(target)`、非目录、`fs.canonical` 非空，任一不满足即具名拒绝。✔
5. 凭据只交回环：`DOWNLOADS_FP_CRED` 仅在 `request_service` 内、gate 通过后读取并放入请求体（收件地址已被第 1 条限定为 127.0.0.1）；前端源码无凭据字样，桌面只见后端 JSON。✔

另核对 `downloads.at`/路由与 12-12 复审描述无功能性出入；ACE 迁移内联 `download_cards` 进 `app.at` 属实且字段映射完整。

## 阻断发现

### F-1 · 新用例 `test_05_downloads_panel_reports_service_gate` 超过 10 秒门禁（测试纪律 · 用户裁决 2026-11-14）

纪律原文：「Every new test case must complete in **<=10.000 seconds**……Review must return **needs_fix**, not pass or a nonblocking suggestion, for a new case exceeding 10 seconds」「Moving a new slow test to PERF/special, marking it ignored, splitting away assertions, or recording debt does not waive this new-case limit」。

- 用例：`tests/ace_acceptance.py::AutoExplorerAceAcceptanceTests.test_05_downloads_panel_reports_service_gate`（工作提交 `4d6372d` 新增）。
- 命令：`env -u AUTO_GET_DAEMON AUTO_UI_TOOL_BIN="D:/autostack/auto-ui/target/debug/auto-ui-tool.exe" python -B -m unittest tests.ace_acceptance.AutoExplorerAceAcceptanceTests.test_05_downloads_panel_reports_service_gate -v`。
- 基线/工具：`4d6372d` 干净工作树 · Windows · 新版工具 `cb40a6d4…` · 空闲机器（占用检查见头部）。
- 实测：**21.540 s**（unittest 计时；墙钟 21.7 s）→ **FAIL 门禁**（用例本身断言全过）。实施留存 27.749 s（`ace-test05-newtool.log`），本评审 21.5 s，同数量级，均远超 10 s。
- 阶段构成：单次冷启动（脚本 `Tick×5 + tick60 ToggleDownloads`，tick 100 ms ≈ 6 s 应用内等待）× 3 个子例（未配置 / 回环空端口 / 非回环），外加各次引导与清理；套件内运行时该用例同样占整套 73.8 s 的大头。
- 结构性约束：三条不同消息需三个不同 `AUTO_GET_DAEMON` 环境，而环境是进程级的——单进程内无法合并；压到 ≤10 s 至多容纳一次冷启动，必然丢弃至少两条控制消息，损及 C4 的区分性。
- 最小跟进（二选一）：(a) 由用户对「ACE 桌面下载门控验收轨」给出明确书面豁免（范围含本用例，回签本报告；先例：plan-018 F-1 的解除方式），披露义务不豁免、耗时仍逐项入表；或 (b) 重构用例把门控消息矩阵移出 10 s 约束的日常轨（如拆为显式验收脚本通道并单列其成本），须保持三消息区分性。本评审不能代授豁免，故按纪律记 `needs_fix`。

## 非阻断发现

### N-1 · 计划 11-30 段引用的任务号不可溯源（记录准确性）

`docs/plans/007-downloads-featurepack.md` 第 24 行引用 `tsk_37122640598f53a2d5917145`，本评审在 OS-082 归档与 auto-os/auto-get 全部文档中检索无果；OS-082 归档的联合验收与主干复验实用的是 `tsk_18661e8f028f8ee192a636fb`、`tsk_b7997b8d9a8beb3ce50a44bf`、`tsk_381ce93404b980625bed26ee`（证据实质等价：提交、同 ID 双入口、重开定位、SHA-256、`permission_denied` 双拒）。最小跟进：随 F-1 的文档回写，把该行任务号改为 OS-082 归档中实际存在的 ID（或注明「任务号见 OS-082 归档某行」），保持「证据在 OS-082 桌面回执」可溯源。

### N-2 · 工作记录漏记一次新版工具 `test_01` 时序首败（lane 稳定性）

实施留存的 `ace-baseline-main-newtool.log`（改动前基线，新版工具）中 `test_01` 曾以 `verification deadline reached (frames=198, script_settled=false)` 失败一次；工作记录的 lane 限制只登记了 `test_02`。本评审整套复跑 `test_01` 通过，plan-018 复审亦有该轨「间歇」先例，故方向是多记 `test_02` 而漏记 `test_01` 单次，不改变任何结论；建议随 F-1 一并在 lane 限制里补一句「ACE Windows 轨偶发引导超时（新版工具亦有一次实录）」。

### N-3 · 二分逐提交判定的超时边界敏感性（归因不受影响）

`bisect_run.sh` 以 `BOOT_TIMEOUT=170`、rc 124 为坏；导出树冷编译对新版面大的提交（如 `e0a4c2b` 的 app.at +24k 行）可能单纯越界。因 HEAD 钉定版 433 s 仍无证据、且 `e0a4c2b`/HEAD 在新版工具下均通过，「工具陈旧」归因不依赖首坏边界的精确性。仅提示后续复用该 bisect 方法时对边界提交加二次确认。

## 独立复跑（本评审执行；串行，每台次独占）

| 运行 | 命令要点 | 结果 | 耗时 |
|---|---|---|---|
| 整套 ace_acceptance（新版工具） | `env -u AUTO_GET_DAEMON AUTO_UI_TOOL_BIN=…cb40a6d4… python -B tests/ace_acceptance.py -v` | `test_01 ok · test_02 FAIL(line 286) · test_03 ok · test_04 ok · test_05 ok`，与实施留存口径一致 | 73.829 s |
| `test_05` 单跑（新版工具） | `python -B -m unittest …test_05… -v` | **ok**：三子例消息逐字相符、`downloads_open=True`、`downloads_loading=False`、`errors=[]`、目录不变 | 用例 21.540 s（墙钟 21.7 s）→ 门禁 FAIL（F-1） |
| `test_02` 单跑（新版工具） | 同上 filter | FAIL：`dst_dir/note_renamed.txt` 不存在（line 286），与实施 7 跥同因 | 9.097 s |
| 钉定版工具 → main 工作树 | 本评审自写探针：套件同等启动 env（无脚本、hold 20 s、tick 100 ms、min_frames 4），`timeout 200` 封顶 | rc=124，**无证据文件**（复现「钉定版带不动现行 main」） | 223 s（含封顶 200 s） |
| 钉定版工具 → 导出 `47d26b4` | `git archive 47d26b4 pac.at src vendor` → 组合布局（auto-get 组件同级）→ 冷启动 | rc=0、`booted=True`、`errors=[]`（复现「钉定版可启 `47d26b4`」；实施留存 86 s） | 26 s |
| 身份重算 | `sha256sum` 两工具、`git -C auto-get rev-parse HEAD`、`git diff 483b008..4d6372d -- src/ pac.at vendor/`、`git status --short` | 两哈希、`0b49579e`、空 diff、干净树，全部相符 | — |

实施证据只读采信（未重跑）：`bisect.log` 及 8 份逐提交日志、`bisect-e0a4c2b-newtool.log`（56 s rc=0 带完整状态字典）、`replay-HEAD-toggled-newtool` 与两份 `control-HEAD-*` 的日志＋证据 JSON、`ace-full-pinnedtool.log`（4×180 s 超时，仅 VM 拒绝过，720 s）、`ace-test05-test02-repeat.log`（5 跑全败 8.8–9.5 s）、`probe_test02.py/.log`。

## lane 限制核对

- **EXPLORER-007-WIN-TOOL**：属实。`DEFAULT_TOOL` 指向不存在的 plan-064 路径（本评审实测报 `FileNotFoundError`）；钉定版无法启动现行 main（本评审复现）；新版工具为非可复现 debug 构建。登记诚实，未计入通过。
- **EXPLORER-007-WIN-TEST02**：属实且为确定性（7+2 跑全败）；机制有实录；非本计划改动所致（diff 为空）；未被计入通过。建议移交文件操作负责人时附 `probe_test02.log`。
- Linux 轨未测：计划已如实标注（新用例耗时的 Linux 数字缺位也一并声明），本评审未跑 Linux。

## 处置

按技能表记 **`needs_fix`**（绑定 `plan_revision: 1` · `reviewed_commit = 4d6372dfd0442b5daa0e8d48407a5540e18b68ef`）。

- 实质结论全部成立：F-01 在 main 上以现行工具重放通过且经本评审独立复现；「钉定版工具陈旧」归因两端均经本评审独立证实；新用例对按钮→消息→列表→后端 `service_gate` 链真实区分；`env_set/unset_env` 为无操作；`test_02` 失败确属既有 Windows lane 问题且与本计划无关；安全不变式逐条仍在。
- 唯一阻断 F-1 是过程门禁：`test_05` 实测 21.5 s（实施 27.7 s）> 10 s。处置路径：用户书面豁免（先例 plan-018）或保持区分性的重构，随后同版重测受影响项并重新送审；文档回写时一并落实 N-1（任务号更正）与 N-2（lane 限制补记）。
- 本评审未回填计划 §9 的 `stage: review` 回执（写入边界仅本文档），由 work 在整改提交时补记并链接本文档；`reviewed_commit` 不因文档提交改变。

---

## 复审（第 2 轮 · F-1 整改后 · 最终）· 2026-12-25

- **review_scope**：final（repair focused acceptance） · **outcome**：**`pass`**
- **reviewer**：同一独立评审 `reviewer-007-r3`（separate subagent，未参与实施与整改）
- **reviewed_commit（第 2 轮）**：`2c79c75d6bde3ff093b356cc538aa7c2464ec4f4`（自第 1 轮起：`7c36e64` docs-only 收录第 1 轮复审文档；`2c79c75` 整改 `tests/ace_acceptance.py` ＋ 计划文档）。`git diff 4d6372d..2c79c75 -- src/ pac.at vendor/` 为空（本评审复核）——产品代码零变化，第 1 轮对 C1–C4、C6、C8 的全部实质复跑、钉定版双端探针与安全不变式逐条核对**原样沿用**（同 plan-009/plan-018 先例）。工作树干净，HEAD 实测一致。
- **limits**：本轮做了整改差旅核对（`git show 2c79c75` 两文件逐行）、N-1/N-2 落实核对（OS-082 归档重检索）；实跑：三条新用例各 3 遍（9 次启动）＋整套 1 遍（7 用例），均新版工具、串行。未实跑：Linux 轨（计划如实保留未测）、钉定版工具（第 1 轮双端探针未受整改影响，留存沿用）。评审自用探针脚本与临时目录已清除；除本文档追加外未写任何仓库文件，未提交，未触碰其他仓，未杀任何进程。
- **占用检查**：复跑前核查整机——`D:\autostack\.wt\edit-036`（PLAN-036，另一会话）6 个 auto-ui-tool 进程在册，其中 3 个活跃（6 秒窗口累计 +24.2 CPU 秒 ≈ 4 核）；按纪律后台轮询等待，02:44:07 活跃增量归零（余为空闲遗留桌面进程）后才开始实跑，全部启动串行。等待时间未计入任何用例耗时。机器 20 逻辑核。
- **依赖身份**：与第 1 轮相同，未变（工具两枚哈希、auto-get `0b49579e` 均沿用第 1 轮重算值；本轮无新依赖）。

### F-1 · 以整改解除：拆分为三条单启动用例，门禁逐条实测通过（明确裁定：非规避）

**裁定：整改真实满足纪律，不属「拆分不豁免总义务」所禁的规避。** 依据四点：

1. **门禁按用例计，逐条实测过关。** 纪律单位是「每条新用例 ≤10.000 s」。整改后新增义务即三条门控验证，各为一条独立用例：实施 3 跑（6.629–9.164 s，`ace-test05-07-timing.log`）＋本评审各 3 跑（见下表，最大 8.844 s），六组实测全部 ≤10.000 s。规则是数值门，无裕量要求；实测达标即过。
2. **断言零流失，义务仍全额在测。** 纪律禁止的是让义务逃出测量（移 PERF、标记忽略、拆走断言使断言不入任何 ≤10 s 受测用例、记债了事）。本整改三条用例仍同居 `tests/ace_acceptance.py` 日常套件、同一次调用全跑、逐条计时受门禁；第 1 轮的断言全集（`errors=[]`、`booted`、`downloads_open`、`downloads_loading=False`、三种互异消息逐字断言、`keep.txt` 不变、目录仅 `keep.txt`）逐条保留，且磁盘不变断言**加强**——第 1 轮只在三次启动后总查一次，现在每条用例（即每次启动）后都查。全套运行中三条用例合计仍付 ~24 s（整套 52.8 s），总义务没有任何一克转移到非受测通道。
3. **验证强度语义不变。** 第 1 轮本就是三次独立冷启动（每条消息一次启动），拆分只是把既有的一启动一断言配对从单用例改为三用例，一比一对应，区分力无损；对比 plan-018 中不可拆的用例（如 394 s rq-files，单步重试的固有成本使任何拆分单元都 >10 s，故「拆分不豁免」）——本案第 1 轮的超时来自「三次启动打包进一条用例」的包装异常，而非单断言固有成本，自然验证单元本就低于门禁。
4. **无旁路无减负。** 整改未动 `run_ace_explorer`、未动既有用例、未引入 skip/ignore/expectedFailure、未建新 lane；`unset_env=("AUTO_GET_DAEMON",)` 等门控条件在共用助手 `_downloads_panel_error` 中原样保留。

**裕量提示（不阻断）**：`test_06`（回环空端口）最贴线，六跑最大 9.164 s（实施，约 16% 负载）/ 8.844 s（本评审，空闲），余量 ~0.8–1.4 s；本轨已有引导时长波动的实录（第 1 轮 N-2 的 test_01 一次超时）。日后若日常运行中任一新用例实测越过 10 s，本发现按纪律自动重开。计划文档已如实写下「贴近 10 s 上限」。

### 断言等价核对（问题 2）

逐行比对 `git show 2c79c75 -- tests/ace_acceptance.py`：三用例共用 `_downloads_panel_error`（冷启动 + `ToggleDownloads`），每用例断言 `errors==[]`、`booted`、`downloads_open`、`downloads_loading=False`、`keep.txt` 内容不变、目录恰为 `["keep.txt"]`，再各自断言唯一消息（`未配置下载服务地址` / `无法连接到下载服务` / `下载服务地址须为本机回环地址`）。与第 1 轮逐项等价；`sorted(...)` 改直接列表比较在单元素下等价；`try/finally` 改 `addCleanup` 语义等价且清理仍计入用例计时。**无弱化，一处强化（磁盘核对频率）。**

### N-1 / N-2 落实核对（问题 3）

- **N-1 已落实。** 计划 11-30 段改为「任务号以 OS-082 桌面回执为准：`tsk_18661e8f028f8ee192a636fb` 等，见复审 N-1」；本评审重检索 OS-082 归档确认该 ID 实录于第 120 行联合验收段（提交→关窗→下载中心同 ID→重开定位→SHA-256），幽灵 ID 在计划文档中已不存在（仅第 1 轮复审文档作为发现记录引用）。可溯源达成。
- **N-2 已落实。** lane 限制新增「ACE Windows 轨偶发引导超时：改动前以新版工具跑基线时，`test_01` 有一次 `verification deadline reached`（`ace-baseline-main-newtool.log`），其后整套与复审复跑均通过」——与第 1 轮发现的实录一致，归类诚实。
- 附：整改提交顺带补记了 §9 `stage: review` 回执（outcome needs_fix→已整改待复审、绑定 `4d6372d`、链接本文档），内容与第 1 轮报告相符，C7 未被错记为通过。计划 frontmatter 保持 `executing`/r1，符合待复审状态。

### 其余 diff 检查（问题 4）

仅模块 docstring 更新（描述三用例）、助手抽取与上述等价改写；`test_01–04` 与 `run_ace_explorer` 零改动（本轮整套复跑 test_01/03/04 ok 旁证）；无其他隐藏变更。`test_02` 的既有失败原样保留（已知 lane 限制，未计入通过）。

### 独立复跑（本评审执行；02:44 空闲确认后串行）

| 用例/运行 | 结果 | 耗时（unittest 计时，含清理） |
|---|---|---|
| test_05_unconfigured ×3 | OK ×3 | 6.702 / 6.990 / 6.652 s |
| test_06_unreachable ×3 | OK ×3 | 8.610 / 8.844 / 8.626 s |
| test_07_non_loopback ×3 | OK ×3 | 6.579 / 6.523 / 6.745 s |
| 整套 ace_acceptance（7 用例，新版工具） | 6 ok + test_02 FAIL（line 286，既有 lane 问题不变） | 52.824 s |
| 身份复核 | `git diff 4d6372d..2c79c75 -- src/ pac.at vendor/` 空、树干净、OS-082 ID 重检索相符 | — |

实施留存（只读采信）：`ace-test05-07-timing.log` 3×3 全 OK、6.629–9.164 s，与本评审实测同分布。

### 判定

**`PASS`**（final · `plan_revision: 1` · `reviewed_commit = 2c79c75d6bde3ff093b356cc538aa7c2464ec4f4`）。F-1 以真实整改解除（拆分后每条新用例实测 ≤10 s、断言全集保留且一处强化、总义务仍在日常套件内全额受测）；N-1、N-2 落实相符；第 1 轮其余实质结论（C1–C4、C6、C8、安全不变式、钉定版工具归因）因产品代码零变化原样沿用。披露边界保持如实：EXPLORER-007-WIN-TOOL（DEFAULT_TOOL 缺路径、新版工具非可复现构建）、EXPLORER-007-WIN-TEST02（test_02 Windows 确定性失败，移交文件操作负责人）、ACE Windows 轨偶发引导超时、Linux 轨未测、新用例贴线提示。Merge 现可进行，owns：计划归档、`reviewed_commit` 差额复核、`docs/reports/plan-007.md` 与台账交接；上述 lane 限制与贴线裕量随交付如实带出，不因归档消失。
