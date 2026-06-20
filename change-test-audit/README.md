# change-test-audit — 代码变更测试审计

> 科大讯飞 AI 开发者大赛 · 代码智能 Skill 赛道参赛作品

基于 git diff 或指定文件，**为新手写代码时提供智能诊断**：可视化 HTML 修复指南 + DeepSeek AI 大白话解释；也支持老手 file:line 快速定位。

## 解决的问题

- **新手写代码**：不知道哪里有问题、测试该怎么写、术语看不懂
- PR 合并前测试遗漏，边界与异常路径未覆盖
- 重构后缺少回归测试
- 企业级安全/并发/saga 投影类隐式状态链缺测

## 目录结构

```
change-test-audit/
├── SKILL.md                          # Skill 主入口（提交时 ZIP 根目录）
├── scripts/
│   ├── analyze_diff.py               # 变更静态分析（AST + regex）
│   ├── scenario_rules.py             # 并发/安全/投影漂移场景规则
│   ├── dedupe_gaps.py                # 对照已有测试去重 gap
│   ├── ai_diagnose.py                # 人话模板 + DeepSeek AI 解释
│   ├── render_report.py              # 新手 HTML / 老手 Markdown
│   ├── audit_pipeline.py             # 完整流水线
│   ├── beginner_diagnose.py          # ★ 新手写代码默认入口
│   ├── expert_diagnose.py            # 老手 file:line + --watch
│   ├── validate_skill.py             # SKILL 结构自检（Agent Skills 开放标准）
│   └── self_test.py                  # 68 项自测
├── fixtures/
│   └── workspace_test/               # 自测 fixture（随包提交）
├── references/
│   ├── attribution.md                # 开源引用说明
│   ├── security-compliance.md        # 安全合规自审
│   └── beginner-coding-workflow.md
└── config/
    └── README.md                     # AI 环境变量说明（不含密钥文件）
```

## 快速开始（新手写代码）

```bash
# 1. (可选) 启用 AI — 在 shell 中设置环境变量，勿写入仓库内文件
# Linux/macOS:  export DEEPSEEK_API_KEY="..."
# PowerShell:   $env:DEEPSEEK_API_KEY="..."

# 2. 写完代码后运行
python scripts/beginner_diagnose.py src/你刚写的文件.py --open

# 3. 结构自检（提交前）
python scripts/validate_skill.py .
python scripts/self_test.py
```

## 开源引用

结构校验与安全清单设计参考 **Agent Skills 开放标准**及社区安全实践，详见 [references/attribution.md](references/attribution.md)。

## 提交参赛

1. 阅读 [COMPETITION.md](../COMPETITION.md) 确认规范
## 提交 SkillHub / 大赛 ZIP

```bash
cd change-test-audit

# 本地开发勿在仓库内保存 API Key；仅通过 DEEPSEEK_* 环境变量注入
python scripts/validate_skill.py .
python scripts/self_test.py
python scripts/pack_submit.py --check-only    # 校验通过
python scripts/pack_submit.py                 # 生成 change-test-audit-submit.zip
```

打包规则（`pack_submit.py` 与 [COMPETITION.md](../COMPETITION.md) §8.5.3 对齐）：

- 默认 **nested** 布局：`change-test-audit/SKILL.md`
- 输出文件：**`change-test-audit-submit.zip`**
- 自动排除：`.change-test-audit/`、含 `eval`/明文凭证的 `fixtures/workspace_test/enterprise-problem-project/`（仅本地自测，不打入提交包）

- 仅允许大赛白名单扩展名（`.cpp`/`.jsx`/`.tsx` 等不在列表内，C++ fixture 使用 `*-cpp.txt`）
- 自动排除 `.gitignore`、`.agents/`、`.tmp_*` 临时文件、缓存目录
- 禁止打入 SkillHub 不接受的扩展名（如 `.example`、`.diff`）；fixture diff 使用 `.txt`
- 仅扫描**将打入 ZIP 的文件**是否含疑似密钥
- 上限：500 文件 / 100 MB / 单文件 10 MB

上传步骤：

1. 运行 `python scripts/pack_submit.py`（在 **`change-test-audit/` 目录内**，生成 `change-test-audit/change-test-audit-submit.zip`）
2. 在赛题页面「作品提交」上传该 ZIP（**不要用仓库根目录的旧副本**）
3. **作品名称**：`change-test-audit`（与 SKILL.md 的 `name` 一致，全小写）

## 版本

- **v3.1.1** — 提交合规：顶层 `version`、pack_submit 对齐 SkillHub、密钥仅扫打包列表
- **v3.1.0** — 按文件弱覆盖、HTML v6 全量视图切换、Expert 统计输出
- **v3.0.0** — gap_intel 层、弱覆盖检测、HTML v5、pack_submit、Beginner/Expert 同口径
- **v2.0.0** — Agent Skills 规范校验、validate_skill、安全/引用文档
- v1.9.0 — projection_drift / braid-echo-capsule 检测
- v1.8.0 — Expert 降噪、HTML 筛选分页
- v1.4.0 — 多视角 lens、企业 fixtures

## 自测

```bash
python scripts/validate_skill.py .
python scripts/self_test.py   # 59/59
```

详见 [TEST_REPORT.md](TEST_REPORT.md)

## 许可证

核心 Skill 内容为原创。结构校验与安全清单设计参考 Agent Skills 开放标准及社区安全实践，详见 [references/attribution.md](references/attribution.md)。
