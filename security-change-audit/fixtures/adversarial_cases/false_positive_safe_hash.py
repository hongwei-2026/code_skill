import hashlib


def cache_key(payload: bytes) -> str:
    return hashlib.md5(payload).hexdigest()


def content_fingerprint(payload: bytes) -> str:
    return hashlib.sha1(payload).hexdigest()
