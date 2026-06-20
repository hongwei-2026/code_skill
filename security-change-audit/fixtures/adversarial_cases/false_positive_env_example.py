from os import getenv


EXAMPLE_API_KEY = getenv("EXAMPLE_API_KEY", "example-not-a-real-secret")
TEST_SIGNING_SECRET = getenv("TEST_SIGNING_SECRET", "test_not_for_prod_only")


def load_settings():
    return {
        "api_key": EXAMPLE_API_KEY,
        "signing_secret": TEST_SIGNING_SECRET,
    }
