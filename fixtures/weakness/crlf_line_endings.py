"""Weakness: CRLF line endings should not break analysis."""
def crlf_func(x: int) -> int:
    if x == 0:
        return 1
    return x
