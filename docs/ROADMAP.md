# Auto Explorer 浏览器优化路线

2026-12-22 立项 · 基线 [auto-explorer@fb6e71a](https://github.com/auto-stack/auto-explorer/tree/fb6e71a83e89f6d87ef0c54e0ad6ff331002428e)

**截至 2026-12-25，PLAN-011 至 017 已全部归档，40/40 项任务完成。** 本版重点是在一侧浏览大目录时，仍能在另一侧定位目标、复制和移动文件。用户已将双文件面板从 [v0.7 展望](REQUIREMENTS.md) 调整为本版 P0。实际能力见 [SPEC](../SPEC.md) 和 [各宿主文件操作差异](specs/spark-file-operations.md)。

<a id="autopacs-release"></a>
## AutoPacs 首次发行（2026-12-25 立项）

发行主计划为 [AutoPacs PLAN-007](https://github.com/auto-stack/auto-pacs/blob/main/docs/plans/007-auto-explorer-release.md)，目标是 Windows x64 普通用户从正式渠道执行 `auto install auto-explorer` 并启动文件管理器。当前尚未上架。发行工作单独跟踪，不计入下方七项优化计划。

- Explorer 负责可复现的独立构建、发行版本和文件操作验收。核实[本仓下载集成报告 §4](reports/plan-007.md)中导航后复制对象错误的原因，验证未启动 AutoOS、未配置 AutoGet 时仍能正确管理文件。
- AutoPacs 负责组包、同根共存、发行审批后的签发与官网发布，并从正式索引实装回读。保留工程名 `file-manager` 和桌面 ID `027-file-manager`。本仓 [PLAN-007](plans/archive/007-downloads-featurepack.md) 仅指已归档的下载集成。

## 计划及依赖

| 专项 | 计划 | 范围 | 归档进度 | 交付结果与证据 | 前置输入 |
|---|---|---|---|---|---|
| A | [PLAN-011 · 性能基线与双面板架构验证](plans/archive/011-measurement-baseline.md) | 本版 P0 | 5/5 | 首屏、枚举和交互测量基线，宿主能力及测量限制。[基线报告](reports/plan-011.md) | 无 |
| B | [PLAN-012 · 文件浏览器布局与视觉层次](plans/archive/012-explorer-layout.md) | 本版 P0 | 5/5 | 三种布局的[设计稿](design/explorer-layout.md)与单面板实装。[复审](reviews/plan-012.md) · [报告](reports/plan-012.md) | 与 A 并行 |
| C | [PLAN-013 · 双文件面板与跨面板操作](plans/archive/013-dual-pane.md) | 本版 P0 | 7/7 | 独立导航、选择、共享预览和跨侧复制移动。[复审](reviews/plan-013.md) · [报告](reports/plan-013.md) | A、B |
| D | [PLAN-014 · 大目录加载与交互性能](plans/archive/014-large-directories.md) | 本版 P0 | 6/6 | 万项文件名可达，五组规模无缺失或重复。多数 AC-04 性能目标未达，第 480 项之后的属性仍未自动补齐。[复审](reviews/plan-014.md) · [报告](reports/plan-014.md) | A、C |
| E | [PLAN-015 · 导航现场恢复与快速预览](plans/archive/015-navigation-preview.md) | 本版 P1 | 6/6 | 每侧独立恢复焦点与位置，记忆目录偏好，支持 F3 快看和按需统计。Windows ACE 已实测，VM、A2R、Vue 仍有覆盖缺口。[复审](reviews/plan-015.md) · [报告](reports/plan-015.md) | C、D |
| F | [PLAN-016 · 递归搜索与后台文件任务](plans/archive/016-search-transfers.md) | 本版 P1 | 6/6 | 流式搜索、后台传输、进度、取消及重试。Windows ACE 专项通过 28/28。[复审](reviews/plan-016.md) · [报告](reports/plan-016.md) | C、D，与 E 联验 |
| G | [PLAN-017 · 多标签工作区与目录比较可行性评估](plans/archive/017-workspaces-comparison.md) | 后续 P2 | 5/5 | 已交付[可行性评估](design/workspaces-comparison.md)，四项候选功能均未立项或实装。[独立复审](reviews/plan-017.md) · [交付报告](reports/plan-017.md) | A、C 至 F 的证据 |

**下一个验证步骤**是[独立全套回归](#独立全套回归)。全盘常驻索引、系统替换和迁移到 Rust 或 GPUI 均不在本次范围。

### G · 评估结论与待决（2026-12-25，仅决策材料）

以下来自 [工作区与目录比较可行性评估](design/workspaces-comparison.md) 的文字走查与操作步数复算（估算口径见该文 §1）；未新增产品代码，**不是已交付能力或已立项承诺**。

- **标签：不建议在后续 P2 优先立项，本轮不实施。** 同一组四任务下，单次源→备份复制和目录核对不因标签受益；首次配置并回环三组项目的步数估算为现有双面板 25、每窗口标签保存一组单/双面板（W）22、左右各有标签组（S）25，配置后每次换组分别约 6/1/2。W 的主要价值是保留筛选/选择而非点击，S 的独立组合又显著增加状态归属与镜像成本；多标签内容复制/预览/搜索预算风险均未实测。W 仅作为以后有真实多上下文证据时的重评形态，S 暂搁置。
- **工作区：建议后续 P2 优先有界立项，但尚未授权。** 当前跨重启只恢复逐目录显示偏好，恢复先前双面板路径需重新开双栏并各导航一次（估算 7 步）；候选“单窗口最后一份快照”可在两路径有效时自动恢复（条件估算 0 次动作）。外置盘离线/路径失效须保留原路径占位、可重试，不自动回主目录、不创建目录；只保存最小结构，不存内容/搜索词/批选/剪贴板，提供独立清除，且不覆盖既有 `fileman.dir_prefs`。
- **同步浏览：建议后续 P2 有条件立项，排在单窗口恢复之后。** 仅对当前两真实目录显式建锚点，按相对段只读镜像另一侧；不镜像筛选/选择/写入，不创建缺失目录；缺目录、`not_dir`、拒读分别显示暂停原因，暂停保留锚点、解除清除，恢复须同相对段否则显式重锚。快速连续导航的 latest-wins、链接越界与跨文件系统大小写规则尚未验证，不能作为已支持能力。
- **只读目录比较：建议延期，本轮不立项。** 缺失名单只有在另一侧完整成功枚举且排除大小写歧义时才能判定；大小/整数秒 mtime 相等只可显示“属性未发现差异，内容未核验”，不得宣称相同；权限、链接、时间精度、未补齐/变更中对象归“无法判断”。若以后仅做单层缺失/属性差异原型可另评审；真正内容相等须先有流式只读字节校验等能力，本评估不授权复制、覆盖、删除或“一键镜像”。
- **仍需产品负责人决定：** 是否把单窗口恢复列为后续 P2 首选及默认/询问与隐私清理边界；是否接受标签暂缓并正式搁置 S；联动的暂停/重锚/链接与大小写边界是否可接受；比较的最小价值是否接受“内容未核验”，或是否要求字节级结论并因此延期/放弃。未决定前不启动候选功能开发。

## PLAN-011 至 017 验证安排

2026-12-22 用户确定本组测试范围。此安排适用于七份计划的执行、复审、修复复验与合并前检查，优先于既有文档中对逐计划整套回放的要求。PLAN-012 的历史结果保留。

| 阶段 | 验证范围 |
|---|---|
| 执行及复审前 | 只测当前计划新增能力及对应的边界和失败路径。011 验证测量工具与基线，012–016 各测本项新增功能，017 只走查评估文档。 |
| 独立复审及合并前 | 对照本计划的验收标准核对同一候选版本的证据。只在证据缺失、失效或修复后补测本计划相关用例。保留必要的文档、提交与组合指针检查。 |
| 七项全部结束后 | 对包含全部交付的同一版本，独立执行 **一次 Explorer 全功能回归**。所有单项均可先合并归档，全套回归不作为任何单项的前置条件。 |

单项验证优先使用隔离目录、无界面断言与已留存证据。确需真实键鼠时优先独立会话或虚拟显示。会占用前台、抢焦点或注入系统输入的用例，仅在不影响用户的空闲时段运行。没有合适环境时写明待测项，不把未测项记为通过。

### 独立全套回归

**状态（2026-12-25） · 已满足执行条件，待独立回归。** [PLAN-017 的归档提交](https://github.com/auto-stack/auto-explorer/commit/59e2a265d4120e45a68a91a539f34b35762bb47c)已进入 `main`，覆盖七项交付。仓库中尚无本批次全套回归报告。专项结果不能证明全套通过。

集中回归时核对 [PLAN-014 的性能差距](reports/plan-014.md) 和 [PLAN-016 报告 §2.3](reports/plan-016.md) 中的双面板预热问题。后者在 24 例中出现 12 例失败、1 例跳过，已记入 [AutoOS 债务台账](https://github.com/auto-stack/auto-os/blob/main/docs/plans/DEBTS.md) 的 `EXPLORER-016-DUALPANE-PREPARE-BUDGET`。

1. **触发条件**　最后一项归档后，由回归负责人核对 PLAN-011、012、013、014、015、016、017 均已归档且交付已进入 `main`。按实际完成顺序判断，不能仅凭编号或 PLAN-017 单独完成触发。即使 PLAN-017 是后续版本研究项，也计入七项完成条件。
2. **单次执行**　固定覆盖七项交付的 `main` 提交，检查该批次有无在跑或已完成的记录，按最终版本盘点并去重全部适用套件。一次集中执行，失败或中断只补相关失败及未完成项，保留首次结果。单项验收记录不能替代这次全套回归。
3. **覆盖清单**　以 [SPEC §6](../SPEC.md)、[宿主文件操作合同](specs/spark-file-operations.md) 和最终 `tests/` 为准。覆盖下表及期间新增的功能用例。准备步骤、造数和辅助模块不算测试通过。
4. **独立报告**　结果写入 `docs/reports/explorer-011-017-regression.md`，记录七项交付版本、覆盖提交、环境、实际命令、用例结果和耗时。分列新失败、已知问题、阻断和未执行项，保留证据并登记后续修复。仅在所有适用项目均通过后标全套通过。
5. **已知须处理项（来自 PLAN-016，用户 2026-12-24 裁决登记为债务）**：`tests/test_dual_pane.py`（PLAN-013）在含 PLAN-016 的代码上无法预热——`ClearSelFilter` 惰性闭包 4,289,250 字节超宿主单 handler 缓存落盘预算 4,194,304，24 例 12 败 1 跳；`test_search_transfers.py`（PLAN-016）依用户裁决不受单例 10 秒上限约束，改为逐例披露墙钟并设分级看门狗。详见 [PLAN-016 §9/§10](plans/archive/016-search-transfers.md)。

| 测试组 | 集中回归覆盖 |
|---|---|
| Windows ACE | 单独运行 `python -B tests/ace_acceptance.py -v`。按文件说明准备并运行 `test_quick_filters.py`、`test_explorer_layout.py`，包含真实输入与落盘校验。 |
| 新增功能与性能 | 合入的双面板、大目录、导航与预览、搜索与传输专项，按 A 的口径验证性能，并贯通下文跨计划场景。 |
| Linux 与旧版入口 | 用 `tests/verify_spark_files.py` 覆盖适用的 AV、文件操作、A2R 真窗和失败路径。按最终支持情况核对 `desktop_mcp.py`、`verify_p2.py` 至 `verify_p6.py` 及 `perf_check.py`，逐项说明不适用或阻断原因。 |
| Vue 和 AutoOS | Vue 生成及实际交互，桌面主题、打开关联、下载链与缺服务降级。按平台分别记录，不能用单一宿主通过替代。 |

## 一条贯穿本版的使用场景

1. 打开左侧一万项的照片目录，在尚未读完时进入右侧备份目录。右侧应当能独立响应操作。A 测量等待时间，B、C 负责布局和焦点，D 负责读盘与绘制。
2. 在左侧过滤出照片，查看缩略图和大图，进入子目录再返回。左侧恢复刚才的文件位置，右侧不变。C、E 负责现场与预览。
3. 将选中文件复制到右侧，随后在右侧打开第三个目录。目标仍是提交时的备份目录。C 核对落盘，F 验证进度、冲突、取消、失败及重试。
4. 收起双面板再打开，确认两侧路径、筛选和滚动位置均可恢复。两侧同时展示同一目录时也要各自保持浏览状态。

## 借鉴取舍

| 参考 [Arke](https://github.com/Koimsurai/Arke) | Auto Explorer 的取舍 |
|---|---|
| [独立路径与共享预览](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/features.md#L57-L60) | 侧栏、任务、预览各一份，两侧分别保存导航、视图与选择。双面板不依赖标签页。 |
| [目录请求失效](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/crates/core/src/service.rs#L1-L22) 与 [可见项队列](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/crates/core/src/loader.rs#L1-L13) | 快速切换时按面板丢弃过期结果，让可见文件先获得图标和元数据。 |
| [逐目录视图](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/features.md#L41-L47) 与 [按需统计](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/docs/features.md#L88-L89) | 分离会话内浏览现场和跨会话显示偏好，选中文件夹不会自动扫描整棵树。 |
| [按查询版本接收结果](https://github.com/Koimsurai/Arke/blob/06c1ea9fddf591f1c44345c741b1f3002e8a59bf/crates/app/src/explorer/search.rs#L151-L181) | 搜索可丢弃旧结果，写任务必须按提交时的源和目标逐项对账。 |

## 验收与协作

- **性能**沿用 [需求 §3](REQUIREMENTS.md) 的指标。A 产出同机基线，D 提供优化后对照与差距。真实输入到首屏、完整列举和应用内部耗时分别留证，外部产品数据只作参考。
- **平台**分别记录 Windows ACE、Linux A2R 真窗和 Vue 的入口、命中分支与结果。保留现有下载组件。已知 Vue 生成与 ACE 首次回放缺口见 [AutoOS 债务台账](https://github.com/auto-stack/auto-os/blob/main/docs/plans/DEBTS.md) 中的 EXPLORER-010-VUE 和 EXPLORER-010-ACE。被阻断的路径不标通过。
- **交付**遵循 [AutoOS 组合流程](https://github.com/auto-stack/auto-os/blob/main/docs/design/strategy/app-submodule-workflow.md)。产品立项与执行归 auto-explorer，父仓只保留[路线入口](https://github.com/auto-stack/auto-os/blob/main/README.md#文件浏览器优化计划)和固定版本。下载集成由 [PLAN-007](plans/archive/007-downloads-featurepack.md) 单独跟踪，已归档（[交付报告](reports/plan-007.md)），不计入上述七项。
