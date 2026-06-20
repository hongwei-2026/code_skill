"""Existing tests — skill should extend this file, not replace."""

import pytest

from src.payment import parse_amount


def test_parse_amount_happy_path():
    assert parse_amount("100") == 100


def test_parse_amount_strips_whitespace():
    assert parse_amount("  42  ") == 42


def test_parse_amount_raises_type_error_for_none():
    with pytest.raises(TypeError, match="raw must be str"):
        parse_amount(None)


def test_parse_amount_raises_value_error_for_empty():
    with pytest.raises(ValueError, match="empty amount"):
        parse_amount("   ")


def test_parse_amount_raises_value_error_for_non_numeric():
    with pytest.raises(ValueError, match="non-numeric"):
        parse_amount("12abc")
