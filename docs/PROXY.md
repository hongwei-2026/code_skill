# 网络代理配置（Git / pip / AI API）

本仓库托管在 GitHub。若直连不稳定，可使用本地代理（示例：**127.0.0.1:7890**）。

## Windows（PowerShell，当前会话）

```powershell
$env:HTTP_PROXY  = "http://127.0.0.1:7890"
$env:HTTPS_PROXY = "http://127.0.0.1:7890"
$env:ALL_PROXY   = "http://127.0.0.1:7890"
```

## Git 克隆 / 推送（单次命令，不改全局 config）

```powershell
$env:HTTP_PROXY="http://127.0.0.1:7890"; $env:HTTPS_PROXY="http://127.0.0.1:7890"
git clone https://github.com/hongwei-2026/code_skill.git
cd code_skill
git fetch --all
```

推送示例：

```powershell
$env:HTTP_PROXY="http://127.0.0.1:7890"; $env:HTTPS_PROXY="http://127.0.0.1:7890"
git push -u origin main
```

## pip 安装依赖

```powershell
$env:HTTP_PROXY="http://127.0.0.1:7890"; $env:HTTPS_PROXY="http://127.0.0.1:7890"
pip install pyyaml
```

`change-test-audit` / `api-change-guide` 可选 AI 能力还需：

```powershell
pip install -r change-test-audit/requirements-ai.txt
```

## DeepSeek API（可选）

代理只影响网络出口；API Key **不要写入仓库**，在 shell 中设置：

```powershell
$env:DEEPSEEK_API_KEY = "your-key-here"
```

## 代理绕过（本地地址）

若系统代理软件支持「排除列表」，建议加入：

```
localhost;127.0.0.1;*.local
```
