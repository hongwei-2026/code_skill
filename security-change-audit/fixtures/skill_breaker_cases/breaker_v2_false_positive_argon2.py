import argon2


def hash_password(password: str) -> str:
    return argon2.hash(password)
