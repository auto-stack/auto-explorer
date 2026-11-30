---
plan_id: PLAN-007
status: execution_done
feature_name: 文件管理器接入 AutoGet 下载
created_at: 2026-11-30
updated_at: 2026-11-30
plan_revision: 1
current_step: 2
total_steps: 3
---

# PLAN-007 · 文件管理器接入 AutoGet 下载

主计划为 [AutoOS PLAN-082](../../../auto-os/docs/plans/082-auto-get-explorer-desktop-integration.md)。

D:/autostack/auto-explorer · main · 基线 8505ef2。组件固定使用 GET-004 交付提交 a37d90e145c77fe2bc85a3dc5a58a30dd63d6635。

从文件管理器工具栏提交 HTTP(S) 下载到当前授权目录，使用已交付的 FeaturePack 紧凑列表。受管代理只可访问本主体任务。验收与下载中心共用同一任务，在真实目录定位文件，并回归浏览和文件传输。

- [x] 实现并验证产品或宿主改动。
- [x] 配合 OS-082 完成真实桌面联合验收。
- [ ] 复审并交付。

2026-11-30 · AutoOS Vue 桌面联合验收。通过工具栏提交任务 tsk_37122640598f53a2d5917145，下载中心 Explorer 来源记录同一 ID。重新打开文件管理器，从主目录点击定位，成功在 Downloads 选中实际文件。校验文件哈希，确认另一主体任务和越权目标目录均返回 permission_denied。证据在 OS-082 桌面回执。
