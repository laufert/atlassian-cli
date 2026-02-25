"""Shared pytest fixtures for the atlassian-cli test suite."""

from __future__ import annotations

import pytest

from atlassian_cli.formatting.colors import Colors


@pytest.fixture(autouse=True)
def _disable_colors():
    """Disable ANSI colours for all tests so assertions are predictable."""
    Colors.disable()
    yield
    Colors.enable()


@pytest.fixture
def sample_issue_minimal():
    """A minimal Jira issue dict with only the fields used by the list view."""
    return {
        "id": "12345",
        "key": "TEST-1",
        "fields": {
            "summary": "Fix the widget",
            "status": {
                "name": "In Progress",
                "statusCategory": {
                    "key": "indeterminate",
                    "name": "In Progress",
                    "colorName": "yellow",
                },
            },
            "priority": {"name": "Normal", "id": "10000"},
            "issuetype": {"name": "Bug", "id": "10001"},
            "assignee": {
                "displayName": "Tilo Laufer",
                "accountId": "abc123",
                "emailAddress": "tilo@example.com",
            },
            "project": {"key": "TEST", "name": "Test Project"},
            "updated": "2026-02-24T14:59:08.047+0100",
            "labels": ["backend"],
        },
    }


@pytest.fixture
def sample_issue_full(sample_issue_minimal):
    """A full Jira issue dict with all fields used by the detail view."""
    issue = sample_issue_minimal.copy()
    issue["fields"] = {
        **issue["fields"],
        "reporter": {
            "displayName": "Jane Reporter",
            "accountId": "def456",
        },
        "created": "2026-01-19T16:35:17.757+0100",
        "description": {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [
                        {"type": "text", "text": "This is the description."},
                    ],
                },
            ],
        },
        "comment": {
            "comments": [
                {
                    "id": "1001",
                    "author": {
                        "displayName": "Alice Commenter",
                        "accountId": "ghi789",
                    },
                    "created": "2026-02-20T10:00:00.000+0100",
                    "body": {
                        "type": "doc",
                        "version": 1,
                        "content": [
                            {
                                "type": "paragraph",
                                "content": [
                                    {"type": "text", "text": "Looks good!"},
                                ],
                            },
                        ],
                    },
                },
            ],
        },
        "parent": {
            "key": "TEST-0",
            "fields": {
                "summary": "Parent Epic",
                "status": {"name": "To Do"},
            },
        },
        "subtasks": [
            {
                "key": "TEST-2",
                "fields": {
                    "summary": "Sub-task one",
                    "status": {"name": "Done"},
                },
            },
        ],
        "issuelinks": [
            {
                "id": "5001",
                "type": {
                    "name": "Blocks",
                    "inward": "is blocked by",
                    "outward": "blocks",
                },
                "outwardIssue": {
                    "key": "TEST-99",
                    "fields": {
                        "summary": "Blocked ticket",
                        "status": {"name": "To Do"},
                    },
                },
            },
        ],
        "fixVersions": [{"name": "v1.0"}],
        "components": [{"name": "Backend"}],
        "resolution": None,
        "attachment": [
            {
                "id": "10001",
                "filename": "screenshot.png",
                "size": 204800,
                "mimeType": "image/png",
                "author": {
                    "displayName": "Alice Commenter",
                    "accountId": "ghi789",
                },
                "created": "2026-01-20T09:00:00.000+0100",
            },
            {
                "id": "10002",
                "filename": "design-spec.pdf",
                "size": 1048576,
                "mimeType": "application/pdf",
                "author": {
                    "displayName": "Jane Reporter",
                    "accountId": "def456",
                },
                "created": "2026-01-21T11:30:00.000+0100",
            },
        ],
    }
    return issue


@pytest.fixture
def sample_remote_links():
    """Sample remote links (web links) as returned by the Jira remote link API."""
    return [
        {
            "id": 2001,
            "object": {
                "url": "https://example.com/docs/overview",
                "title": "Project Documentation",
            },
        },
        {
            "id": 2002,
            "object": {
                "url": "https://github.com/org/repo/pull/42",
                "title": "PR #42 — Fix login flow",
            },
        },
    ]


@pytest.fixture
def adf_doc_simple():
    """A simple ADF document with a single paragraph."""
    return {
        "type": "doc",
        "version": 1,
        "content": [
            {
                "type": "paragraph",
                "content": [
                    {"type": "text", "text": "Hello, world!"},
                ],
            },
        ],
    }


@pytest.fixture
def adf_doc_complex():
    """A complex ADF document exercising many node types."""
    return {
        "type": "doc",
        "version": 1,
        "content": [
            {
                "type": "heading",
                "attrs": {"level": 2},
                "content": [{"type": "text", "text": "Title"}],
            },
            {
                "type": "paragraph",
                "content": [
                    {"type": "text", "text": "Bold text", "marks": [{"type": "strong"}]},
                    {"type": "text", "text": " and "},
                    {"type": "text", "text": "italic", "marks": [{"type": "em"}]},
                    {"type": "text", "text": "."},
                ],
            },
            {
                "type": "bulletList",
                "content": [
                    {
                        "type": "listItem",
                        "content": [
                            {
                                "type": "paragraph",
                                "content": [{"type": "text", "text": "Item A"}],
                            },
                        ],
                    },
                    {
                        "type": "listItem",
                        "content": [
                            {
                                "type": "paragraph",
                                "content": [{"type": "text", "text": "Item B"}],
                            },
                        ],
                    },
                ],
            },
            {
                "type": "codeBlock",
                "attrs": {"language": "python"},
                "content": [{"type": "text", "text": "print('hi')"}],
            },
            {
                "type": "blockquote",
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": "A wise quote."}],
                    },
                ],
            },
            {"type": "rule"},
            {
                "type": "orderedList",
                "content": [
                    {
                        "type": "listItem",
                        "content": [
                            {
                                "type": "paragraph",
                                "content": [{"type": "text", "text": "First"}],
                            },
                        ],
                    },
                    {
                        "type": "listItem",
                        "content": [
                            {
                                "type": "paragraph",
                                "content": [{"type": "text", "text": "Second"}],
                            },
                        ],
                    },
                ],
            },
            {
                "type": "panel",
                "attrs": {"panelType": "warning"},
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": "Watch out!"}],
                    },
                ],
            },
            {
                "type": "table",
                "content": [
                    {
                        "type": "tableRow",
                        "content": [
                            {
                                "type": "tableHeader",
                                "content": [
                                    {
                                        "type": "paragraph",
                                        "content": [{"type": "text", "text": "Name"}],
                                    },
                                ],
                            },
                            {
                                "type": "tableHeader",
                                "content": [
                                    {
                                        "type": "paragraph",
                                        "content": [{"type": "text", "text": "Value"}],
                                    },
                                ],
                            },
                        ],
                    },
                    {
                        "type": "tableRow",
                        "content": [
                            {
                                "type": "tableCell",
                                "content": [
                                    {
                                        "type": "paragraph",
                                        "content": [{"type": "text", "text": "foo"}],
                                    },
                                ],
                            },
                            {
                                "type": "tableCell",
                                "content": [
                                    {
                                        "type": "paragraph",
                                        "content": [{"type": "text", "text": "bar"}],
                                    },
                                ],
                            },
                        ],
                    },
                ],
            },
        ],
    }


@pytest.fixture
def mock_cookies():
    """A list of cookie dicts matching the Firefox moz_cookies schema."""
    return [
        {
            "host": "your-instance.atlassian.net",
            "name": "tenant.session.token",
            "value": "eyJhbGciOiJIUzI1NiJ9.fake-token-payload.signature",
            "path": "/",
            "expiry": 9999999999,
            "isSecure": 1,
            "isHttpOnly": 1,
            "sameSite": 0,
        },
        {
            "host": ".your-instance.atlassian.net",
            "name": "ajs_anonymous_id",
            "value": "some-uuid-value",
            "path": "/",
            "expiry": 9999999999,
            "isSecure": 0,
            "isHttpOnly": 0,
            "sameSite": 0,
        },
    ]


# ---------------------------------------------------------------------------
# Board fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_board_scrum():
    """A sample Scrum board dict as returned by the Agile API."""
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
# Board view fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_board_config():
    """A board configuration dict with column-to-status mapping."""
    return {
        "id": 42,
        "name": "My Scrum Board",
        "columnConfig": {
            "columns": [
                {
                    "name": "To Do",
                    "statuses": [{"id": "10001"}],
                },
                {
                    "name": "In Progress",
                    "statuses": [{"id": "10002"}],
                },
                {
                    "name": "Done",
                    "statuses": [{"id": "10003"}],
                },
            ],
        },
    }


@pytest.fixture
def sample_board_view_issues():
    """Issues with status IDs that map to the sample board config columns."""
    return [
        {
            "id": "201",
            "key": "PROJ-20",
            "fields": {
                "summary": "Write unit tests",
                "status": {
                    "id": "10001",
                    "name": "To Do",
                    "statusCategory": {"key": "new"},
                },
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
                "status": {
                    "id": "10003",
                    "name": "Done",
                    "statusCategory": {"key": "done"},
                },
                "priority": {"name": "Low"},
                "issuetype": {"name": "Task"},
                "assignee": None,
                "project": {"key": "PROJ"},
                "updated": "2026-02-18T11:00:00.000+0100",
                "labels": [],
            },
        },
    ]
