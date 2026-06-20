# DeepSeek AI 配置（可选）

启用 AI 解释时，**仅通过系统环境变量**传入配置；请勿在仓库或 Skill 目录内创建含密钥的配置文件。

## 环境变量

| 变量 | 必填 | 说明 |
|------|------|------|
| `DEEPSEEK_API_KEY` | 启用 AI 时 | API 密钥 |
| `DEEPSEEK_MODEL` | 否 | 默认 `deepseek-v4-pro` |
| `DEEPSEEK_BASE_URL` | 否 | 默认 `https://api.deepseek.com` |
| `DEEPSEEK_THINKING` | 否 | 默认 `true` |

## 设置示例

```bash
# Linux / macOS
export DEEPSEEK_API_KEY="your_key_from_console"

# Windows PowerShell（当前会话）
$env:DEEPSEEK_API_KEY = "your_key_from_console"
```

## 依赖

AI 调用使用 Python 标准库 `urllib`，**无需**安装第三方包。

## 无 API Key 时

所有脚本支持 `--no-ai`，使用内置人话模板，不访问网络。

## 安全

- 密钥只存在于进程环境变量中，本 Skill **不读取**任何本地密钥配置文件
- 提交 ZIP 前运行 `python scripts/pack_submit.py --check-only`
