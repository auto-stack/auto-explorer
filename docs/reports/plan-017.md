# PLAN-017 · 多标签工作区与目录比较可行性评估 · 交付报告

## 1. 交付范围、提交追溯与路线边界

- **Plan**：PLAN-017（`plan_revision: 2`），[浏览器优化路线](../ROADMAP.md) G 项，**仅交付决策材料，不进入本版发布条件**。归档 [017-workspaces-comparison.md](../plans/archive/017-workspaces-comparison.md)、正式[独立复审](../reviews/plan-017.md)与[可行性评估](../design/workspaces-comparison.md)。
- **交付内容**：新增 `docs/design/workspaces-comparison.md`（320 行），固定四项 R1–R4 与计步口径；以 W（每个窗口标签保存一组单/双面板）和 S（左右文件区各有标签组）对照现有双面板。逐项评估标签、工作区恢复、同步浏览、只读目录比较的建议、成本/依据、负面案例、所需能力和退出条件；给候选低保真图、恢复与联动流程、目录比较四类结果/未知状态及大小写、整数秒 mtime、链接、ACL 拒读与大文件负例。ROADMAP G 状态改为“后续 P2（仅评估交付，未立项）”，回写四项结论、最小范围与仍待产品负责人决定的事项。
- **四项建议（均未授权实装）**：
  - 标签：不建议在后续 P2 优先立项；仅保留有上限的 W 在以后有真实证据时重评，S 暂搁置。共享预览/剪贴板/任务管理器、固定两槽身份、复合面板身份、搜索暂停与隐藏标签脏刷新是架构成本，真实内存/编译账单未知。
  - 工作区恢复：建议后续 P2 优先有界立项“单窗口最后一份结构快照”；不存内容/搜索词/批选/剪贴板，不自动创建目录或重放任务，离线盘保留原路径占位并支持独立清除；不覆盖既有 `fileman.dir_prefs` v1。
  - 同步浏览：建议后续 P2 有条件立项、排在工作区之后；仅真实目录显式建锚、相对段只读联动，不建目录、不自动跟写任务；缺目录/非目录/拒读分别暂停，暂停保留锚、解除清除、不匹配只显式重锚。latest-wins、链接越界、大小写规则必须另测。
  - 只读目录比较：建议延期；仅另一侧完整枚举且排除大小写歧义时才可报仅左/仅右；大小和整数秒 mtime 相同只能报“属性未发现差异（内容未核验）”，不能断言内容相同；权限/链接/未补齐/变更中归“无法判断”。真正内容相等须另证流式只读字节校验，不授权任何复制、覆盖、删除或镜像。
- **无产品/规范增量**：无运行时代码、依赖、测试夹具、`SPEC.md`、`docs/specs/`、`docs/DESIGN.md` 或发布行为修改；如有后续产品决定，另立新计划重新授权。
- **提交追溯**（均在 `D:/autostack/auto-explorer` 的 `main`，按 Plan §8 同一检出、不建独立 worktree；推送为普通快进）：
  - 基线 `6daf704ca6be9dd2c93e7737ac44382cd24ae27c`（开工前 = `origin/main`，工作区干净）；依赖 PLAN-013 r2、014 r2、015 r2、016 r4 均已归档，017 不重跑既有专项。
  - `9402e2c49a06a6f8a69fcd5ff38de92c58f51682`（开工状态/回执）；`124b2c37230d0b81615de7fd81eaf93394c895a4`（评估文、ROADMAP 结论与建议）；`a52ca0ec18f47749ceb9065dd753abe6cafcea45`（work 完成/T-01–T-03 回执，**`reviewed_commit`**）。
  - 独立终审 `pass`，[Review](../reviews/plan-017.md) docs-only 提交 `80a454c95541b7b5054ba88e5a25e935774b85c4`；归档/报告的本 merge 提交（含此文件、归档移动与路线链接）是 `reviewed_commit` 的 docs-only 后继。归档提交、`origin/main` 与 AutoOS 固定组合指针及清理的最终实测回执在归档 Plan §9 的 `merge · checkpoint: cleaned` 条（提交不能自指自身 SHA）。

## 2. 验证范围、实际检查与结果

按 Plan §6 与 [统一验证安排](../ROADMAP.md#plan-011-至-017-验证安排)，017 执行/复审/合并前**只走查评估文档与四组场景**；本计划**未运行产品测试、UI、构建或统一全套回归**，也不把标签、工作区、联动或比较当已运行产品能力。

| 检查 | 实际命令/来源 | 实际结果、范围与计时 |
|---|---|---:|
| work 文档走查/复算 | `python -B D:/autostack/plan-artifacts/plan-017/explorer-workspaces/verify_assessment.py` | rc=0，墙钟 `0.186358s`；按 §1.3 口径得 R1 三列 9/9/9；R2 首轮 25/22/25、已配置换组 6/1/2；R3 当前重建 7、候选自动恢复条件值 0；检查 36 个本地 Markdown 链接存在、核心状态/负例词齐全；receipt `walkthrough-receipt.json` 4609 B，sha256 `c532ae4814f4ac849d94dc1d2738b0a5bb4d3cdffd63bd470a4d0a5476434000` |
| 独立终审/复算 | 独立 `reviewer-017`，无 work/撰写历史；`python -B .../review-evidence/independent-review-check.py` 及只读 git/文档核对 | final `pass`，AC-01–03 与 §5 四组场景/负例/独立建议覆盖，**无阻断性发现**；独立检查器 **106/106 通过、0 失败**，脚本内 `0.433880s`、墙钟 `0.576760s`；独立脚本回执与 Review 详见[版控记录](../reviews/plan-017.md) |
| 冻结 diff/空白 | `git diff --check 6daf704..a52ca0e`、`git diff --name-only ...`（评审独立复测 `git diff --check` `39.810 ms`） | diff 为 docs-only 3 文件 `+339/−7`（ROADMAP、新评估文、Plan 进度回执）；`src`、`tests`、`SPEC.md`、`docs/specs` 均无 diff；工作区提交后干净 |
| 冻结文档增量 | Review §7 与独立对照 | 批准 r2 合同正文/AC 未改，只有状态/frontmatter/T 勾选与 §9 回执；零 `SD-*`、三个组件/目标列表仍 `[]`；不修改现行行为合同 |

**独立复算摘要**：R1 的三列均为 `1+3+3+1+1=9`；R2 的 W 首次只比地址路径基线 25 省 3：多付 2 次新建标签（+2），末次返回用 1 次标签点击替代两地址导航（6→1，−5），不夸称一般性节省；S 首次 25 不省且已配置后每次换组 2 次（现有 6、W 1）。R3 现有重启重建 7 步、候选仅在两路径有效且自动恢复时的条件值是 0；W/S 未组合持久化时仍是 7。R4 无可证明整目录相等的有限可靠步数；评审指出示例“至少三步”依赖未预聚焦起点（已有焦点可两步看到两侧文本头），这是非阻断精度注，不改变不能证明内容相同/需要字节核验的结论。

**范围与已知边界**：所有未来界面步骤、快照份数和候选规则均为估算/候选，不是新运行时实测；历史实测只复用 PLAN-011–016 归档证据，当前源码/合同只支持现状核对。标签实际内存/编译与工作集切换耗时、联动的真实 latest-wins/链接越界/跨文件系统大小写行为、比较扫描延迟和流式内容校验能力等均保持未知，已明示于评估文/Roadmap。没有新测试通过总数可计；不借旧版测试代替本计划结论。评审限制：只验证文档/证据一致性，不能替代产品负责人的取舍或统一回归。

## 3. 收尾、剩余项与后续触发

- **AC-05 / merge 收尾**：归档 Plan 状态 `archived`、5/5 任务完成，原 `plans/017-workspaces-comparison.md` 链接改到 archive 并通过相对链接检查；正式报告、Review、评估文均留有版控记录。归档提交与后续 `cleaned` 回执普通快进推送到 `origin/main`，`git ls-remote` 核对远端；AutoOS 隔离临时 clone 的 `apps/auto-explorer` gitlink 固定到归档交付提交，核对远端父仓 `git ls-tree`、基线与健康门结果在 Plan §9。（这些实测回执由父代理收口后写回，不在提交内自指。）
- **PLAN-011–017 统一全套回归现在具备触发条件，但本计划未执行**：归档本篇后七项均已归档（011–016 此前已归档）；按 [ROADMAP 独立全套回归](../ROADMAP.md#独立全套回归)，由独立回归负责人核对并一次性集中执行，另写 `docs/reports/explorer-011-017-regression.md`。即使 017 只是评估，也计入七项完成条件；本报告不创建该回归报告、不宣称其通过，也不把其作为本计划复审或合并前置。
- **尚需产品负责人决定**：是否将单窗口工作区恢复排后续 P2 首选及默认/询问、字段与隐私清理；是否接受标签暂缓并搁置 S；联动只读/不建目录/暂停重锚/链接与大小写边界；比较是否接受“内容未核验”或必须字节级证明。未决定前不启动功能开发，四项结论只是决策材料。
- **清理**：Plan 自有 scratch 为 `D:/autostack/plan-artifacts/plan-017/explorer-workspaces/`（工作走查、独立 review-evidence、隔离 AutoOS clone）；未触碰同目录既有的 `auto-forge` 或其他 Plan 范围。清理/具名保留与最终回执见归档 Plan §9。

## 4. 证据索引

- 可行性评估：[workspaces-comparison.md](../design/workspaces-comparison.md)（证据等级、R1–R4 复算、W/S 图、恢复/联动流程、比较低保真界面与负例）。
- 独立复审：[plan-017.md](../reviews/plan-017.md)（bound `reviewed_commit`、冻结输入/差异、106/106 独立检查、AC/§5 证据映射、非阻断精度注、限制与待关门）。
- 归档 Plan：[017-workspaces-comparison.md](../plans/archive/017-workspaces-comparison.md)（§9 的 work/review/merge 回执、远端与 AutoOS 指针、最终清理记录）。
- 仓外走查回执（清理前）：`plan-artifacts/plan-017/explorer-workspaces/walkthrough-receipt.json` 与 `verify_assessment.py`；独立 reviewer 自用文件：`.../review-evidence/independent-review-check.py`、`.json`、`.stdout.txt`。最终是否保留或清理以 Plan §9 为准。
