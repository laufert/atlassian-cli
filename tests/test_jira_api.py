"""Tests for :mod:`atlassian_cli.jira.api`."""

from __future__ import annotations

import json
from typing import Any
from unittest import mock

import requests

from atlassian_cli.jira.api import (
    DEFAULT_JQL,
    DETAIL_FIELDS,
    LIST_FIELDS,
    _print_api_error,
    jira_assign_issue,
    jira_clone_issue,
    jira_create_issue,
    jira_create_issue_link,
    jira_get_issue,
    jira_get_remote_links,
    jira_get_transitions,
    jira_search,
    jira_search_assignable_users,
    jira_transition_issue,
    jira_update_issue,
)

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


BASE = "https://mycompany.atlassian.net"


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------


class TestConstants:
    """Verify the module-level constants are sensible."""

    def test_default_jql_mentions_current_user(self):
        assert "currentUser()" in DEFAULT_JQL

    def test_default_jql_filters_unresolved(self):
        assert "Unresolved" in DEFAULT_JQL

    def test_list_fields_includes_summary(self):
        assert "summary" in LIST_FIELDS

    def test_list_fields_includes_status(self):
        assert "status" in LIST_FIELDS

    def test_detail_fields_includes_description(self):
        assert "description" in DETAIL_FIELDS

    def test_detail_fields_includes_comment(self):
        assert "comment" in DETAIL_FIELDS

    def test_detail_fields_includes_attachment(self):
        assert "attachment" in DETAIL_FIELDS

    def test_detail_fields_is_superset_of_list_fields(self):
        list_set = set(LIST_FIELDS.split(","))
        detail_set = set(DETAIL_FIELDS.split(","))
        assert list_set.issubset(detail_set)


# ---------------------------------------------------------------------------
# jira_search — single-page results
# ---------------------------------------------------------------------------


class TestJiraSearchSinglePage:
    """Tests for ``jira_search`` when results fit in a single page."""

    def test_returns_issues(self):
        payload = {
            "issues": [
                {"id": "1", "key": "TEST-1", "fields": {"summary": "First"}},
                {"id": "2", "key": "TEST-2", "fields": {"summary": "Second"}},
            ],
            "isLast": True,
        }
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        issues = jira_search(session, BASE, jql="assignee = currentUser()")
        assert len(issues) == 2
        assert issues[0]["key"] == "TEST-1"
        assert issues[1]["key"] == "TEST-2"

    def test_calls_correct_endpoint(self):
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        jira_search(session, BASE, jql="project = X")

        session.get.assert_called_once()
        call_args = session.get.call_args
        assert call_args[0][0] == f"{BASE}/rest/api/3/search/jql"

    def test_passes_jql_and_fields(self):
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        jira_search(session, BASE, jql="status = Done", fields="summary,status")

        params = session.get.call_args[1]["params"]
        assert params["jql"] == "status = Done"
        assert params["fields"] == "summary,status"

    def test_default_jql_used(self):
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        jira_search(session, BASE)

        params = session.get.call_args[1]["params"]
        assert params["jql"] == DEFAULT_JQL

    def test_default_fields_used(self):
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        jira_search(session, BASE)

        params = session.get.call_args[1]["params"]
        assert params["fields"] == LIST_FIELDS

    def test_max_results_respected(self):
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        jira_search(session, BASE, max_results=10)

        params = session.get.call_args[1]["params"]
        assert params["maxResults"] == 10

    def test_max_results_capped_at_50(self):
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        jira_search(session, BASE, max_results=200)

        params = session.get.call_args[1]["params"]
        assert params["maxResults"] == 50

    def test_empty_results(self):
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        issues = jira_search(session, BASE)
        assert issues == []

    def test_timeout_set(self):
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        jira_search(session, BASE)

        assert session.get.call_args[1]["timeout"] == 30

    def test_is_last_true_stops_pagination(self):
        payload = {
            "issues": [{"id": "1", "key": "T-1", "fields": {}}],
            "isLast": True,
            "nextPageToken": "should-not-be-used",
        }
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        issues = jira_search(session, BASE)
        assert len(issues) == 1
        session.get.assert_called_once()

    def test_missing_is_last_defaults_to_true(self):
        """When ``isLast`` is absent from the response, treat it as True."""
        payload = {
            "issues": [{"id": "1", "key": "T-1", "fields": {}}],
        }
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        issues = jira_search(session, BASE)
        assert len(issues) == 1
        session.get.assert_called_once()

    def test_missing_next_page_token_stops(self):
        payload = {
            "issues": [{"id": "1", "key": "T-1", "fields": {}}],
            "isLast": False,
            # No nextPageToken
        }
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        issues = jira_search(session, BASE)
        assert len(issues) == 1
        session.get.assert_called_once()


# ---------------------------------------------------------------------------
# jira_search — paginated results
# ---------------------------------------------------------------------------


class TestJiraSearchPagination:
    """Tests for ``jira_search`` when results span multiple pages."""

    def test_two_pages(self):
        page1 = {
            "issues": [
                {"id": "1", "key": "T-1", "fields": {"summary": "Page 1a"}},
                {"id": "2", "key": "T-2", "fields": {"summary": "Page 1b"}},
            ],
            "isLast": False,
            "nextPageToken": "token-page2",
        }
        page2 = {
            "issues": [
                {"id": "3", "key": "T-3", "fields": {"summary": "Page 2a"}},
            ],
            "isLast": True,
        }

        session = mock.MagicMock(spec=requests.Session)
        session.get.side_effect = [
            _mock_response(json_data=page1),
            _mock_response(json_data=page2),
        ]

        issues = jira_search(session, BASE, max_results=50)
        assert len(issues) == 3
        assert issues[0]["key"] == "T-1"
        assert issues[1]["key"] == "T-2"
        assert issues[2]["key"] == "T-3"

        # Second call should include the nextPageToken
        second_call_params = session.get.call_args_list[1][1]["params"]
        assert second_call_params["nextPageToken"] == "token-page2"

    def test_first_call_has_no_page_token(self):
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        jira_search(session, BASE)

        params = session.get.call_args[1]["params"]
        assert "nextPageToken" not in params

    def test_stops_when_max_results_reached(self):
        page1 = {
            "issues": [
                {"id": "1", "key": "T-1", "fields": {}},
                {"id": "2", "key": "T-2", "fields": {}},
                {"id": "3", "key": "T-3", "fields": {}},
            ],
            "isLast": False,
            "nextPageToken": "token-page2",
        }

        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=page1)

        issues = jira_search(session, BASE, max_results=3)
        assert len(issues) == 3
        # Should not request a second page since max_results already met
        session.get.assert_called_once()

    def test_max_results_limits_page_size(self):
        """When remaining quota is less than 50, page size should shrink."""
        page1 = {
            "issues": [{"id": str(i), "key": f"T-{i}", "fields": {}} for i in range(3)],
            "isLast": False,
            "nextPageToken": "tok2",
        }
        page2 = {
            "issues": [{"id": "99", "key": "T-99", "fields": {}}],
            "isLast": True,
        }

        session = mock.MagicMock(spec=requests.Session)
        session.get.side_effect = [
            _mock_response(json_data=page1),
            _mock_response(json_data=page2),
        ]

        jira_search(session, BASE, max_results=5)

        # First call: min(5 - 0, 50) = 5
        first_params = session.get.call_args_list[0][1]["params"]
        assert first_params["maxResults"] == 5

        # Second call: min(5 - 3, 50) = 2
        second_params = session.get.call_args_list[1][1]["params"]
        assert second_params["maxResults"] == 2

    def test_three_pages(self):
        pages = [
            {
                "issues": [{"id": "1", "key": "T-1", "fields": {}}],
                "isLast": False,
                "nextPageToken": "tok2",
            },
            {
                "issues": [{"id": "2", "key": "T-2", "fields": {}}],
                "isLast": False,
                "nextPageToken": "tok3",
            },
            {
                "issues": [{"id": "3", "key": "T-3", "fields": {}}],
                "isLast": True,
            },
        ]

        session = mock.MagicMock(spec=requests.Session)
        session.get.side_effect = [_mock_response(json_data=p) for p in pages]

        issues = jira_search(session, BASE, max_results=50)
        assert len(issues) == 3
        assert session.get.call_count == 3


# ---------------------------------------------------------------------------
# jira_search — error handling
# ---------------------------------------------------------------------------


class TestJiraSearchErrors:
    """Tests for error handling in ``jira_search``."""

    def test_non_200_returns_empty_and_prints_error(self, capsys):
        error_payload = {
            "errorMessages": ["JQL parse error at position 0"],
            "errors": {},
        }
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(status_code=400, json_data=error_payload)

        issues = jira_search(session, BASE, jql="invalid jql !!!")
        assert issues == []

        captured = capsys.readouterr()
        assert "400" in captured.err
        assert "JQL parse error" in captured.err

    def test_401_unauthorized(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            status_code=401,
            json_data={"errorMessages": ["Unauthorized"], "errors": {}},
        )

        issues = jira_search(session, BASE)
        assert issues == []

        captured = capsys.readouterr()
        assert "401" in captured.err

    def test_500_server_error(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            status_code=500,
            json_data={"errorMessages": ["Internal error"], "errors": {}},
        )

        issues = jira_search(session, BASE)
        assert issues == []

    def test_error_on_second_page_returns_partial(self, capsys):
        page1 = {
            "issues": [{"id": "1", "key": "T-1", "fields": {}}],
            "isLast": False,
            "nextPageToken": "tok2",
        }

        session = mock.MagicMock(spec=requests.Session)
        session.get.side_effect = [
            _mock_response(json_data=page1),
            _mock_response(
                status_code=500,
                json_data={"errorMessages": ["Server error"], "errors": {}},
            ),
        ]

        issues = jira_search(session, BASE, max_results=50)
        # Should return the first page's results
        assert len(issues) == 1
        assert issues[0]["key"] == "T-1"

    def test_error_response_with_field_errors(self, capsys):
        error_payload = {
            "errorMessages": [],
            "errors": {"jql": "Field 'foo' does not exist"},
        }
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(status_code=400, json_data=error_payload)

        jira_search(session, BASE)

        captured = capsys.readouterr()
        assert "foo" in captured.err

    def test_error_with_non_json_body(self, capsys):
        resp = mock.MagicMock(spec=requests.Response)
        resp.status_code = 502
        resp.text = "<html>Bad Gateway</html>"
        resp.json.side_effect = ValueError("No JSON")

        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = resp

        issues = jira_search(session, BASE)
        assert issues == []

        captured = capsys.readouterr()
        assert "502" in captured.err
        assert "Bad Gateway" in captured.err

    def test_empty_issues_key_in_response(self):
        """Response has ``issues`` as an empty list — not an error."""
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        issues = jira_search(session, BASE)
        assert issues == []

    def test_missing_issues_key_in_response(self):
        """Response is 200 but missing the ``issues`` key entirely."""
        payload = {"isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        issues = jira_search(session, BASE)
        assert issues == []


# ---------------------------------------------------------------------------
# jira_get_issue — success
# ---------------------------------------------------------------------------


class TestJiraGetIssueSuccess:
    """Tests for ``jira_get_issue`` on successful responses."""

    def test_returns_issue_dict(self):
        issue_data = {
            "id": "12345",
            "key": "TEST-42",
            "fields": {
                "summary": "Fix the bug",
                "status": {"name": "In Progress"},
            },
        }
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=issue_data)

        result = jira_get_issue(session, BASE, "TEST-42")
        assert result is not None
        assert result["key"] == "TEST-42"
        assert result["fields"]["summary"] == "Fix the bug"

    def test_calls_correct_endpoint(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data={"id": "1", "key": "X-1", "fields": {}})

        jira_get_issue(session, BASE, "X-1")

        call_url = session.get.call_args[0][0]
        assert call_url == f"{BASE}/rest/api/3/issue/X-1"

    def test_passes_fields_param(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data={"id": "1", "key": "X-1", "fields": {}})

        jira_get_issue(session, BASE, "X-1", fields="summary,status")

        params = session.get.call_args[1]["params"]
        assert params["fields"] == "summary,status"

    def test_default_fields(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data={"id": "1", "key": "X-1", "fields": {}})

        jira_get_issue(session, BASE, "X-1")

        params = session.get.call_args[1]["params"]
        assert params["fields"] == DETAIL_FIELDS

    def test_timeout_set(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data={"id": "1", "key": "X-1", "fields": {}})

        jira_get_issue(session, BASE, "X-1")

        assert session.get.call_args[1]["timeout"] == 30

    def test_returns_full_fields(self):
        issue_data = {
            "id": "99",
            "key": "PROJ-99",
            "fields": {
                "summary": "Summary text",
                "status": {"name": "To Do", "statusCategory": {"key": "new"}},
                "priority": {"name": "High"},
                "issuetype": {"name": "Bug"},
                "assignee": {"displayName": "Dev User"},
                "reporter": {"displayName": "PM User"},
                "created": "2026-01-01T00:00:00.000+0000",
                "updated": "2026-02-01T00:00:00.000+0000",
                "description": {"type": "doc", "content": []},
                "comment": {"comments": []},
                "labels": ["backend", "urgent"],
                "project": {"key": "PROJ", "name": "My Project"},
            },
        }
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=issue_data)

        result = jira_get_issue(session, BASE, "PROJ-99")
        assert result is not None
        assert result["fields"]["labels"] == ["backend", "urgent"]
        assert result["fields"]["assignee"]["displayName"] == "Dev User"


# ---------------------------------------------------------------------------
# jira_get_issue — error handling
# ---------------------------------------------------------------------------


class TestJiraGetIssueErrors:
    """Tests for ``jira_get_issue`` error handling."""

    def test_404_returns_none(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            status_code=404,
            json_data={"errorMessages": ["Issue Does Not Exist"], "errors": {}},
        )

        result = jira_get_issue(session, BASE, "NOPE-999")
        assert result is None

        captured = capsys.readouterr()
        assert "NOPE-999" in captured.err
        assert "not found" in captured.err

    def test_401_returns_none(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            status_code=401,
            json_data={"errorMessages": ["Unauthorized"], "errors": {}},
        )

        result = jira_get_issue(session, BASE, "SECRET-1")
        assert result is None

        captured = capsys.readouterr()
        assert "401" in captured.err

    def test_403_returns_none(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            status_code=403,
            json_data={"errorMessages": ["Forbidden"], "errors": {}},
        )

        result = jira_get_issue(session, BASE, "PRIV-1")
        assert result is None

    def test_500_returns_none(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            status_code=500,
            json_data={"errorMessages": ["Internal Server Error"], "errors": {}},
        )

        result = jira_get_issue(session, BASE, "CRASH-1")
        assert result is None

        captured = capsys.readouterr()
        assert "500" in captured.err

    def test_non_json_error_body(self, capsys):
        resp = mock.MagicMock(spec=requests.Response)
        resp.status_code = 502
        resp.text = "Bad Gateway Nginx"
        resp.json.side_effect = ValueError("not json")

        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = resp

        result = jira_get_issue(session, BASE, "ERR-1")
        assert result is None

        captured = capsys.readouterr()
        assert "502" in captured.err
        assert "Bad Gateway" in captured.err

    def test_404_error_message_includes_issue_key(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            status_code=404,
            json_data={"errorMessages": ["Issue Does Not Exist"], "errors": {}},
        )

        jira_get_issue(session, BASE, "MISSING-42")

        captured = capsys.readouterr()
        assert "MISSING-42" in captured.err


# ---------------------------------------------------------------------------
# _print_api_error
# ---------------------------------------------------------------------------


class TestPrintApiError:
    """Tests for the internal ``_print_api_error`` helper."""

    def test_prints_status_code(self, capsys):
        resp = _mock_response(
            status_code=400,
            json_data={"errorMessages": [], "errors": {}},
        )
        _print_api_error("TestContext", resp)

        captured = capsys.readouterr()
        assert "400" in captured.err
        assert "TestContext" in captured.err

    def test_prints_error_messages(self, capsys):
        resp = _mock_response(
            status_code=400,
            json_data={
                "errorMessages": ["First error", "Second error"],
                "errors": {},
            },
        )
        _print_api_error("Ctx", resp)

        captured = capsys.readouterr()
        assert "First error" in captured.err
        assert "Second error" in captured.err

    def test_prints_field_errors(self, capsys):
        resp = _mock_response(
            status_code=400,
            json_data={
                "errorMessages": [],
                "errors": {"summary": "Summary is required"},
            },
        )
        _print_api_error("Ctx", resp)

        captured = capsys.readouterr()
        assert "summary" in captured.err
        assert "Summary is required" in captured.err

    def test_prints_both_message_types(self, capsys):
        resp = _mock_response(
            status_code=422,
            json_data={
                "errorMessages": ["General error"],
                "errors": {"field1": "Field error"},
            },
        )
        _print_api_error("Ctx", resp)

        captured = capsys.readouterr()
        assert "General error" in captured.err
        assert "field1" in captured.err

    def test_non_json_response_falls_back_to_text(self, capsys):
        resp = mock.MagicMock(spec=requests.Response)
        resp.status_code = 503
        resp.text = "Service Unavailable - please retry"
        resp.json.side_effect = ValueError("not JSON")

        _print_api_error("Fallback", resp)

        captured = capsys.readouterr()
        assert "503" in captured.err
        assert "Service Unavailable" in captured.err

    def test_truncates_long_text_response(self, capsys):
        resp = mock.MagicMock(spec=requests.Response)
        resp.status_code = 500
        resp.text = "X" * 500
        resp.json.side_effect = ValueError("not JSON")

        _print_api_error("Long", resp)

        captured = capsys.readouterr()
        # Should only print first 300 characters
        error_line = next(line for line in captured.err.split("\n") if "X" in line)
        # Count the Xs in the output — should be at most 300
        x_count = error_line.count("X")
        assert x_count <= 300

    def test_context_appears_in_output(self, capsys):
        resp = _mock_response(
            status_code=418,
            json_data={"errorMessages": ["I'm a teapot"], "errors": {}},
        )
        _print_api_error("TeapotCheck", resp)

        captured = capsys.readouterr()
        assert "TeapotCheck" in captured.err

    def test_empty_error_messages_and_errors(self, capsys):
        resp = _mock_response(
            status_code=400,
            json_data={"errorMessages": [], "errors": {}},
        )
        _print_api_error("Empty", resp)

        captured = capsys.readouterr()
        assert "400" in captured.err


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Various edge cases and boundary conditions."""

    def test_jira_search_with_zero_max_results(self):
        """max_results=0 should request 0 items and return nothing."""
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        issues = jira_search(session, BASE, max_results=0)
        assert issues == []

    def test_jira_search_with_max_results_one(self):
        payload = {
            "issues": [{"id": "1", "key": "T-1", "fields": {}}],
            "isLast": True,
        }
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        issues = jira_search(session, BASE, max_results=1)
        assert len(issues) == 1

        params = session.get.call_args[1]["params"]
        assert params["maxResults"] == 1

    def test_jira_search_preserves_issue_structure(self):
        """The returned dicts should be the exact objects from the API."""
        original = {
            "id": "42",
            "key": "Z-42",
            "fields": {
                "summary": "Preserve me",
                "nested": {"deep": {"value": True}},
            },
            "expand": "renderedFields",
        }
        payload = {"issues": [original], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        issues = jira_search(session, BASE)
        assert issues[0]["fields"]["nested"]["deep"]["value"] is True
        assert issues[0]["expand"] == "renderedFields"

    def test_jira_get_issue_preserves_structure(self):
        original = {
            "id": "7",
            "key": "FULL-7",
            "fields": {
                "summary": "Full details",
                "comment": {
                    "comments": [
                        {"id": "c1", "body": {"type": "doc"}},
                    ],
                },
            },
        }
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=original)

        result = jira_get_issue(session, BASE, "FULL-7")
        assert result is not None
        assert result["fields"]["comment"]["comments"][0]["id"] == "c1"

    def test_jira_search_with_special_characters_in_jql(self):
        """JQL with special characters should be passed through as-is."""
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        jql = 'summary ~ "hello world" AND labels in ("foo-bar", "baz/qux")'
        jira_search(session, BASE, jql=jql)

        params = session.get.call_args[1]["params"]
        assert params["jql"] == jql

    def test_jira_search_custom_fields(self):
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        jira_search(session, BASE, fields="customfield_10001,summary")

        params = session.get.call_args[1]["params"]
        assert params["fields"] == "customfield_10001,summary"

    def test_jira_get_issue_custom_fields(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data={"id": "1", "key": "C-1", "fields": {}})

        jira_get_issue(session, BASE, "C-1", fields="customfield_10001")

        params = session.get.call_args[1]["params"]
        assert params["fields"] == "customfield_10001"

    def test_base_url_with_trailing_slash(self):
        """Trailing slash on base_url should not cause double slashes."""
        payload = {"issues": [], "isLast": True}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        # Note: the function does NOT strip trailing slashes — callers
        # are expected to pass a clean URL.  We just verify it doesn't crash.
        jira_search(session, BASE + "/", jql="project = X")
        call_url = session.get.call_args[0][0]
        assert "/rest/api/3/search/jql" in call_url

    def test_jira_get_issue_case_preserved(self):
        """Issue key should be passed as-is (caller uppercases)."""
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            json_data={"id": "1", "key": "lower-1", "fields": {}}
        )

        jira_get_issue(session, BASE, "lower-1")

        call_url = session.get.call_args[0][0]
        assert call_url.endswith("/lower-1")


# ---------------------------------------------------------------------------
# jira_update_issue
# ---------------------------------------------------------------------------


class TestJiraUpdateIssueSuccess:
    """Tests for ``jira_update_issue`` — successful updates."""

    def test_returns_true_on_204(self):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(204)

        result = jira_update_issue(session, BASE, "TEST-1", fields={"summary": "New title"})
        assert result is True

    def test_calls_correct_endpoint(self):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(204)

        jira_update_issue(session, BASE, "PROJ-42", fields={"summary": "X"})

        session.put.assert_called_once()
        call_url = session.put.call_args[0][0]
        assert call_url == f"{BASE}/rest/api/3/issue/PROJ-42"

    def test_sends_fields_payload(self):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(204)

        jira_update_issue(session, BASE, "T-1", fields={"summary": "Hello"})

        body = session.put.call_args[1]["json"]
        assert body == {"fields": {"summary": "Hello"}}

    def test_sends_update_payload(self):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(204)

        jira_update_issue(session, BASE, "T-1", update={"labels": [{"add": "urgent"}]})

        body = session.put.call_args[1]["json"]
        assert body == {"update": {"labels": [{"add": "urgent"}]}}

    def test_sends_both_fields_and_update(self):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(204)

        jira_update_issue(
            session,
            BASE,
            "T-1",
            fields={"summary": "X"},
            update={"labels": [{"add": "y"}]},
        )

        body = session.put.call_args[1]["json"]
        assert body == {
            "fields": {"summary": "X"},
            "update": {"labels": [{"add": "y"}]},
        }

    def test_empty_body_returns_true_without_request(self):
        session = mock.MagicMock(spec=requests.Session)

        result = jira_update_issue(session, BASE, "T-1")
        assert result is True
        session.put.assert_not_called()

    def test_timeout_set(self):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(204)

        jira_update_issue(session, BASE, "T-1", fields={"summary": "X"})

        assert session.put.call_args[1]["timeout"] == 30


class TestJiraUpdateIssueErrors:
    """Tests for ``jira_update_issue`` — error handling."""

    def test_404_returns_false(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(
            404, {"errorMessages": ["Not found"], "errors": {}}
        )

        result = jira_update_issue(session, BASE, "T-1", fields={"summary": "X"})
        assert result is False
        captured = capsys.readouterr()
        assert "not found" in captured.err.lower()

    def test_400_returns_false(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(
            400, {"errorMessages": ["Bad request"], "errors": {"summary": "too long"}}
        )

        result = jira_update_issue(session, BASE, "T-1", fields={"summary": "X"})
        assert result is False
        captured = capsys.readouterr()
        assert "400" in captured.err

    def test_500_returns_false(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(
            500, {"errorMessages": ["Server error"], "errors": {}}
        )

        result = jira_update_issue(session, BASE, "T-1", fields={"summary": "X"})
        assert result is False

    def test_error_message_includes_issue_key(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(404, {"errorMessages": [], "errors": {}})

        jira_update_issue(session, BASE, "PROJ-99", fields={"summary": "X"})

        captured = capsys.readouterr()
        assert "PROJ-99" in captured.err


# ---------------------------------------------------------------------------
# jira_get_transitions
# ---------------------------------------------------------------------------


class TestJiraGetTransitions:
    """Tests for ``jira_get_transitions``."""

    def test_returns_transitions_list(self):
        payload = {
            "transitions": [
                {"id": "11", "name": "To Do"},
                {"id": "21", "name": "In Progress"},
                {"id": "31", "name": "Done"},
            ]
        }
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        result = jira_get_transitions(session, BASE, "TEST-1")
        assert len(result) == 3
        assert result[0]["id"] == "11"
        assert result[1]["name"] == "In Progress"
        assert result[2]["name"] == "Done"

    def test_calls_correct_endpoint(self):
        payload = {"transitions": []}
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=payload)

        jira_get_transitions(session, BASE, "PROJ-42")

        call_url = session.get.call_args[0][0]
        assert call_url == f"{BASE}/rest/api/3/issue/PROJ-42/transitions"

    def test_timeout_set(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data={"transitions": []})

        jira_get_transitions(session, BASE, "T-1")

        assert session.get.call_args[1]["timeout"] == 30

    def test_empty_transitions(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data={"transitions": []})

        result = jira_get_transitions(session, BASE, "T-1")
        assert result == []

    def test_error_returns_empty_list(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            404, {"errorMessages": ["Not found"], "errors": {}}
        )

        result = jira_get_transitions(session, BASE, "T-1")
        assert result == []
        captured = capsys.readouterr()
        assert "404" in captured.err

    def test_500_returns_empty_list(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            500, {"errorMessages": ["Server error"], "errors": {}}
        )

        result = jira_get_transitions(session, BASE, "T-1")
        assert result == []


# ---------------------------------------------------------------------------
# jira_transition_issue
# ---------------------------------------------------------------------------


class TestJiraTransitionIssue:
    """Tests for ``jira_transition_issue``."""

    def test_returns_true_on_204(self):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(204)

        result = jira_transition_issue(session, BASE, "TEST-1", "21")
        assert result is True

    def test_calls_correct_endpoint(self):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(204)

        jira_transition_issue(session, BASE, "PROJ-42", "11")

        call_url = session.post.call_args[0][0]
        assert call_url == f"{BASE}/rest/api/3/issue/PROJ-42/transitions"

    def test_sends_transition_payload(self):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(204)

        jira_transition_issue(session, BASE, "T-1", "31")

        body = session.post.call_args[1]["json"]
        assert body == {"transition": {"id": "31"}}

    def test_timeout_set(self):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(204)

        jira_transition_issue(session, BASE, "T-1", "21")

        assert session.post.call_args[1]["timeout"] == 30

    def test_404_returns_false(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(
            404, {"errorMessages": ["Not found"], "errors": {}}
        )

        result = jira_transition_issue(session, BASE, "T-1", "21")
        assert result is False
        captured = capsys.readouterr()
        assert "not found" in captured.err.lower()

    def test_400_returns_false(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(
            400, {"errorMessages": ["Invalid transition"], "errors": {}}
        )

        result = jira_transition_issue(session, BASE, "T-1", "99")
        assert result is False
        captured = capsys.readouterr()
        assert "400" in captured.err

    def test_error_message_includes_issue_key(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(404, {"errorMessages": [], "errors": {}})

        jira_transition_issue(session, BASE, "PROJ-99", "21")

        captured = capsys.readouterr()
        assert "PROJ-99" in captured.err


# ---------------------------------------------------------------------------
# jira_search_assignable_users
# ---------------------------------------------------------------------------


class TestJiraSearchAssignableUsers:
    """Tests for ``jira_search_assignable_users``."""

    def test_returns_user_list(self):
        users = [
            {"accountId": "u1", "displayName": "Jane Doe", "emailAddress": "jane@ex.com"},
            {"accountId": "u2", "displayName": "John Smith", "emailAddress": "john@ex.com"},
        ]
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=users)

        result = jira_search_assignable_users(session, BASE, "TEST-1", "Jane")
        assert len(result) == 2
        assert result[0]["accountId"] == "u1"
        assert result[1]["displayName"] == "John Smith"

    def test_calls_correct_endpoint(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=[])

        jira_search_assignable_users(session, BASE, "PROJ-42", "query")

        call_url = session.get.call_args[0][0]
        assert call_url == f"{BASE}/rest/api/3/user/assignable/search"

    def test_passes_query_params(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=[])

        jira_search_assignable_users(session, BASE, "PROJ-42", "jane", max_results=5)

        params = session.get.call_args[1]["params"]
        assert params["issueKey"] == "PROJ-42"
        assert params["query"] == "jane"
        assert params["maxResults"] == 5

    def test_default_max_results(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=[])

        jira_search_assignable_users(session, BASE, "T-1", "q")

        params = session.get.call_args[1]["params"]
        assert params["maxResults"] == 10

    def test_timeout_set(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=[])

        jira_search_assignable_users(session, BASE, "T-1", "q")

        assert session.get.call_args[1]["timeout"] == 30

    def test_empty_results(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(json_data=[])

        result = jira_search_assignable_users(session, BASE, "T-1", "nobody")
        assert result == []

    def test_error_returns_empty_list(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            400, {"errorMessages": ["Bad request"], "errors": {}}
        )

        result = jira_search_assignable_users(session, BASE, "T-1", "q")
        assert result == []
        captured = capsys.readouterr()
        assert "400" in captured.err

    def test_404_returns_empty_list(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            404, {"errorMessages": ["Not found"], "errors": {}}
        )

        result = jira_search_assignable_users(session, BASE, "T-1", "q")
        assert result == []


# ---------------------------------------------------------------------------
# jira_assign_issue
# ---------------------------------------------------------------------------


class TestJiraAssignIssue:
    """Tests for ``jira_assign_issue``."""

    def test_returns_true_on_204(self):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(204)

        result = jira_assign_issue(session, BASE, "TEST-1", "user123")
        assert result is True

    def test_calls_correct_endpoint(self):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(204)

        jira_assign_issue(session, BASE, "PROJ-42", "user123")

        call_url = session.put.call_args[0][0]
        assert call_url == f"{BASE}/rest/api/3/issue/PROJ-42/assignee"

    def test_sends_account_id(self):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(204)

        jira_assign_issue(session, BASE, "T-1", "abc456")

        body = session.put.call_args[1]["json"]
        assert body == {"accountId": "abc456"}

    def test_unassign_sends_null(self):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(204)

        jira_assign_issue(session, BASE, "T-1", None)

        body = session.put.call_args[1]["json"]
        assert body == {"accountId": None}

    def test_timeout_set(self):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(204)

        jira_assign_issue(session, BASE, "T-1", "u1")

        assert session.put.call_args[1]["timeout"] == 30

    def test_404_returns_false(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(
            404, {"errorMessages": ["Not found"], "errors": {}}
        )

        result = jira_assign_issue(session, BASE, "T-1", "u1")
        assert result is False
        captured = capsys.readouterr()
        assert "not found" in captured.err.lower()

    def test_400_returns_false(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(
            400, {"errorMessages": ["Invalid user"], "errors": {}}
        )

        result = jira_assign_issue(session, BASE, "T-1", "bad_user")
        assert result is False
        captured = capsys.readouterr()
        assert "400" in captured.err

    def test_error_message_includes_issue_key(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.put.return_value = _mock_response(404, {"errorMessages": [], "errors": {}})

        jira_assign_issue(session, BASE, "PROJ-99", "u1")

        captured = capsys.readouterr()
        assert "PROJ-99" in captured.err


# ---------------------------------------------------------------------------
# jira_create_issue
# ---------------------------------------------------------------------------


class TestJiraCreateIssueSuccess:

    def test_returns_created_issue(self):
        session = mock.MagicMock(spec=requests.Session)
        created = {"id": "50001", "key": "PROJ-100", "self": f"{BASE}/rest/api/3/issue/50001"}
        session.post.return_value = _mock_response(201, created)

        result = jira_create_issue(session, BASE, {
            "project": {"key": "PROJ"},
            "summary": "New issue",
            "issuetype": {"id": "10001"},
        })

        assert result is not None
        assert result["key"] == "PROJ-100"
        assert result["id"] == "50001"

    def test_calls_correct_endpoint(self):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(201, {"id": "1", "key": "T-1"})

        fields = {"project": {"key": "T"}, "summary": "s", "issuetype": {"id": "1"}}
        jira_create_issue(session, BASE, fields)

        url = session.post.call_args[0][0]
        assert url == f"{BASE}/rest/api/3/issue"

    def test_sends_fields_payload(self):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(201, {"id": "1", "key": "T-1"})

        fields = {"project": {"key": "P"}, "summary": "Hello", "issuetype": {"id": "10"}}
        jira_create_issue(session, BASE, fields)

        sent = session.post.call_args[1]["json"]
        assert sent == {"fields": fields}

    def test_timeout_set(self):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(201, {"id": "1", "key": "T-1"})

        fields = {"project": {"key": "P"}, "summary": "s", "issuetype": {"id": "1"}}
        jira_create_issue(session, BASE, fields)

        assert session.post.call_args[1]["timeout"] == 30


class TestJiraCreateIssueErrors:

    def test_400_returns_none(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(
            400, {"errorMessages": ["Field required"], "errors": {"summary": "is required"}}
        )

        result = jira_create_issue(session, BASE, {"project": {"key": "P"}})
        assert result is None
        captured = capsys.readouterr()
        assert "400" in captured.err

    def test_401_returns_none(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(
            401, {"errorMessages": ["Unauthorized"], "errors": {}}
        )

        fields = {"project": {"key": "P"}, "summary": "s", "issuetype": {"id": "1"}}
        result = jira_create_issue(session, BASE, fields)
        assert result is None
        captured = capsys.readouterr()
        assert "401" in captured.err

    def test_500_returns_none(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(
            500, {"errorMessages": ["Server error"], "errors": {}}
        )

        fields = {"project": {"key": "P"}, "summary": "s", "issuetype": {"id": "1"}}
        result = jira_create_issue(session, BASE, fields)
        assert result is None
        captured = capsys.readouterr()
        assert "500" in captured.err

    def test_error_prints_context(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(400, {"errorMessages": ["Bad"], "errors": {}})

        fields = {"project": {"key": "P"}, "summary": "s", "issuetype": {"id": "1"}}
        jira_create_issue(session, BASE, fields)

        captured = capsys.readouterr()
        assert "Create issue" in captured.err


# ---------------------------------------------------------------------------
# jira_create_issue_link
# ---------------------------------------------------------------------------


class TestJiraCreateIssueLinkSuccess:

    def test_returns_true_on_201(self):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(201)

        result = jira_create_issue_link(
            session, BASE,
            link_type="Cloners",
            inward_key="PROJ-100",
            outward_key="PROJ-42",
        )
        assert result is True

    def test_calls_correct_endpoint(self):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(201)

        jira_create_issue_link(
            session, BASE,
            link_type="Cloners",
            inward_key="A-1",
            outward_key="A-2",
        )

        url = session.post.call_args[0][0]
        assert url == f"{BASE}/rest/api/3/issueLink"

    def test_sends_correct_payload(self):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(201)

        jira_create_issue_link(
            session, BASE,
            link_type="Cloners",
            inward_key="PROJ-100",
            outward_key="PROJ-42",
        )

        sent = session.post.call_args[1]["json"]
        assert sent == {
            "type": {"name": "Cloners"},
            "inwardIssue": {"key": "PROJ-100"},
            "outwardIssue": {"key": "PROJ-42"},
        }

    def test_timeout_set(self):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(201)

        jira_create_issue_link(
            session, BASE,
            link_type="Cloners",
            inward_key="A-1",
            outward_key="A-2",
        )

        assert session.post.call_args[1]["timeout"] == 30


class TestJiraCreateIssueLinkErrors:

    def test_400_returns_false(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(
            400, {"errorMessages": ["Invalid link type"], "errors": {}}
        )

        result = jira_create_issue_link(
            session, BASE,
            link_type="BadType",
            inward_key="A-1",
            outward_key="A-2",
        )
        assert result is False
        captured = capsys.readouterr()
        assert "400" in captured.err

    def test_404_returns_false(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(
            404, {"errorMessages": ["Issue not found"], "errors": {}}
        )

        result = jira_create_issue_link(
            session, BASE,
            link_type="Cloners",
            inward_key="BAD-1",
            outward_key="BAD-2",
        )
        assert result is False
        captured = capsys.readouterr()
        assert "404" in captured.err

    def test_error_prints_context(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.post.return_value = _mock_response(
            500, {"errorMessages": ["Server error"], "errors": {}}
        )

        jira_create_issue_link(
            session, BASE,
            link_type="Cloners",
            inward_key="A-1",
            outward_key="A-2",
        )

        captured = capsys.readouterr()
        assert "Create issue link" in captured.err


# ---------------------------------------------------------------------------
# jira_clone_issue
# ---------------------------------------------------------------------------


def _source_issue(
    key: str = "PROJ-42",
    summary: str = "Original summary",
    project_key: str = "PROJ",
    issuetype_id: str = "10001",
    priority_id: str = "3",
    description: dict[str, Any] | None = None,
    labels: list[str] | None = None,
    components: list[dict[str, Any]] | None = None,
    fix_versions: list[dict[str, Any]] | None = None,
    assignee: dict[str, Any] | None = None,
    parent: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a fake source issue dict for clone tests."""
    fields: dict[str, Any] = {
        "summary": summary,
        "project": {"key": project_key, "name": "My Project"},
        "issuetype": {"name": "Task", "id": issuetype_id},
        "priority": {"name": "Medium", "id": priority_id},
        "status": {"name": "To Do"},
        "labels": labels or [],
        "components": components or [],
        "fixVersions": fix_versions or [],
        "assignee": assignee,
        "description": description,
        "parent": parent,
    }
    return {"id": "9999", "key": key, "fields": fields}


class TestJiraCloneIssueSuccess:

    def test_basic_clone(self):
        source = _source_issue()
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "50001", "key": "PROJ-100"}),  # create
            _mock_response(201),  # link
        ]

        result = jira_clone_issue(session, BASE, "PROJ-42")

        assert result is not None
        assert result["key"] == "PROJ-100"

    def test_default_summary_format(self):
        source = _source_issue(summary="Fix the bug")
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "PROJ-100"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["summary"] == "Clone of PROJ-42: Fix the bug"

    def test_summary_override(self):
        source = _source_issue()
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "PROJ-100"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42", summary_override="Custom title")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["summary"] == "Custom title"

    def test_copies_project(self):
        source = _source_issue(project_key="ORIG")
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "ORIG-50"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "ORIG-1")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["project"] == {"key": "ORIG"}

    def test_target_project_override(self):
        source = _source_issue(project_key="ORIG")
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "OTHER-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "ORIG-1", target_project="OTHER")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["project"] == {"key": "OTHER"}

    def test_copies_issuetype(self):
        source = _source_issue(issuetype_id="10005")
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["issuetype"] == {"id": "10005"}

    def test_copies_priority(self):
        source = _source_issue(priority_id="2")
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["priority"] == {"id": "2"}

    def test_copies_description(self):
        adf = {
            "type": "doc",
            "version": 1,
            "content": [
                {"type": "paragraph", "content": [{"type": "text", "text": "Hello"}]},
            ],
        }
        source = _source_issue(description=adf)
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["description"] == adf

    def test_description_media_inline_converted_to_text(self):
        adf = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [
                        {"type": "text", "text": "See "},
                        {
                            "type": "mediaInline",
                            "attrs": {"id": "abc-123", "type": "file", "alt": "report.pdf"},
                        },
                        {"type": "text", "text": " for details."},
                    ],
                },
            ],
        }
        source = _source_issue(description=adf)
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_desc = create_call[1]["json"]["fields"]["description"]
        para_content = sent_desc["content"][0]["content"]
        # The mediaInline node must be gone; replaced by a plain text node.
        assert all(node["type"] == "text" for node in para_content)
        texts = [node["text"] for node in para_content]
        assert texts == ["See ", "[report.pdf]", " for details."]

    def test_description_media_inline_no_alt_uses_type(self):
        adf = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [
                        {"type": "mediaInline", "attrs": {"id": "xyz", "type": "image"}},
                    ],
                },
            ],
        }
        source = _source_issue(description=adf)
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_desc = create_call[1]["json"]["fields"]["description"]
        node = sent_desc["content"][0]["content"][0]
        assert node == {"type": "text", "text": "[image]"}

    def test_copies_labels(self):
        source = _source_issue(labels=["backend", "urgent"])
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["labels"] == ["backend", "urgent"]

    def test_copies_components(self):
        source = _source_issue(components=[{"id": "100", "name": "Backend"}])
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["components"] == [{"id": "100"}]

    def test_copies_fix_versions(self):
        source = _source_issue(fix_versions=[{"id": "200", "name": "v1.0"}])
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["fixVersions"] == [{"id": "200"}]

    def test_copies_assignee(self):
        source = _source_issue(assignee={"accountId": "u123", "displayName": "Alice"})
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["assignee"] == {"accountId": "u123"}

    def test_creates_link_by_default(self):
        source = _source_issue()
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "PROJ-100"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        # Two POST calls: create issue + create link.
        assert session.post.call_count == 2
        link_call = session.post.call_args_list[1]
        link_url = link_call[0][0]
        assert "/rest/api/3/issueLink" in link_url
        link_payload = link_call[1]["json"]
        assert link_payload["type"]["name"] == "Cloners"
        assert link_payload["inwardIssue"]["key"] == "PROJ-100"
        assert link_payload["outwardIssue"]["key"] == "PROJ-42"

    def test_no_link_when_disabled(self):
        source = _source_issue()
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.return_value = _mock_response(201, {"id": "1", "key": "PROJ-100"})

        jira_clone_issue(session, BASE, "PROJ-42", link=False)

        # Only one POST call: create issue (no link).
        assert session.post.call_count == 1

    def test_skips_none_description(self):
        source = _source_issue(description=None)
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert "description" not in sent_fields

    def test_skips_empty_labels(self):
        source = _source_issue(labels=[])
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert "labels" not in sent_fields

    def test_skips_none_assignee(self):
        source = _source_issue(assignee=None)
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert "assignee" not in sent_fields

    def test_skips_empty_components(self):
        source = _source_issue(components=[])
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert "components" not in sent_fields

    def test_skips_empty_fix_versions(self):
        source = _source_issue(fix_versions=[])
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert "fixVersions" not in sent_fields

    def test_copies_parent(self):
        source = _source_issue(parent={"id": "10010", "key": "PROJ-10", "self": "https://example.com/issue/10010"})
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert sent_fields["parent"] == {"key": "PROJ-10"}

    def test_skips_none_parent(self):
        source = _source_issue(parent=None)
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        create_call = session.post.call_args_list[0]
        sent_fields = create_call[1]["json"]["fields"]
        assert "parent" not in sent_fields


class TestJiraCloneIssueErrors:

    def test_source_not_found_returns_none(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            404, {"errorMessages": ["Issue not found"], "errors": {}}
        )

        result = jira_clone_issue(session, BASE, "BAD-1")
        assert result is None
        captured = capsys.readouterr()
        assert "not found" in captured.err.lower()

    def test_create_failure_returns_none(self, capsys):
        source = _source_issue()
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.return_value = _mock_response(
            400, {"errorMessages": ["Bad request"], "errors": {}}
        )

        result = jira_clone_issue(session, BASE, "PROJ-42")
        assert result is None
        captured = capsys.readouterr()
        assert "400" in captured.err

    def test_link_failure_still_returns_created_issue(self, capsys):
        source = _source_issue()
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "PROJ-100"}),  # create OK
            _mock_response(400, {"errorMessages": ["Link failed"], "errors": {}}),  # link fails
        ]

        result = jira_clone_issue(session, BASE, "PROJ-42")

        # Clone still succeeds even if link fails.
        assert result is not None
        assert result["key"] == "PROJ-100"
        captured = capsys.readouterr()
        assert "400" in captured.err

    def test_missing_project_returns_none(self, capsys):
        source = {
            "id": "9999",
            "key": "PROJ-42",
            "fields": {
                "summary": "No project",
                "project": None,
                "issuetype": {"name": "Task", "id": "10001"},
                "priority": {"name": "Medium", "id": "3"},
                "status": {"name": "To Do"},
                "labels": [],
                "components": [],
                "fixVersions": [],
                "assignee": None,
                "description": None,
            },
        }
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)

        result = jira_clone_issue(session, BASE, "PROJ-42")
        assert result is None
        captured = capsys.readouterr()
        assert "Cannot determine project" in captured.err

    def test_fetches_source_with_detail_fields(self):
        source = _source_issue()
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, source)
        session.post.side_effect = [
            _mock_response(201, {"id": "1", "key": "T-1"}),
            _mock_response(201),
        ]

        jira_clone_issue(session, BASE, "PROJ-42")

        get_call = session.get.call_args
        params = get_call[1].get("params", {})
        assert "fields" in params
        assert "description" in params["fields"]
        assert "comment" in params["fields"]


# ---------------------------------------------------------------------------
# jira_get_remote_links
# ---------------------------------------------------------------------------


class TestJiraGetRemoteLinksSuccess:
    """Tests for successful remote-link fetching."""

    def test_returns_remote_links_list(self):
        links = [
            {"id": 1, "object": {"url": "https://example.com", "title": "Example"}},
            {"id": 2, "object": {"url": "https://docs.example.com", "title": "Docs"}},
        ]
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, links)

        result = jira_get_remote_links(session, BASE, "PROJ-10")

        assert result == links
        assert len(result) == 2

    def test_calls_correct_endpoint(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, [])

        jira_get_remote_links(session, BASE, "PROJ-10")

        url = session.get.call_args[0][0]
        assert url == f"{BASE}/rest/api/3/issue/PROJ-10/remotelink"

    def test_timeout_set(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, [])

        jira_get_remote_links(session, BASE, "PROJ-10")

        kwargs = session.get.call_args[1]
        assert kwargs.get("timeout") == 30

    def test_empty_results(self):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, [])

        result = jira_get_remote_links(session, BASE, "PROJ-10")

        assert result == []

    def test_preserves_link_structure(self):
        link = {
            "id": 42,
            "self": "https://mycompany.atlassian.net/rest/api/3/issue/PROJ-10/remotelink/42",
            "object": {
                "url": "https://github.com/org/repo/pull/99",
                "title": "PR #99 — Feature branch",
                "icon": {"url16x16": "https://github.com/favicon.ico"},
            },
        }
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(200, [link])

        result = jira_get_remote_links(session, BASE, "PROJ-10")

        assert len(result) == 1
        assert result[0]["object"]["url"] == "https://github.com/org/repo/pull/99"
        assert result[0]["object"]["title"] == "PR #99 — Feature branch"


class TestJiraGetRemoteLinksErrors:
    """Tests for remote-link error handling."""

    def test_404_returns_empty_list_silently(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            404, {"errorMessages": ["Not found"], "errors": {}}
        )

        result = jira_get_remote_links(session, BASE, "PROJ-10")

        assert result == []
        # 404 should NOT print an error (it's silently ignored)
        captured = capsys.readouterr()
        assert captured.err == ""

    def test_401_returns_empty_and_prints_error(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            401, {"errorMessages": ["Unauthorized"], "errors": {}}
        )

        result = jira_get_remote_links(session, BASE, "PROJ-10")

        assert result == []
        captured = capsys.readouterr()
        assert "Error" in captured.err

    def test_500_returns_empty_and_prints_error(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            500, {"errorMessages": ["Internal server error"], "errors": {}}
        )

        result = jira_get_remote_links(session, BASE, "PROJ-10")

        assert result == []
        captured = capsys.readouterr()
        assert "Error" in captured.err
        assert "500" in captured.err

    def test_403_returns_empty_and_prints_error(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            403, {"errorMessages": ["Forbidden"], "errors": {}}
        )

        result = jira_get_remote_links(session, BASE, "PROJ-10")

        assert result == []
        captured = capsys.readouterr()
        assert "Error" in captured.err

    def test_error_message_includes_issue_key(self, capsys):
        session = mock.MagicMock(spec=requests.Session)
        session.get.return_value = _mock_response(
            500, {"errorMessages": ["Server error"], "errors": {}}
        )

        jira_get_remote_links(session, BASE, "PROJ-10")

        captured = capsys.readouterr()
        assert "PROJ-10" in captured.err
