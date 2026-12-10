"""Unit tests for the deterministic date parser (today = Wed 9 Dec 2026)."""
import datetime as dt

import pytest

from conftest import TODAY
from pca.nlu.dates import parse_date


@pytest.mark.parametrize("text,expected", [
    ("last Tuesday", dt.date(2026, 12, 8)),
    ("on thursday", dt.date(2026, 12, 3)),
    ("yesterday", dt.date(2026, 12, 8)),
    ("day before yesterday", dt.date(2026, 12, 7)),
    ("3 days ago", dt.date(2026, 12, 6)),
    ("8 Dec", dt.date(2026, 12, 8)),
    ("December 3rd", dt.date(2026, 12, 3)),
    ("30 November", dt.date(2026, 11, 30)),
    ("08/12/2026", dt.date(2026, 12, 8)),       # Indian DD/MM/YYYY
    ("2026-12-01", dt.date(2026, 12, 1)),
    ("actually it was Thursday, not Tuesday", dt.date(2026, 12, 3)),  # negated date ignored
])
def test_parse_valid_dates(text, expected):
    m = parse_date(text, TODAY)
    assert m is not None and m.value == expected


@pytest.mark.parametrize("text", ["I waited 2-3 hours", "I sat in the queue", "my id is P1001"])
def test_no_false_dates(text):
    assert parse_date(text, TODAY) is None


def test_invalid_calendar_date_is_flagged():
    m = parse_date("it was on 31/02/2026", TODAY)
    assert m is not None and m.value is None
