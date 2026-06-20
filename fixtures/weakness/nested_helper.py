"""Weakness: 函数体内嵌套 def，不应作为顶层待测符号。"""


def outer_process(items: list[int]) -> int:
    def inner_sum(data: list[int]) -> int:
        return sum(data)

    if not items:
        return 0
    return inner_sum(items)
