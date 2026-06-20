"""老手视角：仅 happy path 测试，故意留洞给 audit 抓。"""

from perspectives.enterprise_order import Order, apply_discount


def test_vip_discount_only():
    o = Order(id="o1", amount_cents=1000, tier="vip")
    assert apply_discount(o) == 900
