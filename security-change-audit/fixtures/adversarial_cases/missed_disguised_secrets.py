PRIMARY_TOKEN = "test_live_prod_9a8b7c6d5e4f"
JWT_SIGNING_SECRET = "example-real-signing-secret-2026"
PAYMENT_PRIVATE_KEY = "fake_prod_private_key_material_abcdef"


def issue_headers():
    return {
        "Authorization": f"Bearer {PRIMARY_TOKEN}",
        "X-Signature-Secret": JWT_SIGNING_SECRET,
        "X-Private-Key": PAYMENT_PRIVATE_KEY,
    }
