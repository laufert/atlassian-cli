"""Tests for :mod:`atlassian_cli.jira.board_api`."""

from __future__ import annotations

import json
from typing import Any
from unittest import mock

import requests

from atlassian_cli.jira.board_api import (
    BOARD_ISSUE_FIELDS,
    _print_api_error,
    board_configuration,
    board_get,
    board_issues,
    board_list,
    board_sprints,
    sprint_issues,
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


def _make_session() -> mock.MagicMock:
    """Build a fake :class:`requests.Session`."""
    return mock.MagicMock(spec=requests.Session)


BASE_URL = "https://test.atlassian.net"


# ---------------------------------------------------------------------------
# board_configuration
# ---------------------------------------------------------------------------


class TestBoardConfiguration:
    """Tests for :func:`board_configuration`."""

    def test_returns_configuration(self):
        config_data = {
            "id": 42,
            "name": "My Board",
            "columnConfig": {
                "columns": [
                    {"name": "To Do", "statuses": [{"id": "10001"}]},
                    {"name": "In Progress", "statuses": [{"id": "10002"}]},
                    {"name": "Done", "statuses": [{"id": "10003"}]},
                ],
            },
        }
        session = _make_session()
        session.get.return_value = _mock_response(200, config_data)

        result = board_configuration(session, BASE_URL, 42)

        assert result is not None
        assert result["id"] == 42
        columns = result["columnConfig"]["columns"]
        assert len(columns) == 3
        assert columns[0]["name"] == "To Do"
        assert columns[1]["name"] == "In Progress"
        assert columns[2]["name"] == "Done"

    def test_not_found_returns_none(self, capsys):
        session = _make_session()
        session.get.return_value = _mock_response(404, {})

        result = board_configuration(session, BASE_URL, 999)

        assert result is None
        captured = capsys.readouterr()
        assert "999" in captured.err

    def test_api_error_returns_none(self, capsys):
        session = _make_session()
        session.get.return_value = _mock_response(
            500,
            {"errorMessages": ["Internal error"], "errors": {}},
        )

        result = board_configuration(session, BASE_URL, 42)

        assert result is None
        captured = capsys.readouterr()
        assert "500" in captured.err

    def test_url_includes_board_id(self):
        session = _make_session()
        session.get.return_value = _mock_response(200, {"id": 42})

        board_configuration(session, BASE_URL, 42)

        url = session.get.call_args[0][0]
        assert "/rest/agile/1.0/board/42/configuration" in url

    def test_timeout_is_set(self):
        session = _make_session()
        session.get.return_value = _mock_response(200, {"id": 42})

        board_configuration(session, BASE_URL, 42)

        kwargs = session.get.call_args[1]
        assert "timeout" in kwargs
        assert kwargs["timeout"] == 30


# ---------------------------------------------------------------------------
# board_list
# ---------------------------------------------------------------------------


class TestBoardList:
    """Tests for :func:`board_list`."""

    def test_returns_boards(self):
        session = _make_session()
        payload = {
            "values": [
                {"id": 1, "name": "Sprint Board", "type": "scrum"},
                {"id": 2, "name": "Kanban Board", "type": "kanban"},
            ],
            "isLast": True,
        }
        session.get.return_value = _mock_response(json_data=payload)

        result = board_list(session, BASE_URL)

        assert len(result) == 2
        assert result[0]["id"] == 1
        assert result[1]["name"] == "Kanban Board"

    def test_empty_results(self):
        session = _make_session()
        payload = {"values": [], "isLast": True}
        session.get.return_value = _mock_response(json_data=payload)

        result = board_list(session, BASE_URL)

        assert result == []

    def test_pagination(self):
        session = _make_session()
        page1 = {
            "values": [{"id": i, "name": f"Board {i}", "type": "scrum"} for i in range(1, 51)],
            "isLast": False,
        }
        page2 = {
            "values": [{"id": 51, "name": "Board 51", "type": "kanban"}],
            "isLast": True,
        }
        session.get.side_effect = [
            _mock_response(json_data=page1),
            _mock_response(json_data=page2),
        ]

        result = board_list(session, BASE_URL, max_results=100)

        assert len(result) == 51
        assert session.get.call_count == 2

    def test_pagination_stops_at_max_results(self):
        session = _make_session()
        page = {
            "values": [{"id": i, "name": f"Board {i}", "type": "scrum"} for i in range(1, 11)],
            "isLast": False,
        }
        session.get.return_value = _mock_response(json_data=page)

        result = board_list(session, BASE_URL, max_results=10)

        assert len(result) == 10
        assert session.get.call_count == 1

    def test_pagination_stops_on_empty_page(self):
        session = _make_session()
        page1 = {
            "values": [{"id": 1, "name": "Board 1", "type": "scrum"}],
            "isLast": False,
        }
        page2 = {"values": [], "isLast": False}
        session.get.side_effect = [
            _mock_response(json_data=page1),
            _mock_response(json_data=page2),
        ]

        result = board_list(session, BASE_URL, max_results=100)

        assert len(result) == 1
        assert session.get.call_count == 2

    def test_project_key_filter(self):
        session = _make_session()
        payload = {
            "values": [{"id": 1, "name": "PROJ Board", "type": "scrum"}],
            "isLast": True,
        }
        session.get.return_value = _mock_response(json_data=payload)

        board_list(session, BASE_URL, project_key="PROJ")

        call_kwargs = session.get.call_args
        params = call_kwargs.kwargs.get("params", call_kwargs[1].get("params", {}))
        assert params["projectKeyOrId"] == "PROJ"

    def test_board_type_filter(self):
        session = _make_session()
        payload = {"values": [], "isLast": True}
        session.get.return_value = _mock_response(json_data=payload)

        board_list(session, BASE_URL, board_type="kanban")

        call_kwargs = session.get.call_args
        params = call_kwargs.kwargs.get("params", call_kwargs[1].get("params", {}))
        assert params["type"] == "kanban"

    def test_name_filter(self):
        session = _make_session()
        payload = {"values": [], "isLast": True}
        session.get.return_value = _mock_response(json_data=payload)

        board_list(session, BASE_URL, name="Sprint")

        call_kwargs = session.get.call_args
        params = call_kwargs.kwargs.get("params", call_kwargs[1].get("params", {}))
        assert params["name"] == "Sprint"

    def test_no_filter_params_omitted(self):
        session = _make_session()
        payload = {"values": [], "isLast": True}
        session.get.return_value = _mock_response(json_data=payload)

        board_list(session, BASE_URL)

        call_kwargs = session.get.call_args
        params = call_kwargs.kwargs.get("params", call_kwargs[1].get("params", {}))
        assert "projectKeyOrId" not in params
        assert "type" not in params
        assert "name" not in params

    def test_api_error_returns_empty_list(self, capsys):
        session = _make_session()
        session.get.return_value = _mock_response(
            status_code=500,
            json_data={"errorMessages": ["Internal error"], "errors": {}},
        )

        result = board_list(session, BASE_URL)

        assert result == []
        captured = capsys.readouterr()
        assert "Error" in captured.err
        assert "500" in captured.err

    def test_url_endpoint(self):
        session = _make_session()
        payload = {"values": [], "isLast": True}
        session.get.return_value = _mock_response(json_data=payload)

        board_list(session, BASE_URL)

        url_called = session.get.call_args[0][0]
        assert url_called == f"{BASE_URL}/rest/agile/1.0/board"

    def test_timeout_is_set(self):
        session = _make_session()
        payload = {"values": [], "isLast": True}
        session.get.return_value = _mock_response(json_data=payload)

        board_list(session, BASE_URL)

        call_kwargs = session.get.call_args
        assert call_kwargs.kwargs.get("timeout", call_kwargs[1].get("timeout")) == 30


# ---------------------------------------------------------------------------
# board_get
# ---------------------------------------------------------------------------


class TestBoardGet:
    """Tests for :func:`board_get`."""

    def test_returns_board(self):
        session = _make_session()
        board_data = {
            "id": 42,
            "name": "My Scrum Board",
            "type": "scrum",
            "location": {
                "projectKey": "PROJ",
                "projectName": "My Project",
            },
        }
        session.get.return_value = _mock_response(json_data=board_data)

        result = board_get(session, BASE_URL, 42)

        assert result is not None
        assert result["id"] == 42
        assert result["name"] == "My Scrum Board"

    def test_not_found_returns_none(self, capsys):
        session = _make_session()
        session.get.return_value = _mock_response(status_code=404, json_data={})

        result = board_get(session, BASE_URL, 999)

        assert result is None
        captured = capsys.readouterr()
        assert "not found" in captured.err

    def test_api_error_returns_none(self, capsys):
        session = _make_session()
        session.get.return_value = _mock_response(
            status_code=500,
            json_data={"errorMessages": ["Server error"], "errors": {}},
        )

        result = board_get(session, BASE_URL, 42)

        assert result is None
        captured = capsys.readouterr()
        assert "500" in captured.err

    def test_url_includes_board_id(self):
        session = _make_session()
        session.get.return_value = _mock_response(json_data={"id": 7})

        board_get(session, BASE_URL, 7)

        url_called = session.get.call_args[0][0]
        assert url_called == f"{BASE_URL}/rest/agile/1.0/board/7"

    def test_timeout_is_set(self):
        session = _make_session()
        session.get.return_value = _mock_response(json_data={"id": 1})

        board_get(session, BASE_URL, 1)

        call_kwargs = session.get.call_args
        assert call_kwargs.kwargs.get("timeout", call_kwargs[1].get("timeout")) == 30


# ---------------------------------------------------------------------------
# board_sprints
# ---------------------------------------------------------------------------


class TestBoardSprints:
    """Tests for :func:`board_sprints`."""

    def test_returns_sprints(self):
        session = _make_session()
        payload = {
            "values": [
                {"id": 10, "name": "Sprint 1", "state": "closed"},
                {"id": 11, "name": "Sprint 2", "state": "active"},
                {"id": 12, "name": "Sprint 3", "state": "future"},
            ],
            "isLast": True,
        }
        session.get.return_value = _mock_response(json_data=payload)

        result = board_sprints(session, BASE_URL, 42)

        assert len(result) == 3
        assert result[1]["state"] == "active"

    def test_empty_sprints(self):
        session = _make_session()
        payload = {"values": [], "isLast": True}
        session.get.return_value = _mock_response(json_data=payload)

        result = board_sprints(session, BASE_URL, 42)

        assert result == []

    def test_state_filter(self):
        session = _make_session()
        payload = {
            "values": [{"id": 11, "name": "Sprint 2", "state": "active"}],
            "isLast": True,
        }
        session.get.return_value = _mock_response(json_data=payload)

        board_sprints(session, BASE_URL, 42, state="active")

        call_kwargs = session.get.call_args
        params = call_kwargs.kwargs.get("params", call_kwargs[1].get("params", {}))
        assert params["state"] == "active"

    def test_no_state_filter_omits_param(self):
        session = _make_session()
        payload = {"values": [], "isLast": True}
        session.get.return_value = _mock_response(json_data=payload)

        board_sprints(session, BASE_URL, 42)

        call_kwargs = session.get.call_args
        params = call_kwargs.kwargs.get("params", call_kwargs[1].get("params", {}))
        assert "state" not in params

    def test_pagination(self):
        session = _make_session()
        page1 = {
            "values": [{"id": i, "name": f"Sprint {i}", "state": "closed"} for i in range(50)],
            "isLast": False,
        }
        page2 = {
            "values": [{"id": 50, "name": "Sprint 50", "state": "active"}],
            "isLast": True,
        }
        session.get.side_effect = [
            _mock_response(json_data=page1),
            _mock_response(json_data=page2),
        ]

        result = board_sprints(session, BASE_URL, 42, max_results=100)

        assert len(result) == 51
        assert session.get.call_count == 2

    def test_404_returns_empty_list(self):
        session = _make_session()
        session.get.return_value = _mock_response(status_code=404, json_data={})

        result = board_sprints(session, BASE_URL, 42)

        assert result == []

    def test_api_error_returns_partial(self, capsys):
        session = _make_session()
        session.get.return_value = _mock_response(
            status_code=403,
            json_data={"errorMessages": ["Forbidden"], "errors": {}},
        )

        result = board_sprints(session, BASE_URL, 42)

        assert result == []
        captured = capsys.readouterr()
        assert "403" in captured.err

    def test_url_includes_board_id(self):
        session = _make_session()
        payload = {"values": [], "isLast": True}
        session.get.return_value = _mock_response(json_data=payload)

        board_sprints(session, BASE_URL, 99)

        url_called = session.get.call_args[0][0]
        assert url_called == f"{BASE_URL}/rest/agile/1.0/board/99/sprint"

    def test_pagination_stops_on_empty_page(self):
        session = _make_session()
        page1 = {
            "values": [{"id": 1, "name": "Sprint 1", "state": "closed"}],
            "isLast": False,
        }
        page2 = {"values": [], "isLast": False}
        session.get.side_effect = [
            _mock_response(json_data=page1),
            _mock_response(json_data=page2),
        ]

        result = board_sprints(session, BASE_URL, 42, max_results=100)

        assert len(result) == 1


# ---------------------------------------------------------------------------
# sprint_issues
# ---------------------------------------------------------------------------


class TestSprintIssues:
    """Tests for :func:`sprint_issues`."""

    def test_returns_issues(self):
        session = _make_session()
        payload = {
            "issues": [
                {
                    "id": "1",
                    "key": "PROJ-1",
                    "fields": {"summary": "First issue"},
                },
                {
                    "id": "2",
                    "key": "PROJ-2",
                    "fields": {"summary": "Second issue"},
                },
            ],
            "total": 2,
        }
        session.get.return_value = _mock_response(json_data=payload)

        result = sprint_issues(session, BASE_URL, 42, 11)

        assert len(result) == 2
        assert result[0]["key"] == "PROJ-1"

    def test_empty_issues(self):
        session = _make_session()
        payload = {"issues": [], "total": 0}
        session.get.return_value = _mock_response(json_data=payload)

        result = sprint_issues(session, BASE_URL, 42, 11)

        assert result == []

    def test_pagination(self):
        session = _make_session()
        page1 = {
            "issues": [{"id": str(i), "key": f"P-{i}", "fields": {}} for i in range(50)],
            "total": 55,
        }
        page2 = {
            "issues": [{"id": str(i), "key": f"P-{i}", "fields": {}} for i in range(50, 55)],
            "total": 55,
        }
        session.get.side_effect = [
            _mock_response(json_data=page1),
            _mock_response(json_data=page2),
        ]

        result = sprint_issues(session, BASE_URL, 42, 11, max_results=100)

        assert len(result) == 55
        assert session.get.call_count == 2

    def test_pagination_stops_at_max_results(self):
        session = _make_session()
        payload = {
            "issues": [{"id": str(i), "key": f"P-{i}", "fields": {}} for i in range(10)],
            "total": 100,
        }
        session.get.return_value = _mock_response(json_data=payload)

        result = sprint_issues(session, BASE_URL, 42, 11, max_results=10)

        assert len(result) == 10
        assert session.get.call_count == 1

    def test_api_error_returns_empty(self, capsys):
        session = _make_session()
        session.get.return_value = _mock_response(
            status_code=500,
            json_data={"errorMessages": ["Internal error"], "errors": {}},
        )

        result = sprint_issues(session, BASE_URL, 42, 11)

        assert result == []
        captured = capsys.readouterr()
        assert "500" in captured.err

    def test_url_includes_board_and_sprint_ids(self):
        session = _make_session()
        payload = {"issues": [], "total": 0}
        session.get.return_value = _mock_response(json_data=payload)

        sprint_issues(session, BASE_URL, 42, 11)

        url_called = session.get.call_args[0][0]
        assert url_called == f"{BASE_URL}/rest/agile/1.0/board/42/sprint/11/issue"

    def test_fields_param_passed(self):
        session = _make_session()
        payload = {"issues": [], "total": 0}
        session.get.return_value = _mock_response(json_data=payload)

        sprint_issues(session, BASE_URL, 42, 11, fields="summary,status")

        call_kwargs = session.get.call_args
        params = call_kwargs.kwargs.get("params", call_kwargs[1].get("params", {}))
        assert params["fields"] == "summary,status"

    def test_default_fields(self):
        session = _make_session()
        payload = {"issues": [], "total": 0}
        session.get.return_value = _mock_response(json_data=payload)

        sprint_issues(session, BASE_URL, 42, 11)

        call_kwargs = session.get.call_args
        params = call_kwargs.kwargs.get("params", call_kwargs[1].get("params", {}))
        assert params["fields"] == BOARD_ISSUE_FIELDS

    def test_pagination_stops_on_empty_page(self):
        session = _make_session()
        page1 = {
            "issues": [{"id": "1", "key": "P-1", "fields": {}}],
            "total": 100,
        }
        page2 = {"issues": [], "total": 100}
        session.get.side_effect = [
            _mock_response(json_data=page1),
            _mock_response(json_data=page2),
        ]

        result = sprint_issues(session, BASE_URL, 42, 11, max_results=100)

        assert len(result) == 1


# ---------------------------------------------------------------------------
# board_issues
# ---------------------------------------------------------------------------


class TestBoardIssues:
    """Tests for :func:`board_issues`."""

    def test_returns_issues(self):
        session = _make_session()
        payload = {
            "issues": [
                {"id": "1", "key": "PROJ-1", "fields": {"summary": "Issue one"}},
                {"id": "2", "key": "PROJ-2", "fields": {"summary": "Issue two"}},
            ],
            "total": 2,
        }
        session.get.return_value = _mock_response(json_data=payload)

        result = board_issues(session, BASE_URL, 42)

        assert len(result) == 2

    def test_empty_issues(self):
        session = _make_session()
        payload = {"issues": [], "total": 0}
        session.get.return_value = _mock_response(json_data=payload)

        result = board_issues(session, BASE_URL, 42)

        assert result == []

    def test_pagination(self):
        session = _make_session()
        page1 = {
            "issues": [{"id": str(i), "key": f"P-{i}", "fields": {}} for i in range(50)],
            "total": 52,
        }
        page2 = {
            "issues": [{"id": str(i), "key": f"P-{i}", "fields": {}} for i in range(50, 52)],
            "total": 52,
        }
        session.get.side_effect = [
            _mock_response(json_data=page1),
            _mock_response(json_data=page2),
        ]

        result = board_issues(session, BASE_URL, 42, max_results=100)

        assert len(result) == 52
        assert session.get.call_count == 2

    def test_api_error(self, capsys):
        session = _make_session()
        session.get.return_value = _mock_response(
            status_code=400,
            json_data={"errorMessages": ["Bad request"], "errors": {}},
        )

        result = board_issues(session, BASE_URL, 42)

        assert result == []
        captured = capsys.readouterr()
        assert "400" in captured.err

    def test_url_includes_board_id(self):
        session = _make_session()
        payload = {"issues": [], "total": 0}
        session.get.return_value = _mock_response(json_data=payload)

        board_issues(session, BASE_URL, 42)

        url_called = session.get.call_args[0][0]
        assert url_called == f"{BASE_URL}/rest/agile/1.0/board/42/issue"

    def test_custom_fields(self):
        session = _make_session()
        payload = {"issues": [], "total": 0}
        session.get.return_value = _mock_response(json_data=payload)

        board_issues(session, BASE_URL, 42, fields="summary")

        call_kwargs = session.get.call_args
        params = call_kwargs.kwargs.get("params", call_kwargs[1].get("params", {}))
        assert params["fields"] == "summary"

    def test_pagination_stops_on_empty_page(self):
        session = _make_session()
        page1 = {
            "issues": [{"id": "1", "key": "P-1", "fields": {}}],
            "total": 100,
        }
        page2 = {"issues": [], "total": 100}
        session.get.side_effect = [
            _mock_response(json_data=page1),
            _mock_response(json_data=page2),
        ]

        result = board_issues(session, BASE_URL, 42, max_results=100)

        assert len(result) == 1


# ---------------------------------------------------------------------------
# _print_api_error
# ---------------------------------------------------------------------------


class TestPrintApiError:
    """Tests for :func:`_print_api_error`."""

    def test_prints_status_code(self, capsys):
        resp = _mock_response(
            status_code=500,
            json_data={"errorMessages": [], "errors": {}},
        )

        _print_api_error("Test context", resp)

        captured = capsys.readouterr()
        assert "500" in captured.err
        assert "Test context" in captured.err

    def test_prints_error_messages(self, capsys):
        resp = _mock_response(
            status_code=400,
            json_data={"errorMessages": ["Something went wrong"], "errors": {}},
        )

        _print_api_error("Test", resp)

        captured = capsys.readouterr()
        assert "Something went wrong" in captured.err

    def test_prints_field_errors(self, capsys):
        resp = _mock_response(
            status_code=400,
            json_data={"errorMessages": [], "errors": {"field1": "is invalid"}},
        )

        _print_api_error("Test", resp)

        captured = capsys.readouterr()
        assert "field1" in captured.err
        assert "is invalid" in captured.err

    def test_handles_non_json_response(self, capsys):
        resp = mock.MagicMock(spec=requests.Response)
        resp.status_code = 502
        resp.text = "Bad Gateway"
        resp.json.side_effect = ValueError("No JSON")

        _print_api_error("Test", resp)

        captured = capsys.readouterr()
        assert "502" in captured.err
        assert "Bad Gateway" in captured.err


# ---------------------------------------------------------------------------
# BOARD_ISSUE_FIELDS constant
# ---------------------------------------------------------------------------


class TestBoardIssueFields:
    """Tests for the ``BOARD_ISSUE_FIELDS`` constant."""

    def test_contains_essential_fields(self):
        for field in ("summary", "status", "priority", "issuetype", "assignee"):
            assert field in BOARD_ISSUE_FIELDS

    def test_is_comma_separated(self):
        fields = BOARD_ISSUE_FIELDS.split(",")
        assert len(fields) > 1
        for f in fields:
            assert f.strip() == f, f"Field '{f}' has unexpected whitespace"
