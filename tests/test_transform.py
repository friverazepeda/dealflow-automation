import datetime
import pytest
from pipeline.transform import clean_val


def test_none_returns_none():
    assert clean_val(None) is None


def test_empty_string_returns_none():
    assert clean_val("") is None
    assert clean_val("   ") is None


def test_not_found_variants():
    for val in ("not found", "Not Found", "NOT FOUND", "n/a", "N/A", "not public", "missing data"):
        assert clean_val(val) is None, f"Expected None for {val!r}"


def test_normal_string_passthrough():
    assert clean_val("FinTech") == "FinTech"
    assert clean_val("  hello  ") == "hello"


def test_float_artifact_stripped():
    assert clean_val("1900000.0") == "1900000"
    assert clean_val("500000.0") == "500000"


def test_non_integer_float_preserved():
    assert clean_val("1.5") == "1.5"


def test_datetime_formatted():
    dt = datetime.datetime(2024, 3, 15, 10, 30)
    assert clean_val(dt) == "2024-03-15"


def test_date_formatted():
    d = datetime.date(2024, 3, 15)
    assert clean_val(d) == "2024-03-15"


def test_integer_passthrough():
    assert clean_val(42) == "42"


def test_trigger_value_normalization():
    assert clean_val(1.0) == "1"
    assert clean_val("1.0") == "1"
    assert clean_val(1) == "1"
