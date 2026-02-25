"""Tests for :mod:`atlassian_cli.formatting.dates`."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from atlassian_cli.formatting.dates import format_date, parse_date, relative_time, smart_date

# ---------------------------------------------------------------------------
# parse_date
# ---------------------------------------------------------------------------


class TestParseDate:
    """Tests for ``parse_date``."""

    def test_none_returns_none(self):
        assert parse_date(None) is None

    def test_empty_string_returns_none(self):
        assert parse_date("") is None

    def test_iso_with_colon_offset(self):
        dt = parse_date("2026-02-24T14:59:08.047+01:00")
        assert dt is not None
        assert dt.year == 2026
        assert dt.month == 2
        assert dt.day == 24
        assert dt.hour == 14
        assert dt.minute == 59
        assert dt.second == 8

    def test_iso_without_colon_offset_jira_style(self):
        """Jira returns ``+0100`` rather than ``+01:00``."""
        dt = parse_date("2026-02-24T14:59:08.047+0100")
        assert dt is not None
        assert dt.year == 2026
        assert dt.month == 2
        assert dt.day == 24
        assert dt.hour == 14
        assert dt.minute == 59

    def test_negative_offset_without_colon(self):
        dt = parse_date("2024-12-20T11:10:00.000-0500")
        assert dt is not None
        assert dt.year == 2024
        assert dt.month == 12
        assert dt.day == 20

    def test_utc_z_suffix(self):
        dt = parse_date("2026-01-01T00:00:00Z")
        # Python 3.11+ handles 'Z'; older versions may fail → None
        if dt is not None:
            assert dt.year == 2026

    def test_naive_datetime(self):
        dt = parse_date("2026-06-15T12:30:00")
        assert dt is not None
        assert dt.year == 2026
        assert dt.hour == 12
        assert dt.minute == 30

    def test_date_only(self):
        dt = parse_date("2026-06-15")
        assert dt is not None
        assert dt.year == 2026
        assert dt.month == 6
        assert dt.day == 15

    def test_garbage_returns_none(self):
        assert parse_date("not-a-date") is None

    def test_numeric_string_returns_none(self):
        assert parse_date("12345") is None

    def test_preserves_timezone_info(self):
        dt = parse_date("2026-02-24T14:59:08.047+0100")
        assert dt is not None
        assert dt.tzinfo is not None

    def test_millisecond_precision(self):
        dt = parse_date("2026-02-24T14:59:08.047+01:00")
        assert dt is not None
        assert dt.microsecond == 47000

    def test_zero_offset(self):
        dt = parse_date("2026-02-24T14:59:08.047+0000")
        assert dt is not None
        assert dt.utcoffset() == timedelta(0)


# ---------------------------------------------------------------------------
# format_date
# ---------------------------------------------------------------------------


class TestFormatDate:
    """Tests for ``format_date``."""

    def test_none_returns_na(self):
        assert format_date(None) == "N/A"

    def test_formats_datetime_correctly(self):
        dt = datetime(2026, 2, 24, 14, 59, tzinfo=timezone.utc)
        assert format_date(dt) == "2026-02-24 14:59"

    def test_midnight(self):
        dt = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
        assert format_date(dt) == "2026-01-01 00:00"

    def test_single_digit_month_day(self):
        dt = datetime(2026, 3, 5, 9, 7, tzinfo=timezone.utc)
        assert format_date(dt) == "2026-03-05 09:07"

    def test_naive_datetime(self):
        dt = datetime(2025, 12, 31, 23, 59)
        assert format_date(dt) == "2025-12-31 23:59"


# ---------------------------------------------------------------------------
# relative_time
# ---------------------------------------------------------------------------


class TestRelativeTime:
    """Tests for ``relative_time``."""

    def test_none_returns_na(self):
        assert relative_time(None) == "N/A"

    def test_just_now(self):
        dt = datetime.now(timezone.utc) - timedelta(seconds=10)
        assert relative_time(dt) == "just now"

    def test_seconds_boundary(self):
        dt = datetime.now(timezone.utc) - timedelta(seconds=59)
        assert relative_time(dt) == "just now"

    def test_minutes_ago(self):
        dt = datetime.now(timezone.utc) - timedelta(minutes=5)
        assert relative_time(dt) == "5m ago"

    def test_one_minute_ago(self):
        dt = datetime.now(timezone.utc) - timedelta(seconds=60)
        assert relative_time(dt) == "1m ago"

    def test_59_minutes_ago(self):
        dt = datetime.now(timezone.utc) - timedelta(minutes=59)
        assert relative_time(dt) == "59m ago"

    def test_hours_ago(self):
        dt = datetime.now(timezone.utc) - timedelta(hours=3)
        assert relative_time(dt) == "3h ago"

    def test_one_hour_ago(self):
        dt = datetime.now(timezone.utc) - timedelta(hours=1)
        assert relative_time(dt) == "1h ago"

    def test_23_hours_ago(self):
        dt = datetime.now(timezone.utc) - timedelta(hours=23)
        assert relative_time(dt) == "23h ago"

    def test_days_ago(self):
        dt = datetime.now(timezone.utc) - timedelta(days=3)
        assert relative_time(dt) == "3d ago"

    def test_one_day_ago(self):
        dt = datetime.now(timezone.utc) - timedelta(days=1)
        assert relative_time(dt) == "1d ago"

    def test_six_days_ago(self):
        dt = datetime.now(timezone.utc) - timedelta(days=6)
        assert relative_time(dt) == "6d ago"

    def test_older_than_seven_days_falls_back_to_absolute(self):
        dt = datetime.now(timezone.utc) - timedelta(days=8)
        result = relative_time(dt)
        # Should be an absolute date string like "YYYY-MM-DD HH:MM"
        assert "ago" not in result
        assert len(result) == 16  # "YYYY-MM-DD HH:MM"

    def test_far_future_returns_absolute(self):
        dt = datetime.now(timezone.utc) + timedelta(days=100)
        result = relative_time(dt)
        # Negative delta → falls back to format_date
        assert "ago" not in result
        assert len(result) == 16

    def test_exact_boundary_60_seconds(self):
        dt = datetime.now(timezone.utc) - timedelta(seconds=60)
        result = relative_time(dt)
        assert result == "1m ago"

    def test_exact_boundary_3600_seconds(self):
        dt = datetime.now(timezone.utc) - timedelta(seconds=3600)
        result = relative_time(dt)
        assert result == "1h ago"

    def test_exact_boundary_86400_seconds(self):
        dt = datetime.now(timezone.utc) - timedelta(seconds=86400)
        result = relative_time(dt)
        assert result == "1d ago"

    def test_exact_boundary_604800_seconds(self):
        dt = datetime.now(timezone.utc) - timedelta(seconds=604800)
        result = relative_time(dt)
        # 7 days exactly → falls back to absolute
        assert "ago" not in result

    def test_naive_datetime_uses_local_now(self):
        dt = datetime.now() - timedelta(minutes=10)
        result = relative_time(dt)
        assert result == "10m ago"


# ---------------------------------------------------------------------------
# smart_date
# ---------------------------------------------------------------------------


class TestSmartDate:
    """Tests for ``smart_date``."""

    def test_none_returns_na(self):
        assert smart_date(None) == "N/A"

    def test_recent_shows_both_absolute_and_relative(self):
        dt = datetime.now(timezone.utc) - timedelta(hours=2)
        result = smart_date(dt)
        # Should contain both absolute and "(Xh ago)"
        assert "(" in result
        assert ")" in result
        assert "2h ago" in result
        # Should also contain the absolute date portion
        assert dt.strftime("%Y-%m-%d") in result

    def test_old_date_shows_only_absolute(self):
        dt = datetime.now(timezone.utc) - timedelta(days=30)
        result = smart_date(dt)
        # relative_time returns format_date for >7 days, which matches
        # the absolute — so no parenthetical.
        assert "(" not in result
        assert dt.strftime("%Y-%m-%d") in result

    def test_just_now_shows_parenthetical(self):
        dt = datetime.now(timezone.utc) - timedelta(seconds=5)
        result = smart_date(dt)
        assert "(just now)" in result

    def test_days_ago_shows_parenthetical(self):
        dt = datetime.now(timezone.utc) - timedelta(days=3)
        result = smart_date(dt)
        assert "(3d ago)" in result

    def test_smart_date_format_consistency(self):
        """The absolute portion should always be YYYY-MM-DD HH:MM."""
        dt = datetime.now(timezone.utc) - timedelta(hours=5)
        result = smart_date(dt)
        # The absolute date is the first part before the parenthetical.
        absolute_part = result.split(" (")[0]
        assert len(absolute_part) == 16  # "YYYY-MM-DD HH:MM"


# ---------------------------------------------------------------------------
# Integration: parse_date → relative_time round-trip
# ---------------------------------------------------------------------------


class TestParseAndFormat:
    """Verify that ``parse_date`` output feeds into the formatting functions."""

    def test_jira_timestamp_to_relative_time(self):
        # Build a timestamp string for "5 minutes ago" in the local tz
        tz = timezone(timedelta(hours=1))
        dt = datetime.now(tz) - timedelta(minutes=5)
        iso = dt.strftime("%Y-%m-%dT%H:%M:%S.000+0100")
        parsed = parse_date(iso)
        assert parsed is not None
        result = relative_time(parsed)
        assert result == "5m ago"

    def test_jira_timestamp_to_smart_date(self):
        tz = timezone(timedelta(hours=1))
        dt = datetime.now(tz) - timedelta(hours=2)
        iso = dt.strftime("%Y-%m-%dT%H:%M:%S.000+0100")
        parsed = parse_date(iso)
        assert parsed is not None
        result = smart_date(parsed)
        assert "2h ago" in result

    def test_format_date_with_parsed_input(self):
        parsed = parse_date("2026-02-24T14:59:08.047+0100")
        assert parsed is not None
        result = format_date(parsed)
        assert result == "2026-02-24 14:59"
