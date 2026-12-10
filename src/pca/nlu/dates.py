"""Deterministic date parser for the phrases patients use about a past visit.

We parse dates in Python (not with the LLM) so that "last Tuesday" always maps to the
same calendar date for a given "today". The LLM may only hand us the raw phrase.
Supported: today, yesterday, day before yesterday, N days ago, (last|on|this past) <weekday>,
ISO 2026-12-08, Indian-style 08/12/2026 or 8-12-26, "8 Dec", "8th December 2026", "Dec 8".
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
WEEKDAY_ABBR = {d[:3]: i for i, d in enumerate(WEEKDAYS)}
WEEKDAY_ABBR.update({"tue": 1, "tues": 1, "wed": 2, "thu": 3, "thur": 3, "thurs": 3})
MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "a": 1}

_MONTH_RE = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_WD_RE = r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tues?|wed|thur?s?|fri|sat|sun)"

PATTERNS: list[tuple[str, re.Pattern]] = [
    ("iso", re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")),
    ("dmy_num", re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")),
    ("dmy_num", re.compile(r"\b(\d{1,2})[-.](\d{1,2})[-.](\d{2,4})\b")),
    ("d_month", re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH_RE}\b(?:,?\s+(\d{{4}}))?", re.I)),
    ("month_d", re.compile(rf"\b{_MONTH_RE}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(\d{{4}}))?", re.I)),
    ("day_before_yesterday", re.compile(r"\bday before yesterday\b", re.I)),
    ("yesterday", re.compile(r"\byesterday\b", re.I)),
    ("today", re.compile(r"\b(today|this morning|this afternoon|earlier today)\b", re.I)),
    ("days_ago", re.compile(r"\b(\d+|one|two|three|four|five|six|seven|a)\s+days?\s+ago\b", re.I)),
    ("weekday", re.compile(rf"\b(?:(last|on|this past|past|previous)\s+)?{_WD_RE}\b", re.I)),
]


@dataclass
class DateMatch:
    value: dt.date | None  # None means "a date was mentioned but it is not a valid calendar date"
    text: str
    start: int


def _safe_date(y: int, m: int, d: int) -> dt.date | None:
    try:
        return dt.date(y, m, d)
    except ValueError:
        return None


def _infer_year(month: int, day: int, today: dt.date) -> int:
    """'8 Dec' with no year: choose the most recent such date that is not in the future."""
    candidate = _safe_date(today.year, month, day)
    if candidate and candidate > today:
        return today.year - 1
    return today.year


def _resolve(kind: str, m: re.Match, today: dt.date) -> dt.date | None:
    if kind == "iso":
        return _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    if kind == "dmy_num":
        d, mo = int(m.group(1)), int(m.group(2))
        y = m.group(3)
        if y is None:
            year = _infer_year(mo, d, today) if 1 <= mo <= 12 else today.year
        else:
            year = int(y) + 2000 if len(y) == 2 else int(y)
        return _safe_date(year, mo, d)
    if kind in ("d_month", "month_d"):
        if kind == "d_month":
            d, mon, y = m.group(1), m.group(2), m.group(3)
        else:
            mon, d, y = m.group(1), m.group(2), m.group(3)
        month = MONTHS[mon[:4].lower() if mon[:4].lower() == "sept" else mon[:3].lower()]
        year = int(y) if y else _infer_year(month, int(d), today)
        return _safe_date(year, month, int(d))
    if kind == "today":
        return today
    if kind == "yesterday":
        return today - dt.timedelta(days=1)
    if kind == "day_before_yesterday":
        return today - dt.timedelta(days=2)
    if kind == "days_ago":
        raw = m.group(1).lower()
        n = int(raw) if raw.isdigit() else NUM_WORDS[raw]
        return today - dt.timedelta(days=n)
    if kind == "weekday":
        wd_raw = m.group(2).lower()
        target = WEEKDAYS.index(wd_raw) if wd_raw in WEEKDAYS else WEEKDAY_ABBR.get(wd_raw, WEEKDAY_ABBR.get(wd_raw[:3]))
        # Most recent past occurrence (1-7 days back). Patients complain about past visits.
        delta = (today.weekday() - target) % 7 or 7
        return today - dt.timedelta(days=delta)
    return None


def find_dates(text: str, today: dt.date) -> list[DateMatch]:
    """Return every date mention in order of appearance (non-overlapping)."""
    found: list[DateMatch] = []
    taken: list[tuple[int, int]] = []
    for kind, pattern in PATTERNS:
        for m in pattern.finditer(text):
            span = m.span()
            if any(not (span[1] <= a or span[0] >= b) for a, b in taken):
                continue
            # Avoid treating IDs / phone numbers / times as dates.
            if kind == "dmy_num" and (re.search(r"[A-Za-z]$", text[: span[0]]) or ":" in m.group(0)):
                continue
            if kind == "weekday" and m.group(2).lower() in ("sun", "sat", "wed", "mon") and not m.group(1):
                # bare 3-letter abbreviations are too ambiguous ("sat in the queue")
                continue
            taken.append(span)
            # "Thursday, not Tuesday": a negated date is recognised (so it is not re-matched) but not returned.
            if re.search(r"\bnot\s+(on\s+)?$", text[: span[0]], re.I):
                continue
            found.append(DateMatch(_resolve(kind, m, today), m.group(0), span[0]))
    found.sort(key=lambda d: d.start)
    return found


def parse_date(text: str, today: dt.date) -> DateMatch | None:
    """The last date mentioned wins: 'not Tuesday, it was Thursday' -> Thursday."""
    matches = find_dates(text, today)
    return matches[-1] if matches else None
