# Auto Explorer 浏览器优化路线

2026-12-22 立项 · 基线 [auto-explorer@fb6e71a](https://github.com/auto-stack/auto-explorer/tree/fb6e71a83e89f6d87ef0c54e0ad6ff331002428e)

**本版要让用户在浏览大目录时，仍能在另一个文件面板里定位目标、复制和移动文件。** 2026-12-22 用户将双文件面板从 [v0.7 展望](REQUIREMENTS.md) 调整为本版 P0。下表记录待交付范围。运行时现状见 [SPEC](../SPEC.md) 和 [各宿主文件操作差异](specs/spark-file-operations.md)。

## 计划及依赖

| 专项 | 计划 | 范围 | 主要交付物 | 前置输入 |
|---|---|---|---|---|
| A | [PLAN-011 · 性能基线与双面板架构验证](plans/011-measurement-baseline.md) | 本版 P0 | 建立首屏、完整枚举与交互延迟基线，确认各宿主能力 | 可先行 |
| B | [PLAN-012 · 文件浏览器布局与视觉层次](plans/archive/012-explorer-layout.md) | 本版 P0 | 三种布局设计（[设计稿](design/explorer-layout.md)、[复审](reviews/plan-012.md)、[报告](reports/plan-012.md)）和单面板实装，覆盖主题、窄窗和状态反馈 | 可与 A 并行 |
| C | [PLAN-013 · 双文件面板与跨面板操作](plans/013-dual-pane.md) | 本版 P0 | 左右独立导航与选择，活动面板、共享预览、跨侧复制移动 | A 能力表、B 布局稿 |
| D | [PLAN-014 · 大目录加载与交互性能](plans/014-large-directories.md) | 本版 P0 | 分批列举、可见行优先、万项可达，双侧交错操作 | A 测量口径、C 面板接口 |
| E | [PLAN-015 · 导航现场恢复与快速预览](plans/015-navigation-preview.md) | 本版 P1 | 按目录恢复位置，快速查看与按需统计 | C 焦点路由、D 窗口定位 |
| F | [PLAN-016 · 递归搜索与后台文件任务](plans/016-search-transfers.md) | 本版 P1 | 流式搜索、后台传输、进度、取消及失败恢复 | C 任务参数、D 增量读取，与 E 联验 |
| G | [PLAN-017 · 多标签工作区与目录比较可行性评估](plans/017-workspaces-comparison.md) | 后续 P2 | 评估标签页、工作区、同步浏览和只读目录比较 | 使用本版证据，不阻塞本版 |

A 与 B 可先开展调查和布局设计。C 在单面板模型上接入左右两侧，D 结合 C 验证万项性能。E 与 F 各自使用同一套面板身份与请求规则。可并行准备设计，独立应用检出保持单写入者。G 仅交付评估材料。全盘常驻索引、系统替换和迁移到 Rust 或 GPUI 均不在本次范围。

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
