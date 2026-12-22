# PLAN-011 — 性能基线与双面板架构验证

2026-12-22 · PLAN-011 r2 · 交付报告

- **计划**：[PLAN-011 r2（已归档）](../plans/archive/011-measurement-baseline.md)
- **独立复审**：[docs/reviews/plan-011.md](../reviews/plan-011.md)（首审 `needs_fix`；修复后聚焦复核 `pass`，审查候选 `c091324`，基线 `cf8fc0d`）
- **测量源码快照**：`cf8fc0d7441b9f3f07dc49c48eef5294c24ad45`。此提交在 PLAN-012 合入前捕获，产品文件与计划依据 `fb6e71a` 一致。
- **读数边界**：PLAN-012 的布局随后合入 `main`（`71766ab`）；本报告的数字只属于上面那个基线快照，不外推到新布局或新实现。
- **落地记录**：复审候选 `c091324`；远端 `auto-explorer` `main` 已落地为 `c99c246`（`git ls-remote` 一致），AutoOS 父仓 `8d9b170` 的 `apps/auto-explorer` 固定同一交付提交。归档计划：[PLAN-011 r2](../plans/archive/011-measurement-baseline.md)。
- **机器可读记录**：[原始逐次记录](plan-011-raw.json)（80 次尝试及全部失败/边界案例）、[8001/10000 缺失清单](plan-011-missing.json)。
- **复算入口**：`python -B tests/measure_browse.py analyze docs/reports/plan-011-raw.json`。

## 1. 结论

1. **500 项样本取得完整的真实窗口基线**：20 次导航、20 次换列、20 次隐藏切换全部有效；20 次过滤击键中 19 次有效、1 次在 120 s 上限超时（原样保留，不进入有效样本）。
2. **完整枚举与首屏必须分开报告**。500 项目录的快照有全部 500 项，`d_trunc=false`；未打开隐藏开关时 `view_total=483` 是因为同一份清单中的 17 个 `.dir-*` 隐藏项被规则排除，不是缺失。该样本的首行、首屏元数据在同一观察帧出现。
3. **ACE 大目录在首屏前失败**：5000、8000、8001、10000 项的 checked ACE 处理在 `Tick` 中被宿主拒绝，错误为 `InstrSteps: execution exceeded 1000000 instruction steps`。它们的实际磁盘条目存在，但成功填充的界面项为 0，因此没有可用延迟样本，也不拿内部 `last_*_ms` 顶替。8001/10000 的完整缺失清单见 JSON 附件。按用户 2026-12-22 指示，观察到 5000 项边界后不再重复测更大规模。
4. **Vue 路径阻断**：当前主分支上 `auto-ui-tool gen-vue` 仍报 `source.module-missing: module fpack::fp_download_list: unknown module back.api`（20.5 s），没有可运行产物或帧信号。
5. **Linux A2R 未测**：本轮 WSL 前置检查只有 `Xvfb`，没有 Linux `auto-ui-tool` / `emit-aunix-a2r-app`，也没有可复用的就绪包，故没有 A2R 窗口证据；未把“未测”记成通过。
6. 本计划 r2 §6 已把验证范围限定为新增能力；本次没有重跑其他计划的回归套件，全套 Explorer 回归按路线图的统一安排留到 PLAN-011–017 全部归档之后。

## 2. 测量口径

- **输入**：真实 Win32 `SendInput` 鼠标/键盘；鼠标按住 80 ms 后在释放前记 `t_input`，过滤击键在键按下前记 `t_input`。不使用 `autoui_fixture`，不调用产品 handler 伪造输入。
- **窗口观察**：Windows 桌面 ACE（`auto-ui-tool --internal-vm-exec-ace`），对属于被测进程、标题/类为 Auto UI/`Window Class` 的真实窗口按帧调用 `PrintWindow(...PW_RENDERFULLCONTENT)` 抓取。结果变化用亮墨文字掩模判定，排除行悬停背景造成的假变化；选中响应另用完整像素帧确认。
- **四个时间点**：首行可见、首屏可操作、首屏元数据齐备、枚举完成分别定义。首行必须有真实文件名；首屏元数据须有大小/类型/日期。加载占位和空骨架不算成功。对于 500 项，本实现的快照+元数据+首窗在同一帧齐备；对 8001/10000 根本没有达到这些点。
- **冷启动**：从 Python `Popen` 前开始到真实首行和元数据出现。新窗口前 200 ms 内的旧 HWND 残留画面可能被 `PrintWindow` 返回，故要求 200 ms 之后连续两次观察到行+元数据才确认；报告的 `first_row_ms`/`metadata_ms` 是该连续帧的第一帧，`ready_ms` 是确认观察帧。
- **输入到新结果**：导航为真实 Back 按钮释出到新目录行可用的帧；排序为真实 Size 表头释出到文字掩模变化且行/元数据可见；隐藏切换为真实眼睛按钮释出；过滤为聚焦真实搜索框的 F 键按下到含行的新结果帧。过滤每次用真实 Escape 清空查询作下一组准备；若 Escape 未在时限内还原，则用真实 Up/Back 导航恢复查询为空的基线，恢复记录另存，**不计入**时延样本。
- **分位数**：有效样本升序，第 `ceil(p×n)` 项（1 基）。n=0 时 p50/p95 都为 `null`。失败/超时不删除；计时是输入到抓取返回的**外部观察上界**，包含 OS 调度、应用处理和轮询抓帧延迟，不等于硬件呈现时间戳。
- **排序预热**：Name asc→Size asc 对这批样本的可见目录顺序相同（目录大小相同、次级按键为名称），无法作为可见结果变化；用两次不计数的真实点击切到 Size desc，然后开始 20 次 measured click，交替 desc/asc，每次都可观察到行顺序变化。
- **复审后的纳入检查**：第一版采样只用固定 ROI 的亮像素计数。独立复审 F-02 指出这可能把占位亮字当成真行。修复后的 harness 额外要求三条相邻行带都有亮墨，并把 ACE 证据帧的 `labels` 与本样本 manifest 名单、类型、大小和日期标签核对；`selftest` 新增占位文案、空骨架、只有名称无元数据三类负向断言。旧 500 项的证据帧已离线用此校验：120 个可见名称匹配 manifest，类型/大小/日期标签均存在，无占位文案。由于用户要求不再重开桌面窗口，旧 campaign 没有用加强后的实帧守卫重跑，因此中间各接受帧的内容没有逐帧复验；该缺口留待重测。
- **原始时刻字段**：独立复审 F-01 指出首版逐条记录只保存 `latency_ms` 等派生时长，没有绝对 `t_input`/帧时刻或每次的 panel/request/target。修复后的 harness 为未来运行保存这些纳秒字段、冷启动起止点和面板/请求/目标身份；字段已实现但没有改写旧 raw（不从时长倒推绝对时刻）。本报告相应只声称保留逐次时延原始值，不再声称原始 JSON 已有完整时戳；现有数据仍可完整重算 p50/p95。

## 3. 实测环境

| 项 | 值 |
|---|---|
| 系统 / python | Windows 11（`Windows-11-10.0.26300-SP0`），Python 3.14，x64 |
| CPU / 内存 | Intel i5-13600KF，20 个逻辑处理器 / 34,163,630,080 B |
| GPU 显示 | ToDesk Virtual Display Adapter |
| D: | NTFS；测量时约 730.9 GB 总量、122.9 GB 可用 |
| 引擎 / 构建 | ACE（Windows x64，`--internal-vm-exec-ace`，checked/package lane）；debug 预编译工具 |
| `auto-ui-tool.exe` | SHA-256 `13e77f3a210671b408ca428909fba1f975e190958431bd04fd726eaaf7bdacc6`（没有在测量中重编） |
| 被测源码 | `app.at` SHA-256 `e23edcc772c791a3cd0b906b10125fb1ac1cd5d1e4a421d78feccd4b7898f51c`；`api.at` `e34a50b052614c61ac43a69af8428cdc58b934d263564e7c4de4a2d54a4784f4` |
| 工具脚本（产生 80 条采样的版本） | `tests/measure_browse.py` SHA-256 `2f63d86f35552cb4fc861259f68a41460a53b4f246ef6469bd67ac8074f43a33` |
| 工具脚本（复审修复后） | SHA-256 `e2e8b152d9eef4690721bcec8c5388e77ded41e27333ae4819bbb37e9d3f5ca7`；见 §7 修复说明，未在旧采样上冒名重跑 |
| 依赖快照（起始值，工作区有既存 WIP） | auto-ui `9263a5d1`（205 改动行）；auto-lang `6766cd82`（18）；auto-get `0b49579e`（1）。未更改这些依赖仓。 |
| 视图 / 窗口 | 默认列表，ACE 默认窗口；实际抓取帧 2586×1671 像素（含窗口边框） |
| 缓存 | `AUTO_UI_APP_STORAGE=0`；独立 widget cache `D:/autostack/plan-artifacts/plan-011/ace-cache`；磁盘缓存不可控，标未知 |

环境有同一桌面上的其他 auto-ui/浏览器负载，前台曾被反复切走；测量窗口在每次输入/抓帧前重新激活。因而这些是**共享机器上的基线**，不是静默机基准。60 个有记录的抓帧样本中位 `grab_ms` 为 80.7445 ms（旧稿 80.79 是舍入）、范围 61.3467–162.6819 ms。报告保留高方差原值，不作“通过预算”判断。

## 4. 固定语料与边界样本

用 `tests/mkbig.py` 的同一个确定性索引前缀生成各规模；为避免隐藏开关没有真实结果，在生成后把每个 30 的倍数索引的目录 `dir-NNNNN` 改名为 `.dir-NNNNN`（项目数不变，生成规则对全部规模相同）。磁盘重扫数与 manifest 一致：

| 规模 | 实际条目 | dot-hidden | 未开隐藏项时可见 | 生成结果 |
|---:|---:|---:|---:|---|
| 0 | 0 | 0 | 0 | 空目录 |
| 500 | 500 | 17 | 483 | 基线 |
| 5000 | 5000 | 167 | 4833 | ACE 失败 |
| 8000 | 8000 | 267 | 7733 | ACE 失败 |
| 8001 | 8001 | 267 | 7734 | ACE 失败 |
| 10000 | 10000 | 334 | 9666 | ACE 失败 |

边界样本 `corpus/boundary/scope/edge`（顶层 9 项）：长中文路径共 4 层、单文件名 25 个字符、完整路径 181 字符；两张真实 PNG（含中文文件名和空格）；`UPPER.TXT`/`lower.txt`/含空格文件名/一个 dot-hidden 文件；以及 `拒读目录`。Windows ACL 实测 `os.listdir` 拒绝读取，manifests 记录 `unreadable_verified=true`。边界样本本轮只完成构造与可读性核对，没有冒称它有真实窗口时延。

完整清单在 `plan-artifacts/plan-011/corpus/manifest.json`；它的 SHA-256
`38b22f4ea8af54901e042891dc92dbcbf6419962c9430fc6545acb4521c72c6f`
记在 [plan-011-raw.json](plan-011-raw.json) 的 `manifest_sha256`，原始采样的 corpus 路径可回溯到它。

## 5. Windows ACE 真实窗口结果

### 5.1 首次启动、应用启动后的首次访问、重复访问（N=500）

| 观察 | 值 |
|---|---:|
| 进程启动 → 真实窗口首次可见 | 1548.1716 ms |
| 进程启动 → 首行/首屏元数据（同一个像素帧） | 6010.6332 ms（26 次观察） |
| 进程启动 → 连续两次确认首屏稳定 | 6197.5103 ms |
| 应用已启动后，离开到父目录再首次 Back 进入 | 3823.9966 ms |
| 重复进入（n=19）p50 / p95 | 3735.2897 / 4473.1478 ms |
| 重复进入范围 | 3510.8421–4473.1478 ms |

首行/元数据齐备后，在真实窗口中对首行做一次真实点击，完整像素帧发生变化且仍是行+元数据帧，`operability.ok=true`、1 次抓帧确认；随后用真实 Up/Back 清除选中后开始排序阶段。

### 5.2 四组输入到新结果（均为原始值，ms）

| 组 | 有效 n / 尝试 | 超时/失败 | p50 | p95 |
|---|---:|---:|---:|---:|
| 导航 Back→big500 | 20 / 20 | 0 | 3735.2897 | 4060.5706 |
| 换列（Size 升降序） | 20 / 20 | 0 | 1255.3309 | 1427.5774 |
| 隐藏项切换 | 20 / 20 | 0 | 1336.2946 | 1543.2904 |
| 过滤击键 F | 19 / 20 | 1 超时（trial 4，120000 ms） | 1294.7518 | 80919.1666 |

按 trial 顺序的逐次有效值（超时原样标出；每条 `input`/`valid`/`latency_ms`/`grab_ms`/错误字段在原始 JSON）：

```text
navigate       3823.9966 3510.8421 3742.4045 3638.5235 3656.1582 3735.2897 3738.3773 3588.3683 3790.8541 4473.1478 4011.2585 4060.5706 3705.5803 3747.8037 3535.1261 3838.4729 3556.0882 3776.9892 3602.5687 3720.8722
sort           1873.7090 75.1228 82.4313 1273.8861 1240.5629 1344.1487 1255.3309 1427.5774 1130.6138 1331.7700 1307.8964 1330.9895 1344.0423 79.9680 88.6292 665.8787 1375.0008 1244.2557 1285.9454 72.7503
hidden_toggle  77.8556 813.2886 1330.7937 1230.3753 1355.7987 1205.5333 1489.1715 1400.3348 1453.6382 1256.6718 1323.3629 1293.4595 1336.2946 1550.3521 1442.6389 1309.4898 1421.2108 1512.4788 1397.3475 1543.2904
filter         1213.6549 1329.3771 1294.7518 timeout 44199.0091 242.8587 128.9580 240.3360 1254.4288 29007.6254 221.0307 80919.1666 305.5642 279.6359 6183.5665 78.7512 1798.3923 2613.4966 2131.1101 1932.8127
```

解释：这些毫秒数包含该共享桌面上的调度等待和抓帧间隔（中位一帧抓取 80.79 ms），不能直接和产品内部 `last_derive_ms`（本轮证据中为 -1，未用于统计）相减或当作硬件呈现时间。过滤第 4 次超时没有重采样替换；第 12 次的 80919 ms 是保留的实测离群点，因此 p95 取 19 个有效值排序后的第 19 项。

最终 ACE 状态核对通过：`booted=true`、`current_path` 为 big500、`d_real_total=500`、`d_total=500`、`d_trunc=false`、`show_hidden=false`、`search_q=""`、`sort_col="size"`、`sort_dir="desc"`、`selected_id=-1`、`pending_refresh=false`，`errors=[]`。其中 `view_total=483` 对应 17 个 dot-hidden 项未显示（不是缺失）。过滤阶段共 2 次 Escape 未恢复基线，按原始记录改用真实 Up/Back 恢复后再测下一次；`filter_reset` 留在 raw JSON。

### 5.3 8001/10000（以及更早触发的 5000/8000）

真实窗口 Evidence 的最终状态均为 `booted=false`、`current_path=""`、`d_total=0`、`d_real_total=0`、`view_total=0`，且 `Trace/Evidence` 含重复的 `InstrSteps: execution exceeded 1000000 instruction steps`。因此实际存在数取自已重新扫描的 manifest 清单，**可达数 0**，缺失为全部条目。8001/10000 的逐项缺失清单在 [plan-011-missing.json](plan-011-missing.json)（各含 `actual_count/reachable_count/missing_count/missing`）。

| 规模 | 实际数 | 可达数 | 缺失数 | 真实窗口结果 |
|---:|---:|---:|---:|---|
| 0 | 0 | 0 | 0 | 空目录状态成功加载：`booted=true`、`current_path=...big0`、`d_total=0`、`errors=[]`；但测量器的冷启动稳定性判定未在 60 s 内确认，**无有效冷启动时延**，也不冒充行操作样本 |
| 5000 | 5000 | 0 | 5000 | 206 个 `InstrSteps` 证据错误，`booted=false`，无有效样本 |
| 8000 | 8000 | 0 | 8000 | 202 个 `InstrSteps` 证据错误，`booted=false`，无有效样本 |
| 8001 | 8001 | 0 | 8001 | 145 个 `InstrSteps` 证据错误；启动后窗口已无有效面积，`booted=false`，无有效样本 |
| 10000 | 10000 | 0 | 10000 | 4 个 `InstrSteps` 证据错误；窗口已无有效面积，`booted=false`，无有效样本 |

5000 的缺陷已经在 Tick 中、在产生任何真实首屏行之前发生；8000+ 后续压力探针只重复确认同一指令预算边界，不再继续增长测试。该失败是真实的 ACE 处理边界，不能记为“首屏已可交互、枚举未完成”。

## 6. 宿主能力矩阵

### 6.1 按宿主路径

| 宿主路径 | 本轮探针证据 | 能否取消底层工作 / 并行两个目录 | 结论与最小依赖 |
|---|---|---|---|
| Windows ACE（cf8fc0d checked 包面） | 真实窗口 500 项 20 次采样（本报告 §5）；5000+ 处理器 1M 指令拒绝，见日志 `measurements-edges-a/logs/ace-5000-tool.log` 等 | 目录读盘和 1M 指令 handler 不能从另一输入取消；单 UI 线程、单面板状态，不能并行处理两目录。`x_cancel` 只在 Tick 分片边界停止后续复制，底层单次 `fs.copy_recursive` 不可抢占 | 基线仅支持“先做后画”整包；PLAN-013 的状态拆分可应用层先行；PLAN-014/016 需要宿主异步/可取消/预算隔离或后端 worker。 |
| Linux A2R | 本轮未产生 A2R 帧：WSL 前置检查只有 `/usr/bin/Xvfb`，`auto-ui-tool`、`emit-aunix-a2r-app` 均不在 PATH，plan-artifacts 也没有就绪包（`a2r-prerequisites.log`） | 未验证；不能据此回答取消/并行 | 不能标通过。最小依赖是不同的 Linux 原生 auto-ui 工具/A2R 发射器和已校验包；用现有 `tests/a2r_window_flow.py` + X11 真输入抓帧复测，再补能力表。 |
| Vue | 当前主分支 `auto-ui-tool gen-vue D:/autostack/auto-explorer` RC=1、20.504 s，`source.module-missing: module fpack::fp_download_list: unknown module back.api` | 未运行；无帧信号。源码中 `fs_list(...).wait` 是整包等待，给出的是阻塞风险，不是本轮运行证据 | 不能标通过。先修生成器/模块解析，产出可运行的 Vue 后再用同表测输入、帧和取消；本轮未改 AutoGet/生成器。 |

### 6.2 六项能力结论（ACE checked 源码审计 + 本轮探针）

| 能力 | 观察到的事实（cf8fc0d 行号） | 分类 | 受影响计划 / 备选 |
|---|---|---|---|
| 异步列举 | `src/back/api.at:67-95` 的 `impl_list` 先完整读目录、逐个做元数据；`src/front/app.at:1787-1926` 的 `NavTo` 在同一 handler 中同步 `fs.read_dir` 并建全量快照，超过 4000 项只把 `RefreshView` 推到后续 Tick（1919-1924）；Vue 分支还整包 `fs_list(...).wait`（1934） | **需要框架支持**（可先做应用层拆链，但不是真正异步 I/O） | PLAN-014 的主阻塞。最小依赖：异步目录枚举句柄/游标、批次与取消/完成信号；无可取消结果时只报失败或可恢复游标。 |
| 增量元数据 | 逐项 native `file.is_dir/file.size/fs.mtime` 存在，应用可在 Tick 分批；但快照循环先把全部条目的元数据算完（1858-1913），`sort_col=size/date` 全排序也需要整目录键 | **应用可自行实现**（小批）／大目录海量批处理仍 **需框架预算支持** | PLAN-014。先按可见行填名称/种类，再补大小、日期，并明确部分排序状态；单批预算问题要先解决。 |
| 可见行范围 | `RefreshView` 固定物化 `render_cap=120` 行（1919、2190-2229），`GrowRender` 每次 +500 行并重建（2264-2267）；状态里无滚动偏移/可见行范围字段，滚动容器是原生控件 | **应用可实现固定窗口；精确可见优先排程需框架支持** | PLAN-014。最小依赖：滚动/可见范围观测或 scroll offset；否则只能拿固定窗口近似并声明不覆盖真实滚动。 |
| 滚动定位 | 当前只能靠 `GrowRender` 增长窗口后让原生容器滚动；无可恢复滚动锚点/选中位置所需宿主观测 | **需要框架支持** | PLAN-015 / 014。备选：应用只保证窗口大小内的定位，跨大目录滚动恢复延后，不能宣称已验证。 |
| 后台任务取消 | 分片复制 `Tick` 中检查 `x_cancel`（1450-1452）可停后续片；单次同步复制、`fs.read_dir` 不能抢占，取消在本轮 ACE 真实窗口未验证 | **应用可做协作式取消；底层取消需框架支持** | PLAN-016（进度/取消）和 PLAN-014。需要可取消的 os 调用或独立 worker 进程；否则最小粒度是一批一检查，注明已开始操作不可撤回。 |
| 过期响应丢弃 | 单线程同步 `NavTo` 的当前形态没有并发重叠可丢弃；模型无 `panel_id/request_seq/generation` 字段。若改异步必须由应用加 generation，但宿主需先能提供重叠响应/中断点 | **当前阻塞使其不可测；真并行需框架支持** | PLAN-013/014。最小复现：两个请求 A→B 并让 A 延迟；需要异步返回句柄、取消点和请求序列。 |

**双目录结论**：当前只有一个 `current_path`、一份 `d_*` 快照、一份 `files_view`/选择集合，历史也只有一条线；所以应用层不能靠现有模型同时维护两侧。PLAN-013 可先拆面板状态和路由；真正的并行读盘/可丢过期回包需要宿主异步能力或由后端承担，不能把同步 `fs.read_dir` 套两层异步外观。PLAN-014 必做增量/可取消；PLAN-016 必做任务取消与代际；PLAN-015 需要滚动锚点观测。

## 7. 验证范围、缺口与后续

- **本轮实际执行**：`measure_browse.py --help`、`selftest`、生成六档语料+边界样本、500 项的 20 次真窗测量、0/5000/8000/8001/10000 的探测、原始 JSON 复算、Vue 生成命令、WSL 工具前置检查。**未执行**其他计划/旧套件，按 r2 §6 与用户要求留给统一回归。
- **测量器自身限制**：本轮用 `PrintWindow` 像素抓取而不是 DWM 帧时间戳；60 个有记录的抓帧样本中位 `grab_ms` 为 80.7445 ms、前台受其他代理争用，所以时间值是保守的观察上界；保留离群值。0 项样本的稳定性标准未捕捉到完成（状态证据显示加载成功），因此不为空目录计算（也无行可测）时延分位数。`measure_browse.py` 的 `--help` 已给出默认路径；`analyze` 可从本报告的 raw 附件重算。
- **独立复审后的修复与未重跑边界**：F-01 的原有 80 条记录不能补造绝对时刻；修复版代码已能在未来记录 `t_input_ns`/`t_frame_ns` 及身份（见 §2），但受“不重开窗口”约束没有产生新实测 raw，无法声称旧数据已满足新的审计级时刻保存。F-02 已加行带结构、证据标签/manifest 核对和负向 selftest，并对旧 500 证据的最终帧通过（120 个名称、类型/大小/日期齐备）；但旧运行中每一次早期帧没有新守卫的逐帧内容留证。是否接受这些限制由复审在修复提交上判断。
- **对后续计划的输入**：先解除 ACE 1M 指令边界与同步整包读取，再讨论 PLAN-014 的毫秒目标；不要让 PLAN-013 让两个面板共享同一个 `RefreshView` 状态。Vue 生成缺陷与 A2R 无就绪包是环境/框架阻断，不计作性能收益。
- **原始证据折叠与清理**：完整日志/证据在清理前已折叠进 [plan-011-raw.json](plan-011-raw.json) 与 [plan-011-missing.json](plan-011-missing.json)，并保留文件哈希与失败计数。`clean-corpus` 先恢复拒读夹具 ACL，随后按合并清理规则移除 `D:/autostack/plan-artifacts/plan-011/` 的剩余 3089 个文件、49,418,769 B；`D:/autostack/.wt/plan-011` 的基线工作树与依赖副本也在 `wt-guard.ps1` 返回 clean 后删除。本报告不再引用已删除的临时路径作为可访问证据。

## 8. 本次会话实际运行的检查与耗时

| 检查 | 结果 / 计数 | 准备 | 发现/定位 | 测试/测量 | 清理 | 总墙钟 |
|---|---|---:|---:|---:|---:|---:|
| `python -B tests/measure_browse.py selftest`（初版） | PASS：20 值 p50=10、p95=19；0 有效样本 p=None | 0 | — | 0.1745 s | 0 | 0.1745 s |
| `python -B tests/measure_browse.py selftest`（复审修复后） | PASS，并拒绝占位/空骨架/仅名称无元数据三类负控 | 0 | — | 0.1432 s | 0 | 0.1432 s |
| `python -B tests/measure_browse.py --help` | rc=0，6 个入口可见 | — | 0.1231 s | — | — | 0.1231 s |
| `python -B tests/measure_browse.py corpus` | 6 档样本+边界，4.25 s；边界 `unreadable_verified=true` | 4.25 s | — | — | — | 4.25 s |
| `measure --sizes 500 --trials 20`（cf8fc0d） | 80 次尝试：79 有效、1 超时（过滤 trial4）；20/20/20/19 有效；状态核对通过；raw 内部 elapsed 859.2 s | 语料已固定，未单拆 | 未单拆 | 已包含在测量中 | 已写 raw/evidence，未单拆 | 859.2 s（含启动/超时/抓帧/等待） |
| `measure --sizes 0,5000 --trials 1` | 0：空目录状态成功但无有效时延；5000：206 个 InstrSteps，无有效样本 | 未单拆 | 未单拆 | 未单拆 | raw 已写一次 | 123.8 s |
| `measure --sizes 8000,8001,10000 --trials 1` | 8000：202、8001：145、10000：4 个 InstrSteps；无有效样本 | 未单拆 | 未单拆 | 未单拆 | raw 已写一次 | 113.6 s |
| `measure_browse.py analyze docs/reports/plan-011-raw.json` | n=19/20、失败1；重算 p50/p95 与 raw 一致（例如导航 3735.2897/4060.5706） | 0 | 0.1184 s | 0.1184 s | 0 | 0.1184 s |
| `auto-ui-tool gen-vue D:/autostack/auto-explorer` | rc=1，`source.module-missing`；失败探针非功能通过 | — | — | 20.504 s | 未生成产物 | 20.504 s |

新增案例 `measure_browse.selftest` 初版 0.1745 s，修复后 0.1432 s（均 ≤10 s，单进程 python）；真窗测量是计划要求的测运动，按规模和 20 次采样执行，不冒充日常 ≤10 s 单测。没有运行 Cargo 构建或统一回归套件。

新增测试/检查资产：`tests/measure_browse.py`（模块 CLI：corpus / measure / reachability / analyze / selftest / clean-corpus），`docs/reports/plan-011-raw.json`（80 条 attempt）、`docs/reports/plan-011-missing.json`（两个大样本缺失清单）。`measure_browse.py` 的正常真窗测量需显式准备语料和 `AUTO_UI_TOOL_BIN`/默认工具；`selftest` 不依赖 UI。

## 9. 复审与合并的待办

- T-04：已完成。`review011` 独立从 `plan-011-raw.json` 重算 p95（navigate 20 项 p95=4060.5706；其余三组一致），复核过滤 trial4 的 120 s 超时保留且未删除，并核定 Vue 阻断、A2R 未测不标通过；复审记录见 [docs/reviews/plan-011.md](../reviews/plan-011.md)。
- T-05：归档到 `docs/plans/archive/`、更新路线 A 链接并经 `AutoOS apps/auto-explorer` 组合指针核对本交付版本；合并/清理回执在计划 §9。报告与验收记录以该归档版为准，后续不再修改本报告的技术结论。
