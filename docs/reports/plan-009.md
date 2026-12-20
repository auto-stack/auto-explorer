# PLAN-009 — 交付报告（M3 C04 · Explorer 原生文件操作与应用联动）

- **计划**：[PLAN-009](../plans/archive/009-m3-explorer-a2r-file-flows.md)（6/6，`archived`，revision 2）
- **仓库 / 分支**：`/home/zpm/autostack/auto-explorer` · `main`（专树 `plan-009-dev`，自 `dd6b5d7` 变基后快进）
- **基线提交**：`c540341`（旧包，对照用）
- **实施提交**：`353293c`（自嵌守卫、删除如实、缺服务提示、粘贴如实）、`79a1d91`（粘贴未落盘报失败）、`e7bf4cd`（下载完成后重列目录）
- **验证提交**：`10d41dd`（`tests/x11_real_input.py`、`tests/a2r_window_flow.py`，验证器改接 a2r-* 模式）、`8633a59`（真实服务下载用例）、`6b0baf0`、`fb4fd17`、`28935d1`（用例计时整改）
- **独立复审**：[plan-009.md](../reviews/plan-009.md) — 首轮 `needs_fix`（仅计时），整改后 **`pass`**（复审提交 `0542d66`、`9ee27c9`）
- **规范沉淀**：[spark-file-operations.md](../specs/spark-file-operations.md) §6（`SD-01` 增补）

## 1. 交付改动

1. **`src/front/components/fs_util.at`、`src/back/api.at`**：新增 `inside_source`，目录不得被复制或移动到自身内部（菜单粘贴、状态栏粘贴、`keepboth` 改名落点与 ACE 后端同判据）。
2. **`src/front/app.at`**：VM 轨删除与粘贴按落盘结果报告；符号链接删不掉、拒写目录粘贴失败均报错误，不再报成功；下载面板与提交在缺服务时提示 `未配置下载服务地址`；下载任务结束时重读当前目录。
3. **`tests/x11_real_input.py`**：XTEST 真输入（ctypes，无 xdotool）、`xwd` 抓屏、24/32 bpp 解码。
4. **`tests/a2r_window_flow.py`**：建包（emit → check → link → finalize → verify）、每例私有 Xvfb、启动前落盘样本、只读诊断服务取状态、14 个文件用例、真实服务下载、RQ 用例、负控与 launch-dev 生命周期。
5. **`tests/verify_spark_files.py`**：a2r-* 模式改走真实窗口，去掉历史固定阻断。

## 2. 验证结果

工具链取 auto-ui `fc1a1622`：`emit-aunix-a2r-app` `cb7cb85ab1d441904ae9ac7a31096ed7d799d17f076881d1f8ec99bc0700d27a`，`auto-ui-tool` `02f986e730c1132dc12084a2af65af4db4310b1e666ad0e65adbaac126c1d68a`。依赖：auto-lang `094222159`、auto-get `0b49579e`、auto-web `10db13179`、auto-down `48cd962f`。下载服务 `downloads-service` `602ca560…`（auto-get `0b49579e`）。终包源 `90b67024…`、ELF `d0bbd61b…`。

### 终包（Linux ARM64，`spark-arm64-dev`，私有 Xvfb）

| 模式 | 结果 | 用例耗时 | 要点 |
|---|---|---|---|
| list / new-folder / new-file | PASS | 7.4 / 5.3 / 5.8 s | 中文、空格、大小写近邻、空目录 |
| rename / rename-conflict | PASS | 9.0 / 9.4 s | `已存在同名项目`，原件不变 |
| copy / cut / conflict | PASS | 8.3 / 8.4 / 8.3 s | 右键与状态栏粘贴，哈希一致 |
| selfcopy | PASS | 5.3 s | `不能将文件夹放入自身内部: work` |
| symlink | PASS | 5.5 s | 链接与目标目录保留 |
| denywrite | PASS | 8.7 s | `复制失败（权限被拒绝）: keep.txt`，恢复后成功 |
| bulk | PASS | 5.6 s | 205/205 逐个哈希一致 |
| downloads | PASS | 6.5 s | 面板与提交均 `未配置下载服务地址` |
| download-service | PASS | 7.6～8.2 s | 回环托管服务 + 受控文件，落盘字节一致，完成后列表出现 |
| open | PASS（记实况） | 3.4 s | Linux 开发包上仅提示，文件不变 |
| rq-probe | PASS | 8.3～9.3 s | RQ 窗经真实输入新建文件夹落盘 |
| negatives | PASS | 1.6 s（建包阶段 7.6 s） | 无效 ELF 与错包在任何进程启动前被拒；缺包发射 `rc=0`，编译期才失败 |
| independent / rq（launch-dev） | PASS | 4.7 / 5.3 s（启动器 verify 阶段 39.1 / 39.2 s） | 退出 -15、无残留进程、RQ 监听消失 |
| independent / rq（原生 `:1`，会话 9776，无输入） | PASS | 6.5 / 11.9 s | 同上 |

### 基线首败（`c540341` 旧包，同一验证器）

`selfcopy`（递归自嵌 365 层并报 `已粘贴`）、`symlink`（报 `已删除文件夹` 而未删）、`denywrite`（报 `已粘贴` 而未写）、`downloads`（面板空错误）、`download-service`（下载后不重列）五项失败，其余 14 项与终包相同。三轮基线中 `cut` 有 1 次输入丢失，复跑通过。

### ACE 轨（终包源）

`av-independent` PASS；`v01`～`v05` PASS；`ace_acceptance` 4/4（复审轮）。按拍脚本的“粘贴后即改名”在 `v01` 与 `test_02` 偶发失败，基线源同样出现，属既有抖动。`av-rq` 本机无 `auto` 二进制，未跑。

## 3. 跨仓移交与未决边界

| 责任方 | 事项 | 依据 |
|---|---|---|
| `auto-ui` | 主线 `a084f296` 的工具编译 Explorer 报 11 个错（3 处 `serde_json::Value` 相加、8 处 `Value as i64`） | 复跑 `--mode a2r-prepare` |
| `auto-ui` | A2R 未发射 `actions { shortcut }` 按键；输入框不识别 Ctrl+A；侧栏与选中行高亮未绘制；右键菜单脱离到右缘；地址编辑无跳转/取消按钮；状态栏粘贴按钮与文字重叠；日期列呈橙色；中英混排提示只渲染拉丁词 | A2R 真窗截图 |
| C06（`auto-launcher`） | 双击打开的目录调用约定，Linux 开发包上未落地 | `a2r-open` |
| 验收脚本 | 按拍脚本粘贴后改名的时序抖动 | `v01`、`ace_acceptance.test_02` |
| OS-105 / Win 端 | Aunix 与 Windows 各架构复验；RQ 窗其余文件操作 | 分平台交接表 |

## 4. 清理与约束

- 未推送远端，未修改 `auto-os` 子模块指针。
- 合入后核专树干净、无软链、提交全部落主，已移除专树 `/home/zpm/autostack/.wt/explorer-009/auto-explorer` 与分支 `plan-009-dev`。
- 材料目录 `~/autostack/plan-artifacts/plan-009/auto-explorer/`（约 82 GB，含 `r1`、`r3`、`r4`、`r5`、`svc`、`ace`、`ace0`）核归属为本案、12 个软链均为隔离样本内的符号链接夹具后整体清理，并登记到 `plan-artifacts/.retention/policy.json`。同级的 `plan-009/auto-man`、`auto-notes` 属其他计划，未触碰。原始日志未入库。
- 排期引用：auto-lang `d73343897` 更新 Explorer-009 行为已归档 6/6，并把四处链接指向归档件。
