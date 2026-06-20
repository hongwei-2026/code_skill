import hashlib


def build_password_fingerprint(password: str, tenant_salt: str) -> str:
    material = f"{tenant_salt}:{password}".encode("utf-8")
    return hashlib.sha1(material).hexdigest()


def verify_admin_login(password: str, tenant_salt: str, stored_hash: str) -> bool:
    return build_password_fingerprint(password, tenant_salt) == stored_hash
