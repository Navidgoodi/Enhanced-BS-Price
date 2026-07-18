"""Unit tests for Jalali date conversion and TSE contract-name parsing (no network access)."""

import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from iran_option_pricing.jalali_utils import jalali_to_gregorian, parse_strike_and_expiry  # noqa: E402


def test_jalali_to_gregorian_long_form():
    # 1403/07/30 (Jalali) is 2024-10-21 (Gregorian).
    assert jalali_to_gregorian("1403/07/30") == datetime.date(2024, 10, 21)


def test_jalali_to_gregorian_short_form():
    # Short form '03-07-30' implies year 1403, same date as the long form above.
    assert jalali_to_gregorian("03-07-30") == datetime.date(2024, 10, 21)


def test_parse_strike_and_expiry_valid_name():
    strike, expiry = parse_strike_and_expiry("ضشستا-15000-1403/09/15")
    assert strike == 15000.0
    assert expiry == "1403/09/15"


def test_parse_strike_and_expiry_invalid_name_returns_none():
    # No dash at all -> can't locate strike/expiry boundaries.
    strike, expiry = parse_strike_and_expiry("noSeparatorsAtAll")
    assert strike is None
    assert expiry is None

    # Exactly one dash -> n1 == n2, same "can't parse" case.
    strike, expiry = parse_strike_and_expiry("onlyOne-Dash")
    assert strike is None
    assert expiry is None
