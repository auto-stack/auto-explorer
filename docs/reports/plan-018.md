# PLAN-018 · Explorer 首发文件打开与 RQ 窗内业务交付报告

[归档计划与完整记录](../plans/archive/018-m35-spark-window-file-operations.md) · [独立复审](../reviews/plan-018.md) · [现行规范](../specs/spark-file-operations.md)

## 1. 交付范围与提交

交付 A2R 包的文件打开（`xdg-open` 单参数，先验目标，成功只说“已请求”）与真实窗口证据：双击、Enter 均把逐字相同的路径送到隔离接收方；无关联、目标消失、弹窗占焦均无接收记录。交付 A2R-RQ 与 AV-RQ 窗内的复制、同名拒绝、拒写、恢复业务，以及错窗、断宿主、伪造记录三类反控。AV 构建的打开未接线，保持未验。

- 基线 `33bdf18`，`main` 单写，无独立工作树。
- 实施 `ab06af1`；独立复审首轮 `needs_fix`（`9754b8f` 为文档）；修复 `753cf19`（最终 `reviewed_commit`）；复审第二轮 `pass`，回执 `7991cc6`。
- 产品代码只改 `src/front/app.at`；`src/back/api.at` 未改。工具与源码身份见计划 §9。

## 2. 验证结果

| 项 | 结果 | 耗时 |
|---|---|---|
| manifest-selftest、v01～v05 | 通过（v04 一次一次性超时后复跑通过） | 6～65 s/模式 |
| AV / A2R 生命周期、a2r-negatives、rq-probe | 通过 | 1.5～5.8 s |
| A2R 独立窗打开（第 68 行） | 通过 | 24.7 s |
| A2R-RQ 打开（第 70 行） | 通过，但不稳（近 6 跑 2 败） | 46 s |
| A2R-RQ 文件业务（第 70 行） | 通过 3/3 | 394～423 s |
| AV-RQ 文件业务（第 66 行，脚本通道） | 通过 | 203 s |
| AV-RQ 打开未接线 | 通过 | 40 s |
| AV 独立窗打开未接线 | 不稳，未计通过 | 24 s |
| V-04 反控（四种窗型/轨） | 修复后通过；A2R 两种窗型伪造组六项全真 | 28～117 s |
| `tests/ace_acceptance.py` | 间歇：留存新旧各一跑 `test_02` 失败，复审同提交 3 跑 4/4 | 22～55 s |

10 秒门禁：新增真窗与 RQ 用例由用户于 2026-12-23 书面豁免（范围见计划 §9），耗时按实测披露。

## 3. 未验、限制与移交

- **AV 打开未接线**（第 64、66 行，EXPLORER-018-AV-OPEN）：AV 轨应用与 ACE 后端均无进程能力，需 auto-ui/auto-lang 接线后补验。
- **AV 真实输入不稳**（EXPLORER-018-AV-INPUT）：AV 独立窗与 AV-RQ 的真实输入文件业务未成，第 66 行只有脚本通道证据。
- **RQ 输入通道**（EXPLORER-018-RQ-INPUT、RQ-DBLCLICK、A2R-ICONS、A2R-SHORTCUT）：输入迟注册、首个事件需下一个事件冲刷、右键菜单位置不稳；打开用例因此不稳。
- Windows 分支未真机验证；真实发行包关联与菜单仍交 C04-A。

## 4. 规范、归档与清理

- SD-01：`docs/specs/spark-file-operations.md` §3 系统打开一行与 §6 打开、RQ 两条已更新。
- 计划归档到 `docs/plans/archive/`，状态 `archived`。
- 独占目录 `$HOME/autostack/plan-artifacts/plan-018/auto-explorer/` 的处置见计划 §9 清理回执。
