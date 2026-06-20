"""企业视角：订单校验 + 折扣，多分支，需快速定位补测点。"""

from dataclasses import dataclass


@dataclass
class Order:
    id: str
    amount_cents: int
    tier: str


def validate_order(order: Order) -> None:
    if not order.id:
        raise ValueError("order id required")
    if order.amount_cents < 0:
        raise ValueError("negative amount")
    if order.tier not in ("standard", "vip", "svip"):
        raise ValueError("invalid tier")


def apply_discount(order: Order) -> int:
    validate_order(order)
    if order.tier == "vip":
        return int(order.amount_cents * 0.9)
    if order.tier == "svip":
        return int(order.amount_cents * 0.8)
    return order.amount_cents
