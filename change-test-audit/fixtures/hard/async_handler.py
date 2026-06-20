"""Hard case: async, decorators, nested functions."""

from functools import wraps


def retry(times: int):
    def decorator(fn):
        @wraps(fn)
        async def wrapper(*args, **kwargs):
            last_err = None
            for _ in range(times):
                try:
                    return await fn(*args, **kwargs)
                except TimeoutError as e:
                    last_err = e
            raise last_err
        return wrapper
    return decorator


@retry(3)
async def fetch_data(url: str) -> bytes:
    if not url.startswith("http"):
        raise ValueError("invalid url")
    # simulated
    return b"ok"
