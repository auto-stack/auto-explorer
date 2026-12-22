# PLAN-011 r2 · 独立最终复审

- **review_scope**：final · **outcome**：`needs_fix`
- **reviewer**：独立只读评审 `review011`（separate subagent）
- **reviewed_commit**：`2d8cb4b2968a06ed1e775fc3765654defcbfc176`（main；实施 `a98d855` + 文档交接 `2d8cb4b`）
- **测量基线**：`cf8fc0d7441b9f3f07dc49c48eef5294c24ad45`；其 `app.at`/`api.at` 哈希与 raw environment 一致，产品文件等于授权的 `fb6e71a`。
- **Reviewer limits**：只做契约、harness、JSON 与留存材料的只读静态复审、Git 祖先与独立算术复算；未运行 harness、未打开 Explorer、未构建、未执行回归套件，也未修改文件。selftest 与 campaign 的耗时取自记录，没有在本轮重跑。符合 r2 §6 的新增能力验证范围。

## AC 结论

| AC | 结论 | 复核依据 |
|---|---|---|
| AC-01 | **needs_fix** | 环境、固定语料、80 条逐次时延（79 有效、1 超时）和 p50/p95 可独立重算；但 F-01 原始事件时刻/身份缺字段，F-02 占位行防护不足。 |
| AC-02 | **pass** | 500 项 `d_real_total=d_total=500`、`view_total=483`，manifest 独立确认 17 个 dot-hidden 不是缺失；8001/10000 的 missing JSON 与 manifest 的 8001/10000 名字逐一相等、唯一且排序，reachable 为 0，未用内部零耗时字段替代；0/5000/8000 亦未冒充有效时延。 |
| AC-03 | **bounded pass（披露边界）** | ACE 有真窗探针及 `InstrSteps` 拒绝证据，源码审计支持同步整包、不可取消/不可并行判断，并列受影响计划；没有独立双请求实窗实验，报告已披露为不能运行/未验证，不能称已完成该实验。Vue RC=1 的 `source.module-missing`（20.504 s）按阻断记录；A2R `ran:false` 有 WSL 无工具日志，列了最小依赖与复测路径，未记通过。 |

## 阻断发现

### F-01 · 原始事件的开始时刻与身份证据缺失（AC-01）

报告 §5.2 声称原始 JSON 含“完整时戳与错误字段”；实际 80 条 attempt 仅含 `latency_ms`、`grab_ms`、`frame_sig`、`valid`、行/元数据布尔等，**没有 `t_input`、起止事件时刻、面板 ID、请求序号或目标目录字段**。导航记录的 `first_row_ms` 与 `metadata_ms` 是同一个派生时延；首屏可操作只做过一次导航后的点击探针。因此 Plan §5.2/§5.3 与 SD-01 的实际输入起点及可分开核验的时间点不足，报告的“完整时戳”措辞与留存数据不符。期望：逐次保存起点/终点或等价的原始事件时刻，并能分别复核报告声称的时间点；实际：只有派生 durations。独立的 p50/p95 算术复算不受此影响。

### F-02 · 真行/占位行防护未实现且未做负向 selftest（AC-01）

`tests/measure_browse.py`（2d8cb4b，`row_present`/`meta_present` 约 L541–556）只用固定 ROI 的高亮像素计数；冷启动（约 L659–676）、点击（约 L578–583）、过滤（约 L888–896）成功路径只看布尔值和亮墨签名变化。若加载占位/骨架的亮字落入两个 ROI，也会被认作真行；后置的一次点击只证明像素有反应，不证明有真实文件名或大小/类型/日期元数据。`selftest`（约 L1176–1187）只检查最近秩与零有效样本规则，未检查占位/骨架拒绝。故报告“加载占位和骨架不算成功”“真实文件与元数据”的承诺没有被 harness 强制，已接受帧也没有留存可独立核验的内容。期望：显式的清单/真实内容检查与占位/骨架负向 selftest；实际：仅亮度启发式。

## 独立重算（复算依据：raw 的 valid==true 值）

| 组 | n | k50 / p50（ms） | k95 / p95（ms） |
|---|---:|---|---|
| navigate | 20 | 10 / 3735.2897 | 19 / 4060.5706 |
| sort | 20 | 10 / 1255.3309 | 19 / 1427.5774 |
| hidden_toggle | 20 | 10 / 1336.2946 | 19 / 1543.2904 |
| filter_keystroke | 19 | 10 / 1294.7518 | 19 / 80919.1666 |

与报告和 raw statistics 一致。重复导航子集 n=19 的 p50/p95 为 3735.2897 / 4473.1478。

## 超时与不同宿主复核

- 过滤 trial 4 保留为 `valid:false`、`latency_ms:null`、`timed_out:true`、`timeout_ms:120000`；统计 `attempts:20,n:19,failures:1,timeouts:1`。它从 valid 样本排除但未被删。trial 12 的 80919.1666 ms 是**有效离群值**，按 n=19 第 19 项成为 p95；报告表述正确。大尺寸没有分位数声明；零有效 selftest 为 None；未用 `last_*_ms`（原始证据中为 -1）。
- Vue 的 `gen-vue` 在 `main @71766ab` 上 RC=1、20.504 s、`source.module-missing: module fpack::fp_download_list: unknown module back.api`，无运行产物；A2R 留存 `ran:false`、只有 Xvfb、没有 Linux 工具/发射器或就绪包。报告将二者列为阻断/未测并列复测依赖，没有标通过。AC-03 的源码审计取消/并行判断是本轮推断，不是独立运行实验；报告应保持这一限定。

## 非阻断问题

- 报告写的抓帧中位数 80.79 ms 与 raw 内 60 个 populated `grab_ms` 的精确中位数 **80.7445 ms** 有舍入差异；范围 61.3467–162.6819 正确。
- 报告 §4 说 manifest 含 SHA-256；实际 manifest 是名字与构造记录，SHA-256 在会话/证据哈希，不在 manifest 字段中。
- harness 记录的协议标签仍为 `PLAN-011 r1`，整合 raw 顶标为 r2；属版本标签不一致，不是数值错误。

## 处置

评审在 work 候选提交 `2d8cb4b` 上冻结给出 `needs_fix`；不改写本复审结论。下一步回 work 处理 F-01、F-02，保留 AC-02 与 AC-03 已复核的不受影响结论；修复后以同一 main 线的新候选重新冻结并复审。
