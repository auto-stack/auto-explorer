# PLAN-010 · 按类型找文件与连续预览

[归档计划及完整测量](../plans/archive/010-quick-filters-preview.md) · [独立复审](../reviews/plan-010.md) · [行为规范](../../SPEC.md)

应用独立 main 从 851199c 到实现 c5fa198。d56b7de 确认 r1 终审通过。README 记录使用方式。参考 Arke 的类型搜索和右侧预览交互，未引入新运行时或第三方文件索引。

- 主目录快捷访问复用目录列举响应。搜索词、大小写、隐藏开关和类型筛选共同决定列表与网格结果。批量操作只使用匹配路径。
- 连续预览支持上一项、下一项与关闭。修正文本头误显示分块 JSON、文件重排后焦点偏移、非 VM 目录统计悬空等问题。
- Windows ACE 调试工具与依赖见计划 §9。独立缓存准备 56.588649 s，新增 3/3，14.967411 s，各项含清理均低于 10 s。旧验收首跑 3/4，重命名独立回放 8.678 s，全套重跑 4/4，18.950898 s。未跳过用例。
- 原版和本版 Vue 生成均缺失下载组件的 back.api 模块。未验 Vue 运行态、Linux/A2R 和真实键盘。Windows 首次重命名回放失败原因未定。交付时在 [AutoOS 台账](https://github.com/auto-stack/auto-os/blob/main/docs/plans/DEBTS.md) 按 EXPLORER-010-VUE 与 EXPLORER-010-ACE 分列。
- 独立 main 保留。自动审批拒绝递归清理，Explorer 维护者保留隔离复现材料 D:/autostack/plan-artifacts/plan-010/explorer-arke-851199c，待上述验证缺口复核后再清理。远端交付及组合按本次归档提交固定，不更换 OS-108 候选。
