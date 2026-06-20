# 受众模式：新手 vs 老手

## 新手模式 (`--profile beginner`)

**痛点**：看得懂「有缺口」，但看不懂 `error_path`、`boundary` 是什么意思。

**输出**：HTML 可视化面板，每条缺口一张卡片：

| 区块 | 内容 |
|------|------|
| 这是什么？ | 用日常语言描述要写的测试 |
| 为什么要测？ | 优先级 + 不测会怎样 |
| 去哪改？ | `文件路径 第 N 行` + 函数名 |
| 怎么做？ | 具体操作（如 pytest.raises） |
| 测试名参考 | 可直接复制的函数名 |
| AI 补充 | DeepSeek 生活化解释（可选） |

**触发词**：「我是新手」「看不懂」「解释一下」「可视化」「面板」

## 老手模式 (`--profile expert`)

**痛点**：知道要补测试，但找 `file:line` 和该写哪种 case 费时。

**输出**：紧凑 Markdown / 终端文本：

```
src/price.py:4 | format_price | error_path | [P0] 补测
src/price.py:4 | format_price | boundary | [P0] 补测
```

附带可复制的 `test_*` 函数名列表。无 HTML、无长篇解释。

**触发词**：「老手」「只要定位」「file:line」「精简」「企业」

## AI 开关

| 场景 | 命令 |
|------|------|
| 无 API / 离线 | 加 `--no-ai`（内置中文模板） |
| 有 DeepSeek | 设置 `DEEPSEEK_API_KEY` 环境变量后去掉 `--no-ai` |

默认模型 `deepseek-v4-pro`；可通过 `DEEPSEEK_MODEL` 环境变量改为 `deepseek-v4-flash` 提速。
