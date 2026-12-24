# Auto Explorer 浏览器优化路线

2026-12-22 立项 · 基线 [auto-explorer@fb6e71a](https://github.com/auto-stack/auto-explorer/tree/fb6e71a83e89f6d87ef0c54e0ad6ff331002428e)

**本版要让用户在浏览大目录时，仍能在另一个文件面板里定位目标、复制和移动文件。** 2026-12-22 用户将双文件面板从 [v0.7 展望](REQUIREMENTS.md) 调整为本版 P0。下表记录待交付范围。运行时现状见 [SPEC](../SPEC.md) 和 [各宿主文件操作差异](specs/spark-file-operations.md)。

## 计划及依赖

| 专项 | 计划 | 范围 | 主要交付物 | 前置输入 |
|---|---|---|---|---|
| A | [PLAN-011 · 性能基线与双面板架构验证](plans/archive/011-measurement-baseline.md) | 本版 P0 | 建立首屏、完整枚举与交互延迟基线，确认各宿主能力；[基线报告](reports/plan-011.md) | 可先行 |
| B | [PLAN-012 · 文件浏览器布局与视觉层次](plans/archive/012-explorer-layout.md) | 本版 P0 | 三种布局设计（[设计稿](design/explorer-layout.md)、[复审](reviews/plan-012.md)、[报告](reports/plan-012.md)）和单面板实装，覆盖主题、窄窗和状态反馈 | 可与 A 并行 |
| C | [PLAN-013 · 双文件面板与跨面板操作](plans/archive/013-dual-pane.md) | 本版 P0 | 左右独立导航与选择，活动面板、共享预览、跨侧复制移动（本项专项与边界验收；万项性能联验归 D、后台任务进度/取消归 F；[复审](reviews/plan-013.md)、[报告](reports/plan-013.md)） | A 能力表、B 布局稿 |
| D | [PLAN-014 · 大目录加载与交互性能](plans/archive/014-large-directories.md) | 本版 P0 | 首包全名表+首页属性加载与定时名称计数推进、万项名称可达（五规模无缺失/重复）与双侧隔离、派生缓存与有界窗口（本项专项验收；AC-04 多数性能 ms 目标未达已如实记 `false`，>480 属性不自动补齐等边界见[复审](reviews/plan-014.md)、[报告](reports/plan-014.md)；A 同口径对照见[基线报告](reports/plan-011.md)） | A 测量口径、C 面板接口 |
| E | [PLAN-015 · 导航现场恢复与快速预览](plans/archive/015-navigation-preview.md) | 本版 P1 | 每侧会话历史焦点/窗口锚点恢复（缺失相邻/空态回退、批选不复活）、逐目录有界显示偏好（24 条 LRU）跨重启恢复、可调共享预览、F3 快速查看浮层与按需目录大小统计（进度/停止/部分失败/不随链接）。宿主能力：Windows ACE 非 VM 已实测（后端单层 `fs_dir_size_page` 统计、图片显示元信息卡与宿主提示）；VM 原生 512 图与同步步进代码已写未在本项实测；A2R/Vue 未实测（见[复审](reviews/plan-015.md)、[报告](reports/plan-015.md)） | C 焦点路由、D 窗口定位 |
| F | [PLAN-016 · 递归搜索与后台文件任务](plans/archive/016-search-transfers.md) | 本版 P1 | 流式搜索、后台传输、进度、取消及失败恢复 | C 任务参数、D 增量读取，与 E 联验 | 已交付（见[复审](reviews/plan-016.md)、[报告](reports/plan-016.md)） |
| G | [PLAN-017 · 多标签工作区与目录比较可行性评估](plans/017-workspaces-comparison.md) | 后续 P2 | 评估标签页、工作区、同步浏览和只读目录比较 | 使用本版证据，不阻塞本版 |

A 与 B 可先开展调查和布局设计。C 在单面板模型上接入左右两侧，D 结合 C 验证万项性能。E 与 F 各自使用同一套面板身份与请求规则。可并行准备设计，独立应用检出保持单写入者。G 仅交付评估材料。全盘常驻索引、系统替换和迁移到 Rust 或 GPUI 均不在本次范围。

## PLAN-011 至 017 验证安排

2026-12-22 用户确定本组测试范围。此安排适用于七份计划的执行、复审、修复复验与合并前检查，优先于既有文档中对逐计划整套回放的要求。PLAN-012 的历史结果保留。

| 阶段 | 验证范围 |
|---|---|
| 执行及复审前 | 只测当前计划新增能力及对应的边界和失败路径。011 验证测量工具与基线，012–016 各测本项新增功能，017 只走查评估文档。 |
| 独立复审及合并前 | 对照本计划的验收标准核对同一候选版本的证据。只在证据缺失、失效或修复后补测本计划相关用例。保留必要的文档、提交与组合指针检查。 |
| 七项全部结束后 | 对包含全部交付的同一版本，独立执行 **一次 Explorer 全功能回归**。所有单项均可先合并归档，全套回归不作为任何单项的前置条件。 |

单项验证优先使用隔离目录、无界面断言与已留存证据。确需真实键鼠时优先独立会话或虚拟显示。会占用前台、抢焦点或注入系统输入的用例，仅在不影响用户的空闲时段运行。没有合适环境时写明待测项，不把未测项记为通过。

### 独立全套回归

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
- **交付**遵循 [AutoOS 组合流程](https://github.com/auto-stack/auto-os/blob/main/docs/design/strategy/app-submodule-workflow.md)。产品立项与执行归 auto-explorer，父仓只保留[路线入口](https://github.com/auto-stack/auto-os/blob/main/README.md#文件浏览器优化计划)和固定版本。下载集成仍归 [PLAN-007](plans/007-downloads-featurepack.md)。本次立项不变更应用行为或发行冻结结论。
