"""Jira board formatters — list view (table), detail view (card), and board view (columns).

This module is responsible for all terminal output when displaying Jira
boards, their sprints, and the Kanban-style columnar board view.  It uses
:mod:`atlassian_cli.formatting.colors` for ANSI colouring,
:mod:`atlassian_cli.formatting.dates` for timestamp rendering, and reuses
helpers from :mod:`atlassian_cli.jira.formatter` for issue-level formatting.
"""

from __future__ import annotations

import os
from typing import Any

from atlassian_cli.formatting.colors import C
from atlassian_cli.formatting.dates import parse_date, smart_date
from atlassian_cli.jira.formatter import (
    priority_fmt,
    safe_get,
    status_badge,
    type_icon,
)

# ---------------------------------------------------------------------------
# Unicode box-drawing constants
# ---------------------------------------------------------------------------

_BOX_H = "─"
_BOX_V = "│"
_BOX_TL = "┌"
_BOX_TR = "┐"
_BOX_BL = "└"
_BOX_BR = "┘"
_BOX_TJ = "┬"
_BOX_BJ = "┴"
_BOX_LJ = "├"
_BOX_RJ = "┤"
_BOX_CROSS = "┼"

# ---------------------------------------------------------------------------
# Lookup tables
# ---------------------------------------------------------------------------

BOARD_TYPE_ICONS: dict[str, str] = {
    "scrum": "🏃",
    "kanban": "📋",
    "simple": "📝",
}

DEFAULT_BOARD_ICON: str = "📌"

SPRINT_STATE_COLOURS: dict[str, tuple[str, str]] = {
    "active": ("BG_GREEN", "WHITE"),
    "closed": ("BG_GRAY", "WHITE"),
    "future": ("BG_BLUE", "WHITE"),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _board_type_icon(board_type: str | None) -> str:
    """Return an emoji icon for the given board type.

    Parameters
    ----------
    board_type:
        The board type string (e.g. ``"scrum"``), or *None*.

    Returns
    -------
    str
        An emoji string such as ``"🏃"`` or the default ``"📌"``.

    """
    if not board_type:
        return DEFAULT_BOARD_ICON
    return BOARD_TYPE_ICONS.get(board_type.lower(), DEFAULT_BOARD_ICON)


def _sprint_state_badge(state: str | None) -> str:
    """Format a sprint state with colour.

    Parameters
    ----------
    state:
        The sprint state string (``"active"``, ``"closed"``, ``"future"``),
        or *None*.

    Returns
    -------
    str
        A coloured badge such as ``" active "``.

    """
    if not state:
        return f"{C.DIM}unknown{C.RESET}"
    key = state.lower()
    bg_name, fg_name = SPRINT_STATE_COLOURS.get(key, ("BG_GRAY", "WHITE"))
    bg = str(getattr(C, bg_name, ""))
    fg = str(getattr(C, fg_name, ""))
    return f"{bg}{fg} {state} {C.RESET}"


def _get_terminal_width() -> int:
    """Return the current terminal width, falling back to 120."""
    try:
        return os.get_terminal_size().columns
    except OSError:
        return 120


# ---------------------------------------------------------------------------
# List view
# ---------------------------------------------------------------------------


def format_board_list(
    boards: list[dict[str, Any]],
    base_url: str,
) -> str:
    """Render a compact table of Jira boards.

    Parameters
    ----------
    boards:
        A list of board dicts as returned by the Agile API.
    base_url:
        The Atlassian Cloud base URL (used to print a browser link).

    Returns
    -------
    str
        A multi-line string ready to be printed to the terminal.

    """
    if not boards:
        return f"\n{C.DIM}  No boards found.{C.RESET}\n"

    rows: list[dict[str, Any]] = []
    for board in boards:
        location = board.get("location", {})
        rows.append(
            {
                "id": str(board.get("id", "?")),
                "icon": _board_type_icon(board.get("type")),
                "name": board.get("name", ""),
                "type": board.get("type", "unknown"),
                "project_key": safe_get(location, "projectKey", default=""),
                "project_name": safe_get(location, "projectName", default=""),
            }
        )

    term_width = _get_terminal_width()

    id_w = max(len(r["id"]) for r in rows)
    id_w = max(id_w, 2)  # minimum width for "ID" header
    type_w = max(len(r["type"]) for r in rows)
    type_w = max(type_w, 4)  # minimum width for "Type" header
    proj_w = max(len(r["project_key"]) for r in rows)
    proj_w = max(proj_w, 7)  # minimum width for "Project" header

    # Remaining width goes to board name
    fixed_width = id_w + type_w + proj_w + 24  # padding/icons/separators
    name_w = max(20, term_width - fixed_width)

    lines: list[str] = [""]

    # Header
    header = (
        f"  {C.BOLD}{C.DIM}"
        f"{'':3s}"
        f"{'ID':<{id_w}s}  "
        f"{'Name':<{name_w}s}  "
        f"{'Type':<{type_w}s}  "
        f"{'Project':<{proj_w}s}"
        f"{C.RESET}"
    )
    lines.append(header)
    lines.append(f"  {C.DIM}{'─' * (term_width - 4)}{C.RESET}")

    for r in rows:
        name = str(r["name"])
        if len(name) > name_w:
            name = name[: name_w - 1] + "…"

        line = (
            f"  {r['icon']} "
            f"{C.BOLD}{C.CYAN}{r['id']!s:<{id_w}s}{C.RESET}  "
            f"{name:<{name_w}s}  "
            f"{r['type']!s:<{type_w}s}  "
            f"{C.DIM}{r['project_key']!s:<{proj_w}s}{C.RESET}"
        )
        lines.append(line)

    lines.append("")
    count = len(rows)
    lines.append(f"  {C.DIM}{count} board{'s' if count != 1 else ''}{C.RESET}")
    lines.append(f"  {C.DIM}View in browser: {base_url}/jira/software/projects{C.RESET}")
    lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Detail view
# ---------------------------------------------------------------------------


def format_board_detail(
    board: dict[str, Any],
    base_url: str,
    sprints: list[dict[str, Any]] | None = None,
    active_sprint_issues: list[dict[str, Any]] | None = None,
) -> str:
    """Render a detailed card for a single Jira board.

    Parameters
    ----------
    board:
        A board dict as returned by the Agile board API.
    base_url:
        The Atlassian Cloud base URL.
    sprints:
        Optional list of sprint dicts for the board.
    active_sprint_issues:
        Optional list of issue dicts from the active sprint.

    Returns
    -------
    str
        A multi-line string ready to be printed to the terminal.

    """
    board_id: int = board.get("id", 0)
    name: str = board.get("name", "")
    board_type: str = board.get("type", "unknown")
    location: dict[str, Any] = board.get("location", {})
    project_key: str = safe_get(location, "projectKey", default="N/A")
    project_name: str = safe_get(location, "projectName", default="N/A")

    term_width = _get_terminal_width()
    box_width = min(term_width - 4, 100)
    label_w = 14

    lines: list[str] = []

    def _row(label: str, value: str) -> None:
        lines.append(f"  {C.DIM}{label + ':':<{label_w}}{C.RESET} {value}")

    # ── Header ──
    lines.append("")
    lines.append(f"  {C.DIM}{'━' * box_width}{C.RESET}")
    lines.append(
        f"  {_board_type_icon(board_type)} "
        f"{C.BOLD}{C.CYAN}Board #{board_id}{C.RESET}  "
        f"{C.BOLD}{name}{C.RESET}"
    )
    lines.append(f"  {C.DIM}{'━' * box_width}{C.RESET}")

    # ── Metadata ──
    lines.append("")
    _row("Type", f"{_board_type_icon(board_type)} {board_type}")
    _row("Project", f"{project_key} — {project_name}")
    url = f"{base_url}/jira/software/projects/{project_key}/boards/{board_id}"
    _row("URL", f"{C.UNDERLINE}{url}{C.RESET}")

    # ── Sprints ──
    if sprints is not None:
        lines.append("")
        lines.append(f"  {C.BOLD}Sprints ({len(sprints)}){C.RESET}")
        if sprints:
            lines.append(f"  {C.DIM}{'─' * (box_width - 2)}{C.RESET}")
            for sprint in sprints:
                sprint_id = sprint.get("id", "?")
                sprint_name = sprint.get("name", "Unnamed")
                sprint_state = sprint.get("state", "unknown")
                state_str = _sprint_state_badge(sprint_state)

                start_date_str = sprint.get("startDate")
                end_date_str = sprint.get("endDate")

                date_range = ""
                if start_date_str or end_date_str:
                    start_dt = parse_date(start_date_str)
                    end_dt = parse_date(end_date_str)
                    start_fmt = smart_date(start_dt) if start_dt else "?"
                    end_fmt = smart_date(end_dt) if end_dt else "?"
                    date_range = f"  {C.DIM}{start_fmt} → {end_fmt}{C.RESET}"

                goal = sprint.get("goal", "")

                lines.append(f"    {C.CYAN}#{sprint_id}{C.RESET} {sprint_name}  {state_str}")
                if date_range:
                    lines.append(f"      {date_range}")
                if goal:
                    max_goal = box_width - 10
                    goal_preview = goal if len(goal) <= max_goal else goal[: max_goal - 1] + "…"
                    lines.append(f"      {C.DIM}Goal: {goal_preview}{C.RESET}")
            lines.append(f"  {C.DIM}{'─' * (box_width - 2)}{C.RESET}")
        else:
            lines.append(f"  {C.DIM}  No sprints found.{C.RESET}")

    # ── Active Sprint Issues ──
    if active_sprint_issues is not None:
        lines.append("")
        active_sprint_name = _find_active_sprint_name(sprints)
        header_label = (
            f"Active Sprint Issues ({len(active_sprint_issues)})"
            if not active_sprint_name
            else f"{active_sprint_name} — Issues ({len(active_sprint_issues)})"
        )
        lines.append(f"  {C.BOLD}{header_label}{C.RESET}")
        if active_sprint_issues:
            lines.append(f"  {C.DIM}{'─' * (box_width - 2)}{C.RESET}")
            lines.extend(_format_issue_rows(active_sprint_issues, box_width))
            lines.append(f"  {C.DIM}{'─' * (box_width - 2)}{C.RESET}")
        else:
            lines.append(f"  {C.DIM}  No issues in the active sprint.{C.RESET}")

    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Board view (Kanban-style columns)
# ---------------------------------------------------------------------------


def format_board_view(
    board: dict[str, Any],
    base_url: str,
    columns: list[dict[str, Any]],
    issues: list[dict[str, Any]],
    sprint_names: list[str] | None = None,
) -> str:
    """Render a Kanban-style columnar board view mimicking the Jira browser.

    Issues are grouped into columns based on their status.  Each column
    shows compact issue cards with the type icon, key, summary, and
    assignee — similar to what you see in the Jira board view for an
    active sprint.

    Parameters
    ----------
    board:
        A board dict as returned by the Agile board API.
    base_url:
        The Atlassian Cloud base URL.
    columns:
        A list of column dicts from the board configuration.  Each dict
        must have a ``"name"`` key and a ``"statuses"`` list whose
        elements have an ``"id"`` key.
    issues:
        A list of issue dicts to display on the board.
    sprint_names:
        Optional list of active sprint names (shown in the header).

    Returns
    -------
    str
        A multi-line string ready to be printed to the terminal.

    """
    board_id: int = board.get("id", 0)
    board_name: str = board.get("name", "")
    board_type: str = board.get("type", "unknown")
    location: dict[str, Any] = board.get("location", {})
    project_key: str = safe_get(location, "projectKey", default="N/A")

    term_width = _get_terminal_width()

    lines: list[str] = []

    # ── Header ──
    lines.append("")
    header_label = (
        f"{_board_type_icon(board_type)} "
        f"{C.BOLD}{C.CYAN}Board #{board_id}{C.RESET}  "
        f"{C.BOLD}{board_name}{C.RESET}"
    )
    if sprint_names:
        sprint_label = ", ".join(sprint_names)
        header_label += f"  {C.DIM}—{C.RESET}  {_sprint_state_badge('active')} {sprint_label}"
    lines.append(f"  {header_label}")
    url = f"{base_url}/jira/software/projects/{project_key}/boards/{board_id}"
    lines.append(f"  {C.DIM}{url}{C.RESET}")
    lines.append("")

    if not columns:
        lines.append(f"  {C.DIM}No column configuration available.{C.RESET}")
        lines.append("")
        return "\n".join(lines)

    # ── Map issues into columns ──
    column_issues = _bucket_issues_by_column(columns, issues)

    # ── Compute column widths ──
    num_cols = len(columns)
    # Account for border characters: num_cols + 1 vertical bars, plus 2 leading spaces
    available = term_width - 2 - (num_cols + 1)
    col_w = max(18, available // num_cols)

    # ── Render the board grid ──
    lines.extend(_render_column_grid(columns, column_issues, col_w))

    # ── Footer ──
    total = len(issues)
    lines.append(f"  {C.DIM}{total} issue{'s' if total != 1 else ''} on the board{C.RESET}")
    lines.append("")
    return "\n".join(lines)


def _bucket_issues_by_column(
    columns: list[dict[str, Any]],
    issues: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """Group issues into columns based on status-to-column mapping.

    Parameters
    ----------
    columns:
        Column configuration list from the board configuration API.
    issues:
        Issue dicts containing ``fields.status.id``.

    Returns
    -------
    dict[str, list[dict[str, Any]]]
        A mapping of column name → list of issue dicts.

    """
    # Build a lookup: status id → column name
    status_to_column: dict[str, str] = {}
    for col in columns:
        col_name = col.get("name", "")
        for st in col.get("statuses", []):
            sid = st.get("id", "")
            if sid:
                status_to_column[str(sid)] = col_name

    result: dict[str, list[dict[str, Any]]] = {col.get("name", ""): [] for col in columns}

    for issue in issues:
        fields: dict[str, Any] = issue.get("fields", {})
        status: dict[str, Any] = fields.get("status", {})
        status_id = str(status.get("id", ""))
        status_name = status.get("name", "")

        col_name = status_to_column.get(status_id)
        # Fallback: try matching by status name against column name
        if col_name is None:
            for c in columns:
                if c.get("name", "").lower() == status_name.lower():
                    col_name = c.get("name", "")
                    break
        # Last resort: put in first column
        if col_name is None:
            col_name = columns[0].get("name", "") if columns else ""

        if col_name in result:
            result[col_name].append(issue)

    return result


def _render_column_grid(
    columns: list[dict[str, Any]],
    column_issues: dict[str, list[dict[str, Any]]],
    col_w: int,
) -> list[str]:
    """Render the box-drawing grid with issue cards inside columns.

    Parameters
    ----------
    columns:
        Column configuration list.
    column_issues:
        Mapping of column name → list of issue dicts.
    col_w:
        Character width for each column (inner width, excluding borders).

    Returns
    -------
    list[str]
        Formatted lines making up the board grid.

    """
    col_names = [c.get("name", "") for c in columns]
    num_cols = len(col_names)

    # ── Build card lines for each column ──
    col_cards: list[list[str]] = []
    for name in col_names:
        issues = column_issues.get(name, [])
        col_cards.append(_render_issue_cards(issues, col_w))

    # Pad all columns to the same height
    max_rows = max((len(c) for c in col_cards), default=0)
    empty_cell = " " * col_w
    for cards in col_cards:
        while len(cards) < max_rows:
            cards.append(empty_cell)

    lines: list[str] = []

    # ── Top border ──
    top = _BOX_TL + _BOX_TJ.join(_BOX_H * col_w for _ in range(num_cols)) + _BOX_TR
    lines.append(f"  {top}")

    # ── Header row (column names with issue counts) ──
    header_cells: list[str] = []
    for name in col_names:
        count = len(column_issues.get(name, []))
        label = f"{name} ({count})"
        if len(label) > col_w - 2:
            label = label[: col_w - 3] + "…"
        cell = f" {C.BOLD}{label}{C.RESET}"
        # Pad to col_w accounting for invisible ANSI codes
        visible_len = 1 + len(label)  # leading space + label
        pad = col_w - visible_len
        cell += " " * max(0, pad)
        header_cells.append(cell)
    lines.append(f"  {_BOX_V}{_BOX_V.join(header_cells)}{_BOX_V}")

    # ── Header separator ──
    sep = _BOX_LJ + _BOX_CROSS.join(_BOX_H * col_w for _ in range(num_cols)) + _BOX_RJ
    lines.append(f"  {sep}")

    # ── Body rows ──
    for row_idx in range(max_rows):
        cells: list[str] = []
        for col_idx in range(num_cols):
            cells.append(col_cards[col_idx][row_idx])
        lines.append(f"  {_BOX_V}{_BOX_V.join(cells)}{_BOX_V}")

    # ── Bottom border ──
    bottom = _BOX_BL + _BOX_BJ.join(_BOX_H * col_w for _ in range(num_cols)) + _BOX_BR
    lines.append(f"  {bottom}")

    return lines


def _render_issue_cards(
    issues: list[dict[str, Any]],
    col_w: int,
) -> list[str]:
    """Render compact issue cards that fit inside a single column.

    Each issue card occupies 3-4 lines:
    1. icon + key + priority
    2. summary (truncated)
    3. assignee (if present)
    4. blank separator line

    Parameters
    ----------
    issues:
        Issue dicts for this column.
    col_w:
        Available character width (inner column width).

    Returns
    -------
    list[str]
        A list of padded line strings (each exactly *col_w* characters
        of visible content).

    """
    card_lines: list[str] = []
    inner_w = col_w - 2  # 1 char padding on each side

    for i, issue in enumerate(issues):
        fields: dict[str, Any] = issue.get("fields", {})
        key = issue.get("key", "???")
        icon = type_icon(fields.get("issuetype"))
        summary = fields.get("summary", "")
        priority = fields.get("priority")
        assignee = fields.get("assignee")

        # Line 1: icon key  priority
        prio_str = priority_fmt(priority)
        key_part = f"{icon} {C.CYAN}{key}{C.RESET}"
        # Visible length of key_part: icon(1-2) + space + key
        key_visible = len(icon) + 1 + len(key)
        prio_visible = len(priority.get("name", "—")) if priority else 1
        gap = inner_w - key_visible - prio_visible
        if gap < 1:
            gap = 1
        line1 = f" {key_part}{' ' * gap}{prio_str} "
        # Pad with spaces to reach col_w visible width
        visible1 = 1 + key_visible + gap + prio_visible + 1
        line1 += " " * max(0, col_w - visible1)
        card_lines.append(line1)

        # Line 2: summary (truncated)
        if len(summary) > inner_w:
            summary = summary[: inner_w - 1] + "…"
        line2 = f" {summary:<{inner_w}s} "
        card_lines.append(line2)

        # Line 3: assignee
        if assignee and isinstance(assignee, dict):
            name = assignee.get("displayName", "Unassigned")
        else:
            name = "Unassigned"
        assignee_str = f"👤 {name}"
        if len(assignee_str) > inner_w:
            assignee_str = assignee_str[: inner_w - 1] + "…"
        fmt_assignee = f"{C.DIM}{assignee_str}{C.RESET}"
        visible_assignee = len(assignee_str)
        pad_assignee = inner_w - visible_assignee
        line3 = f" {fmt_assignee}{' ' * max(0, pad_assignee)} "
        card_lines.append(line3)

        # Separator between cards (blank line), except after last card
        if i < len(issues) - 1:
            card_lines.append(" " * col_w)

    return card_lines


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _find_active_sprint_name(
    sprints: list[dict[str, Any]] | None,
) -> str | None:
    """Return the name of the first active sprint, or *None*."""
    if not sprints:
        return None
    for sprint in sprints:
        if sprint.get("state", "").lower() == "active":
            return sprint.get("name")
    return None


def _format_issue_rows(
    issues: list[dict[str, Any]],
    box_width: int,
) -> list[str]:
    """Render compact issue rows for embedding in the board detail view.

    Parameters
    ----------
    issues:
        A list of issue dicts.
    box_width:
        Available width for rendering.

    Returns
    -------
    list[str]
        Formatted lines (without leading/trailing separators).

    """
    lines: list[str] = []

    if not issues:
        return lines

    key_w = max(len(issue.get("key", "")) for issue in issues)
    # Leave room for icon, key, status badge, padding
    sum_w = max(15, box_width - key_w - 30)

    for issue in issues:
        f: dict[str, Any] = issue.get("fields", {})
        key = issue.get("key", "???")
        icon = type_icon(f.get("issuetype"))
        summary = f.get("summary", "")
        status = f.get("status", {})
        priority = f.get("priority")

        if len(summary) > sum_w:
            summary = summary[: sum_w - 1] + "…"

        status_str = status_badge(status)
        prio_str = priority_fmt(priority)

        lines.append(
            f"    {icon} "
            f"{C.CYAN}{key:<{key_w}s}{C.RESET}  "
            f"{summary:<{sum_w}s}  "
            f"{status_str}  "
            f"{prio_str}"
        )

    return lines
