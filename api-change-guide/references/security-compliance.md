# 安全与合规

## 数据处理

- AI 请求仅包含：符号名、变更类型、签名摘要
- **不**发送完整仓库或业务数据

## 执行边界

- 不执行被分析项目的代码
- subprocess 仅调用本 Skill 内 Python 脚本
- 不修改用户源码（只读分析 + 写报告）

## 密钥

- API Key 仅通过 `DEEPSEEK_*` 环境变量读取
- 打包前运行 `python scripts/pack_submit.py --check-only`
