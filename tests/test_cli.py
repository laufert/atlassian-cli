"""Tests for :mod:`atlassian_cli.cli`."""

from __future__ import annotations

import json
from typing import Any
from unittest import mock

import click
import pytest
import requests
from click.testing import CliRunner

from atlassian_cli.cli import DEFAULT_BASE_URL, SharedState, _get_session, cli

_MOCK_SESSION_TARGET = "atlassian_cli.auth.firefox.atlassian_session"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_response(
    status_code: int = 200,
    json_data: Any = None,
    text: str = "",
) -> mock.MagicMock:
    """Build a fake :class:`requests.Response`."""
    resp = mock.MagicMock(spec=requests.Response)
    resp.status_code = status_code
    resp.text = text or json.dumps(json_data or {})

    def _json() -> Any:
        if json_data is not None:
            return json_data
        return json.loads(resp.text)

    resp.json = _json
    return resp


def _patch_session(
    search_response: Any = None,
    issue_response: Any = None,
    jira_myself: Any = None,
    confluence_user: Any = None,
    board_list_response: Any = None,
    board_get_response: Any = None,
    board_sprints_response: Any = None,
    sprint_issues_response: Any = None,
    board_config_response: Any = None,
    board_issues_response: Any = None,
    transitions_response: Any = None,
    assignable_users_response: Any = None,
    create_issue_response: Any = None,
    remote_links_response: Any = None,
    search_status: int = 200,
    issue_status: int = 200,
    myself_status: int = 200,
    confluence_status: int = 200,
    board_list_status: int = 200,
    board_get_status: int = 200,
    board_sprints_status: int = 200,
    sprint_issues_status: int = 200,
    board_config_status: int = 200,
    board_issues_status: int = 200,
    update_issue_status: int = 204,
    transition_status: int = 204,
    assign_status: int = 204,
    transitions_status: int = 200,
    assignable_users_status: int = 200,
    create_issue_status: int = 201,
    create_issue_link_status: int = 201,
    remote_links_status: int = 200,
):
    """Return a context manager that patches ``atlassian_session`` and the HTTP calls.

    The fake session dispatches based on the URL path:
    - ``/rest/api/3/search/jql`` → *search_response*
    - ``/rest/api/3/issue`` (POST, exact) → *create_issue_response*
    - ``/rest/api/3/issue/`` (GET) → *issue_response*
    - ``/rest/api/3/issue/`` (PUT) → update issue (status only)
    - ``GET /rest/api/3/issue/{issueKey}/remotelink`` (GET) → *remote_links_response*
    - ``GET /rest/api/3/issue/{issueKey}/transitions`` (GET) → *transitions_response*
    - ``POST /rest/api/3/issue/{issueKey}/transitions`` (POST) → transition (status only)
    - ``PUT /rest/api/3/issue/{issueKey}/assignee`` (PUT) → assign (status only)
    - ``/rest/api/3/issueLink`` (POST) → create issue link (status only)
    - ``/rest/api/3/user/assignable/search`` → *assignable_users_response*
    - ``/rest/api/3/myself`` → *jira_myself*
    - ``/wiki/rest/api/user/current`` → *confluence_user*
    - ``/rest/agile/1.0/board`` (exact) → *board_list_response*
    - ``/rest/agile/1.0/board/{id}`` → *board_get_response*
    - ``/rest/agile/1.0/board/{id}/configuration`` → *board_config_response*
    - ``/rest/agile/1.0/board/{id}/issue`` → *board_issues_response*
    - ``/rest/agile/1.0/board/{id}/sprint`` (no trailing path) → *board_sprints_response*
    - ``/rest/agile/1.0/board/{id}/sprint/{id}/issue`` → *sprint_issues_response*
    """
    if search_response is None:
        search_response = {"issues": [], "isLast": True}
    if issue_response is None:
        issue_response = {"id": "1", "key": "T-1", "fields": {"summary": "Stub"}}
    if jira_myself is None:
        jira_myself = {
            "displayName": "Test User",
            "emailAddress": "test@example.com",
            "accountId": "abc123",
            "active": True,
        }
    if confluence_user is None:
        confluence_user = {
            "displayName": "Test User",
            "username": "testuser",
            "accountId": "abc123",
            "type": "known",
        }
    if board_list_response is None:
        board_list_response = {"values": [], "isLast": True}
    if board_get_response is None:
        board_get_response = {
            "id": 1,
            "name": "Stub Board",
            "type": "scrum",
            "location": {"projectKey": "STUB", "projectName": "Stub"},
        }
    if board_sprints_response is None:
        board_sprints_response = {"values": [], "isLast": True}
    if sprint_issues_response is None:
        sprint_issues_response = {"issues": [], "total": 0}
    if board_config_response is None:
        board_config_response = {
            "id": 1,
            "columnConfig": {
                "columns": [
                    {"name": "To Do", "statuses": [{"id": "10001"}]},
                    {"name": "In Progress", "statuses": [{"id": "10002"}]},
                    {"name": "Done", "statuses": [{"id": "10003"}]},
                ],
            },
        }
    if board_issues_response is None:
        board_issues_response = {"issues": [], "total": 0}
    if transitions_response is None:
        transitions_response = {"transitions": []}
    if assignable_users_response is None:
        assignable_users_response = []
    if create_issue_response is None:
        create_issue_response = {"id": "50001", "key": "CLONE-1", "self": "https://test.atlassian.net/rest/api/3/issue/50001"}
    if remote_links_response is None:
        remote_links_response = []

    import re as _re

    def _fake_get(url: str, **kwargs: Any) -> mock.MagicMock:
        if "/rest/api/3/search/jql" in url:
            return _mock_response(search_status, search_response)
        if "/rest/api/3/user/assignable/search" in url:
            return _mock_response(assignable_users_status, assignable_users_response)
        # remotelink GET must come before the generic issue GET
        if _re.search(r"/rest/api/3/issue/[^/]+/remotelink", url):
            return _mock_response(remote_links_status, remote_links_response)
        # transitions GET must come before the generic issue GET
        if _re.search(r"/rest/api/3/issue/[^/]+/transitions", url):
            return _mock_response(transitions_status, transitions_response)
        if "/rest/api/3/issue/" in url:
            return _mock_response(issue_status, issue_response)
        if "/rest/api/3/myself" in url:
            return _mock_response(myself_status, jira_myself)
        if "/wiki/rest/api/user/current" in url:
            return _mock_response(confluence_status, confluence_user)
        # Agile endpoints — order matters (most specific first)
        if _re.search(r"/rest/agile/1\.0/board/\d+/sprint/\d+/issue", url):
            return _mock_response(sprint_issues_status, sprint_issues_response)
        if _re.search(r"/rest/agile/1\.0/board/\d+/configuration", url):
            return _mock_response(board_config_status, board_config_response)
        if _re.search(r"/rest/agile/1\.0/board/\d+/issue", url):
            return _mock_response(board_issues_status, board_issues_response)
        if _re.search(r"/rest/agile/1\.0/board/\d+/sprint", url):
            return _mock_response(board_sprints_status, board_sprints_response)
        if _re.search(r"/rest/agile/1\.0/board/\d+$", url):
            return _mock_response(board_get_status, board_get_response)
        if _re.search(r"/rest/agile/1\.0/board$", url):
            return _mock_response(board_list_status, board_list_response)
        return _mock_response(404, {"errorMessages": ["Not found"], "errors": {}})

    def _fake_put(url: str, **kwargs: Any) -> mock.MagicMock:
        if _re.search(r"/rest/api/3/issue/[^/]+/assignee", url):
            return _mock_response(assign_status)
        if "/rest/api/3/issue/" in url:
            return _mock_response(update_issue_status)
        return _mock_response(404, {"errorMessages": ["Not found"], "errors": {}})

    def _fake_post(url: str, **kwargs: Any) -> mock.MagicMock:
        if _re.search(r"/rest/api/3/issue/[^/]+/transitions", url):
            return _mock_response(transition_status)
        if _re.search(r"/rest/api/3/issueLink$", url):
            return _mock_response(create_issue_link_status)
        if _re.search(r"/rest/api/3/issue$", url):
            return _mock_response(create_issue_status, create_issue_response)
        return _mock_response(404, {"errorMessages": ["Not found"], "errors": {}})

    fake_session = mock.MagicMock(spec=requests.Session)
    fake_session.get.side_effect = _fake_get
    fake_session.put.side_effect = _fake_put
    fake_session.post.side_effect = _fake_post
    fake_session.headers = {}

    return mock.patch(
        _MOCK_SESSION_TARGET,
        return_value=(fake_session, "https://test.atlassian.net"),
    )


# ---------------------------------------------------------------------------
# DEFAULT_BASE_URL
# ---------------------------------------------------------------------------


class TestDefaultBaseUrl:
    """Tests for ``DEFAULT_BASE_URL``."""

    def test_default_base_url_is_set(self):
        assert DEFAULT_BASE_URL == "https://your-instance.atlassian.net"


# ---------------------------------------------------------------------------
# SharedState
# ---------------------------------------------------------------------------


class TestSharedState:
    """Tests for ``SharedState`` data container."""

    def test_stores_attributes(self):
        state = SharedState(base_url="https://x.atlassian.net", profile="prof", no_color=True)
        assert state.base_url == "https://x.atlassian.net"
        assert state.profile == "prof"
        assert state.no_color is True

    def test_default_nones(self):
        state = SharedState(base_url=None, profile=None, no_color=False)
        assert state.base_url is None
        assert state.profile is None
        assert state.no_color is False


# ---------------------------------------------------------------------------
# _get_session
# ---------------------------------------------------------------------------


class TestGetSession:
    """Tests for the ``_get_session`` helper."""

    def test_returns_session_and_url(self):
        state = SharedState(base_url="https://co.atlassian.net", profile=None, no_color=False)
        with _patch_session():
            session, base_url = _get_session(state)
        assert base_url == "https://test.atlassian.net"
        assert session is not None

    def test_passes_base_url_and_profile(self):
        state = SharedState(
            base_url="https://co.atlassian.net",
            profile="myprofile",
            no_color=False,
        )
        with _patch_session() as mock_atl:
            _get_session(state)
        mock_atl.assert_called_once_with(
            base_url="https://co.atlassian.net",
            profile="myprofile",
        )

    def test_raises_click_exception_on_value_error(self):
        state = SharedState(base_url=None, profile=None, no_color=False)
        with (
            mock.patch(
                _MOCK_SESSION_TARGET,
                side_effect=ValueError("No base URL supplied."),
            ),
            pytest.raises(click.ClickException, match="No base URL"),
        ):
            _get_session(state)

    def test_raises_click_exception_on_file_not_found(self):
        state = SharedState(base_url="https://x.atlassian.net", profile=None, no_color=False)
        with (
            mock.patch(
                _MOCK_SESSION_TARGET,
                side_effect=FileNotFoundError("No Firefox profile"),
            ),
            pytest.raises(click.ClickException, match="No Firefox profile"),
        ):
            _get_session(state)

    def test_raises_click_exception_on_runtime_error(self):
        state = SharedState(base_url="https://x.atlassian.net", profile=None, no_color=False)
        with (
            mock.patch(
                _MOCK_SESSION_TARGET,
                side_effect=RuntimeError("No cookies found"),
            ),
            pytest.raises(click.ClickException, match="No cookies found"),
        ):
            _get_session(state)


# ---------------------------------------------------------------------------
# CLI group — top-level
# ---------------------------------------------------------------------------


class TestCliGroup:
    """Tests for the top-level ``cli`` group."""

    def test_help_flag(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "Atlassian CLI" in result.output
        assert "tickets" in result.output
        assert "ticket" in result.output
        assert "whoami" in result.output

    def test_short_help_flag(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["-h"])
        assert result.exit_code == 0
        assert "Atlassian CLI" in result.output

    def test_no_subcommand_defaults_to_tickets(self):
        """Invoking ``acli`` with no subcommand should run ``tickets``."""
        runner = CliRunner()
        with _patch_session(search_response={"issues": [], "isLast": True}):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net"])
        assert result.exit_code == 0
        assert "No tickets found" in result.output

    def test_no_color_flag_accepted(self):
        runner = CliRunner()
        with _patch_session():
            result = runner.invoke(
                cli,
                ["--no-color", "--base-url", "https://test.atlassian.net", "tickets"],
            )
        assert result.exit_code == 0

    def test_profile_option_accepted(self):
        runner = CliRunner()
        with _patch_session() as mock_atl:
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "--profile",
                    "myprof",
                    "tickets",
                ],
            )
        assert result.exit_code == 0
        mock_atl.assert_called_once_with(
            base_url="https://test.atlassian.net",
            profile="myprof",
        )

    def test_base_url_passed_to_session(self):
        runner = CliRunner()
        with _patch_session() as mock_atl:
            result = runner.invoke(
                cli,
                ["--base-url", "https://custom.atlassian.net", "tickets"],
            )
        assert result.exit_code == 0
        mock_atl.assert_called_once_with(
            base_url="https://custom.atlassian.net",
            profile=None,
        )

    def test_auth_failure_shows_error(self):
        runner = CliRunner()
        with mock.patch(
            _MOCK_SESSION_TARGET,
            side_effect=ValueError("No base URL supplied."),
        ):
            result = runner.invoke(cli, ["tickets"])
        assert result.exit_code != 0
        assert "No base URL" in result.output

    def test_auth_file_not_found_shows_error(self):
        runner = CliRunner()
        with mock.patch(
            _MOCK_SESSION_TARGET,
            side_effect=FileNotFoundError("Could not locate any Firefox profile"),
        ):
            result = runner.invoke(cli, ["--base-url", "https://x.atlassian.net", "tickets"])
        assert result.exit_code != 0
        assert "Firefox" in result.output


# ---------------------------------------------------------------------------
# tickets command
# ---------------------------------------------------------------------------


class TestTicketsCommand:
    """Tests for the ``tickets`` subcommand."""

    def test_help(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["tickets", "--help"])
        assert result.exit_code == 0
        assert "--jql" in result.output
        assert "--limit" in result.output
        assert "--json" in result.output

    def test_empty_results(self):
        runner = CliRunner()
        with _patch_session(search_response={"issues": [], "isLast": True}):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "tickets"])
        assert result.exit_code == 0
        assert "No tickets found" in result.output

    def test_with_issues(self):
        issues_payload = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-1",
                    "fields": {
                        "summary": "First ticket",
                        "status": {
                            "name": "In Progress",
                            "statusCategory": {"key": "indeterminate"},
                        },
                        "priority": {"name": "Normal"},
                        "issuetype": {"name": "Bug"},
                        "assignee": {"displayName": "Dev"},
                        "project": {"key": "PROJ", "name": "Project"},
                        "updated": "2026-02-24T14:00:00.000+0100",
                        "labels": [],
                    },
                },
                {
                    "id": "2",
                    "key": "PROJ-2",
                    "fields": {
                        "summary": "Second ticket",
                        "status": {"name": "To Do", "statusCategory": {"key": "new"}},
                        "priority": {"name": "High"},
                        "issuetype": {"name": "Story"},
                        "assignee": None,
                        "project": {"key": "PROJ", "name": "Project"},
                        "updated": "2026-02-20T10:00:00.000+0100",
                        "labels": ["frontend"],
                    },
                },
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(search_response=issues_payload):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "tickets"])
        assert result.exit_code == 0
        assert "PROJ-1" in result.output
        assert "PROJ-2" in result.output
        assert "First ticket" in result.output
        assert "Second ticket" in result.output
        assert "2 tickets" in result.output

    def test_json_output(self):
        issues_payload = {
            "issues": [
                {
                    "id": "1",
                    "key": "T-1",
                    "fields": {"summary": "JSON test"},
                },
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(search_response=issues_payload):
            result = runner.invoke(
                cli, ["--base-url", "https://test.atlassian.net", "tickets", "--json"]
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert isinstance(data, list)
        assert len(data) == 1
        assert data[0]["key"] == "T-1"

    def test_custom_jql(self):
        runner = CliRunner()
        with _patch_session() as mock_atl:
            fake_session = mock_atl.return_value[0]
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "tickets",
                    "--jql",
                    "project = CUSTOM",
                ],
            )
        assert result.exit_code == 0
        # Verify the JQL was passed through
        call_args = fake_session.get.call_args
        params = call_args[1]["params"]
        assert params["jql"] == "project = CUSTOM"

    def test_default_jql_used_when_not_specified(self):
        runner = CliRunner()
        with _patch_session() as mock_atl:
            fake_session = mock_atl.return_value[0]
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "tickets"],
            )
        assert result.exit_code == 0
        call_args = fake_session.get.call_args
        params = call_args[1]["params"]
        assert "currentUser()" in params["jql"]
        assert "Unresolved" in params["jql"]

    def test_limit_option(self):
        runner = CliRunner()
        with _patch_session() as mock_atl:
            fake_session = mock_atl.return_value[0]
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "tickets",
                    "--limit",
                    "5",
                ],
            )
        assert result.exit_code == 0
        call_args = fake_session.get.call_args
        params = call_args[1]["params"]
        assert params["maxResults"] == 5

    def test_single_ticket_count(self):
        payload = {
            "issues": [
                {
                    "id": "1",
                    "key": "T-1",
                    "fields": {
                        "summary": "Solo",
                        "status": {"name": "Open", "statusCategory": {"key": "new"}},
                        "priority": {"name": "Normal"},
                        "issuetype": {"name": "Task"},
                        "assignee": None,
                        "project": {"key": "P"},
                        "updated": "2026-01-01T00:00:00.000+0000",
                        "labels": [],
                    },
                },
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(search_response=payload):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "tickets"])
        assert result.exit_code == 0
        assert "1 ticket" in result.output
        # Should be singular, not plural
        assert "1 tickets" not in result.output

    def test_api_error_handled(self):
        runner = CliRunner()
        with _patch_session(
            search_response={"errorMessages": ["Bad query"], "errors": {}},
            search_status=400,
        ):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "tickets"])
        # Should still exit 0 (prints error, returns empty list, renders "No tickets")
        assert result.exit_code == 0
        assert "No tickets found" in result.output


# ---------------------------------------------------------------------------
# ticket command
# ---------------------------------------------------------------------------


class TestTicketCommand:
    """Tests for the ``ticket`` subcommand."""

    def test_help(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["ticket", "--help"])
        assert result.exit_code == 0
        assert "TICKET_KEY" in result.output
        assert "--comments" in result.output
        assert "--full" in result.output
        assert "--json" in result.output

    def test_show_issue(self):
        issue_data = {
            "id": "42",
            "key": "PROJ-42",
            "fields": {
                "summary": "Important bug fix",
                "status": {"name": "In Progress", "statusCategory": {"key": "indeterminate"}},
                "priority": {"name": "High", "id": "2"},
                "issuetype": {"name": "Bug", "id": "10001"},
                "assignee": {"displayName": "Tilo Laufer", "accountId": "abc"},
                "reporter": {"displayName": "Jane Doe", "accountId": "def"},
                "project": {"key": "PROJ", "name": "My Project"},
                "created": "2026-01-15T10:00:00.000+0100",
                "updated": "2026-02-20T14:30:00.000+0100",
                "labels": ["backend", "critical"],
                "description": None,
                "comment": {"comments": []},
                "parent": None,
                "subtasks": [],
                "issuelinks": [],
                "fixVersions": [],
                "components": [],
                "resolution": None,
            },
        }
        runner = CliRunner()
        with _patch_session(issue_response=issue_data):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "ticket", "PROJ-42"],
            )
        assert result.exit_code == 0
        assert "PROJ-42" in result.output
        assert "Important bug fix" in result.output
        assert "In Progress" in result.output
        assert "Tilo Laufer" in result.output
        assert "Jane Doe" in result.output
        assert "My Project" in result.output

    def test_ticket_key_uppercased(self):
        runner = CliRunner()
        with _patch_session() as mock_atl:
            fake_session = mock_atl.return_value[0]
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "ticket", "proj-42"],
            )
        assert result.exit_code == 0
        # The URL should contain the uppercased key
        call_url = fake_session.get.call_args[0][0]
        assert "PROJ-42" in call_url

    def test_json_output(self):
        issue_data = {
            "id": "1",
            "key": "JSON-1",
            "fields": {"summary": "JSON output test"},
        }
        runner = CliRunner()
        with _patch_session(issue_response=issue_data):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "ticket",
                    "JSON-1",
                    "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["key"] == "JSON-1"
        assert data["fields"]["summary"] == "JSON output test"

    def test_comments_flag(self):
        issue_data = {
            "id": "1",
            "key": "CMT-1",
            "fields": {
                "summary": "With comments",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Task"},
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "comment": {
                    "comments": [
                        {
                            "id": "c1",
                            "author": {"displayName": "Alice"},
                            "created": "2026-02-20T10:00:00.000+0100",
                            "body": {
                                "type": "doc",
                                "version": 1,
                                "content": [
                                    {
                                        "type": "paragraph",
                                        "content": [{"type": "text", "text": "Nice work!"}],
                                    },
                                ],
                            },
                        },
                    ],
                },
                "description": None,
                "labels": [],
                "parent": None,
                "subtasks": [],
                "issuelinks": [],
                "fixVersions": [],
                "components": [],
                "resolution": None,
            },
        }
        runner = CliRunner()
        with _patch_session(issue_response=issue_data):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "ticket",
                    "CMT-1",
                    "--comments",
                ],
            )
        assert result.exit_code == 0
        assert "Alice" in result.output
        assert "Nice work!" in result.output

    def test_full_flag(self):
        issue_data = {
            "id": "1",
            "key": "FULL-1",
            "fields": {
                "summary": "Full details",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Task"},
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "description": {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": "Full description here."}],
                        },
                    ],
                },
                "comment": {
                    "comments": [
                        {
                            "id": "c1",
                            "author": {"displayName": "Bob"},
                            "created": "2026-01-15T12:00:00.000+0100",
                            "body": {
                                "type": "doc",
                                "version": 1,
                                "content": [
                                    {
                                        "type": "paragraph",
                                        "content": [{"type": "text", "text": "Full comment."}],
                                    },
                                ],
                            },
                        },
                    ],
                },
                "labels": [],
                "parent": None,
                "subtasks": [],
                "issuelinks": [],
                "fixVersions": [],
                "components": [],
                "resolution": None,
            },
        }
        runner = CliRunner()
        with _patch_session(issue_response=issue_data):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "ticket",
                    "FULL-1",
                    "--full",
                ],
            )
        assert result.exit_code == 0
        assert "Full description here." in result.output
        assert "Bob" in result.output
        assert "Full comment." in result.output

    def test_404_exits_with_error(self):
        runner = CliRunner()
        with _patch_session(
            issue_status=404,
            issue_response={"errorMessages": ["Not found"], "errors": {}},
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "ticket", "NOPE-999"],
            )
        assert result.exit_code == 1

    def test_missing_ticket_key_argument(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["ticket"])
        assert result.exit_code != 0
        assert "Missing argument" in result.output or "TICKET_KEY" in result.output

    def test_issue_with_parent(self):
        issue_data = {
            "id": "1",
            "key": "CHILD-1",
            "fields": {
                "summary": "Child ticket",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Sub-task"},
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "parent": {
                    "key": "PARENT-1",
                    "fields": {"summary": "Parent story", "status": {"name": "In Progress"}},
                },
                "description": None,
                "comment": {"comments": []},
                "labels": [],
                "subtasks": [],
                "issuelinks": [],
                "fixVersions": [],
                "components": [],
                "resolution": None,
            },
        }
        runner = CliRunner()
        with _patch_session(issue_response=issue_data):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "ticket", "CHILD-1"],
            )
        assert result.exit_code == 0
        assert "PARENT-1" in result.output
        assert "Parent story" in result.output

    def test_issue_with_subtasks(self):
        issue_data = {
            "id": "1",
            "key": "PARENT-1",
            "fields": {
                "summary": "Parent with subtasks",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Story"},
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "subtasks": [
                    {
                        "key": "SUB-1",
                        "fields": {"summary": "Sub one", "status": {"name": "Done"}},
                    },
                    {
                        "key": "SUB-2",
                        "fields": {"summary": "Sub two", "status": {"name": "Open"}},
                    },
                ],
                "description": None,
                "comment": {"comments": []},
                "labels": [],
                "parent": None,
                "issuelinks": [],
                "fixVersions": [],
                "components": [],
                "resolution": None,
            },
        }
        runner = CliRunner()
        with _patch_session(issue_response=issue_data):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "ticket", "PARENT-1"],
            )
        assert result.exit_code == 0
        assert "Subtasks" in result.output
        assert "SUB-1" in result.output
        assert "SUB-2" in result.output
        assert "Sub one" in result.output
        assert "Sub two" in result.output

    def test_issue_with_links(self):
        issue_data = {
            "id": "1",
            "key": "LINK-1",
            "fields": {
                "summary": "Linked ticket",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Task"},
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "issuelinks": [
                    {
                        "id": "1",
                        "type": {"name": "Blocks", "outward": "blocks", "inward": "is blocked by"},
                        "outwardIssue": {
                            "key": "BLOCKED-1",
                            "fields": {"summary": "Blocked by me", "status": {"name": "Waiting"}},
                        },
                    },
                ],
                "description": None,
                "comment": {"comments": []},
                "labels": [],
                "parent": None,
                "subtasks": [],
                "fixVersions": [],
                "components": [],
                "resolution": None,
            },
        }
        runner = CliRunner()
        with _patch_session(issue_response=issue_data):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "ticket", "LINK-1"],
            )
        assert result.exit_code == 0
        assert "Links" in result.output
        assert "BLOCKED-1" in result.output
        assert "blocks" in result.output

    def test_issue_with_labels(self):
        issue_data = {
            "id": "1",
            "key": "LBL-1",
            "fields": {
                "summary": "Labeled ticket",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Task"},
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "labels": ["urgent", "backend", "sprint-42"],
                "description": None,
                "comment": {"comments": []},
                "parent": None,
                "subtasks": [],
                "issuelinks": [],
                "fixVersions": [],
                "components": [],
                "resolution": None,
            },
        }
        runner = CliRunner()
        with _patch_session(issue_response=issue_data):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "ticket", "LBL-1"],
            )
        assert result.exit_code == 0
        assert "urgent" in result.output
        assert "backend" in result.output
        assert "sprint-42" in result.output

    def test_issue_with_attachments(self):
        issue_data = {
            "id": "1",
            "key": "ATT-1",
            "fields": {
                "summary": "Ticket with attachments",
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
                        "filename": "screenshot.png",
                        "size": 204800,
                        "author": {"displayName": "Alice Dev", "accountId": "aaa"},
                        "created": "2026-01-10T08:00:00.000+0000",
                    },
                    {
                        "id": "10002",
                        "filename": "report.pdf",
                        "size": 1048576,
                        "author": {"displayName": "Bob PM", "accountId": "bbb"},
                        "created": "2026-01-12T14:30:00.000+0000",
                    },
                ],
            },
        }
        runner = CliRunner()
        with _patch_session(issue_response=issue_data):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "ticket", "ATT-1"],
            )
        assert result.exit_code == 0
        assert "Attachments (2)" in result.output
        assert "screenshot.png" in result.output
        assert "report.pdf" in result.output
        assert "Alice Dev" in result.output
        assert "Bob PM" in result.output

    def test_issue_with_web_links(self):
        issue_data = {
            "id": "1",
            "key": "WEB-1",
            "fields": {
                "summary": "Ticket with web links",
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
            {
                "id": 1001,
                "object": {
                    "url": "https://example.com/docs",
                    "title": "Project Documentation",
                },
            },
            {
                "id": 1002,
                "object": {
                    "url": "https://github.com/org/repo/pull/42",
                    "title": "PR #42 — Fix login",
                },
            },
        ]
        runner = CliRunner()
        with _patch_session(issue_response=issue_data, remote_links_response=remote_links):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "ticket", "WEB-1"],
            )
        assert result.exit_code == 0
        assert "Web Links (2)" in result.output
        assert "Project Documentation" in result.output
        assert "https://example.com/docs" in result.output
        assert "PR #42" in result.output
        assert "https://github.com/org/repo/pull/42" in result.output

    def test_issue_json_includes_remote_links(self):
        issue_data = {
            "id": "1",
            "key": "JSONRL-1",
            "fields": {"summary": "JSON remote links test"},
        }
        remote_links = [
            {
                "id": 1001,
                "object": {
                    "url": "https://example.com",
                    "title": "Example",
                },
            },
        ]
        runner = CliRunner()
        with _patch_session(issue_response=issue_data, remote_links_response=remote_links):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "ticket", "JSONRL-1", "--json"],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "remoteLinks" in data
        assert len(data["remoteLinks"]) == 1
        assert data["remoteLinks"][0]["object"]["title"] == "Example"


# ---------------------------------------------------------------------------
# whoami command
# ---------------------------------------------------------------------------


class TestWhoamiCommand:
    """Tests for the ``whoami`` subcommand."""

    def test_help(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["whoami", "--help"])
        assert result.exit_code == 0
        assert "--json" in result.output

    def test_shows_user_info(self):
        runner = CliRunner()
        with _patch_session(
            jira_myself={
                "displayName": "Jane Doe",
                "emailAddress": "jane.doe@example.com",
                "accountId": "63fb5df9",
                "active": True,
            },
            confluence_user={
                "displayName": "Jane Doe",
                "username": "jane.doe",
                "accountId": "63fb5df9",
                "type": "known",
            },
        ):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "whoami"])
        assert result.exit_code == 0
        assert "Who Am I?" in result.output
        assert "Jane Doe" in result.output
        assert "jane.doe@example.com" in result.output
        assert "63fb5df9" in result.output
        assert "True" in result.output
        assert "Jira" in result.output
        assert "Confluence" in result.output
        assert "jane.doe" in result.output
        assert "known" in result.output

    def test_json_output(self):
        runner = CliRunner()
        with _patch_session(
            jira_myself={
                "displayName": "Test User",
                "emailAddress": "test@example.com",
                "accountId": "abc123",
                "active": True,
            },
            confluence_user={
                "displayName": "Test User",
                "username": "testuser",
                "accountId": "abc123",
                "type": "known",
            },
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "whoami", "--json"],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "jira" in data
        assert "confluence" in data
        assert data["jira"]["displayName"] == "Test User"
        assert data["confluence"]["username"] == "testuser"

    def test_jira_unavailable(self):
        runner = CliRunner()
        with _patch_session(myself_status=401, jira_myself={"error": "Unauthorized"}):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "whoami"])
        assert result.exit_code == 0
        assert "not available" in result.output
        # Confluence should still show
        assert "Confluence" in result.output

    def test_confluence_unavailable(self):
        runner = CliRunner()
        with _patch_session(confluence_status=403, confluence_user={"error": "Forbidden"}):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "whoami"])
        assert result.exit_code == 0
        # Jira should still show
        assert "Jira" in result.output
        # Confluence should show not available
        lines = result.output.split("\n")
        confluence_idx = None
        for i, line in enumerate(lines):
            if "Confluence" in line and "rest/api" in line:
                confluence_idx = i
                break
        if confluence_idx is not None:
            following_text = "\n".join(lines[confluence_idx:])
            assert "not available" in following_text

    def test_both_unavailable(self):
        runner = CliRunner()
        with _patch_session(
            myself_status=500,
            confluence_status=500,
            jira_myself={"error": "Server Error"},
            confluence_user={"error": "Server Error"},
        ):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "whoami"])
        assert result.exit_code == 0
        assert result.output.count("not available") == 2

    def test_json_with_unavailable_services(self):
        runner = CliRunner()
        with _patch_session(
            myself_status=401,
            confluence_status=403,
            jira_myself={"error": "Unauthorized"},
            confluence_user={"error": "Forbidden"},
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "whoami", "--json"],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["jira"] is None
        assert data["confluence"] is None

    def test_jira_exception_handled(self):
        """If the Jira request throws an exception, it should be handled gracefully."""
        runner = CliRunner()

        def _raise_on_jira(url: str, **kwargs: Any) -> mock.MagicMock:
            if "/rest/api/3/myself" in url:
                raise requests.ConnectionError("Connection refused")
            if "/wiki/rest/api/user/current" in url:
                return _mock_response(
                    200,
                    {"displayName": "User", "username": "u", "accountId": "x", "type": "known"},
                )
            return _mock_response(404, {})

        fake_session = mock.MagicMock(spec=requests.Session)
        fake_session.get.side_effect = _raise_on_jira
        fake_session.headers = {}

        with mock.patch(
            _MOCK_SESSION_TARGET,
            return_value=(fake_session, "https://test.atlassian.net"),
        ):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "whoami"])
        assert result.exit_code == 0
        assert "not available" in result.output

    def test_confluence_exception_handled(self):
        """If the Confluence request throws an exception, it should be handled gracefully."""
        runner = CliRunner()

        def _raise_on_confluence(url: str, **kwargs: Any) -> mock.MagicMock:
            if "/rest/api/3/myself" in url:
                return _mock_response(
                    200,
                    {
                        "displayName": "User",
                        "emailAddress": "u@e.com",
                        "accountId": "x",
                        "active": True,
                    },
                )
            if "/wiki/rest/api/user/current" in url:
                raise requests.Timeout("Request timed out")
            return _mock_response(404, {})

        fake_session = mock.MagicMock(spec=requests.Session)
        fake_session.get.side_effect = _raise_on_confluence
        fake_session.headers = {}

        with mock.patch(
            _MOCK_SESSION_TARGET,
            return_value=(fake_session, "https://test.atlassian.net"),
        ):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "whoami"])
        assert result.exit_code == 0
        assert "User" in result.output
        assert "not available" in result.output

    def test_whoami_uses_public_name_fallback(self):
        """If ``username`` is missing, ``publicName`` should be used."""
        runner = CliRunner()
        with _patch_session(
            confluence_user={
                "displayName": "Pub User",
                "publicName": "pub.user",
                "accountId": "xyz",
                "type": "known",
            },
        ):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "whoami"])
        assert result.exit_code == 0
        assert "pub.user" in result.output


# ---------------------------------------------------------------------------
# Color handling
# ---------------------------------------------------------------------------


class TestColorHandling:
    """Tests for color enable/disable logic in the CLI."""

    def test_no_color_disables_colors(self):
        runner = CliRunner()
        with _patch_session():
            result = runner.invoke(
                cli,
                ["--no-color", "--base-url", "https://test.atlassian.net", "tickets"],
            )
        assert result.exit_code == 0
        # No ANSI escape codes should be present
        assert "\033[" not in result.output

    def test_non_tty_disables_colors(self):
        """When stdout is not a tty (like in CliRunner), colors should be off."""
        runner = CliRunner()
        with _patch_session():
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "tickets"],
            )
        assert result.exit_code == 0
        # CliRunner is not a TTY, so colors should be disabled
        assert "\033[" not in result.output


# ---------------------------------------------------------------------------
# Edge cases and integration
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Miscellaneous edge cases."""

    def test_unknown_subcommand(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["nonexistent"])
        assert result.exit_code != 0

    def test_ticket_with_all_flags(self):
        """Combining --comments and --full should work (--full implies --comments)."""
        issue_data = {
            "id": "1",
            "key": "COMBO-1",
            "fields": {
                "summary": "Combo test",
                "status": {"name": "Open", "statusCategory": {"key": "new"}},
                "issuetype": {"name": "Task"},
                "project": {"key": "P", "name": "Proj"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-01-01T00:00:00.000+0000",
                "description": {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {"type": "paragraph", "content": [{"type": "text", "text": "Desc text"}]},
                    ],
                },
                "comment": {
                    "comments": [
                        {
                            "id": "1",
                            "author": {"displayName": "Dev"},
                            "created": "2026-01-15T12:00:00.000+0000",
                            "body": {
                                "type": "doc",
                                "version": 1,
                                "content": [
                                    {
                                        "type": "paragraph",
                                        "content": [
                                            {"type": "text", "text": "A comment"},
                                        ],
                                    },
                                ],
                            },
                        },
                    ],
                },
                "labels": ["test"],
                "parent": None,
                "subtasks": [],
                "issuelinks": [],
                "fixVersions": [],
                "components": [],
                "resolution": None,
            },
        }
        runner = CliRunner()
        with _patch_session(issue_response=issue_data):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "ticket",
                    "COMBO-1",
                    "--comments",
                    "--full",
                ],
            )
        assert result.exit_code == 0
        assert "Desc text" in result.output
        assert "A comment" in result.output
        assert "Dev" in result.output

    def test_tickets_json_empty(self):
        runner = CliRunner()
        with _patch_session(search_response={"issues": [], "isLast": True}):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "tickets", "--json"],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data == []

    def test_whoami_json_structure(self):
        runner = CliRunner()
        with _patch_session():
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "whoami", "--json"],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert isinstance(data, dict)
        assert "jira" in data
        assert "confluence" in data

    def test_multiple_invocations_isolated(self):
        """Running the CLI multiple times should not carry state between runs."""
        runner = CliRunner()

        with _patch_session(search_response={"issues": [], "isLast": True}):
            r1 = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "tickets"])

        with _patch_session(
            search_response={
                "issues": [
                    {
                        "id": "1",
                        "key": "ISO-1",
                        "fields": {
                            "summary": "Isolated",
                            "status": {"name": "Open", "statusCategory": {"key": "new"}},
                            "priority": {"name": "Normal"},
                            "issuetype": {"name": "Task"},
                            "assignee": None,
                            "project": {"key": "P"},
                            "updated": "2026-01-01T00:00:00.000+0000",
                            "labels": [],
                        },
                    },
                ],
                "isLast": True,
            }
        ):
            r2 = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "tickets"])

        assert r1.exit_code == 0
        assert r2.exit_code == 0
        assert "No tickets found" in r1.output
        assert "ISO-1" in r2.output
        assert "ISO-1" not in r1.output

    def test_ticket_command_with_no_fields(self):
        """An issue with completely empty fields should not crash."""
        issue_data: dict[str, Any] = {"id": "1", "key": "EMPTY-1", "fields": {}}
        runner = CliRunner()
        with _patch_session(issue_response=issue_data):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "ticket", "EMPTY-1"],
            )
        assert result.exit_code == 0
        assert "EMPTY-1" in result.output

    def test_ticket_json_preserves_all_data(self):
        """--json should output the raw API response plus remoteLinks."""
        issue_data = {
            "id": "99",
            "key": "RAW-99",
            "fields": {
                "summary": "Raw data test",
                "customfield_10001": "custom value",
                "nested": {"deep": {"value": True}},
            },
        }
        runner = CliRunner()
        with _patch_session(issue_response=issue_data):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "ticket",
                    "RAW-99",
                    "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["fields"]["customfield_10001"] == "custom value"
        assert data["fields"]["nested"]["deep"]["value"] is True
        assert "remoteLinks" in data


# ---------------------------------------------------------------------------
# boards
# ---------------------------------------------------------------------------


class TestBoardsCommand:
    """Tests for the ``boards`` subcommand."""

    def test_help(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["boards", "--help"])
        assert result.exit_code == 0
        assert "--project" in result.output
        assert "--type" in result.output
        assert "--name" in result.output
        assert "--limit" in result.output
        assert "--json" in result.output

    def test_empty_results(self):
        runner = CliRunner()
        with _patch_session(board_list_response={"values": [], "isLast": True}):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "boards"])
        assert result.exit_code == 0
        assert "No boards found" in result.output

    def test_with_boards(self):
        boards_payload = {
            "values": [
                {
                    "id": 1,
                    "name": "Sprint Board",
                    "type": "scrum",
                    "location": {"projectKey": "PROJ", "projectName": "Project"},
                },
                {
                    "id": 2,
                    "name": "Kanban Board",
                    "type": "kanban",
                    "location": {"projectKey": "KAN", "projectName": "Kanban Proj"},
                },
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(board_list_response=boards_payload):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "boards"])
        assert result.exit_code == 0
        assert "Sprint Board" in result.output
        assert "Kanban Board" in result.output
        assert "2 boards" in result.output

    def test_json_output(self):
        boards_payload = {
            "values": [
                {"id": 10, "name": "JSON Board", "type": "scrum"},
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(board_list_response=boards_payload):
            result = runner.invoke(
                cli, ["--base-url", "https://test.atlassian.net", "boards", "--json"]
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert isinstance(data, list)
        assert len(data) == 1
        assert data[0]["name"] == "JSON Board"

    def test_project_filter(self):
        boards_payload = {
            "values": [
                {
                    "id": 5,
                    "name": "Filtered Board",
                    "type": "scrum",
                    "location": {"projectKey": "FIL", "projectName": "Filtered"},
                },
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(board_list_response=boards_payload):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "boards", "--project", "FIL"],
            )
        assert result.exit_code == 0
        assert "Filtered Board" in result.output

    def test_type_filter(self):
        boards_payload = {
            "values": [
                {"id": 3, "name": "Kanban Only", "type": "kanban"},
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(board_list_response=boards_payload):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "boards", "--type", "kanban"],
            )
        assert result.exit_code == 0
        assert "Kanban Only" in result.output

    def test_name_filter(self):
        boards_payload = {
            "values": [
                {"id": 4, "name": "My Specific Board", "type": "scrum"},
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(board_list_response=boards_payload):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "boards", "--name", "Specific"],
            )
        assert result.exit_code == 0
        assert "My Specific Board" in result.output

    def test_limit_option(self):
        boards_payload = {
            "values": [{"id": i, "name": f"Board {i}", "type": "scrum"} for i in range(1, 4)],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(board_list_response=boards_payload):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "boards", "--limit", "3"],
            )
        assert result.exit_code == 0
        assert "3 boards" in result.output

    def test_single_board_count(self):
        boards_payload = {
            "values": [
                {"id": 1, "name": "Only Board", "type": "scrum"},
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(board_list_response=boards_payload):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "boards"])
        assert result.exit_code == 0
        assert "1 board" in result.output
        assert "1 boards" not in result.output

    def test_api_error_handled(self):
        runner = CliRunner()
        with _patch_session(
            board_list_response={"errorMessages": ["Forbidden"], "errors": {}},
            board_list_status=403,
        ):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "boards"])
        assert result.exit_code == 0
        assert "No boards found" in result.output

    def test_invalid_type_rejected(self):
        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["--base-url", "https://test.atlassian.net", "boards", "--type", "invalid"],
        )
        assert result.exit_code != 0

    def test_json_empty(self):
        runner = CliRunner()
        with _patch_session(board_list_response={"values": [], "isLast": True}):
            result = runner.invoke(
                cli, ["--base-url", "https://test.atlassian.net", "boards", "--json"]
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data == []


# ---------------------------------------------------------------------------
# board
# ---------------------------------------------------------------------------


class TestBoardCommand:
    """Tests for the ``board`` subcommand."""

    def test_help(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["board", "--help"])
        assert result.exit_code == 0
        assert "BOARD_ID" in result.output
        assert "--sprints" in result.output
        assert "--issues" in result.output
        assert "--full" in result.output
        assert "--view" in result.output
        assert "--json" in result.output

    def test_show_board(self):
        board_data = {
            "id": 42,
            "name": "My Scrum Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "My Project"},
        }
        runner = CliRunner()
        with _patch_session(board_get_response=board_data):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "board", "42"])
        assert result.exit_code == 0
        assert "Board #42" in result.output
        assert "My Scrum Board" in result.output
        assert "PROJ" in result.output

    def test_board_not_found(self):
        runner = CliRunner()
        with _patch_session(board_get_status=404, board_get_response={}):
            result = runner.invoke(
                cli, ["--base-url", "https://test.atlassian.net", "board", "999"]
            )
        assert result.exit_code == 1

    def test_missing_board_id_argument(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "board"])
        assert result.exit_code != 0

    def test_non_integer_board_id_rejected(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "board", "abc"])
        assert result.exit_code != 0

    def test_json_output(self):
        board_data = {
            "id": 42,
            "name": "JSON Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        runner = CliRunner()
        with _patch_session(board_get_response=board_data):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--json"],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "board" in data
        assert data["board"]["id"] == 42
        assert data["board"]["name"] == "JSON Board"

    def test_json_with_sprints(self):
        board_data = {
            "id": 42,
            "name": "Board",
            "type": "scrum",
            "location": {"projectKey": "P", "projectName": "P"},
        }
        sprints_data = {
            "values": [
                {"id": 10, "name": "Sprint 1", "state": "active"},
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "board",
                    "42",
                    "--sprints",
                    "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "sprints" in data
        assert len(data["sprints"]) == 1
        assert data["sprints"][0]["name"] == "Sprint 1"

    def test_json_with_issues(self):
        board_data = {
            "id": 42,
            "name": "Board",
            "type": "scrum",
            "location": {"projectKey": "P", "projectName": "P"},
        }
        sprints_data = {
            "values": [
                {"id": 10, "name": "Sprint 1", "state": "active"},
            ],
            "isLast": True,
        }
        issues_data = {
            "issues": [
                {"id": "1", "key": "P-1", "fields": {"summary": "Task"}},
            ],
            "total": 1,
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
            sprint_issues_response=issues_data,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "board",
                    "42",
                    "--issues",
                    "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "active_sprint_issues" in data
        assert len(data["active_sprint_issues"]) == 1

    def test_json_full(self):
        board_data = {
            "id": 42,
            "name": "Board",
            "type": "scrum",
            "location": {"projectKey": "P", "projectName": "P"},
        }
        sprints_data = {
            "values": [
                {"id": 10, "name": "Sprint 1", "state": "active"},
                {"id": 11, "name": "Sprint 2", "state": "future"},
            ],
            "isLast": True,
        }
        issues_data = {
            "issues": [
                {"id": "1", "key": "P-1", "fields": {"summary": "A task"}},
            ],
            "total": 1,
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
            sprint_issues_response=issues_data,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "board",
                    "42",
                    "--full",
                    "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "board" in data
        assert "sprints" in data
        assert "active_sprint_issues" in data
        assert len(data["sprints"]) == 2
        assert len(data["active_sprint_issues"]) == 1

    def test_sprints_flag(self):
        board_data = {
            "id": 42,
            "name": "Sprint Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        sprints_data = {
            "values": [
                {"id": 10, "name": "Sprint Alpha", "state": "closed"},
                {"id": 11, "name": "Sprint Beta", "state": "active"},
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--sprints"],
            )
        assert result.exit_code == 0
        assert "Sprint Alpha" in result.output
        assert "Sprint Beta" in result.output
        assert "Sprints (2)" in result.output

    def test_issues_flag(self):
        board_data = {
            "id": 42,
            "name": "Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        sprints_data = {
            "values": [
                {"id": 11, "name": "Active Sprint", "state": "active"},
            ],
            "isLast": True,
        }
        issues_data = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-1",
                    "fields": {
                        "summary": "Do the thing",
                        "status": {
                            "name": "In Progress",
                            "statusCategory": {"key": "indeterminate"},
                        },
                        "priority": {"name": "High"},
                        "issuetype": {"name": "Task"},
                    },
                },
            ],
            "total": 1,
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
            sprint_issues_response=issues_data,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--issues"],
            )
        assert result.exit_code == 0
        assert "PROJ-1" in result.output
        assert "Do the thing" in result.output

    def test_full_flag(self):
        board_data = {
            "id": 42,
            "name": "Full Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        sprints_data = {
            "values": [
                {"id": 11, "name": "Current Sprint", "state": "active"},
            ],
            "isLast": True,
        }
        issues_data = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-5",
                    "fields": {
                        "summary": "Full view issue",
                        "status": {"name": "To Do", "statusCategory": {"key": "new"}},
                        "priority": {"name": "Normal"},
                        "issuetype": {"name": "Story"},
                    },
                },
            ],
            "total": 1,
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
            sprint_issues_response=issues_data,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--full"],
            )
        assert result.exit_code == 0
        assert "Full Board" in result.output
        assert "Sprints (1)" in result.output
        assert "Current Sprint" in result.output
        assert "PROJ-5" in result.output
        assert "Full view issue" in result.output

    def test_no_active_sprint_shows_empty_issues(self):
        board_data = {
            "id": 42,
            "name": "Board",
            "type": "scrum",
            "location": {"projectKey": "P", "projectName": "P"},
        }
        sprints_data = {
            "values": [
                {"id": 10, "name": "Old Sprint", "state": "closed"},
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--issues"],
            )
        assert result.exit_code == 0
        assert "No issues in the active sprint" in result.output

    def test_json_no_active_sprint_empty_issues(self):
        board_data = {
            "id": 42,
            "name": "Board",
            "type": "scrum",
            "location": {"projectKey": "P", "projectName": "P"},
        }
        sprints_data = {
            "values": [
                {"id": 10, "name": "Closed Sprint", "state": "closed"},
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "board",
                    "42",
                    "--issues",
                    "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["active_sprint_issues"] == []

    def test_board_without_flags_shows_basic_info(self):
        board_data = {
            "id": 7,
            "name": "Basic Board",
            "type": "kanban",
            "location": {"projectKey": "BAS", "projectName": "Basic"},
        }
        runner = CliRunner()
        with _patch_session(board_get_response=board_data):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "board", "7"])
        assert result.exit_code == 0
        assert "Board #7" in result.output
        assert "Basic Board" in result.output
        assert "kanban" in result.output
        # Without --sprints or --issues, those sections should not appear
        assert "Sprints" not in result.output

    def test_auth_failure_shows_error(self):
        runner = CliRunner()
        with mock.patch(
            _MOCK_SESSION_TARGET,
            side_effect=RuntimeError("Auth failed"),
        ):
            result = runner.invoke(cli, ["--base-url", "https://test.atlassian.net", "board", "42"])
        assert result.exit_code != 0
        assert "Auth failed" in result.output

    def test_view_flag_scrum(self):
        """Default --view on scrum board shows active sprint issues."""
        board_data = {
            "id": 42,
            "name": "View Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        sprints_data = {
            "values": [
                {"id": 11, "name": "Sprint Active", "state": "active"},
            ],
            "isLast": True,
        }
        issues_data = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-1",
                    "fields": {
                        "summary": "Board view task",
                        "status": {
                            "id": "10002",
                            "name": "In Progress",
                            "statusCategory": {"key": "indeterminate"},
                        },
                        "priority": {"name": "High"},
                        "issuetype": {"name": "Task"},
                        "assignee": {"displayName": "Dev One"},
                    },
                },
            ],
            "total": 1,
        }
        config_data = {
            "id": 42,
            "columnConfig": {
                "columns": [
                    {"name": "To Do", "statuses": [{"id": "10001"}]},
                    {"name": "In Progress", "statuses": [{"id": "10002"}]},
                    {"name": "Done", "statuses": [{"id": "10003"}]},
                ],
            },
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
            sprint_issues_response=issues_data,
            board_config_response=config_data,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--view"],
            )
        assert result.exit_code == 0
        assert "Board #42" in result.output
        assert "View Board" in result.output
        assert "Sprint Active" in result.output
        assert "PROJ-1" in result.output
        assert "Board view task" in result.output
        assert "Dev One" in result.output
        assert "To Do" in result.output
        assert "In Progress" in result.output
        assert "Done" in result.output

    def test_view_flag_kanban(self):
        """Default --view on kanban board shows all board issues."""
        board_data = {
            "id": 42,
            "name": "Kanban Board",
            "type": "kanban",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        issues_data = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-1",
                    "fields": {
                        "summary": "Kanban task",
                        "status": {
                            "id": "10002",
                            "name": "In Progress",
                            "statusCategory": {"key": "indeterminate"},
                        },
                        "priority": {"name": "High"},
                        "issuetype": {"name": "Task"},
                        "assignee": {"displayName": "Dev One"},
                    },
                },
            ],
            "total": 1,
        }
        config_data = {
            "id": 42,
            "columnConfig": {
                "columns": [
                    {"name": "To Do", "statuses": [{"id": "10001"}]},
                    {"name": "In Progress", "statuses": [{"id": "10002"}]},
                    {"name": "Done", "statuses": [{"id": "10003"}]},
                ],
            },
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_issues_response=issues_data,
            board_config_response=config_data,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--view"],
            )
        assert result.exit_code == 0
        assert "Board #42" in result.output
        assert "Kanban Board" in result.output
        assert "PROJ-1" in result.output
        assert "Kanban task" in result.output
        assert "Dev One" in result.output
        assert "To Do" in result.output
        assert "In Progress" in result.output
        assert "Done" in result.output

    def test_view_flag_with_sprint_filter(self):
        """--view --sprint N filters issues by that sprint."""
        board_data = {
            "id": 42,
            "name": "View Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        sprints_data = {
            "values": [
                {"id": 11, "name": "Sprint Active", "state": "active"},
            ],
            "isLast": True,
        }
        issues_data = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-1",
                    "fields": {
                        "summary": "Sprint task",
                        "status": {
                            "id": "10002",
                            "name": "In Progress",
                            "statusCategory": {"key": "indeterminate"},
                        },
                        "priority": {"name": "High"},
                        "issuetype": {"name": "Task"},
                        "assignee": {"displayName": "Dev One"},
                    },
                },
            ],
            "total": 1,
        }
        config_data = {
            "id": 42,
            "columnConfig": {
                "columns": [
                    {"name": "To Do", "statuses": [{"id": "10001"}]},
                    {"name": "In Progress", "statuses": [{"id": "10002"}]},
                    {"name": "Done", "statuses": [{"id": "10003"}]},
                ],
            },
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
            sprint_issues_response=issues_data,
            board_config_response=config_data,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "board",
                    "42",
                    "--view",
                    "--sprint",
                    "11",
                ],
            )
        assert result.exit_code == 0
        assert "Board #42" in result.output
        assert "View Board" in result.output
        assert "Sprint Active" in result.output
        assert "PROJ-1" in result.output
        assert "Sprint task" in result.output
        assert "Dev One" in result.output
        assert "To Do" in result.output
        assert "In Progress" in result.output
        assert "Done" in result.output

    def test_view_flag_shows_column_counts(self):
        board_data = {
            "id": 42,
            "name": "Count Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        sprints_data = {
            "values": [
                {"id": 11, "name": "Sprint 1", "state": "active"},
            ],
            "isLast": True,
        }
        issues_data = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-1",
                    "fields": {
                        "summary": "Task A",
                        "status": {"id": "10001", "name": "To Do"},
                        "priority": {"name": "Normal"},
                        "issuetype": {"name": "Task"},
                        "assignee": None,
                    },
                },
                {
                    "id": "2",
                    "key": "PROJ-2",
                    "fields": {
                        "summary": "Task B",
                        "status": {"id": "10001", "name": "To Do"},
                        "priority": {"name": "Normal"},
                        "issuetype": {"name": "Task"},
                        "assignee": None,
                    },
                },
            ],
            "total": 2,
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
            sprint_issues_response=issues_data,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--view"],
            )
        assert result.exit_code == 0
        assert "To Do (2)" in result.output
        assert "2 issues on the board" in result.output

    def test_view_json_output_scrum(self):
        """Default --view --json on scrum board returns active sprint issues."""
        board_data = {
            "id": 42,
            "name": "JSON View Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        sprints_data = {
            "values": [
                {"id": 11, "name": "Sprint 1", "state": "active"},
            ],
            "isLast": True,
        }
        issues_data = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-1",
                    "fields": {
                        "summary": "A task",
                        "status": {"id": "10002", "name": "In Progress"},
                    },
                },
            ],
            "total": 1,
        }
        config_data = {
            "id": 42,
            "columnConfig": {
                "columns": [
                    {"name": "To Do", "statuses": [{"id": "10001"}]},
                    {"name": "In Progress", "statuses": [{"id": "10002"}]},
                ],
            },
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
            sprint_issues_response=issues_data,
            board_config_response=config_data,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "board",
                    "42",
                    "--view",
                    "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "board" in data
        assert "columns" in data
        assert "sprints" in data
        assert "issues" in data
        assert data["board"]["name"] == "JSON View Board"
        assert len(data["columns"]) == 2
        assert len(data["sprints"]) == 1
        assert data["sprints"][0]["name"] == "Sprint 1"
        assert len(data["issues"]) == 1

    def test_view_json_output_kanban(self):
        """Default --view --json on kanban board returns all board issues."""
        board_data = {
            "id": 42,
            "name": "JSON Kanban Board",
            "type": "kanban",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        issues_data = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-1",
                    "fields": {
                        "summary": "A task",
                        "status": {"id": "10002", "name": "In Progress"},
                    },
                },
            ],
            "total": 1,
        }
        config_data = {
            "id": 42,
            "columnConfig": {
                "columns": [
                    {"name": "To Do", "statuses": [{"id": "10001"}]},
                    {"name": "In Progress", "statuses": [{"id": "10002"}]},
                ],
            },
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_issues_response=issues_data,
            board_config_response=config_data,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "board",
                    "42",
                    "--view",
                    "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "board" in data
        assert "columns" in data
        assert "sprints" in data
        assert "issues" in data
        assert data["board"]["name"] == "JSON Kanban Board"
        assert len(data["columns"]) == 2
        assert data["sprints"] == []
        assert len(data["issues"]) == 1

    def test_view_json_output_with_sprint(self):
        """--view --sprint N --json returns sprint-filtered issues."""
        board_data = {
            "id": 42,
            "name": "JSON View Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        sprints_data = {
            "values": [
                {"id": 11, "name": "Sprint 1", "state": "active"},
            ],
            "isLast": True,
        }
        issues_data = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-1",
                    "fields": {
                        "summary": "A task",
                        "status": {"id": "10002", "name": "In Progress"},
                    },
                },
            ],
            "total": 1,
        }
        config_data = {
            "id": 42,
            "columnConfig": {
                "columns": [
                    {"name": "To Do", "statuses": [{"id": "10001"}]},
                    {"name": "In Progress", "statuses": [{"id": "10002"}]},
                ],
            },
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
            sprint_issues_response=issues_data,
            board_config_response=config_data,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "board",
                    "42",
                    "--view",
                    "--sprint",
                    "11",
                    "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "board" in data
        assert "columns" in data
        assert "sprints" in data
        assert "issues" in data
        assert data["board"]["name"] == "JSON View Board"
        assert len(data["columns"]) == 2
        assert len(data["sprints"]) == 1
        assert data["sprints"][0]["name"] == "Sprint 1"
        assert len(data["issues"]) == 1

    def test_view_scrum_no_active_sprint(self):
        """Scrum --view with no active sprint shows 0 issues."""
        board_data = {
            "id": 42,
            "name": "Empty Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        sprints_data = {
            "values": [
                {"id": 10, "name": "Old Sprint", "state": "closed"},
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--view"],
            )
        assert result.exit_code == 0
        assert "Board #42" in result.output
        assert "0 issues on the board" in result.output

    def test_view_scrum_no_active_sprint_json(self):
        """Scrum --view --json with no active sprint returns empty."""
        board_data = {
            "id": 42,
            "name": "Board",
            "type": "scrum",
            "location": {"projectKey": "P", "projectName": "P"},
        }
        sprints_data = {
            "values": [
                {"id": 10, "name": "Closed", "state": "closed"},
            ],
            "isLast": True,
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "board",
                    "42",
                    "--view",
                    "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["sprints"] == []
        assert data["issues"] == []

    def test_view_scrum_multiple_active_sprints(self):
        """Scrum --view with multiple active sprints shows issues from all."""
        board_data = {
            "id": 42,
            "name": "Multi Sprint Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        sprints_data = {
            "values": [
                {"id": 11, "name": "Sprint A", "state": "active"},
                {"id": 12, "name": "Sprint B", "state": "active"},
            ],
            "isLast": True,
        }
        # sprint_issues_response is returned for every sprint/{id}/issue call,
        # but the dedup logic in cli.py prevents duplicate issues.
        issues_data = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-1",
                    "fields": {
                        "summary": "Task in sprint",
                        "status": {"id": "10001", "name": "To Do"},
                        "priority": {"name": "Normal"},
                        "issuetype": {"name": "Task"},
                        "assignee": None,
                    },
                },
            ],
            "total": 1,
        }
        config_data = {
            "id": 42,
            "columnConfig": {
                "columns": [
                    {"name": "To Do", "statuses": [{"id": "10001"}]},
                    {"name": "Done", "statuses": [{"id": "10003"}]},
                ],
            },
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
            sprint_issues_response=issues_data,
            board_config_response=config_data,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--view"],
            )
        assert result.exit_code == 0
        assert "Board #42" in result.output
        assert "Sprint A" in result.output
        assert "Sprint B" in result.output
        assert "PROJ-1" in result.output
        # Same issue returned for both sprints, but deduped to 1
        assert "1 issue on the board" in result.output

    def test_view_scrum_multiple_active_sprints_json(self):
        """Scrum --view --json with multiple active sprints."""
        board_data = {
            "id": 42,
            "name": "Multi Sprint Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        sprints_data = {
            "values": [
                {"id": 11, "name": "Sprint A", "state": "active"},
                {"id": 12, "name": "Sprint B", "state": "active"},
            ],
            "isLast": True,
        }
        issues_data = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-1",
                    "fields": {
                        "summary": "A task",
                        "status": {"id": "10001", "name": "To Do"},
                    },
                },
            ],
            "total": 1,
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
            sprint_issues_response=issues_data,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "board",
                    "42",
                    "--view",
                    "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert len(data["sprints"]) == 2
        assert data["sprints"][0]["name"] == "Sprint A"
        assert data["sprints"][1]["name"] == "Sprint B"
        # Same issue from both sprints, deduped
        assert len(data["issues"]) == 1

    def test_view_kanban_no_issues(self):
        """Kanban --view with no issues on the board."""
        board_data = {
            "id": 42,
            "name": "Empty Kanban",
            "type": "kanban",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_issues_response={"issues": [], "total": 0},
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--view"],
            )
        assert result.exit_code == 0
        assert "Board #42" in result.output
        assert "0 issues on the board" in result.output

    def test_view_empty_config(self):
        board_data = {
            "id": 42,
            "name": "No Config Board",
            "type": "kanban",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        config_data = {"id": 42, "columnConfig": {"columns": []}}
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_issues_response={"issues": [], "total": 0},
            board_config_response=config_data,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--view"],
            )
        assert result.exit_code == 0
        assert "No column configuration available" in result.output

    def test_view_config_failure_shows_empty_columns(self):
        board_data = {
            "id": 42,
            "name": "Board",
            "type": "kanban",
            "location": {"projectKey": "P", "projectName": "P"},
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_issues_response={"issues": [], "total": 0},
            board_config_status=500,
            board_config_response={"errorMessages": ["Error"], "errors": {}},
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--view"],
            )
        assert result.exit_code == 0
        assert "No column configuration available" in result.output

    def test_view_with_unassigned_issues(self):
        board_data = {
            "id": 42,
            "name": "Board",
            "type": "scrum",
            "location": {"projectKey": "PROJ", "projectName": "Project"},
        }
        sprints_data = {
            "values": [
                {"id": 11, "name": "Sprint 1", "state": "active"},
            ],
            "isLast": True,
        }
        issues_data = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-1",
                    "fields": {
                        "summary": "Unassigned task",
                        "status": {"id": "10001", "name": "To Do"},
                        "priority": {"name": "Normal"},
                        "issuetype": {"name": "Task"},
                        "assignee": None,
                    },
                },
            ],
            "total": 1,
        }
        runner = CliRunner()
        with _patch_session(
            board_get_response=board_data,
            board_sprints_response=sprints_data,
            sprint_issues_response=issues_data,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "board", "42", "--view"],
            )
        assert result.exit_code == 0
        assert "Unassigned" in result.output


# ---------------------------------------------------------------------------
# update
# ---------------------------------------------------------------------------


class TestUpdateCommand:
    """Tests for ``acli update TICKET_KEY``."""

    def test_help(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["update", "--help"])
        assert result.exit_code == 0
        assert "Update a Jira ticket" in result.output
        assert "--description" in result.output
        assert "--status" in result.output
        assert "--add-label" in result.output
        assert "--remove-label" in result.output
        assert "--assign" in result.output
        assert "--unassign" in result.output
        assert "--json" in result.output

    def test_no_options_shows_usage_error(self):
        runner = CliRunner()
        with _patch_session():
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "update", "TEST-1"],
            )
        assert result.exit_code != 0
        assert "Nothing to update" in result.output

    def test_assign_and_unassign_conflict(self):
        runner = CliRunner()
        with _patch_session():
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--assign",
                    "Jane",
                    "--unassign",
                ],
            )
        assert result.exit_code != 0
        assert "Cannot use --assign and --unassign together" in result.output

    def test_missing_ticket_key_argument(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["update"])
        assert result.exit_code != 0

    def test_update_description(self):
        runner = CliRunner()
        with _patch_session() as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--description",
                    "New description text",
                ],
            )
        assert result.exit_code == 0
        assert "updated successfully" in result.output
        assert "description updated" in result.output
        # Verify PUT was called
        fake_session = patched.return_value[0]
        fake_session.put.assert_called()
        put_call = fake_session.put.call_args
        assert "/rest/api/3/issue/TEST-1" in put_call[0][0]
        body = put_call[1]["json"]
        assert "fields" in body
        assert "description" in body["fields"]
        assert body["fields"]["description"]["type"] == "doc"
        assert body["fields"]["description"]["version"] == 1

    def test_update_description_multiline(self):
        runner = CliRunner()
        with _patch_session():
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--description",
                    "Line one\nLine two\n\nNew paragraph",
                ],
            )
        assert result.exit_code == 0
        assert "description updated" in result.output

    def test_add_single_label(self):
        runner = CliRunner()
        with _patch_session() as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--add-label",
                    "urgent",
                ],
            )
        assert result.exit_code == 0
        assert "label(s) added: urgent" in result.output
        fake_session = patched.return_value[0]
        put_call = fake_session.put.call_args
        body = put_call[1]["json"]
        assert "update" in body
        assert body["update"]["labels"] == [{"add": "urgent"}]

    def test_add_multiple_labels(self):
        runner = CliRunner()
        with _patch_session() as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--add-label",
                    "urgent",
                    "--add-label",
                    "backend",
                ],
            )
        assert result.exit_code == 0
        assert "label(s) added: urgent, backend" in result.output
        fake_session = patched.return_value[0]
        put_call = fake_session.put.call_args
        body = put_call[1]["json"]
        assert {"add": "urgent"} in body["update"]["labels"]
        assert {"add": "backend"} in body["update"]["labels"]

    def test_remove_label(self):
        runner = CliRunner()
        with _patch_session() as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--remove-label",
                    "stale",
                ],
            )
        assert result.exit_code == 0
        assert "label(s) removed: stale" in result.output
        fake_session = patched.return_value[0]
        put_call = fake_session.put.call_args
        body = put_call[1]["json"]
        assert body["update"]["labels"] == [{"remove": "stale"}]

    def test_add_and_remove_labels_combined(self):
        runner = CliRunner()
        with _patch_session() as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--add-label",
                    "urgent",
                    "--remove-label",
                    "stale",
                ],
            )
        assert result.exit_code == 0
        assert "label(s) added: urgent" in result.output
        assert "label(s) removed: stale" in result.output
        fake_session = patched.return_value[0]
        put_call = fake_session.put.call_args
        body = put_call[1]["json"]
        assert {"add": "urgent"} in body["update"]["labels"]
        assert {"remove": "stale"} in body["update"]["labels"]

    def test_transition_status(self):
        transitions = {
            "transitions": [
                {"id": "11", "name": "To Do"},
                {"id": "21", "name": "In Progress"},
                {"id": "31", "name": "Done"},
            ]
        }
        runner = CliRunner()
        with _patch_session(transitions_response=transitions) as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--status",
                    "In Progress",
                ],
            )
        assert result.exit_code == 0
        assert "status → In Progress" in result.output
        fake_session = patched.return_value[0]
        fake_session.post.assert_called()
        post_call = fake_session.post.call_args
        assert "/transitions" in post_call[0][0]
        body = post_call[1]["json"]
        assert body == {"transition": {"id": "21"}}

    def test_transition_status_case_insensitive(self):
        transitions = {
            "transitions": [
                {"id": "21", "name": "In Progress"},
            ]
        }
        runner = CliRunner()
        with _patch_session(transitions_response=transitions):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--status",
                    "in progress",
                ],
            )
        assert result.exit_code == 0
        assert "status → In Progress" in result.output

    def test_transition_status_not_found(self):
        transitions = {
            "transitions": [
                {"id": "11", "name": "To Do"},
                {"id": "31", "name": "Done"},
            ]
        }
        runner = CliRunner()
        with _patch_session(transitions_response=transitions):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--status",
                    "In Progress",
                ],
            )
        assert result.exit_code == 1
        assert "no transition to 'In Progress' found" in result.output
        assert "Available transitions: To Do, Done" in result.output

    def test_transition_no_transitions_available(self):
        runner = CliRunner()
        with _patch_session(transitions_response={"transitions": []}):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--status",
                    "Done",
                ],
            )
        assert result.exit_code == 1
        assert "Available transitions: (none)" in result.output

    def test_assign_user(self):
        users = [
            {
                "accountId": "user123",
                "displayName": "Jane Doe",
                "emailAddress": "jane@example.com",
            },
        ]
        runner = CliRunner()
        with _patch_session(assignable_users_response=users) as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--assign",
                    "Jane",
                ],
            )
        assert result.exit_code == 0
        assert "assigned to Jane Doe" in result.output
        fake_session = patched.return_value[0]
        # Verify user search was called
        get_calls = fake_session.get.call_args_list
        assignable_call = [c for c in get_calls if "assignable/search" in str(c)]
        assert len(assignable_call) == 1
        # Verify assign PUT was called
        put_calls = fake_session.put.call_args_list
        assign_call = [c for c in put_calls if "/assignee" in str(c)]
        assert len(assign_call) == 1
        body = assign_call[0][1]["json"]
        assert body == {"accountId": "user123"}

    def test_assign_user_not_found(self):
        runner = CliRunner()
        with _patch_session(assignable_users_response=[]):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--assign",
                    "NonexistentUser",
                ],
            )
        assert result.exit_code == 1
        assert "no assignable user found matching 'NonexistentUser'" in result.output

    def test_assign_picks_first_match(self):
        users = [
            {"accountId": "user1", "displayName": "Jane Doe"},
            {"accountId": "user2", "displayName": "Jane Smith"},
        ]
        runner = CliRunner()
        with _patch_session(assignable_users_response=users) as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--assign",
                    "Jane",
                ],
            )
        assert result.exit_code == 0
        assert "assigned to Jane Doe" in result.output
        fake_session = patched.return_value[0]
        put_calls = fake_session.put.call_args_list
        assign_call = [c for c in put_calls if "/assignee" in str(c)]
        body = assign_call[0][1]["json"]
        assert body == {"accountId": "user1"}

    def test_unassign(self):
        runner = CliRunner()
        with _patch_session() as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--unassign",
                ],
            )
        assert result.exit_code == 0
        assert "assignee removed" in result.output
        fake_session = patched.return_value[0]
        put_calls = fake_session.put.call_args_list
        assign_call = [c for c in put_calls if "/assignee" in str(c)]
        assert len(assign_call) == 1
        body = assign_call[0][1]["json"]
        assert body == {"accountId": None}

    def test_ticket_key_uppercased(self):
        runner = CliRunner()
        with _patch_session() as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "test-1",
                    "--unassign",
                ],
            )
        assert result.exit_code == 0
        fake_session = patched.return_value[0]
        put_call = fake_session.put.call_args
        assert "TEST-1" in put_call[0][0]

    def test_json_output_after_update(self):
        issue_data = {
            "id": "1",
            "key": "TEST-1",
            "fields": {
                "summary": "Test issue",
                "description": None,
                "labels": ["urgent"],
                "status": {"name": "In Progress"},
                "assignee": None,
            },
        }
        runner = CliRunner()
        with _patch_session(issue_response=issue_data):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--add-label",
                    "urgent",
                    "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["key"] == "TEST-1"

    def test_combined_description_and_labels(self):
        runner = CliRunner()
        with _patch_session() as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--description",
                    "Updated desc",
                    "--add-label",
                    "urgent",
                ],
            )
        assert result.exit_code == 0
        assert "description updated" in result.output
        assert "label(s) added: urgent" in result.output
        # Both should be in a single PUT call
        fake_session = patched.return_value[0]
        put_call = fake_session.put.call_args
        body = put_call[1]["json"]
        assert "fields" in body
        assert "description" in body["fields"]
        assert "update" in body
        assert "labels" in body["update"]

    def test_combined_all_operations(self):
        transitions = {
            "transitions": [
                {"id": "21", "name": "In Progress"},
            ]
        }
        users = [
            {"accountId": "user1", "displayName": "Jane Doe"},
        ]
        runner = CliRunner()
        with _patch_session(
            transitions_response=transitions,
            assignable_users_response=users,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--description",
                    "New desc",
                    "--status",
                    "In Progress",
                    "--add-label",
                    "urgent",
                    "--assign",
                    "Jane",
                ],
            )
        assert result.exit_code == 0
        assert "description updated" in result.output
        assert "status → In Progress" in result.output
        assert "label(s) added: urgent" in result.output
        assert "assigned to Jane Doe" in result.output

    def test_update_issue_api_failure(self):
        runner = CliRunner()
        with _patch_session(update_issue_status=400):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--description",
                    "will fail",
                ],
            )
        assert result.exit_code == 1
        assert "failed to update description" in result.output

    def test_update_issue_404(self):
        runner = CliRunner()
        with _patch_session(update_issue_status=404):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--description",
                    "will fail",
                ],
            )
        assert result.exit_code == 1
        assert "failed to update description" in result.output

    def test_transition_api_failure(self):
        transitions = {
            "transitions": [
                {"id": "21", "name": "In Progress"},
            ]
        }
        runner = CliRunner()
        with _patch_session(
            transitions_response=transitions,
            transition_status=400,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--status",
                    "In Progress",
                ],
            )
        assert result.exit_code == 1
        assert "failed to transition" in result.output

    def test_assign_api_failure(self):
        users = [
            {"accountId": "user1", "displayName": "Jane Doe"},
        ]
        runner = CliRunner()
        with _patch_session(
            assignable_users_response=users,
            assign_status=400,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--assign",
                    "Jane",
                ],
            )
        assert result.exit_code == 1
        assert "failed to assign" in result.output

    def test_unassign_api_failure(self):
        runner = CliRunner()
        with _patch_session(assign_status=400):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--unassign",
                ],
            )
        assert result.exit_code == 1
        assert "failed to unassign" in result.output

    def test_label_update_failure_reports_error(self):
        runner = CliRunner()
        with _patch_session(update_issue_status=400):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--add-label",
                    "urgent",
                    "--remove-label",
                    "stale",
                ],
            )
        assert result.exit_code == 1
        assert "failed to update labels" in result.output

    def test_partial_success_still_reports_errors(self):
        """Description succeeds but transition fails."""
        transitions = {
            "transitions": [
                {"id": "21", "name": "In Progress"},
            ]
        }
        runner = CliRunner()
        with _patch_session(
            transitions_response=transitions,
            transition_status=400,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--description",
                    "New desc",
                    "--status",
                    "In Progress",
                ],
            )
        # Description should succeed
        assert "description updated" in result.output
        # Transition should fail
        assert "failed to transition" in result.output
        assert result.exit_code == 1

    def test_auth_failure_shows_error(self):
        runner = CliRunner()
        with mock.patch(
            _MOCK_SESSION_TARGET,
            side_effect=ValueError("No cookies"),
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url",
                    "https://test.atlassian.net",
                    "update",
                    "TEST-1",
                    "--description",
                    "test",
                ],
            )
        assert result.exit_code != 0
        assert "No cookies" in result.output


# ---------------------------------------------------------------------------
# clone
# ---------------------------------------------------------------------------

# Reusable source-issue dict for clone tests.
_CLONE_SOURCE_ISSUE: dict[str, Any] = {
    "id": "9999",
    "key": "PROJ-42",
    "fields": {
        "summary": "Original summary",
        "project": {"key": "PROJ", "name": "My Project"},
        "issuetype": {"name": "Task", "id": "10001"},
        "priority": {"name": "Medium", "id": "3"},
        "status": {"name": "To Do"},
        "labels": ["backend", "urgent"],
        "components": [{"id": "100", "name": "Backend"}],
        "fixVersions": [{"id": "200", "name": "v1.0"}],
        "assignee": {"accountId": "u123", "displayName": "Alice"},
        "description": {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Original description."}],
                },
            ],
        },
        "reporter": {"displayName": "Bob", "accountId": "u456"},
        "created": "2026-01-10T09:00:00.000+0100",
        "updated": "2026-02-20T14:00:00.000+0100",
        "comment": {"comments": []},
        "parent": None,
        "subtasks": [],
        "issuelinks": [],
        "resolution": None,
    },
}

_CLONE_CREATED_ISSUE: dict[str, Any] = {
    "id": "50001",
    "key": "PROJ-100",
    "self": "https://test.atlassian.net/rest/api/3/issue/50001",
}


class TestCloneCommand:

    def test_help(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["clone", "--help"])
        assert result.exit_code == 0
        assert "Clone a Jira ticket" in result.output
        assert "--summary" in result.output
        assert "--project" in result.output
        assert "--no-link" in result.output
        assert "--json" in result.output

    def test_basic_clone(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_response=_CLONE_CREATED_ISSUE,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "clone", "PROJ-42"],
            )
        assert result.exit_code == 0
        assert "PROJ-42" in result.output
        assert "PROJ-100" in result.output
        assert "(linked)" in result.output

    def test_ticket_key_uppercased(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_response=_CLONE_CREATED_ISSUE,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "clone", "proj-42"],
            )
        assert result.exit_code == 0
        assert "PROJ-42" in result.output

    def test_summary_override(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_response=_CLONE_CREATED_ISSUE,
        ) as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url", "https://test.atlassian.net",
                    "clone", "PROJ-42",
                    "--summary", "My custom summary",
                ],
            )
        assert result.exit_code == 0
        # Verify the create call used the custom summary.
        fake_session = patched.return_value[0]
        create_call = fake_session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["summary"] == "My custom summary"

    def test_default_summary_format(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_response=_CLONE_CREATED_ISSUE,
        ) as patched:
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "clone", "PROJ-42"],
            )
        assert result.exit_code == 0
        fake_session = patched.return_value[0]
        create_call = fake_session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["summary"] == "Clone of PROJ-42: Original summary"

    def test_target_project_override(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_response={"id": "1", "key": "OTHER-1"},
        ) as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url", "https://test.atlassian.net",
                    "clone", "PROJ-42",
                    "--project", "OTHER",
                ],
            )
        assert result.exit_code == 0
        fake_session = patched.return_value[0]
        create_call = fake_session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["project"] == {"key": "OTHER"}

    def test_no_link_flag(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_response=_CLONE_CREATED_ISSUE,
        ) as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url", "https://test.atlassian.net",
                    "clone", "PROJ-42",
                    "--no-link",
                ],
            )
        assert result.exit_code == 0
        assert "(linked)" not in result.output
        # Only one POST (create issue), no link POST.
        fake_session = patched.return_value[0]
        assert fake_session.post.call_count == 1

    def test_with_link_makes_two_posts(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_response=_CLONE_CREATED_ISSUE,
        ) as patched:
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "clone", "PROJ-42"],
            )
        assert result.exit_code == 0
        fake_session = patched.return_value[0]
        # Two POST calls: create issue + create link.
        assert fake_session.post.call_count == 2

    def test_json_output(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_response=_CLONE_CREATED_ISSUE,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url", "https://test.atlassian.net",
                    "clone", "PROJ-42",
                    "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["key"] == "PROJ-100"
        assert data["id"] == "50001"

    def test_source_not_found(self):
        runner = CliRunner()
        with _patch_session(issue_status=404):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "clone", "BAD-1"],
            )
        assert result.exit_code == 1

    def test_create_failure(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_status=400,
            create_issue_response={"errorMessages": ["Bad request"], "errors": {}},
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "clone", "PROJ-42"],
            )
        assert result.exit_code == 1

    def test_link_failure_still_succeeds(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_response=_CLONE_CREATED_ISSUE,
            create_issue_link_status=400,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "clone", "PROJ-42"],
            )
        # Clone itself succeeds even if linking fails.
        assert result.exit_code == 0
        assert "PROJ-100" in result.output

    def test_missing_ticket_key_argument(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["clone"])
        assert result.exit_code != 0

    def test_browse_url_in_output(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_response=_CLONE_CREATED_ISSUE,
        ):
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "clone", "PROJ-42"],
            )
        assert result.exit_code == 0
        assert "https://test.atlassian.net/browse/PROJ-100" in result.output

    def test_copies_fields_to_create_call(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_response=_CLONE_CREATED_ISSUE,
        ) as patched:
            result = runner.invoke(
                cli,
                ["--base-url", "https://test.atlassian.net", "clone", "PROJ-42"],
            )
        assert result.exit_code == 0
        fake_session = patched.return_value[0]
        create_call = fake_session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["project"] == {"key": "PROJ"}
        assert sent_fields["issuetype"] == {"id": "10001"}
        assert sent_fields["priority"] == {"id": "3"}
        assert sent_fields["labels"] == ["backend", "urgent"]
        assert sent_fields["components"] == [{"id": "100"}]
        assert sent_fields["fixVersions"] == [{"id": "200"}]
        assert sent_fields["assignee"] == {"accountId": "u123"}
        assert sent_fields["description"] == _CLONE_SOURCE_ISSUE["fields"]["description"]

    def test_auth_failure_shows_error(self):
        runner = CliRunner()
        with mock.patch(
            _MOCK_SESSION_TARGET,
            side_effect=ValueError("No cookies"),
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url", "https://test.atlassian.net",
                    "clone", "PROJ-42",
                ],
            )
        assert result.exit_code != 0
        assert "No cookies" in result.output

    def test_json_output_with_no_link(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_response=_CLONE_CREATED_ISSUE,
        ):
            result = runner.invoke(
                cli,
                [
                    "--base-url", "https://test.atlassian.net",
                    "clone", "PROJ-42",
                    "--no-link", "--json",
                ],
            )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["key"] == "PROJ-100"

    def test_combined_summary_and_project(self):
        runner = CliRunner()
        with _patch_session(
            issue_response=_CLONE_SOURCE_ISSUE,
            create_issue_response={"id": "1", "key": "OTHER-50"},
        ) as patched:
            result = runner.invoke(
                cli,
                [
                    "--base-url", "https://test.atlassian.net",
                    "clone", "PROJ-42",
                    "--summary", "Custom",
                    "--project", "OTHER",
                ],
            )
        assert result.exit_code == 0
        assert "OTHER-50" in result.output
        fake_session = patched.return_value[0]
        create_call = fake_session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["summary"] == "Custom"
        assert sent_fields["project"] == {"key": "OTHER"}
