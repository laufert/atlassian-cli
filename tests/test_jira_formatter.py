"""Tests for :mod:`atlassian_cli.jira.formatter`."""

from __future__ import annotations

from typing import Any

from atlassian_cli.jira.formatter import (
    DEFAULT_ICON,
    ISSUETYPE_ICONS,
    PRIORITY_COLOUR_NAMES,
    STATUS_CATEGORY_COLOURS,
    _format_comments_section,
    _format_description_section,
    _format_file_size,
    _get_terminal_width,
    _resolve_colour,
    format_ticket_detail,
    format_ticket_list,
    priority_fmt,
    safe_get,
    status_badge,
    type_icon,
)

# ---------------------------------------------------------------------------
# safe_get
# ---------------------------------------------------------------------------


class TestSafeGet:
    """Tests for ``safe_get``."""

    def test_single_key(self):
        assert safe_get({"name": "Alice"}, "name") == "Alice"

    def test_nested_keys(self):
        data = {"a": {"b": {"c": "deep"}}}
        assert safe_get(data, "a", "b", "c") == "deep"

    def test_missing_key_returns_default(self):
        assert safe_get({"a": 1}, "b") == "N/A"

    def test_missing_key_custom_default(self):
        assert safe_get({"a": 1}, "b", default="???") == "???"

    def test_none_value_returns_default(self):
        assert safe_get({"a": None}, "a") == "N/A"

    def test_none_value_custom_default(self):
        assert safe_get({"a": None}, "a", default="empty") == "empty"

    def test_non_dict_value_returns_default(self):
        assert safe_get({"a": "string"}, "a", "b") == "N/A"

    def test_non_dict_input_returns_default(self):
        assert safe_get("not a dict", "key") == "N/A"

    def test_none_input_returns_default(self):
        assert safe_get(None, "key") == "N/A"

    def test_integer_input_returns_default(self):
        assert safe_get(42, "key") == "N/A"

    def test_list_input_returns_default(self):
        assert safe_get([1, 2, 3], "key") == "N/A"

    def test_no_keys_returns_string_of_val(self):
        assert safe_get({"a": 1}) == "{'a': 1}"

    def test_integer_value_stringified(self):
        assert safe_get({"count": 42}, "count") == "42"

    def test_boolean_value_stringified(self):
        assert safe_get({"flag": True}, "flag") == "True"

    def test_empty_dict_missing_key(self):
        assert safe_get({}, "anything") == "N/A"

    def test_deeply_nested_missing_intermediate(self):
        data = {"a": {"b": 1}}
        assert safe_get(data, "a", "b", "c") == "N/A"

    def test_deeply_nested_none_intermediate(self):
        data: dict[str, Any] = {"a": {"b": None}}
        assert safe_get(data, "a", "b", "c") == "N/A"


# ---------------------------------------------------------------------------
# _resolve_colour
# ---------------------------------------------------------------------------


class TestResolveColour:
    """Tests for ``_resolve_colour``."""

    def test_known_attribute_returns_string(self):
        # Colors are disabled by conftest, so all are empty strings
        result = _resolve_colour("BOLD")
        assert isinstance(result, str)

    def test_unknown_attribute_returns_empty(self):
        assert _resolve_colour("NONEXISTENT_COLOUR") == ""

    def test_reset(self):
        result = _resolve_colour("RESET")
        assert isinstance(result, str)

    def test_all_status_colours_resolvable(self):
        for _cat, (bg_name, fg_name) in STATUS_CATEGORY_COLOURS.items():
            assert isinstance(_resolve_colour(bg_name), str)
            assert isinstance(_resolve_colour(fg_name), str)

    def test_all_priority_colours_resolvable(self):
        for _prio, colour_names in PRIORITY_COLOUR_NAMES.items():
            for name in colour_names:
                assert isinstance(_resolve_colour(name), str)


# ---------------------------------------------------------------------------
# status_badge
# ---------------------------------------------------------------------------


class TestStatusBadge:
    """Tests for ``status_badge``."""

    def test_basic_status(self):
        status = {"name": "In Progress", "statusCategory": {"key": "indeterminate"}}
        result = status_badge(status)
        assert "In Progress" in result

    def test_unknown_category_defaults_to_gray(self):
        status = {"name": "Custom", "statusCategory": {"key": "custom_key"}}
        result = status_badge(status)
        assert "Custom" in result

    def test_missing_status_category(self):
        status = {"name": "Bare Status"}
        result = status_badge(status)
        assert "Bare Status" in result

    def test_missing_name_defaults_to_unknown(self):
        status: dict[str, Any] = {"statusCategory": {"key": "new"}}
        result = status_badge(status)
        assert "Unknown" in result

    def test_empty_status_dict(self):
        result = status_badge({})
        assert "Unknown" in result

    def test_to_do_category(self):
        status = {"name": "To Do", "statusCategory": {"key": "new"}}
        result = status_badge(status)
        assert "To Do" in result

    def test_done_category(self):
        status = {"name": "Done", "statusCategory": {"key": "done"}}
        result = status_badge(status)
        assert "Done" in result

    def test_undefined_category(self):
        status = {"name": "Limbo", "statusCategory": {"key": "undefined"}}
        result = status_badge(status)
        assert "Limbo" in result

    def test_status_badge_has_padding_spaces(self):
        status = {"name": "Test", "statusCategory": {"key": "new"}}
        result = status_badge(status)
        # Badge format: " Test " (space before and after the name)
        assert " Test " in result


# ---------------------------------------------------------------------------
# priority_fmt
# ---------------------------------------------------------------------------


class TestPriorityFmt:
    """Tests for ``priority_fmt``."""

    def test_none_returns_dash(self):
        result = priority_fmt(None)
        assert "—" in result

    def test_normal_priority(self):
        result = priority_fmt({"name": "Normal", "id": "10000"})
        assert "Normal" in result

    def test_high_priority(self):
        result = priority_fmt({"name": "High", "id": "2"})
        assert "High" in result

    def test_highest_priority(self):
        result = priority_fmt({"name": "Highest", "id": "1"})
        assert "Highest" in result

    def test_low_priority(self):
        result = priority_fmt({"name": "Low", "id": "4"})
        assert "Low" in result

    def test_lowest_priority(self):
        result = priority_fmt({"name": "Lowest", "id": "5"})
        assert "Lowest" in result

    def test_medium_priority(self):
        result = priority_fmt({"name": "Medium", "id": "3"})
        assert "Medium" in result

    def test_unknown_priority_name(self):
        result = priority_fmt({"name": "Blocker"})
        assert "Blocker" in result

    def test_missing_name_returns_dash(self):
        result = priority_fmt({})
        assert "—" in result

    def test_empty_dict_returns_dash(self):
        result = priority_fmt({})
        assert "—" in result


# ---------------------------------------------------------------------------
# type_icon
# ---------------------------------------------------------------------------


class TestTypeIcon:
    """Tests for ``type_icon``."""

    def test_bug_icon(self):
        assert type_icon({"name": "Bug"}) == "🐛"

    def test_epic_icon(self):
        assert type_icon({"name": "Epic"}) == "📦"

    def test_story_icon(self):
        assert type_icon({"name": "Story"}) == "📗"

    def test_task_icon(self):
        assert type_icon({"name": "Task"}) == "✅"

    def test_subtask_icon(self):
        assert type_icon({"name": "Sub-task"}) == "  ↳"

    def test_subtask_alt_icon(self):
        assert type_icon({"name": "Subtask"}) == "  ↳"

    def test_improvement_icon(self):
        assert type_icon({"name": "Improvement"}) == "💡"

    def test_new_feature_icon(self):
        assert type_icon({"name": "New Feature"}) == "🌟"

    def test_spike_icon(self):
        assert type_icon({"name": "Spike"}) == "🔬"

    def test_change_icon(self):
        assert type_icon({"name": "Change"}) == "🔄"

    def test_unknown_type_returns_default(self):
        assert type_icon({"name": "CustomType"}) == DEFAULT_ICON

    def test_none_returns_default(self):
        assert type_icon(None) == DEFAULT_ICON

    def test_empty_dict_returns_default(self):
        assert type_icon({}) == DEFAULT_ICON

    def test_case_insensitive(self):
        assert type_icon({"name": "BUG"}) == "🐛"
        assert type_icon({"name": "bug"}) == "🐛"
        assert type_icon({"name": "Bug"}) == "🐛"

    def test_all_icons_are_in_map(self):
        for name, icon in ISSUETYPE_ICONS.items():
            assert type_icon({"name": name}) == icon


# ---------------------------------------------------------------------------
# _get_terminal_width
# ---------------------------------------------------------------------------


class TestGetTerminalWidth:
    """Tests for ``_get_terminal_width``."""

    def test_returns_int(self):
        result = _get_terminal_width()
        assert isinstance(result, int)

    def test_returns_positive(self):
        assert _get_terminal_width() > 0

    def test_fallback_when_no_tty(self):
        # In a test environment (no TTY), it should return the fallback (120)
        # or the actual terminal width if available. Either way, > 0.
        result = _get_terminal_width()
        assert result >= 80


# ---------------------------------------------------------------------------
# format_ticket_list — empty
# ---------------------------------------------------------------------------


class TestFormatTicketListEmpty:
    """Tests for ``format_ticket_list`` with no issues."""

    def test_empty_list_shows_no_tickets(self):
        result = format_ticket_list([], "https://example.atlassian.net")
        assert "No tickets found" in result

    def test_empty_list_is_string(self):
        result = format_ticket_list([], "https://example.atlassian.net")
        assert isinstance(result, str)


# ---------------------------------------------------------------------------
# format_ticket_list — with data
# ---------------------------------------------------------------------------


class TestFormatTicketListWithData:
    """Tests for ``format_ticket_list`` with issue data."""

    def test_single_issue(self, sample_issue_minimal):
        result = format_ticket_list([sample_issue_minimal], "https://test.atlassian.net")
        assert "TEST-1" in result
        assert "Fix the widget" in result

    def test_multiple_issues(self, sample_issue_minimal):
        issue2 = {
            "id": "12346",
            "key": "TEST-2",
            "fields": {
                "summary": "Another bug",
                "status": {"name": "To Do", "statusCategory": {"key": "new"}},
                "priority": {"name": "High", "id": "2"},
                "issuetype": {"name": "Story"},
                "assignee": None,
                "project": {"key": "TEST", "name": "Test"},
                "updated": "2026-02-20T10:00:00.000+0100",
                "labels": [],
            },
        }
        result = format_ticket_list([sample_issue_minimal, issue2], "https://test.atlassian.net")
        assert "TEST-1" in result
        assert "TEST-2" in result
        assert "Fix the widget" in result
        assert "Another bug" in result

    def test_contains_header_row(self, sample_issue_minimal):
        result = format_ticket_list([sample_issue_minimal], "https://test.atlassian.net")
        assert "Key" in result
        assert "Project" in result
        assert "Summary" in result
        assert "Status" in result
        assert "Priority" in result
        assert "Updated" in result

    def test_contains_ticket_count(self, sample_issue_minimal):
        result = format_ticket_list([sample_issue_minimal], "https://test.atlassian.net")
        assert "1 ticket" in result

    def test_plural_ticket_count(self, sample_issue_minimal):
        issues = [sample_issue_minimal, sample_issue_minimal]
        result = format_ticket_list(issues, "https://test.atlassian.net")
        assert "2 tickets" in result

    def test_contains_browser_link(self, sample_issue_minimal):
        jql = "assignee = currentUser() AND resolution = Unresolved"
        result = format_ticket_list([sample_issue_minimal], "https://test.atlassian.net", jql=jql)
        assert "https://test.atlassian.net/issues/?jql=" in result
        assert "assignee" in result

    def test_browser_link_without_jql(self, sample_issue_minimal):
        result = format_ticket_list([sample_issue_minimal], "https://test.atlassian.net")
        assert "https://test.atlassian.net/issues/" in result

    def test_status_name_visible(self, sample_issue_minimal):
        result = format_ticket_list([sample_issue_minimal], "https://test.atlassian.net")
        assert "In Progress" in result

    def test_priority_name_visible(self, sample_issue_minimal):
        result = format_ticket_list([sample_issue_minimal], "https://test.atlassian.net")
        assert "Normal" in result

    def test_project_key_visible(self, sample_issue_minimal):
        result = format_ticket_list([sample_issue_minimal], "https://test.atlassian.net")
        assert "TEST" in result

    def test_type_icon_visible(self, sample_issue_minimal):
        result = format_ticket_list([sample_issue_minimal], "https://test.atlassian.net")
        assert "🐛" in result

    def test_contains_separator_line(self, sample_issue_minimal):
        result = format_ticket_list([sample_issue_minimal], "https://test.atlassian.net")
        assert "─" in result

    def test_long_summary_truncated(self):
        issue = {
            "id": "1",
            "key": "T-1",
            "fields": {
                "summary": "A" * 300,
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "priority": {"name": "Normal"},
                "issuetype": {"name": "Task"},
                "assignee": None,
                "project": {"key": "P"},
                "updated": "2026-01-01T00:00:00.000+0000",
                "labels": [],
            },
        }
        result = format_ticket_list([issue], "https://test.atlassian.net")
        # Summary should be truncated with ellipsis
        assert "…" in result

    def test_no_priority(self):
        issue = {
            "id": "1",
            "key": "T-1",
            "fields": {
                "summary": "No priority",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "priority": None,
                "issuetype": {"name": "Task"},
                "assignee": None,
                "project": {"key": "P"},
                "updated": "2026-01-01T00:00:00.000+0000",
                "labels": [],
            },
        }
        result = format_ticket_list([issue], "https://test.atlassian.net")
        assert "—" in result

    def test_missing_fields_gracefully_handled(self):
        issue: dict[str, Any] = {"id": "1", "key": "T-1", "fields": {}}
        result = format_ticket_list([issue], "https://test.atlassian.net")
        assert "T-1" in result

    def test_missing_fields_key(self):
        issue: dict[str, Any] = {"id": "1", "key": "T-1"}
        result = format_ticket_list([issue], "https://test.atlassian.net")
        assert "T-1" in result

    def test_result_is_string(self, sample_issue_minimal):
        result = format_ticket_list([sample_issue_minimal], "https://test.atlassian.net")
        assert isinstance(result, str)

    def test_result_has_multiple_lines(self, sample_issue_minimal):
        result = format_ticket_list([sample_issue_minimal], "https://test.atlassian.net")
        lines = result.split("\n")
        assert len(lines) >= 5  # header + separator + data + count + link


# ---------------------------------------------------------------------------
# format_ticket_detail — basic rendering
# ---------------------------------------------------------------------------


class TestFormatTicketDetailBasic:
    """Tests for ``format_ticket_detail`` basic metadata rendering."""

    def test_contains_issue_key(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "TEST-1" in result

    def test_contains_summary(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "Fix the widget" in result

    def test_contains_status(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "In Progress" in result

    def test_contains_priority(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "Normal" in result

    def test_contains_type(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "Bug" in result
        assert "🐛" in result

    def test_contains_project_key_and_name(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "TEST" in result
        assert "Test Project" in result

    def test_contains_assignee(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "Tilo Laufer" in result

    def test_contains_reporter(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "Jane Reporter" in result

    def test_contains_labels(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "backend" in result

    def test_contains_url(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "https://test.atlassian.net/browse/TEST-1" in result

    def test_contains_created_date(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "2026-01-19" in result

    def test_contains_updated_date(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "2026-02-24" in result

    def test_contains_header_separator(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "━" in result

    def test_result_is_string(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert isinstance(result, str)

    def test_result_is_multiline(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        lines = result.split("\n")
        assert len(lines) >= 10


# ---------------------------------------------------------------------------
# format_ticket_detail — parent
# ---------------------------------------------------------------------------


class TestFormatTicketDetailParent:
    """Tests for parent issue rendering."""

    def test_shows_parent_key(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "TEST-0" in result

    def test_shows_parent_summary(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "Parent Epic" in result

    def test_no_parent_omits_parent_line(self, sample_issue_minimal):
        # sample_issue_minimal has no parent
        result = format_ticket_detail(sample_issue_minimal, "https://test.atlassian.net")
        assert "Parent" not in result or "Parent Epic" not in result


# ---------------------------------------------------------------------------
# format_ticket_detail — unassigned
# ---------------------------------------------------------------------------


class TestFormatTicketDetailUnassigned:
    """Tests for unassigned issues."""

    def test_unassigned_shows_unassigned(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "Unassigned ticket",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Task"},
                "assignee": None,
                "reporter": None,
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "Unassigned" in result

    def test_no_reporter_shows_na(self):
        issue = {
            "key": "T-2",
            "fields": {
                "summary": "No reporter",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Task"},
                "assignee": {"displayName": "Someone"},
                "reporter": None,
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "N/A" in result


# ---------------------------------------------------------------------------
# format_ticket_detail — links
# ---------------------------------------------------------------------------


class TestFormatTicketDetailLinks:
    """Tests for issue links rendering."""

    def test_outward_link_displayed(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "blocks" in result
        assert "TEST-99" in result
        assert "Blocked ticket" in result

    def test_inward_link_displayed(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "S",
                "status": {"name": "Open"},
                "issuetype": {"name": "Task"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "issuelinks": [
                    {
                        "id": "1",
                        "type": {
                            "name": "Blocks",
                            "inward": "is blocked by",
                            "outward": "blocks",
                        },
                        "inwardIssue": {
                            "key": "T-50",
                            "fields": {
                                "summary": "Blocker",
                                "status": {"name": "In Progress"},
                            },
                        },
                    },
                ],
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "is blocked by" in result
        assert "T-50" in result
        assert "Blocker" in result

    def test_link_with_neither_direction_skipped(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "S",
                "status": {"name": "Open"},
                "issuetype": {"name": "Task"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "issuelinks": [
                    {
                        "id": "1",
                        "type": {"name": "Unknown"},
                        # No inwardIssue or outwardIssue
                    },
                ],
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        # Should not crash, and "Links" heading might appear but no link content
        assert isinstance(result, str)

    def test_no_links_omits_section(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "S",
                "status": {"name": "Open"},
                "issuetype": {"name": "Task"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "issuelinks": [],
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "Links" not in result

    def test_linked_issue_status_shown(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "To Do" in result


# ---------------------------------------------------------------------------
# format_ticket_detail — subtasks
# ---------------------------------------------------------------------------


class TestFormatTicketDetailSubtasks:
    """Tests for subtask rendering."""

    def test_subtask_displayed(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "Subtasks" in result
        assert "TEST-2" in result
        assert "Sub-task one" in result

    def test_subtask_status_shown(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "Done" in result

    def test_subtask_arrow_prefix(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "↳" in result

    def test_no_subtasks_omits_section(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "S",
                "status": {"name": "Open"},
                "issuetype": {"name": "Task"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "subtasks": [],
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "Subtasks" not in result

    def test_none_subtasks_omits_section(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "S",
                "status": {"name": "Open"},
                "issuetype": {"name": "Task"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "subtasks": None,
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "Subtasks" not in result


# ---------------------------------------------------------------------------
# format_ticket_detail — components & fix versions
# ---------------------------------------------------------------------------


class TestFormatTicketDetailComponents:
    """Tests for components and fix versions rendering."""

    def test_components_displayed(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "Backend" in result
        assert "Components" in result

    def test_fix_versions_displayed(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "v1.0" in result
        assert "Fix Versions" in result

    def test_no_components_omits_line(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "S",
                "status": {"name": "Open"},
                "issuetype": {"name": "Task"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "components": [],
                "fixVersions": [],
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "Components" not in result
        assert "Fix Versions" not in result

    def test_multiple_components(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "S",
                "status": {"name": "Open"},
                "issuetype": {"name": "Task"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "components": [{"name": "API"}, {"name": "Frontend"}],
                "fixVersions": [{"name": "v1.0"}, {"name": "v2.0"}],
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "API" in result
        assert "Frontend" in result
        assert "v1.0" in result
        assert "v2.0" in result


# ---------------------------------------------------------------------------
# format_ticket_detail — resolution
# ---------------------------------------------------------------------------


class TestFormatTicketDetailResolution:
    """Tests for resolution rendering."""

    def test_resolution_displayed_when_present(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "Resolved ticket",
                "status": {"name": "Done", "statusCategory": {"key": "done"}},
                "issuetype": {"name": "Bug"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "resolution": {"name": "Fixed"},
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "Resolution" in result
        assert "Fixed" in result

    def test_no_resolution_omits_line(self, sample_issue_full):
        # sample_issue_full has resolution=None
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "Resolution" not in result


# ---------------------------------------------------------------------------
# _format_description_section
# ---------------------------------------------------------------------------


class TestFormatDescriptionSection:
    """Tests for ``_format_description_section``."""

    def test_none_description_returns_empty(self):
        lines = _format_description_section(
            None, show_full=False, show_comments=False, box_width=80
        )
        assert lines == []

    def test_empty_string_description_returns_empty(self):
        lines = _format_description_section("", show_full=False, show_comments=False, box_width=80)
        assert lines == []

    def test_show_full_renders_full_description(self):
        desc = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Full description text."}],
                },
            ],
        }
        lines = _format_description_section(desc, show_full=True, show_comments=False, box_width=80)
        text = "\n".join(lines)
        assert "Description" in text
        assert "Full description text." in text
        assert "─" in text  # separator lines

    def test_show_comments_also_renders_full(self):
        desc = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Shown via comments flag."}],
                },
            ],
        }
        lines = _format_description_section(desc, show_full=False, show_comments=True, box_width=80)
        text = "\n".join(lines)
        assert "Shown via comments flag." in text

    def test_preview_mode_shows_truncated(self):
        desc = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Line 1 of description"}],
                },
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Line 2 of description"}],
                },
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Line 3 of description"}],
                },
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Line 4 hidden"}],
                },
            ],
        }
        lines = _format_description_section(
            desc, show_full=False, show_comments=False, box_width=80
        )
        text = "\n".join(lines)
        assert "Description" in text
        assert "--full" in text or "expand" in text.lower()
        # First 3 lines should be visible
        assert "Line 1" in text
        # The ellipsis indicator should be present
        assert "…" in text

    def test_preview_short_description_no_ellipsis(self):
        desc = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Short desc."}],
                },
            ],
        }
        lines = _format_description_section(
            desc, show_full=False, show_comments=False, box_width=80
        )
        text = "\n".join(lines)
        assert "Short desc." in text
        # Only one line, no ellipsis needed
        assert "…" not in text

    def test_preview_long_line_truncated(self):
        desc = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "A" * 200}],
                },
            ],
        }
        lines = _format_description_section(
            desc, show_full=False, show_comments=False, box_width=50
        )
        text = "\n".join(lines)
        assert "…" in text


# ---------------------------------------------------------------------------
# _format_comments_section
# ---------------------------------------------------------------------------


class TestFormatCommentsSection:
    """Tests for ``_format_comments_section``."""

    def test_empty_comments_returns_empty(self):
        lines = _format_comments_section([], show_comments=False, show_full=False, box_width=80)
        assert lines == []

    def test_comments_hidden_shows_count(self):
        comments = [
            {
                "id": "1",
                "author": {"displayName": "Alice"},
                "created": "2026-01-01T00:00:00.000+0000",
                "body": {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": "Hello"}],
                        },
                    ],
                },
            },
        ]
        lines = _format_comments_section(
            comments, show_comments=False, show_full=False, box_width=80
        )
        text = "\n".join(lines)
        assert "1 comment" in text
        assert "--comments" in text

    def test_plural_comment_count(self):
        comments = [
            {
                "id": str(i),
                "author": {"displayName": "Author"},
                "created": "2026-01-01T00:00:00.000+0000",
                "body": {
                    "type": "doc",
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": f"Comment {i}"}],
                        },
                    ],
                },
            }
            for i in range(3)
        ]
        lines = _format_comments_section(
            comments, show_comments=False, show_full=False, box_width=80
        )
        text = "\n".join(lines)
        assert "3 comments" in text

    def test_show_comments_renders_all(self):
        comments = [
            {
                "id": "1",
                "author": {"displayName": "Alice"},
                "created": "2026-02-20T10:00:00.000+0100",
                "body": {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": "First comment"}],
                        },
                    ],
                },
            },
            {
                "id": "2",
                "author": {"displayName": "Bob"},
                "created": "2026-02-21T10:00:00.000+0100",
                "body": {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": "Second comment"}],
                        },
                    ],
                },
            },
        ]
        lines = _format_comments_section(
            comments, show_comments=True, show_full=False, box_width=80
        )
        text = "\n".join(lines)
        assert "Alice" in text
        assert "Bob" in text
        assert "First comment" in text
        assert "Second comment" in text
        assert "Comments (2)" in text

    def test_show_full_also_renders_comments(self):
        comments = [
            {
                "id": "1",
                "author": {"displayName": "Charlie"},
                "created": "2026-01-01T00:00:00.000+0000",
                "body": {
                    "type": "doc",
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": "Via full flag"}],
                        },
                    ],
                },
            },
        ]
        lines = _format_comments_section(
            comments, show_comments=False, show_full=True, box_width=80
        )
        text = "\n".join(lines)
        assert "Charlie" in text
        assert "Via full flag" in text

    def test_comment_separators_between_comments(self):
        comments = [
            {
                "id": str(i),
                "author": {"displayName": f"Author{i}"},
                "created": "2026-01-01T00:00:00.000+0000",
                "body": {
                    "type": "doc",
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": f"Comment {i}"}],
                        },
                    ],
                },
            }
            for i in range(3)
        ]
        lines = _format_comments_section(
            comments, show_comments=True, show_full=False, box_width=80
        )
        text = "\n".join(lines)
        # Dot separators between comments
        assert "·" in text

    def test_no_separator_after_last_comment(self):
        comments = [
            {
                "id": "1",
                "author": {"displayName": "Solo"},
                "created": "2026-01-01T00:00:00.000+0000",
                "body": {
                    "type": "doc",
                    "content": [
                        {"type": "paragraph", "content": [{"type": "text", "text": "Only one"}]},
                    ],
                },
            },
        ]
        lines = _format_comments_section(
            comments, show_comments=True, show_full=False, box_width=80
        )
        # Should not have a dot separator after the only comment
        # The separator "· " pattern should only appear between comments
        # With only one comment, we expect no dot separator lines
        dot_lines = [
            line for line in lines if line.strip() and all(c in "· " for c in line.strip())
        ]
        assert len(dot_lines) == 0

    def test_missing_author_shows_unknown(self):
        comments = [
            {
                "id": "1",
                "created": "2026-01-01T00:00:00.000+0000",
                "body": {
                    "type": "doc",
                    "content": [
                        {"type": "paragraph", "content": [{"type": "text", "text": "Anon"}]},
                    ],
                },
            },
        ]
        lines = _format_comments_section(
            comments, show_comments=True, show_full=False, box_width=80
        )
        text = "\n".join(lines)
        assert "Unknown" in text

    def test_header_separator_lines_present(self):
        comments = [
            {
                "id": "1",
                "author": {"displayName": "Dev"},
                "created": "2026-01-01T00:00:00.000+0000",
                "body": {"type": "doc", "content": []},
            },
        ]
        lines = _format_comments_section(
            comments, show_comments=True, show_full=False, box_width=80
        )
        text = "\n".join(lines)
        assert "─" in text


# ---------------------------------------------------------------------------
# format_ticket_detail — description integration
# ---------------------------------------------------------------------------


class TestFormatTicketDetailDescription:
    """Tests for description rendering within ``format_ticket_detail``."""

    def test_description_preview_without_flags(self, sample_issue_full):
        result = format_ticket_detail(
            sample_issue_full,
            "https://test.atlassian.net",
            show_comments=False,
            show_full=False,
        )
        assert "Description" in result
        assert "This is the description." in result
        assert "--full" in result

    def test_description_full_with_show_full(self, sample_issue_full):
        result = format_ticket_detail(
            sample_issue_full,
            "https://test.atlassian.net",
            show_comments=False,
            show_full=True,
        )
        assert "Description" in result
        assert "This is the description." in result
        # Full mode should have separator lines
        assert "─" in result

    def test_description_full_with_show_comments(self, sample_issue_full):
        result = format_ticket_detail(
            sample_issue_full,
            "https://test.atlassian.net",
            show_comments=True,
            show_full=False,
        )
        assert "This is the description." in result

    def test_no_description_omits_section(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "No desc",
                "status": {"name": "Open"},
                "issuetype": {"name": "Task"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "description": None,
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "Description" not in result


# ---------------------------------------------------------------------------
# format_ticket_detail — comments integration
# ---------------------------------------------------------------------------


class TestFormatTicketDetailComments:
    """Tests for comments rendering within ``format_ticket_detail``."""

    def test_comments_count_without_flag(self, sample_issue_full):
        result = format_ticket_detail(
            sample_issue_full,
            "https://test.atlassian.net",
            show_comments=False,
            show_full=False,
        )
        assert "1 comment" in result
        assert "--comments" in result

    def test_comments_shown_with_flag(self, sample_issue_full):
        result = format_ticket_detail(
            sample_issue_full,
            "https://test.atlassian.net",
            show_comments=True,
        )
        assert "Alice Commenter" in result
        assert "Looks good!" in result
        assert "Comments (1)" in result

    def test_comments_shown_with_full_flag(self, sample_issue_full):
        result = format_ticket_detail(
            sample_issue_full,
            "https://test.atlassian.net",
            show_full=True,
        )
        assert "Alice Commenter" in result
        assert "Looks good!" in result

    def test_no_comments_omits_section(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "No comments",
                "status": {"name": "Open"},
                "issuetype": {"name": "Task"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "comment": {"comments": []},
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "comment" not in result.lower() or "Comments" not in result

    def test_comment_data_not_dict(self):
        """If comment field is not a dict, it should not crash."""
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "Weird comment data",
                "status": {"name": "Open"},
                "issuetype": {"name": "Task"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "comment": "not a dict",
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert isinstance(result, str)

    def test_missing_comment_field(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "Missing comment",
                "status": {"name": "Open"},
                "issuetype": {"name": "Task"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert isinstance(result, str)


# ---------------------------------------------------------------------------
# format_ticket_detail — labels
# ---------------------------------------------------------------------------


class TestFormatTicketDetailLabels:
    """Tests for labels rendering."""

    def test_multiple_labels(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "Multi-label",
                "status": {"name": "Open"},
                "issuetype": {"name": "Task"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "labels": ["frontend", "urgent", "sprint-23"],
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "frontend" in result
        assert "urgent" in result
        assert "sprint-23" in result

    def test_no_labels_omits_line(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "No labels",
                "status": {"name": "Open"},
                "issuetype": {"name": "Task"},
                "project": {"key": "P"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "labels": [],
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "Labels" not in result


# ---------------------------------------------------------------------------
# format_ticket_detail — minimal fields
# ---------------------------------------------------------------------------


class TestFormatTicketDetailMinimalFields:
    """Tests for detail view with minimal / missing fields."""

    def test_completely_empty_fields(self):
        issue: dict[str, Any] = {"key": "BARE-1", "fields": {}}
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "BARE-1" in result
        assert isinstance(result, str)

    def test_missing_fields_key(self):
        issue: dict[str, Any] = {"key": "NOFIELDS-1"}
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "NOFIELDS-1" in result

    def test_missing_key(self):
        issue: dict[str, Any] = {"fields": {"summary": "No key"}}
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "???" in result or "No key" in result

    def test_empty_issue_dict(self):
        result = format_ticket_detail({}, "https://test.atlassian.net")
        assert isinstance(result, str)

    def test_all_optional_fields_none(self):
        issue = {
            "key": "T-1",
            "fields": {
                "summary": "Minimal",
                "status": {},
                "issuetype": {},
                "priority": None,
                "assignee": None,
                "reporter": None,
                "project": {},
                "created": None,
                "updated": None,
                "labels": [],
                "description": None,
                "comment": {},
                "parent": None,
                "subtasks": None,
                "issuelinks": None,
                "fixVersions": None,
                "components": None,
                "resolution": None,
                "attachment": None,
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "T-1" in result
        assert "Minimal" in result
        assert isinstance(result, str)


# ---------------------------------------------------------------------------
# _format_file_size
# ---------------------------------------------------------------------------


class TestFormatFileSize:
    """Tests for the ``_format_file_size`` helper."""

    def test_bytes(self):
        assert _format_file_size(0) == "0 B"

    def test_small_bytes(self):
        assert _format_file_size(512) == "512 B"

    def test_one_byte(self):
        assert _format_file_size(1) == "1 B"

    def test_just_under_1kb(self):
        assert _format_file_size(1023) == "1023 B"

    def test_exactly_1kb(self):
        assert _format_file_size(1024) == "1.0 KB"

    def test_kilobytes(self):
        assert _format_file_size(204800) == "200.0 KB"

    def test_just_under_1mb(self):
        result = _format_file_size(1024 * 1024 - 1)
        assert "KB" in result

    def test_exactly_1mb(self):
        assert _format_file_size(1024 * 1024) == "1.0 MB"

    def test_megabytes(self):
        assert _format_file_size(1048576) == "1.0 MB"

    def test_large_megabytes(self):
        assert _format_file_size(5 * 1024 * 1024) == "5.0 MB"

    def test_just_under_1gb(self):
        result = _format_file_size(1024 * 1024 * 1024 - 1)
        assert "MB" in result

    def test_exactly_1gb(self):
        assert _format_file_size(1024 * 1024 * 1024) == "1.0 GB"

    def test_gigabytes(self):
        result = _format_file_size(2 * 1024 * 1024 * 1024)
        assert result == "2.0 GB"

    def test_fractional_kb(self):
        # 1536 bytes = 1.5 KB
        assert _format_file_size(1536) == "1.5 KB"

    def test_fractional_mb(self):
        # 1.5 MB
        assert _format_file_size(int(1.5 * 1024 * 1024)) == "1.5 MB"


# ---------------------------------------------------------------------------
# Attachments section in detail view
# ---------------------------------------------------------------------------


class TestFormatTicketDetailAttachments:
    """Tests for the attachments section in the detail view."""

    def test_attachments_displayed(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "Attachments (2)" in result
        assert "screenshot.png" in result
        assert "design-spec.pdf" in result

    def test_attachment_author_shown(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "Alice Commenter" in result

    def test_attachment_size_shown(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        # 204800 bytes = 200.0 KB
        assert "200.0 KB" in result
        # 1048576 bytes = 1.0 MB
        assert "1.0 MB" in result

    def test_attachment_paperclip_icon(self, sample_issue_full):
        result = format_ticket_detail(sample_issue_full, "https://test.atlassian.net")
        assert "📎" in result

    def test_no_attachments_omits_section(self):
        issue: dict[str, Any] = {
            "key": "NOATT-1",
            "fields": {
                "summary": "No attachments",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Task"},
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "labels": [],
                "description": None,
                "comment": {"comments": []},
                "parent": None,
                "subtasks": [],
                "issuelinks": [],
                "fixVersions": [],
                "components": [],
                "resolution": None,
                "attachment": [],
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "Attachments" not in result

    def test_none_attachments_omits_section(self):
        issue: dict[str, Any] = {
            "key": "NOATT-2",
            "fields": {
                "summary": "Null attachments",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Task"},
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "labels": [],
                "description": None,
                "comment": {"comments": []},
                "parent": None,
                "subtasks": [],
                "issuelinks": [],
                "fixVersions": [],
                "components": [],
                "resolution": None,
                "attachment": None,
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "Attachments" not in result

    def test_missing_attachment_field_omits_section(self):
        issue: dict[str, Any] = {
            "key": "NOATT-3",
            "fields": {
                "summary": "No attachment field",
                "status": {},
                "issuetype": {},
                "project": {},
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "Attachments" not in result

    def test_attachment_with_missing_author(self):
        issue: dict[str, Any] = {
            "key": "ATTNA-1",
            "fields": {
                "summary": "Attachment missing author",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Task"},
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "labels": [],
                "description": None,
                "comment": {"comments": []},
                "parent": None,
                "subtasks": [],
                "issuelinks": [],
                "fixVersions": [],
                "components": [],
                "resolution": None,
                "attachment": [
                    {
                        "id": "10001",
                        "filename": "noauthor.txt",
                        "size": 42,
                        "created": "2026-01-10T08:00:00.000+0000",
                    },
                ],
            },
        }
        result = format_ticket_detail(issue, "https://test.atlassian.net")
        assert "Attachments (1)" in result
        assert "noauthor.txt" in result
        assert "Unknown" in result


# ---------------------------------------------------------------------------
# Web Links section in detail view
# ---------------------------------------------------------------------------


class TestFormatTicketDetailWebLinks:
    """Tests for the web links section in the detail view."""

    def test_web_links_displayed(self, sample_issue_full, sample_remote_links):
        result = format_ticket_detail(
            sample_issue_full,
            "https://test.atlassian.net",
            remote_links=sample_remote_links,
        )
        assert "Web Links (2)" in result
        assert "Project Documentation" in result
        assert "https://example.com/docs/overview" in result
        assert "PR #42" in result
        assert "https://github.com/org/repo/pull/42" in result

    def test_web_link_icon(self, sample_issue_full, sample_remote_links):
        result = format_ticket_detail(
            sample_issue_full,
            "https://test.atlassian.net",
            remote_links=sample_remote_links,
        )
        assert "🔗" in result

    def test_no_remote_links_omits_section(self, sample_issue_full):
        result = format_ticket_detail(
            sample_issue_full,
            "https://test.atlassian.net",
            remote_links=[],
        )
        assert "Web Links" not in result

    def test_none_remote_links_omits_section(self, sample_issue_full):
        result = format_ticket_detail(
            sample_issue_full,
            "https://test.atlassian.net",
            remote_links=None,
        )
        assert "Web Links" not in result

    def test_remote_links_default_none_omits_section(self, sample_issue_full):
        result = format_ticket_detail(
            sample_issue_full,
            "https://test.atlassian.net",
        )
        assert "Web Links" not in result

    def test_web_link_without_title(self):
        issue: dict[str, Any] = {
            "key": "WEBNT-1",
            "fields": {
                "summary": "Link without title",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Task"},
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "labels": [],
                "description": None,
                "comment": {"comments": []},
                "parent": None,
                "subtasks": [],
                "issuelinks": [],
                "fixVersions": [],
                "components": [],
                "resolution": None,
                "attachment": [],
            },
        }
        remote_links = [
            {"id": 3001, "object": {"url": "https://bare-link.com"}},
        ]
        result = format_ticket_detail(
            issue, "https://test.atlassian.net", remote_links=remote_links
        )
        assert "Web Links (1)" in result
        assert "https://bare-link.com" in result

    def test_web_link_without_url_skipped(self):
        issue: dict[str, Any] = {
            "key": "WEBNU-1",
            "fields": {
                "summary": "Link without url",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Task"},
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "labels": [],
                "description": None,
                "comment": {"comments": []},
                "parent": None,
                "subtasks": [],
                "issuelinks": [],
                "fixVersions": [],
                "components": [],
                "resolution": None,
                "attachment": [],
            },
        }
        remote_links = [
            {"id": 3001, "object": {"title": "No URL here"}},
        ]
        result = format_ticket_detail(
            issue, "https://test.atlassian.net", remote_links=remote_links
        )
        # The section header appears because the list is non-empty, but the
        # entry itself is skipped because url is empty.
        assert "No URL here" not in result

    def test_web_link_empty_object(self):
        issue: dict[str, Any] = {
            "key": "WEBEO-1",
            "fields": {
                "summary": "Empty object",
                "status": {},
                "issuetype": {},
                "project": {},
            },
        }
        remote_links = [
            {"id": 3001, "object": {}},
        ]
        result = format_ticket_detail(
            issue, "https://test.atlassian.net", remote_links=remote_links
        )
        assert isinstance(result, str)
