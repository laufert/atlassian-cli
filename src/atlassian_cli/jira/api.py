"""Jira REST API v3 client helpers.

This module provides thin wrappers around the Jira Cloud REST API v3
endpoints for searching issues (via JQL), fetching individual issues
by key, and mutating issues (update fields, transition status, manage
labels, and assign/unassign users).  Authentication is handled
externally — callers pass in an already-authenticated
:class:`requests.Session` (typically obtained via
:func:`atlassian_cli.auth.firefox.atlassian_session`).

Endpoints used
--------------
- ``GET /rest/api/3/search/jql`` — search with JQL (paginated via
  ``nextPageToken``)
- ``GET /rest/api/3/issue/{issueKey}`` — fetch a single issue
- ``PUT /rest/api/3/issue/{issueKey}`` — update issue fields
- ``GET /rest/api/3/issue/{issueKey}/transitions`` — list available
  transitions
- ``POST /rest/api/3/issue/{issueKey}/transitions`` — perform a
  status transition
- ``PUT /rest/api/3/issue/{issueKey}/assignee`` — assign/unassign a
  user
- ``GET /rest/api/3/user/assignable/search`` — search for users
  assignable to an issue
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Any

from atlassian_cli.formatting.adf import adf_replace_media_inline
from atlassian_cli.formatting.colors import C

if TYPE_CHECKING:
    import requests

# Fields requested when listing issues in a table.
LIST_FIELDS: str = "summary,status,priority,issuetype,assignee,project,updated,labels"

# Fields requested when showing a single issue in detail.
DETAIL_FIELDS: str = (
    "summary,status,priority,issuetype,assignee,reporter,project,"
    "created,updated,labels,description,comment,parent,subtasks,"
    "issuelinks,fixVersions,components,resolution,attachment"
)

# Default JQL for "my open tickets".
DEFAULT_JQL: str = "assignee = currentUser() AND resolution = Unresolved ORDER BY updated DESC"

# Jira Cloud API v3 page size cap.
_MAX_PAGE_SIZE: int = 50


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def jira_search(
    session: requests.Session,
    base_url: str,
    jql: str = DEFAULT_JQL,
    fields: str = LIST_FIELDS,
    max_results: int = 50,
) -> list[dict[str, Any]]:
    """Run a JQL search and return all matching issues.

    Handles cursor-based pagination transparently using the
    ``nextPageToken`` mechanism introduced in the v3 search endpoint.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL (e.g.
        ``https://your-instance.atlassian.net``).
    jql:
        A JQL query string.
    fields:
        Comma-separated list of fields to return per issue.
    max_results:
        Maximum total number of issues to retrieve.

    Returns
    -------
    list[dict[str, Any]]
        A list of issue dicts as returned by the Jira API.

    """
    all_issues: list[dict[str, Any]] = []
    next_token: str | None = None

    while True:
        page_size = min(max_results - len(all_issues), _MAX_PAGE_SIZE)
        params: dict[str, Any] = {
            "jql": jql,
            "maxResults": page_size,
            "fields": fields,
        }
        if next_token:
            params["nextPageToken"] = next_token

        resp = session.get(
            f"{base_url}/rest/api/3/search/jql",
            params=params,
            timeout=30,
        )

        if resp.status_code != 200:
            _print_api_error("Search", resp)
            return all_issues

        data: dict[str, Any] = resp.json()
        issues: list[dict[str, Any]] = data.get("issues", [])
        all_issues.extend(issues)

        if data.get("isLast", True) or len(all_issues) >= max_results:
            break

        next_token = data.get("nextPageToken")
        if not next_token:
            break

    return all_issues


def jira_get_issue(
    session: requests.Session,
    base_url: str,
    issue_key: str,
    fields: str = DETAIL_FIELDS,
) -> dict[str, Any] | None:
    """Fetch a single Jira issue by its key.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    issue_key:
        The issue key, e.g. ``"BOP33-24"``.
    fields:
        Comma-separated list of fields to include.

    Returns
    -------
    dict[str, Any] | None
        The issue dict, or *None* if the issue was not found or the
        request failed (an error message is printed to stderr).

    """
    resp = session.get(
        f"{base_url}/rest/api/3/issue/{issue_key}",
        params={"fields": fields},
        timeout=30,
    )

    if resp.status_code == 404:
        print(
            f"{C.RED}Error:{C.RESET} Issue {C.BOLD}{issue_key}{C.RESET} not found.",
            file=sys.stderr,
        )
        return None

    if resp.status_code != 200:
        _print_api_error(f"GET issue {issue_key}", resp)
        return None

    result: dict[str, Any] = resp.json()
    return result


def jira_get_remote_links(
    session: requests.Session,
    base_url: str,
    issue_key: str,
) -> list[dict[str, Any]]:
    """Fetch remote links (web links) for a Jira issue.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    issue_key:
        The issue key, e.g. ``"BOP33-24"``.

    Returns
    -------
    list[dict[str, Any]]
        A list of remote link dicts, or an empty list if the request
        failed (an error message is printed to stderr).

    """
    resp = session.get(
        f"{base_url}/rest/api/3/issue/{issue_key}/remotelink",
        timeout=30,
    )

    if resp.status_code != 200:
        # Remote links are optional — a failure here is non-fatal.
        # Return empty rather than printing noisy errors for 404s
        # (e.g. issue exists but has no remote links endpoint access).
        if resp.status_code != 404:
            _print_api_error(f"GET remote links for {issue_key}", resp)
        return []

    result: list[dict[str, Any]] = resp.json()
    return result


def jira_update_issue(
    session: requests.Session,
    base_url: str,
    issue_key: str,
    *,
    fields: dict[str, Any] | None = None,
    update: dict[str, Any] | None = None,
) -> bool:
    """Update fields on a Jira issue.

    Uses ``PUT /rest/api/3/issue/{issueKey}`` with a JSON body
    containing ``fields`` and/or ``update`` payloads.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    issue_key:
        The issue key, e.g. ``"PROJ-42"``.
    fields:
        A dict of field names to new values (replaces the field).
        Example: ``{"summary": "New title"}``.
    update:
        A dict of field names to edit operations (add/remove/set).
        Example: ``{"labels": [{"add": "urgent"}]}``.

    Returns
    -------
    bool
        *True* if the update succeeded (HTTP 204), *False* otherwise.

    """
    body: dict[str, Any] = {}
    if fields:
        body["fields"] = fields
    if update:
        body["update"] = update

    if not body:
        return True  # nothing to do

    resp = session.put(
        f"{base_url}/rest/api/3/issue/{issue_key}",
        json=body,
        timeout=30,
    )

    if resp.status_code == 204:
        return True

    if resp.status_code == 404:
        print(
            f"{C.RED}Error:{C.RESET} Issue {C.BOLD}{issue_key}{C.RESET} not found.",
            file=sys.stderr,
        )
        return False

    _print_api_error(f"Update issue {issue_key}", resp)
    return False


def jira_get_transitions(
    session: requests.Session,
    base_url: str,
    issue_key: str,
) -> list[dict[str, Any]]:
    """List the available workflow transitions for an issue.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    issue_key:
        The issue key, e.g. ``"PROJ-42"``.

    Returns
    -------
    list[dict[str, Any]]
        A list of transition dicts, each containing at least ``id``
        and ``name`` keys.  Returns an empty list on error.

    """
    resp = session.get(
        f"{base_url}/rest/api/3/issue/{issue_key}/transitions",
        timeout=30,
    )

    if resp.status_code != 200:
        _print_api_error(f"GET transitions for {issue_key}", resp)
        return []

    data: dict[str, Any] = resp.json()
    result: list[dict[str, Any]] = data.get("transitions", [])
    return result


def jira_transition_issue(
    session: requests.Session,
    base_url: str,
    issue_key: str,
    transition_id: str,
) -> bool:
    """Perform a workflow transition on an issue.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    issue_key:
        The issue key, e.g. ``"PROJ-42"``.
    transition_id:
        The numeric transition ID (as a string).

    Returns
    -------
    bool
        *True* if the transition succeeded (HTTP 204), *False* otherwise.

    """
    resp = session.post(
        f"{base_url}/rest/api/3/issue/{issue_key}/transitions",
        json={"transition": {"id": transition_id}},
        timeout=30,
    )

    if resp.status_code == 204:
        return True

    if resp.status_code == 404:
        print(
            f"{C.RED}Error:{C.RESET} Issue {C.BOLD}{issue_key}{C.RESET} not found.",
            file=sys.stderr,
        )
        return False

    _print_api_error(f"Transition issue {issue_key}", resp)
    return False


def jira_search_assignable_users(
    session: requests.Session,
    base_url: str,
    issue_key: str,
    query: str,
    *,
    max_results: int = 10,
) -> list[dict[str, Any]]:
    """Search for users assignable to a specific issue.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    issue_key:
        The issue key to scope the search to.
    query:
        Search string matched against display name, email, etc.
    max_results:
        Maximum number of users to return.

    Returns
    -------
    list[dict[str, Any]]
        A list of user dicts (containing ``accountId``,
        ``displayName``, etc.).

    """
    params: dict[str, Any] = {
        "issueKey": issue_key,
        "query": query,
        "maxResults": max_results,
    }
    resp = session.get(
        f"{base_url}/rest/api/3/user/assignable/search",
        params=params,
        timeout=30,
    )

    if resp.status_code != 200:
        _print_api_error(f"Search assignable users for {issue_key}", resp)
        return []

    result: list[dict[str, Any]] = resp.json()
    return result


def jira_create_issue(
    session: requests.Session,
    base_url: str,
    fields: dict[str, Any],
) -> dict[str, Any] | None:
    """Create a new Jira issue.

    Uses ``POST /rest/api/3/issue`` with the provided fields payload.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    fields:
        A dict of field names to values for the new issue.
        Must include at least ``project``, ``summary``, and
        ``issuetype``.

    Returns
    -------
    dict[str, Any] | None
        The created issue dict (containing ``id``, ``key``, ``self``),
        or *None* if the request failed.

    """
    resp = session.post(
        f"{base_url}/rest/api/3/issue",
        json={"fields": fields},
        timeout=30,
    )

    if resp.status_code == 201:
        result: dict[str, Any] = resp.json()
        return result

    _print_api_error("Create issue", resp)
    return None


def jira_create_issue_link(
    session: requests.Session,
    base_url: str,
    *,
    link_type: str,
    inward_key: str,
    outward_key: str,
) -> bool:
    """Create a link between two Jira issues.

    Uses ``POST /rest/api/3/issueLink``.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    link_type:
        The name of the link type (e.g. ``"Cloners"``).
    inward_key:
        The issue key for the inward side of the link (e.g. the clone).
    outward_key:
        The issue key for the outward side of the link (e.g. the original).

    Returns
    -------
    bool
        *True* if the link was created (HTTP 201), *False* otherwise.

    """
    body: dict[str, Any] = {
        "type": {"name": link_type},
        "inwardIssue": {"key": inward_key},
        "outwardIssue": {"key": outward_key},
    }

    resp = session.post(
        f"{base_url}/rest/api/3/issueLink",
        json=body,
        timeout=30,
    )

    if resp.status_code == 201:
        return True

    _print_api_error("Create issue link", resp)
    return False


def jira_clone_issue(
    session: requests.Session,
    base_url: str,
    source_key: str,
    *,
    summary_override: str | None = None,
    target_project: str | None = None,
    link: bool = True,
) -> dict[str, Any] | None:
    """Clone a Jira issue by fetching it and creating a copy.

    Copies the following fields from the source issue: ``summary``,
    ``description`` (with ``mediaInline`` nodes converted to text),
    ``issuetype``, ``priority``, ``labels``, ``components``,
    ``fixVersions``, ``assignee``, and ``parent``.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    source_key:
        The key of the issue to clone (e.g. ``"PROJ-42"``).
    summary_override:
        If provided, use this as the new issue's summary instead of
        the default ``"Clone of <KEY>: <original summary>"``.
    target_project:
        If provided, create the clone in this project (key) instead
        of the source issue's project.
    link:
        If *True* (default), create a "Cloners" link between the
        clone and the original issue.

    Returns
    -------
    dict[str, Any] | None
        The created issue dict (containing ``id``, ``key``, ``self``),
        or *None* if cloning failed at any stage.

    """
    # 1. Fetch the source issue.
    source = jira_get_issue(session, base_url, source_key, fields=DETAIL_FIELDS)
    if source is None:
        return None

    src_fields: dict[str, Any] = source.get("fields", {})

    # 2. Build the fields payload for the new issue.
    original_summary = src_fields.get("summary", source_key)
    new_summary = summary_override or f"Clone of {source_key}: {original_summary}"

    project_key = target_project or (src_fields.get("project", {}) or {}).get("key")
    if not project_key:
        print(
            f"{C.RED}Error:{C.RESET} Cannot determine project for {C.BOLD}{source_key}{C.RESET}.",
            file=sys.stderr,
        )
        return None

    new_fields: dict[str, Any] = {
        "project": {"key": project_key},
        "summary": new_summary,
    }

    # Issue type — use ID to avoid name ambiguity across projects.
    issuetype = src_fields.get("issuetype")
    if issuetype and issuetype.get("id"):
        new_fields["issuetype"] = {"id": issuetype["id"]}

    # Description — copy ADF document, replacing any mediaInline nodes with
    # plain text.  mediaInline nodes reference media by an internal file ID
    # that is only valid for the original issue's attachments; the clone will
    # not have those attachments, so the references would be dangling.
    description = src_fields.get("description")
    if description:
        new_fields["description"] = adf_replace_media_inline(description)

    # Priority — use ID.
    priority = src_fields.get("priority")
    if priority and priority.get("id"):
        new_fields["priority"] = {"id": priority["id"]}

    # Labels — simple list of strings.
    labels = src_fields.get("labels")
    if labels:
        new_fields["labels"] = list(labels)

    # Components — use IDs.
    components = src_fields.get("components")
    if components:
        new_fields["components"] = [{"id": c["id"]} for c in components if c.get("id")]

    # Fix versions — use IDs.
    fix_versions = src_fields.get("fixVersions")
    if fix_versions:
        new_fields["fixVersions"] = [{"id": v["id"]} for v in fix_versions if v.get("id")]

    # Assignee — use accountId.
    assignee = src_fields.get("assignee")
    if assignee and assignee.get("accountId"):
        new_fields["assignee"] = {"accountId": assignee["accountId"]}

    # Parent — use key to preserve the parent relationship (sub-tasks and
    # next-gen child issues).  Only set when the source issue has a parent.
    parent = src_fields.get("parent")
    if parent and parent.get("key"):
        new_fields["parent"] = {"key": parent["key"]}

    # 3. Create the new issue.
    created = jira_create_issue(session, base_url, new_fields)
    if created is None:
        return None

    # 4. Optionally link the clone to the original.
    if link:
        new_key = created.get("key", "")
        jira_create_issue_link(
            session,
            base_url,
            link_type="Cloners",
            inward_key=new_key,
            outward_key=source_key,
        )

    return created


def jira_assign_issue(
    session: requests.Session,
    base_url: str,
    issue_key: str,
    account_id: str | None,
) -> bool:
    """Assign or unassign a user on an issue.

    Parameters
    ----------
    session:
        An authenticated :class:`requests.Session`.
    base_url:
        The Atlassian Cloud instance URL.
    issue_key:
        The issue key, e.g. ``"PROJ-42"``.
    account_id:
        The ``accountId`` of the user to assign, or *None* to
        unassign the current assignee.

    Returns
    -------
    bool
        *True* if the assignment succeeded (HTTP 204), *False*
        otherwise.

    """
    resp = session.put(
        f"{base_url}/rest/api/3/issue/{issue_key}/assignee",
        json={"accountId": account_id},
        timeout=30,
    )

    if resp.status_code == 204:
        return True

    if resp.status_code == 404:
        print(
            f"{C.RED}Error:{C.RESET} Issue {C.BOLD}{issue_key}{C.RESET} not found.",
            file=sys.stderr,
        )
        return False

    _print_api_error(f"Assign issue {issue_key}", resp)
    return False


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
