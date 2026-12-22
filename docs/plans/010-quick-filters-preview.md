---
plan_id: PLAN-010
status: drafting
feature_name: "按类型找文件与连续预览"
author: [Codex]
created_at: 2026-12-22
updated_at: 2026-12-22
plan_revision: 1
supersedes_spec_components: []
new_spec_components: []
touched_goals: []
affects: [auto-explorer/files]
current_step: 0
total_steps: 3
---

# PLAN-010 · 按类型找文件与连续预览

## 0. 变更摘要

参考 [Arke](https://github.com/Koimsurai/Arke) 的即时搜索和预览区，用已有快照支持按类型缩小范围、连续看文件及安全全选。

## 1. 目标

不用打开文件即可辨认内容，筛选后可放心批量操作。沿用 AutoUI 主题、入口和文件系统能力。

## 2. 架构方案

在 RefreshView 单次过滤时汇总分类，保留匹配快照下标给多选。按路径重新定位焦点。预览共用文件信息和已有读取通道。

## 3. 技术栈

AutoLang / AutoUI，Windows x64 调试态 ACE 和 Vue 生成，Python 复用 tests/ace_acceptance.py。无新依赖。

## 4. 需求分析与背景调查

用户授权参考 Arke 改善 Explorer。依据 docs/REQUIREMENTS.md F3–6、docs/DESIGN.md §2、SPEC.md §1.7–9、docs/specs/spark-file-operations.md §2。851199c 的 SelectAll/InvertSel 遍历 d_total，焦点 id 会漂移，非 VM 目录预览队列无法推进，文档一律当文本。独立 D:/autostack/auto-explorer main，保留既有两提交，不改 OS-108 独立树、下载组件或后端。依 [AutoOS 组合规约](https://github.com/auto-stack/auto-os/blob/main/docs/design/strategy/app-submodule-workflow.md) 区分本地落地和远端交付。

## 5. 详细设计

侧栏显示按名称与隐藏开关筛选后的各类型数量。列表和网格共用筛选摘要与重置。保留本目录区分大小写的默认值，提供切换。只在当前结果中全选、反选，覆盖渐进窗口外的匹配项。改变筛选时清除批选，焦点仍在窗口内则按路径保留。预览区支持前后浏览、关闭和空态，不对二进制办公文件读文本。

### 规范增量

- SD-01 · SPEC.md §1.7、1.9，从按目录全选改为按匹配结果全选，增加类型与大小写选项、重置和导航语义。AC-01、02。
- SD-02 · SPEC.md §1.8，从单一内容或信息卡改为共用信息及连续预览，明确格式边界与关闭清理。AC-03。

README 更新入口，不改变发布路线。

## 6. 测试设计

待执行。Windows 用现有 debug auto-ui-tool --internal-vm-exec-ace、临时根和隔离偏好，python -B -m unittest 运行 tests 下新增定向用例。核对混合扩展名、点文件、超过 120 行、零结果、排序重排、文本与二进制对照。另检查 Vue 生成和 git diff --check。历史 VM、Linux 安装镜像和大规模性能基准另列边界。

## 7. 验收标准

- AC-01 · work · 名称、隐藏和分类取交集，计数、大小、清空及导航正确，切换不重列目录。
- AC-02 · work · 全选、反选和表头只认完整结果集。过滤、排序和导航不误用旧选择或焦点。
- AC-03 · work · 可前后看文件和关闭，文本、目录与非文本展示可信；清理旧预览。桌面状态与 Vue 输出核验分列。

## 8. 执行步骤

- [ ] T-01 work · src/front/app.at 与 components/fs_util.at 筛选、选择与焦点，AC-01/02。
- [ ] T-02 work · 接 T-01 的侧栏、空态、预览和文档，AC-01/03。
- [ ] T-03 work · 接 T-02 新增 tests/test_quick_filters.py，复核各入口与失败对照，AC-01–03。之后独立复审，merge 检查交付。

## 9. 复审记录

- stage: new · PLAN-010 r1 · 851199c，§1–8 · outcome: pass · next: work。

## 10. 待澄清事项

两仓 main 均有在先未推送提交，推送含这些提交的决定单独确认。保留原工作区及发行候选。
