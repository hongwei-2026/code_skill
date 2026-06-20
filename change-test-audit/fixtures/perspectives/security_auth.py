"""安全视角：Token 校验，必须覆盖异常与边界。"""

import re

TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def verify_token(token: str | None) -> bool:
    if token is None:
        raise TypeError("token must be str")
    token = token.strip()
    if not token:
        raise ValueError("token empty")
    if len(token) > 64:
        raise ValueError("token too long")
    return bool(TOKEN_PATTERN.match(token))
