"""新手视角：变量名含糊、只有中文注释，容易看不懂该测什么。"""


def calc(x, y, mode):
    # 模式1正常算，模式2要防除零
    if mode == 1:
        return x + y
    if mode == 2:
        if y == 0:
            raise ZeroDivisionError("不能除零")
        return x / y
    raise ValueError("未知模式")
