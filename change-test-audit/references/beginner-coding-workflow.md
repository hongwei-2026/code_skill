# 新手写代码 — 使用本 Skill 的标准流程

## 你想实现什么

> 写代码时智能诊断；看不懂就用**可视化面板**看问题；需要时再结合 **AI** 解释。

这就是本 Skill 的**默认主场景**，不是 PR 审计的附属功能。

## 三步体验（给用户的话）

```
写完代码 → 运行诊断 → 打开 HTML 面板 → 按卡片修 → PASSED
                      ↳ 不懂？看 AI 折叠解释
```

## Agent 必须怎么做

当用户是新手、正在写代码、表示「看不懂」「帮我看看有什么问题」时：

### 1. 运行新手入口（默认带 AI）

```bash
python scripts/beginner_diagnose.py <用户刚写的文件.py> --open
```

- 自动查找 `tests/`、`__tests__/`
- 输出：`.change-test-audit/diagnose-report.html`（或 `--output` 指定）
- 有 `DEEPSEEK_API_KEY` 环境变量时**默认开启 AI**；用户说离线则加 `--no-ai`

### 2. 告诉用户打开可视化面板

不要只贴 JSON 或术语列表。明确说：

> 「修复指南已生成，请打开 `xxx.html`。每个问题都有：代码片段、不测会怎样、可复制测试、验证命令。」

### 3. 在对话里用一句话概括（辅助，不能替代面板）

从诊断结果挑 **最多 2 条** 用大白话说明，例如：

> 「你的 `format_price` 还没测负数输入，面板里问题 2 有可直接复制的 pytest 代码。」

### 4. 用户仍不懂时

- 指向 HTML 里该问题的 **「AI 用比喻解释」** 折叠区
- 或在对话中引用 `failure_scenario` / `ai_summary` 字段继续解释
- **禁止**堆砌 `error_path`、`boundary` 等术语而不翻译

## 何时用老手模式

仅当用户明确说：「我是老手」「只要 file:line」「不要 HTML」→ 改用：

```bash
python scripts/audit_pipeline.py --files ... --profile expert --no-ai
```

## 配置 AI

在 shell 中设置环境变量（勿写入仓库内文件）：

```bash
export DEEPSEEK_API_KEY="..."   # Linux/macOS
# PowerShell: $env:DEEPSEEK_API_KEY="..."
```

AI 调用仅需 Python 标准库，无需 pip install。详见 [config/README.md](../config/README.md)。

## 面板里有什么（v1.5 行动指南）

每个问题一张卡片，不是展示统计：

| 区块 | 作用 |
|------|------|
| ① 相关代码 | 对上你写的是哪段 |
| ② 不补测试会怎样 | 具体风险（不是术语） |
| ③ 操作步骤 | 打开哪、贴哪、跑啥 |
| ④ 复制测试代码 | 一键复制 pytest/vitest |
| ⑤ 运行验证 | `pytest ... -v` → PASSED |
| AI 折叠区 | 比喻解释（可选） |

## 常见问题

**Q：刚写完一个文件，没有 git commit 可以吗？**  
A：可以。`beginner_diagnose.py` 直接分析文件，不依赖 git。

**Q：还没有 tests 目录？**  
A：面板仍会指出问题并给示例测试；步骤里说明新建 `tests/test_xxx.py`。

**Q：AI 和面板关系？**  
A：面板 = 能动手修；AI = 看不懂时的翻译层。两者结合，不是二选一。
