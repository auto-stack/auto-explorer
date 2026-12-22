# auto-explorer

文件与资源浏览器，使用 AutoLang / AutoUI 开发的独立应用。

本仓是首批产品源码基线；当前能力以导入版本为准，仓库描述中的产品方向不表示全部已实现。

## 浏览器优化计划

[本版路线与验收分工](docs/ROADMAP.md)覆盖性能、布局、[双文件面板](docs/plans/013-dual-pane.md)、大目录、预览、搜索与文件任务。PLAN-011 至 016 为本版计划，PLAN-017 仅评估后续版本方向。当前处于立项阶段。

## 运行

安装对应版本的 `auto` CLI 后，从本仓根执行：

```sh
auto run
auto run -r vm
```

前端端口：`17840`。后端端口：`17841`。

共享 StyleKit 已固定在 `vendor/stylekit`，无需相邻 auto-lang 示例目录。

## 找文件和连续预览

- 左侧「按类型筛选」显示匹配文件名的各类数量。选「文档」也会看到表格，选「全部」可只取消类型限制。搜索框的 `Aa` 默认亮起，点击后在本目录忽略大小写。
- 使用「清除筛选」或 Esc 同时清空名称和类型。切换目录会重置筛选。更改筛选和隐藏项开关会清空批量勾选，避免误操作。
- 在筛选结果中全选或反选会包含尚未滚动到的匹配项，最多 5000 项。批量复制、剪切仍限 500 项。
- 打开工具栏的预览面板，点文件后用面板的上下箭头连续查看。UTF-8 文本最多显示前 8 KB。PDF 和 Word 文档显示文件信息。图片和文件夹统计取决于宿主能力。

## 桌面下载

在 AutoOS 打开文件管理器，进入获授权的下载目录后点击工具栏「下载」按钮（提示「下载任务」）。
工具栏「更多」会在下方展开带文字标签的扩展条（隐藏项开关、收藏当前目录、刷新、下载任务与侧栏开关），可用「收起」或 Esc 关闭。
加载、空目录、无匹配和读取失败分态显示：无匹配可一键清除筛选，读取失败提供「重试」和「返回」原目录。
提交 HTTP(S) 链接后可在紧凑列表查看进度。完成后点击「定位文件」会切到保存目录并选中该文件。
下载中心的 Explorer 来源可查看同一批任务。

桌面 API 客户端随源码交付。修改 src/back/api.at 的端点或类型时，需要同步由该契约生成的 src/back/api.ts。

下载组件由相邻的 AutoGet 检出提供。AutoOS 组合固定其 GET-004 交付版本，受管宿主为文件管理器提供服务地址和普通主体凭据。见 [Explorer PLAN-007](docs/plans/007-downloads-featurepack.md)。

## v0.7 功能全景（PLAN-001..006 已实施，待统一复审）

- 性能基座：三层分离 + 平行标量数组快照 + 渐进扩窗 + SNAP_CAP=8000
  （应用内实测 2000-6000 项快照+派生 <1ms）
- 键盘与多选：全键盘面（导航/操作/范围选择）+ 路径键多选 + 批量
  复制/剪切/粘贴/递归删除 + 冲突三选（覆盖/跳过/保留两者）
- 预览面板：文本头/图片/目录摘要（后台 BFS）/元信息卡
- 递归搜索（子树即搜即显，结果全功能可操作）+ 收藏夹 + 自然排序
- 交互响应优化（PLAN-005）：自适应内联派发——普通目录（≤4000 项）
  目录切换零 Tick 延迟（超大目录保留预算拆链保险）；首屏窗口 300→120；
  右键菜单 content 条件挂载（闭合行空挂载，消闭合态控件爆炸）
- 传输管线（PLAN-006）：大目录（>200 文件）复制分片传输——Tick 分片
  执行不冻结 UI，状态栏进度段可见可控（取消即停、已完成保留）；巨树
  搜索扫描上限 60000 诚实标注；启动引导 750ms；hover 大目录门控
- 验收：desktop_mcp 78 用例 + verify_p2/p3/p4/p5/p6 短探针
  + perf_check 应用内计时门——全部绿

## v0.7 性能基座（PLAN-001）

快照/派生/渲染三层分离：目录切换建一次平行标量数组快照，排序/过滤/
隐藏交互零重读盘（应用内实测 2000-6000 项派生 <1ms）；渐进渲染窗口
（扩窗哨兵）+ 超大目录 SNAP_CAP=8000 分层标注；手写归并排序（原生
sort_by 在 app VM 会话不可链，探针留证）。验收：`tests/desktop_mcp.py`
（73 用例）+ `tests/perf_check.py`（应用内计时门）。详见
`docs/REQUIREMENTS.md` / `docs/DESIGN.md` / `docs/plans/001-*`。

## 来源与组合

来源提交、路径与文件 hash 见 `SOURCE-IMPORT.json`。首次导入提交保留在 `source-sync` 分支；完整 v0.5 恢复后从该基线导入差异，再与产品开发线合并。

AutoOS 通过 [`apps/auto-explorer`](https://github.com/auto-stack/auto-os/tree/main/apps/auto-explorer) submodule 固定本仓版本；教学 Demo 保留在来源仓。

已有测试随源导入；端口与平台相关测试需要按本仓配置准备运行环境。安装/启动与双端完整功能验收是不同检查项。

## 主题（auto-os/PLAN-057 接入）

本产品已接入 AutoUI **官方主题包**正式消费面（2026-11-04，PLAN-057 T-02）：

- `vendor/themes` 为 UI 管理渠道发布的固定版本快照（`themes` 0.2.0，内容
  digest `9fa07742dc68aa5377ae06cb2d966386002063f184c515b6c5dddf8a6bef838e`），
  经 `pac.at` `dep themes` 消费；快照不可二次编辑、非第二权威源。
- 主合同（宿主策略/通知/持久化/拒绝语义）在 **auto-os/PLAN-057**
  （`auto-os` 仓 `docs/plans/057-desktop-utilities-theme-adoption.md`
  与其 canonical specs）：pac 原 `theme: "dark"` 显式键退役 = **follow 宿主**
  （宿主策略完整快照 > 本 `design` 默认 > legacy 回退）；
  `src/front/app.at` `design { theme: "Auto", mode: dark_mode 派生 }` 为
  独立/无宿主环境的默认腿（默认暗色语义不变，`use themes.themes: Auto`
  注册收集链——C-11 合同；PLAN-016 桌面 SetTheme 回写链语义不变）。
- 视图全语义 token 类（bg-background/bg-card/bg-accent 等；其中 `bg-accent`
  为 Tailwind hover 语义位，非品牌 accent 色）；目录列表/排序/选择/持久化
  与文件内容身份不受换肤影响。

## ACE 桌面验收（auto-os/PLAN-064 B-A26）

使用同源候选 `auto-ui-tool --internal-vm-exec-ace`（in-process `back-proxy`）验证隔离根目录列举、目录新建/复制/移动/重命名与重启持久化、同名冲突与 OS ACL 写权限拒绝保源文件、以及 `AUTO_UI_ENGINE=vm` 拒绝：

```sh
python tests/ace_acceptance.py -v
```

