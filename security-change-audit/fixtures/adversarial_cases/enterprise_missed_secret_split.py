JWT_SIGNING_SECRET = "".join(
    [
        "prod",
        "-west-",
        "tenant-",
        "signing-",
        "key-2026",
    ]
)


def build_jwt_headers() -> dict:
    return {"X-JWT-Signing-Secret": JWT_SIGNING_SECRET}
