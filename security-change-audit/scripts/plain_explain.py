"""Plain-language explanations for security findings (offline fallback)."""

from __future__ import annotations

EXPLAIN: dict[str, str] = {
    "sql_injection": "攻击者可通过输入篡改 SQL，读取或删除数据库。这是 OWASP Top 10 高危项。",
    "command_injection": "用户输入若进入 shell 命令，攻击者可执行任意系统命令。",
    "hardcoded_secret": "密钥写入源码会随仓库泄露；CI 日志、fork 副本都可能暴露。",
    "xss": "未转义的用户内容可在浏览器执行脚本，窃取 cookie 或会话。",
    "path_traversal": "攻击者用 ../ 等路径读取服务器上任意文件。",
    "weak_crypto": "MD5/SHA1 易被碰撞或彩虹表破解，不适合保护密码。",
    "insecure_deserialization": "反序列化不可信数据可导致远程代码执行。",
    "ssrf": "服务端替攻击者访问内网或云元数据地址，可横向移动。",
    "cors_wildcard": "任意站点可跨域读取响应，配合 credentials 时风险更高。",
    "jwt_weak": "关闭 JWT 校验或允许 none 算法等于放弃身份认证。",
}


def explain_finding(finding: dict) -> str:
    rule = finding.get("rule_id") or finding.get("category") or ""
    base = EXPLAIN.get(rule, finding.get("fix_hint", ""))
    label = finding.get("label", rule)
    return f"【{label}】{base}"
