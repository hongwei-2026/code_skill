---
name: change-test-audit
version: "4.3.0"
description: >-
  Analyzes source code or git diffs to find test gaps and bug risks, then produces
  a visual HTML repair guide for beginners or compact file:line reports for experts.
  Use when the user is writing or reviewing code and mentions 测试缺口、怎么测、帮我看看代码、
  看不懂审查意见、boundary/error path、PR test audit、安全漏洞、并发竞态、补单元测试 —
  even if they do not name this skill. Supports Python/TS/Go/Java/C++/Rust and optional DeepSeek AI.
metadata:
  version: "4.3.0"
  x-astron-category: testing
compatibility: Python 3.10+; optional DeepSeek API via DEEPSEEK_* env vars; no runtime deps for offline mode
---

# 代码智能诊断 (Change Test Audit)

## 核心场景（默认）

**你是新手，正在写代码 → 用本 Skill 智能诊断 → 看不懂就打开可视化 HTML 面板 → 需要时结合 AI 解释。**

```
写完 / 改完代码
    ↓
beginner_diagnose.py（一键）
    ↓
┌─────────────────────────────────────┐
│  HTML 修复指南（默认交付物）           │
│  · 浅色卡片式 UI + 侧边导航            │
│  · 代码片段 + 高亮                   │
│  · 不测会怎样                        │
│  · 可复制测试 + pytest 命令          │
│  · AI 折叠解释（看不懂时展开）        │
└─────────────────────────────────────┘
    ↓
复制测试 → 运行 PASSED → 问题关闭
```

**Agent 遇到新手写代码、看不懂问题时，优先运行：**

```bash
python scripts/beginner_diagnose.py <file.py> --open
```

详见 [references/beginner-coding-workflow.md](references/beginner-coding-workflow.md)。

---

## 新手 vs 老手（何时用哪个）

| 场景 | 命令 | 交付物 | 适合 |
|------|------|--------|------|
| 看不懂代码 / 要步骤化修复 | `beginner_diagnose.py` | **HTML 修复指南**（筛选+分页） | 新手、演示、写测试 |
| 只要 file:line 定位 | `expert_diagnose.py` | 终端 + `expert-audit.md` | 老手、CI、快速扫 |
| 改代码时实时提示 | `expert_diagnose.py --watch` | 终端增量输出 | 边改边测 |
| 看全量含 boundary | `expert_diagnose.py --full` | 完整清单 | 审计归档 |

**默认新手。** 用户说「定位」「compact」「别 HTML」时用 expert。

### 全量 vs 建议优先（v3.0+）

| 数字 | 含义 |
|------|------|
| **全量缺口** | dedupe 后全部待办（含 boundary 等，企业项目可达 200+） |
| **建议优先** | 与 `expert_diagnose` compact 同口径的 P0 场景项（通常 ~24 条） |
| **弱覆盖警示** | 测试提到符号但**同文件内**缺强断言，可能「测了但没测对」 |

Beginner HTML **默认展示建议优先**，可切换「全量未覆盖」；Expert 终端输出 compact 清单 + 全量/弱覆盖统计。

---

## v4.3.0 变更摘要

- **双模式诊断**：`--mode auto`（默认）静态优先，静态不足 / 假覆盖 / static_miss 时 **AI 兜底**
- **AI 提案**：`ai_propose.py` 生成 `needs_review` 测试草稿（无 API 时用模板兜底）
- **`--mode static`**：纯静态；**`--mode full-ai`**：全量 AI 解释

## v4.2.0 变更摘要

- **TS/JS 符号**：`js_ts_symbols.py`（可选 tree-sitter，默认 brace-aware 回退）
- **rule-families.yaml**：与 JSON 合并加载，扩展 residue/capsule 关键词

## v4.1.0 变更摘要

- **coverage_verdict**：strong / weak / false_covered / line_only / uncovered
- **跨文件测试关联** + coverage.json 联合判定假覆盖
- Expert/HTML **假覆盖** 标签

## v4.0.0 变更摘要

- **置信度分级**：每条缺口 `high/medium/low` + `signals[]`；Expert/HTML 可过滤低置信通用项
- **Git diff 聚焦**：`expert_diagnose --since HEAD` / `beginner_diagnose --diff` 只扫变更源文件
- **缺口聚合**：`--aggregate` 同文件同类型 ≥3 条合并为一条主题卡片
- **coverage.json**：`--coverage-json` 接入 Python coverage / Istanbul 行覆盖证据
- **跨文件测试关联**：dedupe 识别 import/require 被测模块的测试文件
- **可配置规则族**：`config/rule-families.json` 扩展 echo/queue 字段，无需改 Python 分支

## v3.3.0 变更摘要

- **规则族扩展**：`_RESIDUE_TOKEN` 增加 shadow/window/shard/cursor/offset/alias 等；`GENERIC_DB_ECHO_FIELDS` 补全 capsule/braid/cursor 链
- **新规则族 `idempotency_loss`**：outbox 重放、shadow 幂等键、cursorSkew 污染
- **文档**：`references/scenario-families.md` — 如何扩展规则而不写产品专用分支

## v3.2.0 变更摘要

- **跨调用规则族**（`cross_invocation_rules.py`）：`state_residue` / `metadata_drift` / `sync_barrier_loss` / `stale_carryover` — 适用于 ML 推理、调度器、KV 缓存、企业 echo 链，非 vLLM 专用
- **企业 echo 扩展**：`mirrorRelays`、`boundaryOrderEchoes` 等自动归入 `projection_drift`
- **Windows 大项目扫描**：`ai_diagnose.py` UTF-8 输出，避免 emoji 源码导致 GBK 崩溃

## v3.1.1 变更摘要

- **提交合规**：顶层 `version` 字段；`pack_submit` 对齐 SkillHub（500 文件 / 100 MB）；打包时自动排除密钥文件
- **pack_submit**：与 SkillHub 扩展名白名单对齐；排除 `.gitignore` / `.example` / `.diff`；fixture diff 用 `.txt`；仅扫描将打入 ZIP 的文件是否含凭证

## v3.1.0 变更摘要

- **按文件弱覆盖**：符号与 403/forbidden 等强断言须在同一测试文件，修复合并语料误报
- **HTML v6 视图切换**：「建议优先 / 全量未覆盖」一键切换，235 条全量可浏览
- **Expert 统计**：`--project` 时输出 full / focus / weak / noise 计数

## v3.0.0 变更摘要

- **缺口 intelligence 层**（`gap_intel.py`）：全量 / 建议优先 / 弱覆盖统计，Beginner 与 Expert 同口径
- **弱覆盖检测**：测试提到符号但同文件缺 403/forbidden 等强断言 → HTML「弱覆盖」标签
- **HTML v5 仪表盘**：全量 vs 优先 vs 弱覆盖一目了然；默认展示建议优先（≈ Expert 24 条）
- **打包自检**（`pack_submit.py`）：提交前校验 ZIP 规范、体积、无密钥

## v2.0.0 变更摘要

- **规范与安全**：frontmatter 迁入 `metadata`；新增 `validate_skill.py`、`references/security-compliance.md`
- **开源标注**：`references/attribution.md` 标明开放标准与安全实践参考出处
- **description 优化**：强化触发词（第三人称 + WHEN）

## v1.9.0 变更摘要

- **投影漂移检测**：识别 phaseEcho / capsuleLedger / aliasVectors / braidFrames / exportCursorCache 跨导出→审批→月结的隐式状态链
- **Expert 扩展**：`projection_drift` + `saga_consistency`（读模型镜像）单独 file:line 定位
- **Dedupe**：投影类缺口需测试含 `ghost`、`bleed`、`braid`、`must not adopt` 等强断言才视为已覆盖

## v1.8.0 变更摘要

- **Expert 降噪**：存在场景类缺口时，自动隐藏 `logger.ts` / `audit.ts` / controller 上的纯 boundary 噪音
- **HTML 筛选分页**：P0 安全 / 并发 / 业务 / 边界筛选 + 每页 8 条（主题 `yingdao-v4`）
- **Dedupe 加固**：安全类缺口需测试含 `403`、`forbidden`、`malformed` 等强断言才视为已覆盖
- **项目根检测**：`beginner_diagnose` 不再误把上级 `test/` 目录当测试库

---

## 一键命令

### 新手写代码（推荐）

```bash
# 分析刚写的文件，生成 HTML，尝试打开浏览器
python scripts/beginner_diagnose.py src/my_module.py --open

# 多个文件
python scripts/beginner_diagnose.py src/a.py src/b.py

# 扫描整个项目（企业/多模块）
python scripts/beginner_diagnose.py --project . --open

# 离线（无 API）
python scripts/beginner_diagnose.py src/my_module.py --no-ai
```

输出默认：`<项目>/.change-test-audit/diagnose-report.html`

**UI 说明：** 统一模板 `yingdao-v4` — 含筛选（默认 P0 安全）、分页（8 条/页）、动效。任意项目/语言仅内容不同。

### 双模式（静态 + AI 动态兜底）

| `--mode` | 行为 |
|----------|------|
| `auto`（默认） | 静态规则 + 模板；**static_miss / 假覆盖 / 低置信** 时 AI 提案测试草稿 |
| `static` | 仅静态，等同 `--no-ai` 于 AI 兜底层 |
| `full-ai` | 全量缺口走 DeepSeek 解释 |

```bash
python scripts/expert_diagnose.py --project . --mode auto --no-ai   # 仅模板兜底
python scripts/expert_diagnose.py src/a.py --mode auto              # 有 API 时 AI 升级
python scripts/beginner_diagnose.py --project . --mode auto --open
```

---

### 老手快速定位（无 HTML）

```bash
# 紧凑定位 + 保存 session
python scripts/expert_diagnose.py src/a.py src/b.java --no-ai

# 扫描整个项目 src/
python scripts/expert_diagnose.py --project . --no-ai

# 仅 git 变更文件 + 聚合重复缺口
python scripts/expert_diagnose.py --since HEAD --aggregate --min-confidence medium --no-ai

# 带 coverage 证据的完整流水线
python scripts/audit_pipeline.py --files src/foo.py --tests tests/ --coverage-json coverage.json --aggregate

# 改代码时实时监控
python scripts/expert_diagnose.py test/test1.py --watch
```

输出：终端清单 + `.change-test-audit/expert-audit.md` + `expert-session.json`

---

### 完整流水线（可定制）

```bash
python scripts/audit_pipeline.py \
  --files src/foo.py --tests tests/ \
  --profile beginner --lens newcomer \
  --output report.html
```

AI 配置：设置环境变量 `DEEPSEEK_API_KEY`（见 [config/README.md](config/README.md)）

---

## Agent 工作流

```
Task Progress:
- [ ] Step 0: 判断新手 → 是则用 beginner_diagnose.py
- [ ] Step 1: 确定要诊断的文件（用户指定 / 刚编辑 / git diff）
- [ ] Step 2: 运行诊断（默认 HTML + AI）
- [ ] Step 3: 指引用户打开 HTML 面板
- [ ] Step 4: 对话中用 1–2 句大白话概括；细节以面板为准
- [ ] Step 5: 用户不懂 → 指向面板 AI 折叠区或引用 ai_summary
- [ ] Step 6: 帮用户粘贴/运行测试直到 PASSED
```

### Step 1: 确定诊断范围

优先级：

1. 用户指定的文件
2. 对话中刚创建/修改的文件
3. `git diff --name-only` 中的源码
4. 询问用户要诊断哪个文件

### Step 2: 运行诊断

```bash
python scripts/beginner_diagnose.py PATH --open
# 或项目根目录：
python change-test-audit/scripts/beginner_diagnose.py PATH -o ./my-report.html
```

### Step 3–6: 交付与跟进

**必须告诉用户打开 HTML 文件**，并说明面板结构（代码 → 风险 → 复制测试 → PASSED）。

**禁止**只输出 gap_type 术语表而不给面板路径。

---

## 技术流水线（内部）

`analyze_diff.py` → `dedupe_gaps.py` → `ai_diagnose.py` → `render_report.py`

- 新手 HTML = **行动指南**（非统计面板）
- AI = DeepSeek，prompt 聚焦「不测会出什么事」
- 离线 = `plain_language.py` + `code_context.py` 模板

---

## 适用场景

- **新手写代码**，不知道测什么、哪里有问题
- **看不懂**测试/报错/代码审查意见
- PR / commit 后补测试
- 老手快速 file:line 定位

---

## 前置检查（鲁棒性）

| 条件 | 降级 |
|------|------|
| 无 git | 直接 `--files` |
| 无 tests 目录 | 跳过 dedupe，仍生成面板 + 示例测试 |
| 无 API Key | `--no-ai`，人话模板仍可用 |
| 非源码文件 | 跳过并说明 |

---

## 安全约束

- API 密钥仅通过 `DEEPSEEK_*` 环境变量读取（不读本地密钥文件）
- 调 AI 时默认只发：路径、符号名、缺口类型（不发完整仓库）— 见 [references/security-compliance.md](references/security-compliance.md)
- 不执行被测代码；subprocess 仅调用本 Skill 内脚本
- 维护迭代可参考 [references/attribution.md](references/attribution.md) 中的开放标准与安全实践说明

### 结构自检

```bash
python scripts/validate_skill.py .
python scripts/self_test.py
```

---

## 附加资源

- **开源引用**：[references/attribution.md](references/attribution.md)
- **规则族扩展**：[references/scenario-families.md](references/scenario-families.md)
- **安全合规**：[references/security-compliance.md](references/security-compliance.md)
- **新手写代码流程**：[references/beginner-coding-workflow.md](references/beginner-coding-workflow.md)
- 受众模式：[references/audience-modes.md](references/audience-modes.md)
- 测试模板：[references/test-patterns.md](references/test-patterns.md)
- API 配置：[config/README.md](config/README.md)
