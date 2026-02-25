"""Jira Agile REST API client for boards and sprints.

This module provides thin wrappers around the Jira Software (Agile) REST
API endpoints for listing boards, fetching board details, listing sprints,
and retrieving issues on a board or in a sprint.

Endpoints used
--------------
- ``GET /rest/agile/1.0/board`` — list boards (paginated)
- ``GET /rest/agile/1.0/board/{boardId}`` — fetch a single board
- ``GET /rest/agile/1.0/board/{boardId}/sprint`` — list sprints for a board
- ``GET /rest/agile/1.0/board/{boardId}/sprint/{sprintId}/issue`` — issues
  in a sprint
- ``GET /rest/agile/1.0/board/{boardId}/issue`` — all issues on a board
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Any

from atlassian_cli.formatting.colors import C

if TYPE_CHECKING:
    import requests

# Agile API v1 page size cap.
_MAX_PAGE_SIZE: int = 50

# Fields requested when listing issues from a board/sprint.
BOARD_ISSUE_FIELDS: str = "summary,status,priority,issuetype,assignee,project,updated,labels"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def board_configuration(
    session: requests.Session,
    base_url: str,
    board_id: int,
) -> dict[str, Any] | None:
    """Fetch the column configuration for a Jira board.

    The configuration contains the column-to-status mapping that defines
    how the board view is laid out (e.g. "To Do", "In Progress", "Done").

    Endpoint: ``GET /rest/agile/1.0/board/{boardId}/configuration``

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    board_id:
        The numeric board ID.

    Returns
    -------
    dict[str, Any] | None
        The board configuration dict (containing a ``columnConfig`` key
        with ``columns``), or *None* if the request failed.  Each column
        has a ``name`` and a list of ``statuses`` with ``id`` values.

    """
    resp = session.get(
        f"{base_url}/rest/agile/1.0/board/{board_id}/configuration",
        timeout=30,
    )

    if resp.status_code == 404:
        print(
            f"{C.RED}Error:{C.RESET} Configuration for board "
            f"{C.BOLD}{board_id}{C.RESET} not found.",
            file=sys.stderr,
        )
        return None

    if resp.status_code != 200:
        _print_api_error(f"GET board {board_id} configuration", resp)
        return None

    result: dict[str, Any] = resp.json()
    return result


def board_list(
    session: requests.Session,
    base_url: str,
    *,
    project_key: str | None = None,
    board_type: str | None = None,
    name: str | None = None,
    max_results: int = 50,
) -> list[dict[str, Any]]:
    """List Jira boards, optionally filtered by project, type, or name.

    Handles offset-based pagination transparently using the
    ``startAt`` / ``isLast`` mechanism of the Agile REST API.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL (e.g.
        ``https://your-instance.atlassian.net``).
    project_key:
        Filter boards by Jira project key (e.g. ``"PROJ"``).
    board_type:
        Filter by board type: ``"scrum"``, ``"kanban"``, or ``"simple"``.
    name:
        Filter boards whose name contains this substring
        (case-insensitive server-side).
    max_results:
        Maximum total number of boards to retrieve.

    Returns
    -------
    list[dict[str, Any]]
        A list of board dicts as returned by the Agile API.

    """
    all_boards: list[dict[str, Any]] = []
    start_at: int = 0

    while True:
        page_size = min(max_results - len(all_boards), _MAX_PAGE_SIZE)
        params: dict[str, Any] = {
            "startAt": start_at,
            "maxResults": page_size,
        }
        if project_key:
            params["projectKeyOrId"] = project_key
        if board_type:
            params["type"] = board_type
        if name:
            params["name"] = name

        resp = session.get(
            f"{base_url}/rest/agile/1.0/board",
            params=params,
            timeout=30,
        )

        if resp.status_code != 200:
            _print_api_error("List boards", resp)
            return all_boards

        data: dict[str, Any] = resp.json()
        boards: list[dict[str, Any]] = data.get("values", [])
        all_boards.extend(boards)

        if data.get("isLast", True) or len(all_boards) >= max_results:
            break

        start_at += len(boards)
        if not boards:
            break

    return all_boards


def board_get(
    session: requests.Session,
    base_url: str,
    board_id: int,
) -> dict[str, Any] | None:
    """Fetch a single Jira board by its ID.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    board_id:
        The numeric board ID.

    Returns
    -------
    dict[str, Any] | None
        The board dict, or *None* if the board was not found or the
        request failed (an error message is printed to stderr).

    """
    resp = session.get(
        f"{base_url}/rest/agile/1.0/board/{board_id}",
        timeout=30,
    )

    if resp.status_code == 404:
        print(
            f"{C.RED}Error:{C.RESET} Board {C.BOLD}{board_id}{C.RESET} not found.",
            file=sys.stderr,
        )
        return None

    if resp.status_code != 200:
        _print_api_error(f"GET board {board_id}", resp)
        return None

    result: dict[str, Any] = resp.json()
    return result


def board_sprints(
    session: requests.Session,
    base_url: str,
    board_id: int,
    *,
    state: str | None = None,
    max_results: int = 50,
) -> list[dict[str, Any]]:
    """List sprints for a given board.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    board_id:
        The numeric board ID.
    state:
        Filter by sprint state: ``"active"``, ``"closed"``, or
        ``"future"``.  Comma-separated combinations are allowed
        (e.g. ``"active,future"``).  When *None*, all sprints are
        returned.
    max_results:
        Maximum total number of sprints to retrieve.

    Returns
    -------
    list[dict[str, Any]]
        A list of sprint dicts.

    """
    all_sprints: list[dict[str, Any]] = []
    start_at: int = 0

    while True:
        page_size = min(max_results - len(all_sprints), _MAX_PAGE_SIZE)
        params: dict[str, Any] = {
            "startAt": start_at,
            "maxResults": page_size,
        }
        if state:
            params["state"] = state

        resp = session.get(
            f"{base_url}/rest/agile/1.0/board/{board_id}/sprint",
            params=params,
            timeout=30,
        )

        if resp.status_code == 404:
            # Board not found or board does not support sprints (kanban).
            return all_sprints

        if resp.status_code != 200:
            _print_api_error(f"List sprints for board {board_id}", resp)
            return all_sprints

        data: dict[str, Any] = resp.json()
        sprints: list[dict[str, Any]] = data.get("values", [])
        all_sprints.extend(sprints)

        if data.get("isLast", True) or len(all_sprints) >= max_results:
            break

        start_at += len(sprints)
        if not sprints:
            break

    return all_sprints


def sprint_issues(
    session: requests.Session,
    base_url: str,
    board_id: int,
    sprint_id: int,
    *,
    fields: str = BOARD_ISSUE_FIELDS,
    max_results: int = 50,
) -> list[dict[str, Any]]:
    """List issues in a specific sprint on a board.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    board_id:
        The numeric board ID.
    sprint_id:
        The numeric sprint ID.
    fields:
        Comma-separated list of fields to return per issue.
    max_results:
        Maximum total number of issues to retrieve.

    Returns
    -------
    list[dict[str, Any]]
        A list of issue dicts.

    """
    all_issues: list[dict[str, Any]] = []
    start_at: int = 0

    while True:
        page_size = min(max_results - len(all_issues), _MAX_PAGE_SIZE)
        params: dict[str, Any] = {
            "startAt": start_at,
            "maxResults": page_size,
            "fields": fields,
        }

        resp = session.get(
            f"{base_url}/rest/agile/1.0/board/{board_id}/sprint/{sprint_id}/issue",
            params=params,
            timeout=30,
        )

        if resp.status_code != 200:
            _print_api_error(f"List issues for board {board_id} sprint {sprint_id}", resp)
            return all_issues

        data: dict[str, Any] = resp.json()
        issues: list[dict[str, Any]] = data.get("issues", [])
        all_issues.extend(issues)

        total: int = data.get("total", len(all_issues))
        start_at += len(issues)
        if start_at >= total or len(all_issues) >= max_results:
            break
        if not issues:
            break

    return all_issues


def board_issues(
    session: requests.Session,
    base_url: str,
    board_id: int,
    *,
    fields: str = BOARD_ISSUE_FIELDS,
    max_results: int = 50,
) -> list[dict[str, Any]]:
    """List all issues on a board (across all sprints / backlog).

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    board_id:
        The numeric board ID.
    fields:
        Comma-separated list of fields to return per issue.
    max_results:
        Maximum total number of issues to retrieve.

    Returns
    -------
    list[dict[str, Any]]
        A list of issue dicts.

    """
    all_issues: list[dict[str, Any]] = []
    start_at: int = 0

    while True:
        page_size = min(max_results - len(all_issues), _MAX_PAGE_SIZE)
        params: dict[str, Any] = {
            "startAt": start_at,
            "maxResults": page_size,
            "fields": fields,
        }

        resp = session.get(
            f"{base_url}/rest/agile/1.0/board/{board_id}/issue",
            params=params,
            timeout=30,
        )

        if resp.status_code != 200:
            _print_api_error(f"List issues for board {board_id}", resp)
            return all_issues

        data: dict[str, Any] = resp.json()
        issues: list[dict[str, Any]] = data.get("issues", [])
        all_issues.extend(issues)

        total: int = data.get("total", len(all_issues))
        start_at += len(issues)
        if start_at >= total or len(all_issues) >= max_results:
            break
        if not issues:
            break

    return all_issues


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _print_api_error(context: str, resp: requests.Response) -> None:
    """Print a formatted API error to *stderr*."""
    print(
        f"{C.RED}Error ({context}):{C.RESET} HTTP {resp.status_code}",
        file=sys.stderr,
    )
    try:
        body: dict[str, Any] = resp.json()
        for msg in body.get("errorMessages", []):
            print(f"  {msg}", file=sys.stderr)
        errors: dict[str, str] = body.get("errors", {})
        for field, msg in errors.items():
            print(f"  {field}: {msg}", file=sys.stderr)
    except Exception:
        print(f"  {resp.text[:300]}", file=sys.stderr)
