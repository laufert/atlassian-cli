"""Date parsing, formatting, and relative-time helpers.

Jira Cloud returns ISO-8601 timestamps with timezone offsets that lack
a colon (e.g. ``+0100`` instead of ``+01:00``).  Python's
``datetime.fromisoformat`` (before 3.11) cannot handle the bare form,
so :func:`parse_date` normalises the offset before parsing.
"""

from __future__ import annotations

import re
from datetime import datetime


def parse_date(iso_str: str | None) -> datetime | None:
    """Parse an ISO-8601 date string, tolerating Jira's quirky offsets.

    Parameters
    ----------
    iso_str:
        An ISO-8601 datetime string such as
        ``"2026-02-24T14:59:08.047+0100"``.  May be *None*, in which case
        *None* is returned.

    Returns
    -------
    datetime | None
        The parsed datetime (timezone-aware when an offset is present),
        or *None* when *iso_str* is falsy or unparsable.

    """
    if not iso_str:
        return None

    # Fast path — works on Python ≥3.11 and for offsets that already
    # contain a colon.
    try:
        return datetime.fromisoformat(iso_str)
    except (ValueError, TypeError):
        pass

    # Fix bare ±HHMM offset → ±HH:MM  (e.g. +0100 → +01:00)
    fixed = re.sub(r"([+-])(\d{2})(\d{2})$", r"\1\2:\3", iso_str)
    try:
        return datetime.fromisoformat(fixed)
    except (ValueError, TypeError):
        return None


def format_date(dt: datetime | None) -> str:
    """Format a datetime as ``YYYY-MM-DD HH:MM`` or return ``"N/A"``."""
    if dt is None:
        return "N/A"
    return dt.strftime("%Y-%m-%d %H:%M")


def relative_time(dt: datetime | None) -> str:
    """Return a human-friendly relative time string.

    Examples: ``"just now"``, ``"5m ago"``, ``"3h ago"``, ``"2d ago"``.
    Falls back to :func:`format_date` for timestamps older than 7 days.
    """
    if dt is None:
        return "N/A"

    now = datetime.now(dt.tzinfo)
    delta = now - dt
    seconds = int(delta.total_seconds())

    if seconds < 0:
        return format_date(dt)
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        minutes = seconds // 60
        return f"{minutes}m ago"
    if seconds < 86400:
        hours = seconds // 3600
        return f"{hours}h ago"
    if seconds < 604800:
        days = seconds // 86400
        return f"{days}d ago"
    return format_date(dt)


def smart_date(dt: datetime | None) -> str:
    """Return ``"absolute (relative)"`` or just the absolute date.

    When the relative representation already equals the absolute one
    (i.e. the timestamp is older than 7 days) only the absolute date is
    returned to avoid duplication.
    """
    if dt is None:
        return "N/A"
    rel = relative_time(dt)
    absolute = format_date(dt)
    if rel == absolute:
        return absolute
    return f"{absolute} ({rel})"
