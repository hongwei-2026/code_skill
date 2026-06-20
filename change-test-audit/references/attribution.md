# 开源引用与致谢

> 符合大赛开源引用要求；核心诊断流水线为自研，下列条目仅用于**规范校验与安全设计参考**，未嵌入其运行时代码。

## 引用清单

| 来源 | 用途 | 在本 Skill 中的体现 |
|------|------|---------------------|
| **Agent Skills 开放标准** | Skill 结构、frontmatter 校验、description 触发优化 | `scripts/validate_skill.py`、`SKILL.md` 描述与目录结构 |
| **安全审查清单（社区实践）** | 安装前安全审查、权限最小化、红队清单 | `references/security-compliance.md`、SKILL.md 安全约束、AI 仅发送符号/缺口摘要 |

## 核心自研占比说明

以下模块为 **change-test-audit 原创实现**（占功能与代码主体）：

- `analyze_diff.py` — 多语言静态分析与 diff 符号提取
- `scenario_rules.py` — 并发/安全/企业 saga/投影漂移场景规则
- `dedupe_gaps.py` — 测试语料去重与强断言关键词
- `beginner_diagnose.py` / `expert_diagnose.py` / `change_watch.py` — 双模式交付与监控
- `render_report.py` — yingdao-v4 HTML 修复指南
- `plain_language.py` / `code_context.py` — 离线人话与代码片段
- `fixtures/`、`self_test.py` — 自测与弱点集

## 维护者本地校验（可选）

```bash
python scripts/validate_skill.py .
python scripts/self_test.py
```
