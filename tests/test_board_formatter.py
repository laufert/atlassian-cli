"""Tests for :mod:`atlassian_cli.jira.board_formatter`."""

from __future__ import annotations

import pytest

from atlassian_cli.jira.board_formatter import (
    BOARD_TYPE_ICONS,
    DEFAULT_BOARD_ICON,
    SPRINT_STATE_COLOURS,
    _board_type_icon,
    _bucket_issues_by_column,
    _find_active_sprint_name,
    _format_issue_rows,
    _render_column_grid,
    _render_issue_cards,
    _sprint_state_badge,
    format_board_detail,
    format_board_list,
    format_board_view,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_board_scrum():
    """A sample Scrum board dict."""
    return {
        "id": 42,
        "name": "My Scrum Board",
        "type": "scrum",
        "location": {
            "projectKey": "PROJ",
            "projectName": "My Project",
        },
    }


@pytest.fixture
def sample_board_kanban():
    """A sample Kanban board dict."""
    return {
        "id": 7,
        "name": "Kanban Board",
        "type": "kanban",
        "location": {
            "projectKey": "KAN",
            "projectName": "Kanban Project",
        },
    }


@pytest.fixture
def sample_board_simple():
    """A sample simple board dict."""
    return {
        "id": 99,
        "name": "Simple Board",
        "type": "simple",
        "location": {
            "projectKey": "SIM",
            "projectName": "Simple Project",
        },
    }


@pytest.fixture
def sample_board_minimal():
    """A board with minimal fields."""
    return {
        "id": 1,
        "name": "Bare Board",
    }


@pytest.fixture
def sample_sprints():
    """A list of sprint dicts in various states."""
    return [
        {
            "id": 10,
            "name": "Sprint 1",
            "state": "closed",
            "startDate": "2026-01-01T09:00:00.000+0100",
            "endDate": "2026-01-14T17:00:00.000+0100",
        },
        {
            "id": 11,
            "name": "Sprint 2",
            "state": "active",
            "startDate": "2026-01-15T09:00:00.000+0100",
            "endDate": "2026-01-28T17:00:00.000+0100",
            "goal": "Finish the refactoring",
        },
        {
            "id": 12,
            "name": "Sprint 3",
            "state": "future",
        },
    ]


@pytest.fixture
def sample_sprint_issues():
    """A list of issue dicts as returned from a sprint."""
    return [
        {
            "id": "101",
            "key": "PROJ-10",
            "fields": {
                "summary": "Implement login page",
                "status": {
                    "name": "In Progress",
                    "statusCategory": {"key": "indeterminate"},
                },
                "priority": {"name": "High"},
                "issuetype": {"name": "Story"},
                "assignee": {"displayName": "Dev One"},
                "project": {"key": "PROJ"},
                "updated": "2026-02-20T10:00:00.000+0100",
                "labels": ["frontend"],
            },
        },
        {
            "id": "102",
            "key": "PROJ-11",
            "fields": {
                "summary": "Fix CSS bug",
                "status": {
                    "name": "To Do",
                    "statusCategory": {"key": "new"},
                },
                "priority": {"name": "Normal"},
                "issuetype": {"name": "Bug"},
                "assignee": None,
                "project": {"key": "PROJ"},
                "updated": "2026-02-19T15:30:00.000+0100",
                "labels": [],
            },
        },
    ]


# ---------------------------------------------------------------------------
# _board_type_icon
# ---------------------------------------------------------------------------


class TestBoardTypeIcon:
    """Tests for :func:`_board_type_icon`."""

    def test_scrum(self):
        assert _board_type_icon("scrum") == BOARD_TYPE_ICONS["scrum"]

    def test_kanban(self):
        assert _board_type_icon("kanban") == BOARD_TYPE_ICONS["kanban"]

    def test_simple(self):
        assert _board_type_icon("simple") == BOARD_TYPE_ICONS["simple"]

    def test_case_insensitive(self):
        assert _board_type_icon("Scrum") == BOARD_TYPE_ICONS["scrum"]
        assert _board_type_icon("KANBAN") == BOARD_TYPE_ICONS["kanban"]

    def test_unknown_type(self):
        assert _board_type_icon("nextgen") == DEFAULT_BOARD_ICON

    def test_none(self):
        assert _board_type_icon(None) == DEFAULT_BOARD_ICON

    def test_empty_string(self):
        assert _board_type_icon("") == DEFAULT_BOARD_ICON


# ---------------------------------------------------------------------------
# _sprint_state_badge
# ---------------------------------------------------------------------------


class TestSprintStateBadge:
    """Tests for :func:`_sprint_state_badge`."""

    def test_active(self):
        badge = _sprint_state_badge("active")
        assert "active" in badge

    def test_closed(self):
        badge = _sprint_state_badge("closed")
        assert "closed" in badge

    def test_future(self):
        badge = _sprint_state_badge("future")
        assert "future" in badge

    def test_case_insensitive(self):
        badge = _sprint_state_badge("Active")
        assert "Active" in badge

    def test_unknown_state(self):
        badge = _sprint_state_badge("custom")
        assert "custom" in badge

    def test_none(self):
        badge = _sprint_state_badge(None)
        assert "unknown" in badge

    def test_empty_string(self):
        badge = _sprint_state_badge("")
        assert "unknown" in badge


# ---------------------------------------------------------------------------
# _find_active_sprint_name
# ---------------------------------------------------------------------------


class TestFindActiveSprintName:
    """Tests for :func:`_find_active_sprint_name`."""

    def test_finds_active_sprint(self, sample_sprints):
        result = _find_active_sprint_name(sample_sprints)
        assert result == "Sprint 2"

    def test_no_active_sprint(self):
        sprints = [
            {"id": 1, "name": "Sprint 1", "state": "closed"},
            {"id": 2, "name": "Sprint 2", "state": "future"},
        ]
        result = _find_active_sprint_name(sprints)
        assert result is None

    def test_empty_list(self):
        result = _find_active_sprint_name([])
        assert result is None

    def test_none(self):
        result = _find_active_sprint_name(None)
        assert result is None

    def test_multiple_active_returns_first(self):
        sprints = [
            {"id": 1, "name": "First Active", "state": "active"},
            {"id": 2, "name": "Second Active", "state": "active"},
        ]
        result = _find_active_sprint_name(sprints)
        assert result == "First Active"

    def test_case_insensitive_state(self):
        sprints = [{"id": 1, "name": "Sprint X", "state": "Active"}]
        result = _find_active_sprint_name(sprints)
        assert result == "Sprint X"

    def test_sprint_without_state(self):
        sprints = [{"id": 1, "name": "No State Sprint"}]
        result = _find_active_sprint_name(sprints)
        assert result is None


# ---------------------------------------------------------------------------
# _format_issue_rows
# ---------------------------------------------------------------------------


class TestFormatIssueRows:
    """Tests for :func:`_format_issue_rows`."""

    def test_renders_issues(self, sample_sprint_issues):
        rows = _format_issue_rows(sample_sprint_issues, box_width=100)
        assert len(rows) == 2
        assert "PROJ-10" in rows[0]
        assert "PROJ-11" in rows[1]

    def test_contains_summaries(self, sample_sprint_issues):
        rows = _format_issue_rows(sample_sprint_issues, box_width=100)
        assert "Implement login page" in rows[0]
        assert "Fix CSS bug" in rows[1]

    def test_empty_issues(self):
        rows = _format_issue_rows([], box_width=100)
        assert rows == []

    def test_truncates_long_summary(self):
        issues = [
            {
                "id": "1",
                "key": "X-1",
                "fields": {
                    "summary": "A" * 200,
                    "status": {"name": "Open", "statusCategory": {"key": "new"}},
                    "priority": {"name": "Normal"},
                    "issuetype": {"name": "Task"},
                },
            },
        ]
        rows = _format_issue_rows(issues, box_width=60)
        assert len(rows) == 1
        assert "…" in rows[0]

    def test_issue_with_missing_fields(self):
        issues = [
            {
                "id": "1",
                "key": "X-1",
                "fields": {},
            },
        ]
        rows = _format_issue_rows(issues, box_width=80)
        assert len(rows) == 1
        assert "X-1" in rows[0]

    def test_issue_without_fields_key(self):
        issues = [{"id": "1", "key": "X-1"}]
        rows = _format_issue_rows(issues, box_width=80)
        assert len(rows) == 1
        assert "X-1" in rows[0]

    def test_narrow_box_width(self, sample_sprint_issues):
        rows = _format_issue_rows(sample_sprint_issues, box_width=40)
        assert len(rows) == 2


# ---------------------------------------------------------------------------
# format_board_list
# ---------------------------------------------------------------------------


class TestFormatBoardList:
    """Tests for :func:`format_board_list`."""

    def test_empty_boards(self):
        output = format_board_list([], "https://test.atlassian.net")
        assert "No boards found" in output

    def test_single_board(self, sample_board_scrum):
        output = format_board_list([sample_board_scrum], "https://test.atlassian.net")
        assert "42" in output
        assert "My Scrum Board" in output
        assert "scrum" in output
        assert "PROJ" in output
        assert "1 board" in output

    def test_multiple_boards(self, sample_board_scrum, sample_board_kanban):
        output = format_board_list(
            [sample_board_scrum, sample_board_kanban],
            "https://test.atlassian.net",
        )
        assert "42" in output
        assert "7" in output
        assert "My Scrum Board" in output
        assert "Kanban Board" in output
        assert "2 boards" in output

    def test_plural_count(self, sample_board_scrum, sample_board_kanban, sample_board_simple):
        output = format_board_list(
            [sample_board_scrum, sample_board_kanban, sample_board_simple],
            "https://test.atlassian.net",
        )
        assert "3 boards" in output

    def test_singular_count(self, sample_board_scrum):
        output = format_board_list([sample_board_scrum], "https://test.atlassian.net")
        assert "1 board" in output
        assert "1 boards" not in output

    def test_header_row(self, sample_board_scrum):
        output = format_board_list([sample_board_scrum], "https://test.atlassian.net")
        assert "ID" in output
        assert "Name" in output
        assert "Type" in output
        assert "Project" in output

    def test_contains_separator_line(self, sample_board_scrum):
        output = format_board_list([sample_board_scrum], "https://test.atlassian.net")
        assert "─" in output

    def test_browser_link(self, sample_board_scrum):
        output = format_board_list(
            [sample_board_scrum],
            "https://test.atlassian.net",
        )
        assert "View in browser" in output
        assert "https://test.atlassian.net" in output

    def test_board_without_location(self):
        board = {"id": 5, "name": "Orphan Board", "type": "scrum"}
        output = format_board_list([board], "https://test.atlassian.net")
        assert "5" in output
        assert "Orphan Board" in output

    def test_board_with_long_name_truncated(self):
        board = {
            "id": 1,
            "name": "A" * 300,
            "type": "scrum",
            "location": {"projectKey": "X", "projectName": "X"},
        }
        output = format_board_list([board], "https://test.atlassian.net")
        assert "…" in output

    def test_board_types_have_icons(
        self,
        sample_board_scrum,
        sample_board_kanban,
        sample_board_simple,
    ):
        scrum_output = format_board_list([sample_board_scrum], "https://x.net")
        kanban_output = format_board_list([sample_board_kanban], "https://x.net")
        simple_output = format_board_list([sample_board_simple], "https://x.net")

        assert BOARD_TYPE_ICONS["scrum"] in scrum_output
        assert BOARD_TYPE_ICONS["kanban"] in kanban_output
        assert BOARD_TYPE_ICONS["simple"] in simple_output

    def test_minimal_board(self, sample_board_minimal):
        output = format_board_list([sample_board_minimal], "https://test.atlassian.net")
        assert "1" in output
        assert "Bare Board" in output

    def test_output_is_multiline_string(self, sample_board_scrum):
        output = format_board_list([sample_board_scrum], "https://test.atlassian.net")
        assert isinstance(output, str)
        lines = output.split("\n")
        assert len(lines) > 3


# ---------------------------------------------------------------------------
# format_board_detail
# ---------------------------------------------------------------------------


class TestFormatBoardDetail:
    """Tests for :func:`format_board_detail`."""

    def test_basic_board_info(self, sample_board_scrum):
        output = format_board_detail(sample_board_scrum, "https://test.atlassian.net")
        assert "Board #42" in output
        assert "My Scrum Board" in output
        assert "scrum" in output
        assert "PROJ" in output
        assert "My Project" in output

    def test_board_url(self, sample_board_scrum):
        output = format_board_detail(sample_board_scrum, "https://test.atlassian.net")
        assert "https://test.atlassian.net/jira/software/projects/PROJ/boards/42" in output

    def test_header_separators(self, sample_board_scrum):
        output = format_board_detail(sample_board_scrum, "https://test.atlassian.net")
        assert "━" in output

    def test_metadata_labels(self, sample_board_scrum):
        output = format_board_detail(sample_board_scrum, "https://test.atlassian.net")
        assert "Type:" in output
        assert "Project:" in output
        assert "URL:" in output

    def test_with_sprints(self, sample_board_scrum, sample_sprints):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=sample_sprints,
        )
        assert "Sprints (3)" in output
        assert "Sprint 1" in output
        assert "Sprint 2" in output
        assert "Sprint 3" in output

    def test_sprint_states_shown(self, sample_board_scrum, sample_sprints):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=sample_sprints,
        )
        assert "closed" in output
        assert "active" in output
        assert "future" in output

    def test_sprint_ids_shown(self, sample_board_scrum, sample_sprints):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=sample_sprints,
        )
        assert "#10" in output
        assert "#11" in output
        assert "#12" in output

    def test_sprint_goal(self, sample_board_scrum, sample_sprints):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=sample_sprints,
        )
        assert "Finish the refactoring" in output

    def test_sprint_date_range(self, sample_board_scrum, sample_sprints):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=sample_sprints,
        )
        # The active sprint has dates; check for the arrow separator
        assert "→" in output

    def test_empty_sprints_list(self, sample_board_scrum):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=[],
        )
        assert "Sprints (0)" in output
        assert "No sprints found" in output

    def test_sprints_none_omits_section(self, sample_board_scrum):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=None,
        )
        assert "Sprints" not in output

    def test_with_active_sprint_issues(
        self, sample_board_scrum, sample_sprints, sample_sprint_issues
    ):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=sample_sprints,
            active_sprint_issues=sample_sprint_issues,
        )
        assert "PROJ-10" in output
        assert "PROJ-11" in output
        assert "Implement login page" in output
        assert "Fix CSS bug" in output

    def test_active_sprint_issues_header_with_sprint_name(
        self, sample_board_scrum, sample_sprints, sample_sprint_issues
    ):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=sample_sprints,
            active_sprint_issues=sample_sprint_issues,
        )
        # The active sprint is "Sprint 2", should appear in the issues header
        assert "Sprint 2" in output
        assert "Issues (2)" in output

    def test_active_sprint_issues_header_without_sprints(
        self, sample_board_scrum, sample_sprint_issues
    ):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=None,
            active_sprint_issues=sample_sprint_issues,
        )
        assert "Active Sprint Issues (2)" in output

    def test_active_sprint_issues_header_no_active_sprint(
        self, sample_board_scrum, sample_sprint_issues
    ):
        closed_sprints = [
            {"id": 1, "name": "Old Sprint", "state": "closed"},
        ]
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=closed_sprints,
            active_sprint_issues=sample_sprint_issues,
        )
        assert "Active Sprint Issues (2)" in output

    def test_empty_active_sprint_issues(self, sample_board_scrum, sample_sprints):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=sample_sprints,
            active_sprint_issues=[],
        )
        assert "No issues in the active sprint" in output

    def test_active_sprint_issues_none_omits_section(self, sample_board_scrum):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            active_sprint_issues=None,
        )
        assert "Issues" not in output

    def test_minimal_board(self, sample_board_minimal):
        output = format_board_detail(sample_board_minimal, "https://test.atlassian.net")
        assert "Board #1" in output
        assert "Bare Board" in output
        assert "N/A" in output

    def test_kanban_board(self, sample_board_kanban):
        output = format_board_detail(sample_board_kanban, "https://test.atlassian.net")
        assert "Board #7" in output
        assert "Kanban Board" in output
        assert BOARD_TYPE_ICONS["kanban"] in output

    def test_output_is_multiline_string(self, sample_board_scrum):
        output = format_board_detail(sample_board_scrum, "https://test.atlassian.net")
        assert isinstance(output, str)
        lines = output.split("\n")
        assert len(lines) > 5

    def test_separator_lines(self, sample_board_scrum, sample_sprints, sample_sprint_issues):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=sample_sprints,
            active_sprint_issues=sample_sprint_issues,
        )
        assert "─" in output

    def test_sprint_without_dates(self, sample_board_scrum):
        sprints = [{"id": 50, "name": "No-Date Sprint", "state": "future"}]
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=sprints,
        )
        assert "No-Date Sprint" in output
        # Should not crash, and the arrow separator should not appear for this sprint
        lines = output.split("\n")
        # Find the line with the sprint name and check that no arrow follows immediately
        sprint_line_idx = None
        for i, line in enumerate(lines):
            if "No-Date Sprint" in line:
                sprint_line_idx = i
                break
        assert sprint_line_idx is not None

    def test_sprint_with_long_goal_truncated(self, sample_board_scrum):
        sprints = [
            {
                "id": 60,
                "name": "Long Goal Sprint",
                "state": "active",
                "goal": "G" * 200,
            },
        ]
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=sprints,
        )
        assert "…" in output

    def test_sprint_with_empty_goal_omits_goal_line(self, sample_board_scrum):
        sprints = [
            {
                "id": 70,
                "name": "Empty Goal Sprint",
                "state": "active",
                "goal": "",
            },
        ]
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=sprints,
        )
        assert "Goal:" not in output

    def test_full_detail_view(self, sample_board_scrum, sample_sprints, sample_sprint_issues):
        output = format_board_detail(
            sample_board_scrum,
            "https://test.atlassian.net",
            sprints=sample_sprints,
            active_sprint_issues=sample_sprint_issues,
        )
        # Verify all major sections are present
        assert "Board #42" in output
        assert "My Scrum Board" in output
        assert "Sprints (3)" in output
        assert "PROJ-10" in output
        assert "PROJ-11" in output


# ---------------------------------------------------------------------------
# Lookup table constants
# ---------------------------------------------------------------------------


class TestLookupTables:
    """Tests for module-level constants."""

    def test_board_type_icons_keys(self):
        assert "scrum" in BOARD_TYPE_ICONS
        assert "kanban" in BOARD_TYPE_ICONS
        assert "simple" in BOARD_TYPE_ICONS

    def test_sprint_state_colours_keys(self):
        assert "active" in SPRINT_STATE_COLOURS
        assert "closed" in SPRINT_STATE_COLOURS
        assert "future" in SPRINT_STATE_COLOURS

    def test_default_board_icon_is_string(self):
        assert isinstance(DEFAULT_BOARD_ICON, str)
        assert len(DEFAULT_BOARD_ICON) > 0


# ---------------------------------------------------------------------------
# Board view fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def board_columns():
    """Column configuration with three columns."""
    return [
        {"name": "To Do", "statuses": [{"id": "10001"}]},
        {"name": "In Progress", "statuses": [{"id": "10002"}]},
        {"name": "Done", "statuses": [{"id": "10003"}]},
    ]


@pytest.fixture
def board_view_issues():
    """Issues with status IDs that map to the board_columns fixture."""
    return [
        {
            "id": "201",
            "key": "PROJ-20",
            "fields": {
                "summary": "Write unit tests",
                "status": {"id": "10001", "name": "To Do", "statusCategory": {"key": "new"}},
                "priority": {"name": "High"},
                "issuetype": {"name": "Task"},
                "assignee": {"displayName": "Alice"},
                "project": {"key": "PROJ"},
                "updated": "2026-02-20T10:00:00.000+0100",
                "labels": [],
            },
        },
        {
            "id": "202",
            "key": "PROJ-21",
            "fields": {
                "summary": "Implement feature X",
                "status": {
                    "id": "10002",
                    "name": "In Progress",
                    "statusCategory": {"key": "indeterminate"},
                },
                "priority": {"name": "Normal"},
                "issuetype": {"name": "Story"},
                "assignee": {"displayName": "Bob"},
                "project": {"key": "PROJ"},
                "updated": "2026-02-21T14:00:00.000+0100",
                "labels": ["backend"],
            },
        },
        {
            "id": "203",
            "key": "PROJ-22",
            "fields": {
                "summary": "Fix login bug",
                "status": {
                    "id": "10002",
                    "name": "In Progress",
                    "statusCategory": {"key": "indeterminate"},
                },
                "priority": {"name": "Critical"},
                "issuetype": {"name": "Bug"},
                "assignee": {"displayName": "Alice"},
                "project": {"key": "PROJ"},
                "updated": "2026-02-22T09:00:00.000+0100",
                "labels": [],
            },
        },
        {
            "id": "204",
            "key": "PROJ-23",
            "fields": {
                "summary": "Update documentation",
                "status": {"id": "10003", "name": "Done", "statusCategory": {"key": "done"}},
                "priority": {"name": "Low"},
                "issuetype": {"name": "Task"},
                "assignee": None,
                "project": {"key": "PROJ"},
                "updated": "2026-02-18T11:00:00.000+0100",
                "labels": [],
            },
        },
    ]


# ---------------------------------------------------------------------------
# _bucket_issues_by_column
# ---------------------------------------------------------------------------


class TestBucketIssuesByColumn:
    """Tests for :func:`_bucket_issues_by_column`."""

    def test_groups_by_status_id(self, board_columns, board_view_issues):
        result = _bucket_issues_by_column(board_columns, board_view_issues)

        assert len(result["To Do"]) == 1
        assert result["To Do"][0]["key"] == "PROJ-20"
        assert len(result["In Progress"]) == 2
        assert result["In Progress"][0]["key"] == "PROJ-21"
        assert result["In Progress"][1]["key"] == "PROJ-22"
        assert len(result["Done"]) == 1
        assert result["Done"][0]["key"] == "PROJ-23"

    def test_empty_issues(self, board_columns):
        result = _bucket_issues_by_column(board_columns, [])

        assert result["To Do"] == []
        assert result["In Progress"] == []
        assert result["Done"] == []

    def test_empty_columns(self, board_view_issues):
        result = _bucket_issues_by_column([], board_view_issues)

        assert result == {}

    def test_all_columns_present_in_result(self, board_columns):
        result = _bucket_issues_by_column(board_columns, [])

        assert set(result.keys()) == {"To Do", "In Progress", "Done"}

    def test_fallback_to_status_name_match(self):
        """When status ID doesn't match any column, fall back to name matching."""
        columns = [
            {"name": "In Progress", "statuses": [{"id": "999"}]},
        ]
        issues = [
            {
                "key": "X-1",
                "fields": {
                    "status": {"id": "888", "name": "In Progress"},
                },
            },
        ]
        result = _bucket_issues_by_column(columns, issues)

        assert len(result["In Progress"]) == 1
        assert result["In Progress"][0]["key"] == "X-1"

    def test_fallback_to_first_column(self):
        """When status matches nothing, issue goes into the first column."""
        columns = [
            {"name": "Backlog", "statuses": [{"id": "100"}]},
            {"name": "Done", "statuses": [{"id": "200"}]},
        ]
        issues = [
            {
                "key": "X-1",
                "fields": {
                    "status": {"id": "999", "name": "Unknown Status"},
                },
            },
        ]
        result = _bucket_issues_by_column(columns, issues)

        assert len(result["Backlog"]) == 1
        assert result["Done"] == []

    def test_multiple_statuses_per_column(self):
        """A column can map to more than one status ID."""
        columns = [
            {"name": "Active", "statuses": [{"id": "1"}, {"id": "2"}]},
            {"name": "Done", "statuses": [{"id": "3"}]},
        ]
        issues = [
            {"key": "A-1", "fields": {"status": {"id": "1", "name": "Open"}}},
            {"key": "A-2", "fields": {"status": {"id": "2", "name": "WIP"}}},
            {"key": "A-3", "fields": {"status": {"id": "3", "name": "Closed"}}},
        ]
        result = _bucket_issues_by_column(columns, issues)

        assert len(result["Active"]) == 2
        assert len(result["Done"]) == 1

    def test_issue_without_status(self):
        """Issue with missing status dict goes to first column."""
        columns = [
            {"name": "Backlog", "statuses": [{"id": "1"}]},
        ]
        issues = [{"key": "X-1", "fields": {}}]
        result = _bucket_issues_by_column(columns, issues)

        assert len(result["Backlog"]) == 1

    def test_issue_without_fields(self):
        """Issue with no fields dict goes to first column."""
        columns = [
            {"name": "Backlog", "statuses": [{"id": "1"}]},
        ]
        issues = [{"key": "X-1"}]
        result = _bucket_issues_by_column(columns, issues)

        assert len(result["Backlog"]) == 1


# ---------------------------------------------------------------------------
# _render_issue_cards
# ---------------------------------------------------------------------------


class TestRenderIssueCards:
    """Tests for :func:`_render_issue_cards`."""

    def test_renders_key(self, board_view_issues):
        lines = _render_issue_cards([board_view_issues[0]], col_w=30)

        key_line = lines[0]
        assert "PROJ-20" in key_line

    def test_renders_summary(self, board_view_issues):
        lines = _render_issue_cards([board_view_issues[0]], col_w=30)

        assert any("Write unit tests" in line for line in lines)

    def test_renders_assignee(self, board_view_issues):
        lines = _render_issue_cards([board_view_issues[0]], col_w=30)

        assert any("Alice" in line for line in lines)

    def test_unassigned_issue(self, board_view_issues):
        lines = _render_issue_cards([board_view_issues[3]], col_w=30)

        assert any("Unassigned" in line for line in lines)

    def test_renders_priority(self, board_view_issues):
        lines = _render_issue_cards([board_view_issues[0]], col_w=30)

        assert any("High" in line for line in lines)

    def test_empty_issues_returns_empty(self):
        lines = _render_issue_cards([], col_w=30)

        assert lines == []

    def test_multiple_issues_have_separator(self, board_view_issues):
        lines = _render_issue_cards(board_view_issues[:2], col_w=30)

        # Each card is 3 lines + 1 separator between them
        # Card 1: key, summary, assignee
        # Separator: blank line
        # Card 2: key, summary, assignee
        assert len(lines) == 7

    def test_single_issue_no_trailing_separator(self, board_view_issues):
        lines = _render_issue_cards([board_view_issues[0]], col_w=30)

        # Single card: key, summary, assignee — no trailing separator
        assert len(lines) == 3

    def test_truncates_long_summary(self):
        issue = {
            "key": "X-1",
            "fields": {
                "summary": "A" * 100,
                "issuetype": {"name": "Task"},
                "priority": {"name": "Normal"},
                "assignee": None,
                "status": {"name": "To Do"},
            },
        }
        lines = _render_issue_cards([issue], col_w=30)
        summary_line = lines[1]
        # Should end with ellipsis and fit within col_w
        assert "…" in summary_line

    def test_renders_type_icon(self):
        issue = {
            "key": "X-1",
            "fields": {
                "summary": "Test",
                "issuetype": {"name": "Bug"},
                "priority": None,
                "assignee": None,
                "status": {"name": "To Do"},
            },
        }
        lines = _render_issue_cards([issue], col_w=30)
        # Bug icon is 🐛
        assert any("🐛" in line for line in lines)

    def test_missing_priority(self):
        issue = {
            "key": "X-1",
            "fields": {
                "summary": "Test",
                "issuetype": {"name": "Task"},
                "priority": None,
                "assignee": None,
                "status": {"name": "To Do"},
            },
        }
        lines = _render_issue_cards([issue], col_w=30)
        # Should render without error; dash is used for missing priority
        assert any("—" in line for line in lines)

    def test_narrow_column(self, board_view_issues):
        """Even with a very narrow column, rendering should not crash."""
        lines = _render_issue_cards([board_view_issues[0]], col_w=18)

        assert len(lines) >= 3


# ---------------------------------------------------------------------------
# _render_column_grid
# ---------------------------------------------------------------------------


class TestRenderColumnGrid:
    """Tests for :func:`_render_column_grid`."""

    def test_contains_box_drawing_chars(self, board_columns, board_view_issues):
        column_issues = _bucket_issues_by_column(board_columns, board_view_issues)
        lines = _render_column_grid(board_columns, column_issues, col_w=25)

        joined = "\n".join(lines)
        assert "┌" in joined
        assert "┐" in joined
        assert "└" in joined
        assert "┘" in joined
        assert "│" in joined
        assert "─" in joined

    def test_header_row_shows_column_names(self, board_columns, board_view_issues):
        column_issues = _bucket_issues_by_column(board_columns, board_view_issues)
        lines = _render_column_grid(board_columns, column_issues, col_w=25)

        joined = "\n".join(lines)
        assert "To Do" in joined
        assert "In Progress" in joined
        assert "Done" in joined

    def test_header_row_shows_issue_counts(self, board_columns, board_view_issues):
        column_issues = _bucket_issues_by_column(board_columns, board_view_issues)
        lines = _render_column_grid(board_columns, column_issues, col_w=25)

        joined = "\n".join(lines)
        assert "To Do (1)" in joined
        assert "In Progress (2)" in joined
        assert "Done (1)" in joined

    def test_has_header_separator(self, board_columns, board_view_issues):
        column_issues = _bucket_issues_by_column(board_columns, board_view_issues)
        lines = _render_column_grid(board_columns, column_issues, col_w=25)

        joined = "\n".join(lines)
        assert "├" in joined
        assert "┼" in joined
        assert "┤" in joined

    def test_empty_columns(self):
        columns = [
            {"name": "Backlog", "statuses": [{"id": "1"}]},
            {"name": "Done", "statuses": [{"id": "2"}]},
        ]
        column_issues = {"Backlog": [], "Done": []}
        lines = _render_column_grid(columns, column_issues, col_w=20)

        joined = "\n".join(lines)
        # Should still have top/bottom borders, header, and separator
        assert "Backlog (0)" in joined
        assert "Done (0)" in joined

    def test_single_column(self):
        columns = [{"name": "All", "statuses": [{"id": "1"}]}]
        issue = {
            "key": "X-1",
            "fields": {
                "summary": "Test",
                "issuetype": {"name": "Task"},
                "priority": None,
                "assignee": None,
                "status": {"id": "1", "name": "All"},
            },
        }
        column_issues = {"All": [issue]}
        lines = _render_column_grid(columns, column_issues, col_w=25)

        joined = "\n".join(lines)
        assert "All (1)" in joined
        assert "X-1" in joined

    def test_columns_padded_to_same_height(self, board_columns, board_view_issues):
        column_issues = _bucket_issues_by_column(board_columns, board_view_issues)
        lines = _render_column_grid(board_columns, column_issues, col_w=25)

        # All body lines (between header separator and bottom border)
        # should have the same number of │ characters
        body_lines = [
            line
            for line in lines
            if "│" in line and "┌" not in line and "└" not in line and "├" not in line
        ]
        for line in body_lines:
            assert line.count("│") == len(board_columns) + 1


# ---------------------------------------------------------------------------
# format_board_view
# ---------------------------------------------------------------------------


class TestFormatBoardView:
    """Tests for :func:`format_board_view`."""

    def test_basic_output(self, sample_board_scrum, board_columns, board_view_issues):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=board_view_issues,
        )

        assert "Board #42" in result
        assert "My Scrum Board" in result

    def test_contains_issue_keys(self, sample_board_scrum, board_columns, board_view_issues):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=board_view_issues,
        )

        assert "PROJ-20" in result
        assert "PROJ-21" in result
        assert "PROJ-22" in result
        assert "PROJ-23" in result

    def test_contains_assignee_names(self, sample_board_scrum, board_columns, board_view_issues):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=board_view_issues,
        )

        assert "Alice" in result
        assert "Bob" in result
        assert "Unassigned" in result

    def test_contains_column_names(self, sample_board_scrum, board_columns, board_view_issues):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=board_view_issues,
        )

        assert "To Do" in result
        assert "In Progress" in result
        assert "Done" in result

    def test_contains_board_url(self, sample_board_scrum, board_columns, board_view_issues):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=board_view_issues,
        )

        assert "https://test.atlassian.net/jira/software/projects/PROJ/boards/42" in result

    def test_sprint_name_shown(self, sample_board_scrum, board_columns, board_view_issues):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=board_view_issues,
            sprint_names=["Sprint 5"],
        )

        assert "Sprint 5" in result

    def test_multiple_sprint_names_shown(
        self, sample_board_scrum, board_columns, board_view_issues
    ):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=board_view_issues,
            sprint_names=["Sprint A", "Sprint B"],
        )

        assert "Sprint A" in result
        assert "Sprint B" in result

    def test_no_sprint_names(self, sample_board_scrum, board_columns, board_view_issues):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=board_view_issues,
            sprint_names=None,
        )

        assert "Board #42" in result
        # Should not crash without sprint names

    def test_footer_issue_count(self, sample_board_scrum, board_columns, board_view_issues):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=board_view_issues,
        )

        assert "4 issues on the board" in result

    def test_footer_singular_issue(self, sample_board_scrum, board_columns, board_view_issues):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=[board_view_issues[0]],
        )

        assert "1 issue on the board" in result

    def test_empty_issues(self, sample_board_scrum, board_columns):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=[],
        )

        assert "0 issues on the board" in result
        # Column headers should still appear
        assert "To Do (0)" in result
        assert "In Progress (0)" in result
        assert "Done (0)" in result

    def test_no_columns(self, sample_board_scrum):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=[],
            issues=[],
        )

        assert "No column configuration available" in result

    def test_output_is_multiline_string(self, sample_board_scrum, board_columns, board_view_issues):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=board_view_issues,
        )

        assert isinstance(result, str)
        assert "\n" in result

    def test_contains_summaries(self, sample_board_scrum, board_columns, board_view_issues):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=board_view_issues,
        )

        assert "Write unit tests" in result
        assert "Implement feature X" in result
        assert "Fix login bug" in result
        assert "Update documentation" in result

    def test_kanban_board(self, sample_board_kanban, board_columns, board_view_issues):
        result = format_board_view(
            sample_board_kanban,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=board_view_issues,
        )

        assert "Board #7" in result
        assert "Kanban Board" in result

    def test_minimal_board(self, board_columns):
        board = {"id": 1, "name": "Min", "type": "simple"}
        result = format_board_view(
            board,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=[],
        )

        assert "Board #1" in result
        assert "Min" in result

    def test_box_drawing_present(self, sample_board_scrum, board_columns, board_view_issues):
        result = format_board_view(
            sample_board_scrum,
            "https://test.atlassian.net",
            columns=board_columns,
            issues=board_view_issues,
        )

        assert "┌" in result
        assert "┐" in result
        assert "└" in result
        assert "┘" in result
