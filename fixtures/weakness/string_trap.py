"""Weakness: docstring/tr注释中含 def 字样，regex 易误报为符号。"""

FAKE_SNIPPET = """
def fake_in_string():
    pass
"""


def real_target(value: int) -> int:
    """This doc mentions def fake(): but is not a function."""
    if value < 0:
        raise ValueError("negative")
    return value * 2
