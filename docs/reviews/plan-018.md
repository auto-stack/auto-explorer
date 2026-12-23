# PLAN-018 r1 · 独立最终复审

- **review_scope**：final · **outcome**：`needs_fix`
- **reviewer**：独立只读评审 `review018`（separate subagent，未参与实施）
- **reviewed_commit**：`ab06af1e6d684cc77d9fc85872909d9c814a1a8f`（main；基线 `33bdf18` 为其父提交，工作树干净）
- **测量基线**：`33bdf18296315be3d0d2a1b2cd06fae21ba5a5a9`。实施证据产生于改动未提交时的脏树；留存 JSON 的 `identity.app_at_sha256=8435a468…`、`api_at_sha256=e34a50b0…` 与 `ab06af1` 提交内容逐一相符（本复审独立重算），即「脏树＝提交内容」。`src/back/api.at` 在 `33bdf18..ab06af1` 零差异，属实。
- **依赖身份**：auto-lang `bb56a414`、auto-web `41f490cd`、auto-ui `f68ca88e`、auto-get `0b49579e`、auto-down `48cd962f`、auto-man `e9602e0`（§9 误写作 `9602e0`，见非阻断 4）；工具为本轮重建，`TOOLS.sha256` 实测相符：`auto 31b7c75b…`、`auto-ui-tool e62af606…`、`emit-aunix-a2r-app 25a61090…`。A2R 包 `a2r-prepared.json`（r1d，ELF `172118fb…`，只读校验通过）。
- **Reviewer limits**：做了两类工作。(1) 只读核对：diff、harness 源码、`$R` 下全部留存 JSON/日志/接收方落盘记录、新旧基线导出（`old/` 树自带基线版 harness，1152 行与 `33bdf18` 一致）、ace_acceptance 新旧日志；(2) 本复审实跑：见 §「独立复跑（本评审执行）」，含两个真窗用例、三个脚本模式、三遍 ace_acceptance 与一份离线伪造审计探针。未实跑：`a2r-rq-files`（~7 min）、`av-rq-files`、AV 独立窗/RQ 真实输入用例、`a2r-independent/-rq` 生命周期、旧树模式复跑。未修改仓库文件（本评审文档除外），未提交，未触碰其他仓，未杀任何非本评审启动的进程；窗口用例全部在 harness 私有 Xvfb（100–140 号段）上运行。
- **占用检查**：统一复跑前按纪律核查整机——无其他 agent 的构建/测试作业在跑（仅遗留桌面进程）；load 6.4 作为时序敏感用例的环境扰动因素如实记录。

## AC 结论

| AC | 结论 | 复核依据 |
|---|---|---|
| AC-01 | **pass**（附非阻断更正） | 旧树导出自带基线 harness（行数/回溯行号核实），旧 `v01` 时序首败（`KeyError: 'move_dst/demo_renamed.txt'`）与 `manifest pass` 留存；新 v01/v02 首败亦留存（`runs/new/`）。本复审在已提交 `ab06af1` 干净树上复跑 `manifest-selftest`、`v01`（64.85 s，§9 称 65 s）、`a2r-negatives` 均通过，且窗口用例 JSON 的 identity 哈希与提交内容一致、`a2r-prepared.json` 只读校验未被破坏。`v01` 放宽 tick 偏移属对既有用例的 pacing 修改，如实披露。脚本模式 JSON 无 identity 字段，靠轮次目录与 §9 文字绑定（非阻断 5），本复审复跑已用当前树补上该绑定。 |
| AC-02 | **bounded pass（披露边界）** | 第 68 行：实施留存（24.7 s，接收方记录两条、路径逐字含空格/引号/CJK）＋本复审独立复跑（窗口反控内嵌正例亦通过）证实双击与 Enter 均送达隔离接收方，无关联/目标消失/弹窗占焦均无新接收记录且文件不变。第 70 行：实施留存（46.1 s）＋本复审复跑（46.3 s）同样通过（接收方两条、审计 ok、监听回收）。第 64、66 行「打开」在 AV 轨无宿主进程能力，按 §10 预授权登记为 EXPLORER-018-AV-OPEN 缺口、保持未验——§9 未将其计为通过，分类诚实；AV-RQ 仅提示无记录的正控（39.9 s）留存相符。拒绝路径文件不变断言在代码与用例中逐条落实（`file.exists` 先核对、`已请求` 措辞、AV 分支提示）。 |
| AC-03 | **pass**（附 F-2 记录更正） | 第 70 行文件业务三跑全过（copy/conflict/refusal/recovery/cut 逐项 pass、`uid_write_denied_verified=true` 先证 0o555 确不可写、落盘字节逐个核对、残留/监听回收为 false）；V-04 错窗与断 RQ 反控在四种配置下均为「用例失败＋磁盘不变」。审计双向拒收由本复审离线探针独立证实（7 类伪造全部拒收，含实施者自纠的反向）。但 §9 该行「伪造记录……全部被审计拒收」在 4/4 配置口径上超出证据（F-2），须更正；AV 独立窗真实输入文件业务未成（EXPLORER-018-AV-INPUT）如实未计通过。 |
| AC-04 | **本评审即其执行** | 逐项回查真实入口（`OpenItem`/`OpenSelected` 弹窗守卫/容器键绑定/预览类型化局部量）、失败与恢复路径；核对并独立复跑了应拒绝的变体（离线伪造探针 7 项＋`a2r-window-negatives` 复跑），并发现 §9 记录与证据的四处出入（F-2、非阻断 1–3）。未发现 AC-01～03 实质假通过；发现的假通过在 §9 记录口径层（F-2），按约退回。 |
| AC-05 | merge 所有，未审 | — |

## 阻断发现

### F-1 · 新增用例超 10 秒门禁，披露不免除（测试纪律 · 用户裁决 2026-11-14；AC-01～03 的过程门）

纪律原文：「Every new test case must complete in **<=10.000 seconds**……Review must return **needs_fix**, not pass or a nonblocking suggestion, for a new case exceeding 10 seconds」「recording debt does not waive this new-case limit」。PLAN-018 新增/新增包装的以下用例实测全部超限，§9 已如实披露耗时，但按纪律与本仓先例（[plan-009 复审 F1/F2](plan-009.md)，同类真窗用例同样判 `needs_fix`、整改压缩后放行）披露不免除：

| 用例 ID | 来源 / 命令 | 实测（实施留存 / 本复审复跑） | 主要阶段 | 下一步 |
|---|---|---|---|---|
| a2r-open-receiver | `a2r_window_flow.py::case_open018`；`--mode a2r-open-receiver` | 24.7 s（正例随反控内嵌复跑亦过） | Xvfb＋窗 ~2 s、安装隔离关联、双击/Enter 各一次接收等待、三种拒绝子步、进程回收 | 压缩或豁免 |
| a2r-rq-open | `case_rq_open`；`--render-mode rq` | 46.1 s / **本复审 46.3 s** | 盲窗逐帧 `still()`、双击尝试＋Enter 重试（≤4 次/目标）、两次拒绝子步 | 同上 |
| a2r-rq-open-unwired | `case_rq_open_unwired` | 39.9 s | 同上（单目标） | 同上 |
| a2r-rq-files | `case_rq_files` | **394～423 s（3 跑）** | 盲窗复制/冲突/拒写/恢复/剪切，每步自 home 重来 ≤4 次 | 难压入门内，需豁免或拆分（拆分不豁免总义务） |
| a2r-window-negatives | `window_negatives`（包装器） | 28.2～90.7 s（4 配置；本复审 indep 54.9 s） | 两次反控各跑一个完整 `a2r-copy`＋正例重跑＋伪造审计组 | 同上 |
| av-rq-files | `verify_spark_files.py::run_av_rq_files` | 203.2 s | 两段脚本驱动＋rqhost 采纳/回收 | 同上 |
| a2r-open-unwired（AV） | `case_open_unwired` | ~24 s（不稳，未计通过） | 同构于 open-receiver | 同上 |
| v01（既有用例、本案改拍点） | `run_v01`（tick 偏移 108→… 放宽、hold 120→150 s） | 墙钟 57.6～68.6 s / **本复审 64.85 s** | 三段 scripted ACE 会话 | 按既有义务如实报告；因本案改了拍点条件，一并列入豁免申请 |

逐用例计时齐全（`elapsed_ms` 均在），无 F2 型计时缺口；脚本 v01–v05 模式 JSON 无顶层计时（非阻断 5）。二选一处置：把可压缩用例压入 10 s（`a2r-open-*`/`unwired` 有余量：缩短接收等待上限、合并拒绝子步），或由用户对「A2R/AV 真窗验收轨」给出明确书面豁免并回签本报告。**本评审不能代授豁免，故按纪律记 `needs_fix`。**

### F-2 · §9 的 V-04 行「伪造记录全部被审计拒收（4/4）」超出证据；`window_negatives` 第三控把正例失败静默降级（AC-03、AC-04「假通过须退回」）

事实：五项伪造审计组（缺接收记录、改文件、凭空打开、漏报打开、不在盘上的副本）**只在 A2R 独立窗配置里完整跑过**（`a2r-window-negatives-indep.json` 六项全 true，本复审复跑亦然）。`a2r-window-negatives-rq/-av/-av-rq` 三份 JSON 的 `forged_success` 只有单项合成检查 `audit_rejects_an_open_without_a_handler_record`——因为代码 `real = run_case(...) if track == "a2r" else None` 在 rq 配置下内嵌重跑的 `a2r-open-receiver` **失败了**（`$R/a2r/a2r-open-receiver-a2r-rq/open-sink.log` 收到 `a` 两次、`b` 零次，即 RQ 双击缺陷实锤），`else` 分支把这一失败与「AV 不能开」的降级路径混在一起静默吞掉，反控整体仍报 `pass`。期望：§9 按配置如实拆分（错窗/断 RQ 四配置成立；五项伪造组仅 A2R 独立窗），且 `window_negatives` 在 a2r 轨内嵌正例失败时应显式报 fail，而不是落进 AV 降级分支。实际：§9 一行「通过 4/4：……全部被审计拒收」，三份留存 JSON 不支持「全部」。实质审计能力未受怀疑：同一 `audit_case` 与模式无关，本复审离线探针证实双向七类伪造全部拒收（含实施者自纠的反向）。最小跟进：(1) `window_negatives` 对 `track=="a2r"` 断言内嵌正例 pass，AV 降级仅限 av 轨；(2) 为 rq/av/av-rq 配置跑上模式适用的伪造组（如对 `a2r-rq-open` 产物做同等伪造），或改 §9 行文并保留单检查的口径；(3) 同版复跑受影响配置。

## 独立复跑（本评审执行；目录 `$R/review/`）

| 模式 | 命令（env 按 §A2R 交接，`--root` 为复审私根） | 结果 | 耗时 |
|---|---|---|---|
| manifest-selftest | `python3 -B tests/verify_spark_files.py --root $R/review/root --mode manifest-selftest` | pass | <0.5 s |
| v01 | `… --root $R/review/root --mode v01` | pass | 64.85 s（墙钟） |
| a2r-negatives | `… --root $R/review/a2r-root --mode a2r-negatives` | pass（identity=ab06af1 clean） | 用例 1.77 s＋孤儿 FP cargo check 43.4 s（该负控的设计目的，冷 target） |
| a2r-window-negatives（indep/a2r） | `… --root $R/review/a2r-root --mode a2r-window-negatives --render-mode independent --track a2r` | pass：错窗/断 RQ 控「失败＋磁盘不变」，六项伪造组全 true（内嵌正例随之通过，接收方两条记录与 36 步真实输入留存复审私根） | 54.9 s |
| a2r-rq-open（rq/a2r，第 70 行） | `… --root $R/review/a2r-root --mode a2r-rq-open --render-mode rq --track a2r` | pass：接收方记录 `a`、`b` 逐字路径，audit ok，监听回收，identity=ab06af1 clean | 46.3 s |
| ace_acceptance | `python3 -B tests/ace_acceptance.py`（已提交树，3 遍） | 3×**4/4 OK**（23.3/21.8/21.8 s）——与 §9「test_02 新旧同败」不符，见非阻断 3 | — |
| 离线审计探针 | `$R/review/audit_probe.py`（手工伪造调 `audit_case`） | 正例接受；声称无记录、漏报打开、空声明对非空记录、文件哈希错、absent 却存在、打开后文件被改——全部拒收；双向成立 | — |

盲窗残余模糊性（记录为限界，非发现）：RQ 用例不可读状态，冲突「拒绝」由「面包屑确认到位＋toast 有应答＋全树不变」推断；若复制菜单点击丢失而粘贴收到别的错误 toast，理论上可被误读为拒绝。缓解：同一路径在第 1 步成功落地、恢复步成功落地、三跑一致、且脚本通道的 `av-rq-files` 以精确 toast 文本证实同组语义（`success/error/error`）。

## §9 对照与更正（须随 F-1/F-2 一并回写）

1. 「旧 33bdf18：……v02 时序首败」与证据不符：`runs/old/SUMMARY.txt` 旧 v02 `rc=0`（pass，无 traceback）；v02 首败发生在**新树**（`runs/new/v02.log`，`KeyError: 'dst/新件.txt'`）。应改为：旧树仅 v01 首败；v02 首败在新树。
2. 「A2R-RQ 打开……双击在 RQ 未成一击」与两份最终运行及本复审复跑的 `opened_by`（首项均 `"double-click"`，`a` 即由双击送达）不符；双击失效实录于反控内嵌 rq 跑（`a` 送达两次、`b` 零次）。应改为「间歇」并引用两处实录。
3. 「ace_acceptance test_02 重命名后重启未落盘，新旧提交相同，既有问题」：两份留存失败日志属实，但属**间歇**而非确定——本复审在已提交树 3/3 全过；先例见 [plan-009 复审](plan-009.md)（8 跑 2 败）。应改写为间歇并引先例。
4. auto-man 提交 §9 写 `9602e0`，`SOURCES.json` 为 `e9602e0`（丢首位 e）。
5. 证据卫生（不阻断）：`runs/final/` 下 `a2r-*.json` 为错名拷贝（如 `a2r-rq-files.json` 实为 window-negatives 结果、`v04.json` 是 `v03.json` 的字节拷贝、`v04.out` 才是首败记录），易误导后续审计；真实记录在 `runs/final-a2r/`。建议 merge 清理时删除或改名。脚本 v01–v05 结果无 identity 字段，靠目录与 §9 绑定；建议后续给 `run_v0*` 补 `identity()`。

## 未验与缺口核对（§9 披露准确性）

- EXPLORER-018-AV-OPEN（第 64、66 行打开在 AV 轨未接线）：披露准确，未计通过，与 §10 预授权一致。✔
- EXPLORER-018-AV-INPUT（AV 真实输入不稳）：披露准确；留存为 4 条失败记录（`cases-rq-and-av.log` 三条＋round2 一条），失败原因两种（稳定首屏未现 ×2、空原因 ×2），§9「3 次中 2 次未触发」的次数口径与留存不完全对齐，但该行方向是如实多记失败，不影响分类。✔（口径随 §9 更正一并润色）
- EXPLORER-018-RQ-INPUT / RQ-DBLCLICK / A2R-ICONS / A2R-SHORTCUT：与代码注释及实录相符（本复审 rq 复跑仍见 `still()` 冲刷与重试路径在用）。✔
- 第 64/66/70/68 行分类：64 未验（正确）、66 文件业务=脚本通道取证并通过＋打开未验（正确且显式标注不满足真实输入口径）、70 通过 3/3（三份 JSON 均存在、各步全 pass、字节数核实——无夸大）、68 通过（正确）。✔
- Windows 分支（`cmd /c start`）未真机验证：代码在库、未验如实披露。✔

## 处置

按技能表记 **`needs_fix`**（绑定 `plan_revision: 1` · `reviewed_commit = ab06af1`）。AC-01～03 的实质证据经独立复跑与伪造反证未发现假通过；两项阻断均为过程/记录层：F-1 新用例 10 秒门禁（整改或书面豁免，豁免须用户授予，评审不能代授）、F-2 V-04 记录口径与 `window_negatives` 降级缺陷。下一步回 work：处置 F-1（压缩或豁免申请）、修复 F-2（代码＋§9 四处更正＋证据卫生），保留本评审已复核的 AC-01/02/03 实质结论与本评审留存（`$R/review/`，含两窗用例与探针原始产物）；随后同版重测受影响配置并重新送审。§9 的 `stage: review` 回执因本轮「仅允许写 docs/reviews/plan-018.md」的约束未回填，由 work 在整改提交时补记并链接本文档。

---

## 复审（第 2 轮 · F-1/F-2 整改后 · 最终）· 2026-12-23

- **review_scope**：final（repair focused acceptance） · **outcome**：`pass`
- **reviewer**：同一独立评审 `review018`（separate subagent）
- **reviewed_commit（第 2 轮）**：`753cf196e4c4a49865602e4e64cdaf0314109e26`（自第 1 轮起：`9754b8f` 收录第 1 轮评审文档，仅 docs；`753cf19` 整改 `tests/a2r_window_flow.py` ＋ 计划文档）。`git diff ab06af1..753cf19 -- src/` 为空——产品代码零变化，第 1 轮对 AC-01～03 的全部实质复跑与伪造反证**原样沿用**（同 plan-009 先例）。
- **limits**：本轮做了差旅核对（两提交 stat/diff 逐行）、整改后留存 JSON 与计划 §9 三段新文字的只读核对；实跑一项真窗用例（`a2r-window-negatives --render-mode rq --track a2r`，98.0 s，见下）及占用检查（无其他构建/测试作业，load 6.5 记录在案）。未实跑：独立窗反控复跑（第 1 轮已跑、整改未涉其路径，留存为旁证）、AV 轨反控（只读核 JSON）。**根目录偏离说明**：交接建议 `--root $R/a2r`；因 `run_case` 会删除其用例目录（将毁掉整改后 `a2r-copy-a2r-rq`、`a2r-rq-open-a2r-rq`、`a2r-window-negatives-a2r-rq` 的原始材料），改用第 1 轮复审私根 `$R/review/a2r-root`（`a2r-prepared.json` 字节相同、包 ELF `172118fb…` 与身份记录相符，绑定等价）。

### F-1 · 以用户书面豁免解除

计划 §9「F-1 裁决」把 10 秒豁免记录为**用户决定**（2026-12-23，用户 zhaopuming 经会话答复书面豁免），逐项列明七个豁免用例（`a2r-open-receiver`、`a2r-rq-open`、`a2r-rq-open-unwired`、`a2r-open-unwired`、`a2r-rq-files`、`a2r-window-negatives`、`av-rq-files`），并明确 v01 为既有用例（本案仅放宽拍点）按既有义务如实报告、不在豁免内。措辞为用户授权、非实施者自免，含日期与范围；本评审无法亲见用户会话答复，按记录归属采信。披露义务未被豁免，耗时仍逐项在表。**解除阻断。**

### F-2 · 整改核实：降级路径已删，反控不再掩蔽

差旅核对（`git show 753cf19 -- tests/a2r_window_flow.py`）：

1. **回退分支已删**：旧代码「真实用例未过或非 a2r 轨 → 落入 AV 合成检查」整段移除。现仅 `track == "av"` 走合成检查，且结果带 `"scope": "synthetic records only: …"` 标注；A2R 轨按窗型选真实用例（independent→`a2r-open-receiver`，rq→`a2r-rq-open`）。
2. **真实用例失败即控制失败**：`runs[-1].status != "pass"` → `forged["real_case"]["status"] = "fail"` 且 `passed = False`，整体反控报 fail，无任何旁路。
3. **六项伪造组在两种窗型各跑一遍**，第六项目录由硬编码 `a2r-copy-a2r-independent` 改为模式正确 `a2r-copy-a2r-{mode}`。
4. **每次尝试均记录**：`forged_success.real_case.attempts` 含逐次 `status/reason`；通过标注 `"pass"` 或 `"pass on the second attempt"`。

**本评审复跑**（`753cf19` 干净树，复审私根）：`--mode a2r-window-negatives --render-mode rq --track a2r` → **pass，98.0 s**：错窗与断 RQ 两控均为「用例失败＋磁盘不变＋无残留」；`forged_success.real_case` = `a2r-rq-open`、1 次尝试即 pass（接收方落盘两条逐字路径、11 步真实输入留存复审私根）；六项伪造检查全 true；`identity.explorer_commit = 753cf19, clean`。实施者整改后留存相符：`a2r-window-negatives-rq.json`（real_case 首试 pass、六项全 true，97.5 s）、`-indep.json`（六项全 true）、`-av/-av-rq.json`（合成＋scope 标注）。§9 还如实记录整改过程中一次内嵌 rq 打开失败（接收方未收到第二个文件）且控制**正确报 fail**——恰是第 1 轮缺陷的反面验证。

**一次重试的裁定**：可接受，非掩蔽。理由：重试只重新产出审计组所需正例材料（`run_case` 整目录重建，材料新鲜）；两次尝试 `status/reason` 全量入档，双败即 fail；RQ 打开用例自身失稳（6 跑 2 败）单独计入 EXPLORER-018-RQ-INPUT，不在反控里销账。控制的对象是「审计拒收伪造」，不是「真实用例必一次过」。

**随记（不阻断）**：整改后 `-indep.json`（15:46）缺 `attempts` 字段，系最终版前三分钟一次中间迭代所产（15:48 的 av 记录已带最终版 `scope` 字段）；语义与最终版一致，以本评审在最终提交上的复跑为准。整改期间一次失败的 rq 反控运行原始 JSON 未保留（仅 §9 文字），按 §6「失败保留首次证据」宜留档；merge 清理时补记即可。

### §9 更正核实

第 1 轮列出的更正全部按证据回写：旧 v02 改为「v02～05 通过……新树首跑时 v02 另有时序首败」；第 70 行改为「本次记录 `a` 为双击、`b` 为 Enter；双击在 RQ 时序不稳（EXPLORER-018-RQ-DBLCLICK）」；`ace_acceptance` 改为「间歇」并引复审 3/3 全过；auto-man 改 `e9602e0`；AV 独立窗未接线改为「留存 4 条失败记录」；V-04 行如实标注全项伪造组「只在 A2R 独立窗实际跑过」及旧缺陷。`stage: review` 回执已补记并链接本文档。

### 判定

**`PASS`**（final · `plan_revision: 1` · `reviewed_commit = 753cf196e4c4a49865602e4e64cdaf0314109e26`）。F-1 以用户书面豁免解除、F-2 整改经差旅核对与独立复跑证实；AC-01～03 实质结论沿用第 1 轮（产品代码零变化）；披露边界（EXPLORER-018-AV-OPEN / AV-INPUT / RQ-INPUT / RQ-DBLCLICK / A2R-ICONS / A2R-SHORTCUT、Windows 分支未真机）保持如实。AC-05 归 merge（T-06）：冻结 `reviewed_commit` 复核差额、落实 SD-01 规范修订、新增 `docs/reports/plan-018.md`、交接 OS-111 与台账、归档与材料清理；补留上述失败运行记录为卫生事项。
