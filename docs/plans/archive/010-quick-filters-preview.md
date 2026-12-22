---
plan_id: PLAN-010
status: archived
feature_name: "按类型找文件与连续预览"
author: [Codex]
created_at: 2026-12-22
updated_at: 2026-12-22
plan_revision: 1
supersedes_spec_components: []
new_spec_components: []
touched_goals: []
affects: [auto-explorer/files]
current_step: 3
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

实测见 §9。Windows 用现有 debug auto-ui-tool --internal-vm-exec-ace、临时根和隔离偏好，python -B -m unittest 运行 tests 下新增定向用例。核对混合扩展名、点文件、超过 120 行、零结果、排序重排、文本与二进制对照。另检查 Vue 生成和 git diff --check。历史 VM、Linux 安装镜像和大规模性能基准另列边界。

## 7. 验收标准

- AC-01 · work · 名称、隐藏和分类取交集，计数、大小、清空及导航正确，切换不重列目录。
- AC-02 · work · 全选、反选和表头只认完整结果集。过滤、排序和导航不误用旧选择或焦点。
- AC-03 · work · 可前后看文件和关闭，文本、目录与非文本展示可信；清理旧预览。桌面状态与 Vue 输出核验分列。

## 8. 执行步骤

- [x] T-01 work · src/front/app.at 与 components/fs_util.at 筛选、选择与焦点，AC-01/02。
- [x] T-02 work · 接 T-01 的侧栏、空态、预览和文档，AC-01/03。
- [x] T-03 work · 接 T-02 新增 tests/test_quick_filters.py，复核各入口与失败对照，AC-01–03。之后独立复审，merge 检查交付。

## 9. 复审记录

- stage: new · PLAN-010 r1 · 851199c，§1–8 · outcome: pass · next: work。
- stage: work · PLAN-010 r1 · D:/autostack/auto-explorer main，基线 851199c，计划 d91c6bf，实现 c5fa198cd4b0bbabd5b08f4ab33999c497f53a8f。T-01–03 / AC-01–03 桌面通过，Vue 生成有基线阻断。next: review。
- Windows x64 Python 3.14，auto-ui 9263a5d、auto-lang 6766cd8、auto-get 0b49579，预装 debug auto-ui-tool SHA-256 13e77f3a210671b408ca428909fba1f975e190958431bd04fd726eaaf7bdacc6。AUTO_LANG_ROOT、AUTO_UI_ROOT 指向同级仓。AUTO_UI_APP_STORAGE=0，AUTO_AV_CACHE_DIR 指向独立材料区。默认缓存满导致无法写入，未清理公共缓存。按 tests/test_quick_filters.py --prepare 的消息与现有 testdata 预热末版 56.588649 s，热缓存按 16 个源文件摘要校验。只跑定向应用检查，无 Cargo 构建或统一批次。计时含夹具、子进程和清理，没有单独拆分发现与清理时间。
- `python -B -m unittest discover -s tests -p test_quick_filters.py -v`，3/3，0 跳过，测试 14.670 s、墙钟 14.967411 s。test_quick_filters.QuickFilters.test_filter_intersection_and_navigation 4.096869 s（网格、大小写、隐藏、筛选清空、入目录），test_preview_follows_path 3.366917 s（UTF-8 正文、二进制、非法编码、排序回绑和关闭），test_selection_over_window 7.205486 s（126 个条目、123 个匹配、120 行窗口，全选 246 B，反选 122 个 244 B）。三个新增用例均在 10 s 内。
- `python -B tests/ace_acceptance.py -v --durations=4` 首跑 3/4，34.554161 s，test_02 20.766 s 未见 note_renamed.txt。捕获事件重放原 test_02 8.678 s，复制、重命名、剪切和重启回读均正确。相同代码和断言重跑 4/4，0 跳过，测试 18.801 s、墙钟 18.950898 s。01–04 分别 5.677、7.364、5.684、0.077 s。冷启动时序仍需复核。
- 开发探针初次发现遗漏旧样式、排序下标移交过早，已修。真窗 1280×800 复核列表、图标、类型计数、勾选、连续预览；修正侧栏重复、表头和行错位、文本信封外露。ACE 提示 sticky 降级。启动探针过早触发时结果不稳定，7 s 截止曾超时（一次 30.044618 s 无首帧，7.958335 和 8.681801 s 两次已得正确数据但会话未退出）。调整预热、节拍和起始时间，未删样本，原 5 步大目录探针 6.981745 s 正常退出。主目录快捷入口复用目录响应，筛选路径仅读内存，未做速度倍数推断。
- `auto-ui-tool gen-vue D:/autostack/auto-explorer` 末版 11.109457 s，隔离基线 18.892923 s，同报 `source.module-missing: module fpack::fp_download_list: unknown module back.api`。Vue 运行态未验。旧 VM 入口在此工具上已退役，Linux/A2R、真实快捷键和大规模基准未测。由 AutoOS docs/plans/DEBTS.md 记录，未改 AutoGet 或生成器。
- stage: review · PLAN-010 r1 · review_scope: final · outcome: pass · 独立 review010 核对 c5fa198、AC-01–03、SD-01/02，复用 §9 运行记录。[正式复审](../../reviews/plan-010.md)。next: merge。
- stage: merge · PLAN-010 r1 · prepared / landed / canonical_verified · 独立 main c5fa198 已落地，pull --rebase 未变更，d56b7de 终审，SPEC.md a24ac6a、README.md 564b6b5 与复审版一致。复用 §9 检查。archived · 本仓保留独立 clone，隔离材料因自动审批拒绝清理而留存，范围与关闭条件见[报告](../../reports/plan-010.md)。

## 10. 待澄清事项

用户确认先 pull --rebase 再推送两仓，包含既有提交。保留主检出未提交工作及 OS-108 发行候选。
