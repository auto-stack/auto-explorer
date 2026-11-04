# 主题采纳合同（theme-adoption）

> 来源：auto-os/PLAN-057（2026-11-04 work 候选 T-02）。宿主主合同：
> auto-os `docs/specs/shell/host-theme-policy-and-delivery.md`；
> 本批登记页：auto-os `docs/specs/apps/product-theme-batch-057.md`。

## 消费形态

- **固定快照**：`vendor/themes` = UI 管理渠道发布的官方主题包快照
  （`themes` 0.2.0，内容 digest
  `9fa07742dc68aa5377ae06cb2d966386002063f184c515b6c5dddf8a6bef838e`，
  per-file sha256 与源包校验同律）。快照不可二次编辑、非第二权威源；
  升级 = UI 发新快照替换 + 本仓重验。
- **pac 声明**：`dep themes { path: "vendor/themes" }`；原显式
  `theme: "dark"` 键**退役** = follow 宿主。
- **源内导入**：`use themes.themes: Auto`（C-11 收集链注册，031 合同）。
- **design 默认**：dark_mode 位派生（默认 true=暗色，与退役 pac
  `theme:"dark"` 语义等价）；PLAN-016 桌面 SetTheme 回写链语义不变
  （宿主对本变量回写→即时换肤；vue 轨按 dark_mode 绑根 class）。

## 豁免与不变量

- 视图全语义 token 类（其中 `bg-accent` 为 Tailwind hover 语义位，
  非品牌 accent 色，不涉映射）；无品牌 accent 键。
- 内容域豁免：文件名/大小/日期/缩略图像素为内容身份，不随主题重染；
  目录/选择/排序/持久化（fs_list/fs_home/fs_drives 链）业务不变。
- 原完整适用门在采纳前后保持：`tests/desktop_mcp.py`（~78 案）+
  `verify_p2..p6` 短探针 + `perf_check.py` 原性能条件，结果见批次页
  回填；隔离目录纪律不变（文件操作仅测试目录）。

## 验证与测试设施（os-057 冻结工具链：auto.exe 8d1944dd5f66bc6d + auto-ui-tool da5ea1569500c232）

- `tests/desktop_mcp.py` harness 适配（PLAN-057 T-02，检查不变量未动）：
  `pick_free_port` 外置钉定优先——本机 9247..94xx 大段系统保留区间
  （bind 10013），`AUTOUI_MCP_PORT` 显式给钉直接采用（缺省行为不变）。
- 运行 env：`AUTO_LANG_ROOT`/`AUTO_WEB_ROOT`=主检出、`AUTO_BIN`=os-057
  组树 auto.exe、`AUTO_UI_TOOL_BIN`=组树工具。
