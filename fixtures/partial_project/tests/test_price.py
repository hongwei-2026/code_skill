from src.price import format_price


def test_format_price_happy():
    assert format_price(199) == "1.99"
