"""Jira ticket formatters — list view (table) and detail view (card).

This module is responsible for all terminal output when displaying Jira
issues.  It uses :mod:`atlassian_cli.formatting.colors` for ANSI
colouring, :mod:`atlassian_cli.formatting.dates` for timestamp
rendering, and :mod:`atlassian_cli.formatting.adf` for converting
Atlassian Document Format descriptions/comments to plain text.
"""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import quote

from atlassian_cli.formatting.adf import adf_to_text
from atlassian_cli.formatting.colors import C
from atlassian_cli.formatting.dates import parse_date, relative_time, smart_date

# ---------------------------------------------------------------------------
# Lookup tables
# ---------------------------------------------------------------------------

STATUS_CATEGORY_COLOURS: dict[str, tuple[str, str]] = {
    "new": ("BG_BLUE", "WHITE"),
    "indeterminate": ("BG_YELLOW", "WHITE"),
    "done": ("BG_GREEN", "WHITE"),
    "undefined": ("BG_GRAY", "WHITE"),
}

PRIORITY_COLOUR_NAMES: dict[str, list[str]] = {
    "highest": ["RED", "BOLD"],
    "high": ["RED"],
    "medium": ["YELLOW"],
    "normal": ["YELLOW"],
    "low": ["GREEN"],
    "lowest": ["GREEN", "DIM"],
}

ISSUETYPE_ICONS: dict[str, str] = {
    "epic": "📦",
    "story": "📗",
    "task": "✅",
    "sub-task": "  ↳",
    "subtask": "  ↳",
    "bug": "🐛",
    "improvement": "💡",
    "new feature": "🌟",
    "spike": "🔬",
    "change": "🔄",
}

DEFAULT_ICON: str = "📋"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def safe_get(val: Any, *keys: str, default: str = "N/A") -> str:
    """Safely drill into nested dicts, returning *default* on any miss.

    Parameters
    ----------
    val:
        The root value (typically a ``dict``).
    *keys:
        A sequence of string keys to follow.
    default:
        Fallback if any key is missing or *val* is not a dict.

    Returns
    -------
    str
        The stringified leaf value, or *default*.

    """
    current: Any = val
    for k in keys:
        if isinstance(current, dict):
            current = current.get(k)
        else:
            return default
    return str(current) if current is not None else default


def _resolve_colour(name: str) -> str:
    """Look up an ANSI code on :class:`C` by attribute *name*."""
    return str(getattr(C, name, ""))


def status_badge(status: dict[str, Any]) -> str:
    """Format a status name with colour based on its category.

    Parameters
    ----------
    status:
        The ``status`` field dict from a Jira issue.

    Returns
    -------
    str
        A terminal-formatted badge such as ``" In Progress "``.

    """
    name = status.get("name", "Unknown")
    cat_key = safe_get(status, "statusCategory", "key", default="undefined")
    bg_name, fg_name = STATUS_CATEGORY_COLOURS.get(cat_key, ("BG_GRAY", "WHITE"))
    bg = _resolve_colour(bg_name)
    fg = _resolve_colour(fg_name)
    return f"{bg}{fg} {name} {C.RESET}"


def priority_fmt(priority: dict[str, Any] | None) -> str:
    """Format a priority name with colour.

    Parameters
    ----------
    priority:
        The ``priority`` field dict, or *None*.

    Returns
    -------
    str
        A coloured priority string, or a dimmed dash.

    """
    if not priority:
        return f"{C.DIM}—{C.RESET}"
    name: str = priority.get("name", "—")
    colour_names = PRIORITY_COLOUR_NAMES.get(name.lower(), [])
    colour = "".join(_resolve_colour(n) for n in colour_names)
    return f"{colour}{name}{C.RESET}"


def type_icon(issuetype: dict[str, Any] | None) -> str:
    """Return an emoji icon for the given issue type.

    Parameters
    ----------
    issuetype:
        The ``issuetype`` field dict, or *None*.

    Returns
    -------
    str
        An emoji string such as ``"🐛"`` or the default ``"📋"``.

    """
    name = safe_get(issuetype, "name", default="").lower()
    return ISSUETYPE_ICONS.get(name, DEFAULT_ICON)


def _get_terminal_width() -> int:
    """Return the current terminal width, falling back to 120."""
    try:
        return os.get_terminal_size().columns
    except OSError:
        return 120


# ---------------------------------------------------------------------------
# List view
# ---------------------------------------------------------------------------


def format_ticket_list(
    issues: list[dict[str, Any]],
    base_url: str,
    jql: str | None = None,
) -> str:
    """Render a compact table of Jira issues.

    Parameters
    ----------
    issues:
        A list of issue dicts as returned by the Jira search API.
    base_url:
        The Atlassian Cloud base URL (used to print a browser link).
    jql:
        The JQL query used to fetch the issues.  When provided the
        footer includes a clickable browser link with the full query.

    Returns
    -------
    str
        A multi-line string ready to be printed to the terminal.

    """
    if not issues:
        return f"\n{C.DIM}  No tickets found.{C.RESET}\n"

    rows: list[dict[str, Any]] = []
    for issue in issues:
        f: dict[str, Any] = issue.get("fields", {})
        rows.append(
            {
                "key": issue.get("key", "???"),
                "icon": type_icon(f.get("issuetype")),
                "summary": f.get("summary", ""),
                "status": f.get("status", {}),
                "priority": f.get("priority"),
                "project": safe_get(f, "project", "key", default=""),
                "updated": relative_time(parse_date(f.get("updated"))),
                "labels": f.get("labels", []),
            }
        )

    term_width = _get_terminal_width()

    key_w = max(len(str(r["key"])) for r in rows)
    proj_w = max(len(str(r["project"])) for r in rows)
    upd_w = max(len(str(r["updated"])) for r in rows)
    fixed_width = key_w + proj_w + upd_w + 30
    sum_w = max(20, term_width - fixed_width)

    lines: list[str] = [""]

    # Header
    header = (
        f"  {C.BOLD}{C.DIM}"
        f"{'':3s}"
        f"{'Key':<{key_w}s}  "
        f"{'Project':<{proj_w}s}  "
        f"{'Summary':<{sum_w}s}  "
        f"{'Status':<12s}  "
        f"{'Priority':<8s}  "
        f"{'Updated':<{upd_w}s}"
        f"{C.RESET}"
    )
    lines.append(header)
    lines.append(f"  {C.DIM}{'─' * (term_width - 4)}{C.RESET}")

    for r in rows:
        summary = str(r["summary"])
        if len(summary) > sum_w:
            summary = summary[: sum_w - 1] + "…"

        status_str = status_badge(r["status"])
        status_name = (
            r["status"].get("name", "Unknown") if isinstance(r["status"], dict) else "Unknown"
        )
        status_padding = max(0, 12 - len(status_name) - 2)

        prio_str = priority_fmt(r["priority"])
        prio_name = safe_get(r["priority"], "name", default="—") if r["priority"] else "—"
        prio_padding = max(0, 8 - len(prio_name))

        line = (
            f"  {r['icon']} "
            f"{C.BOLD}{C.CYAN}{r['key']!s:<{key_w}s}{C.RESET}  "
            f"{C.DIM}{r['project']!s:<{proj_w}s}{C.RESET}  "
            f"{summary:<{sum_w}s}  "
            f"{status_str}{' ' * status_padding}  "
            f"{prio_str}{' ' * prio_padding}  "
            f"{C.DIM}{r['updated']!s:<{upd_w}s}{C.RESET}"
        )
        lines.append(line)

    lines.append("")
    count = len(rows)
    lines.append(f"  {C.DIM}{count} ticket{'s' if count != 1 else ''}{C.RESET}")
    browser_url = f"{base_url}/issues/?jql={quote(jql, safe='')}" if jql else f"{base_url}/issues/"
    lines.append(f"  {C.DIM}View in browser: {browser_url}{C.RESET}")
    lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Detail view
# ---------------------------------------------------------------------------


def _format_file_size(size_bytes: int) -> str:
    """Format a file size in bytes as a human-readable string.

    Parameters
    ----------
    size_bytes:
        The size in bytes.

    Returns
    -------
    str
        A compact human-readable size like ``"1.2 KB"`` or ``"3.4 MB"``.

    """
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"


def format_ticket_detail(
    issue: dict[str, Any],
    base_url: str,
    show_comments: bool = False,
    show_full: bool = False,
    remote_links: list[dict[str, Any]] | None = None,
) -> str:
    """Render a detailed card for a single Jira issue.

    Parameters
    ----------
    issue:
        An issue dict as returned by the Jira issue API.
    base_url:
        The Atlassian Cloud base URL.
    show_comments:
        If *True*, display the comments section.
    show_full:
        If *True*, display the full description **and** comments.
    remote_links:
        A list of remote link dicts as returned by the Jira remote link
        API.  If *None* or empty, the Web Links section is omitted.

    Returns
    -------
    str
        A multi-line string ready to be printed to the terminal.

    """
    f: dict[str, Any] = issue.get("fields", {})
    key: str = issue.get("key", "???")
    summary: str = f.get("summary", "")
    status: dict[str, Any] = f.get("status", {})
    priority: dict[str, Any] | None = f.get("priority")
    issuetype: dict[str, Any] = f.get("issuetype", {})
    assignee: dict[str, Any] | None = f.get("assignee")
    reporter: dict[str, Any] | None = f.get("reporter")
    project: dict[str, Any] = f.get("project", {})
    created: str | None = f.get("created")
    updated: str | None = f.get("updated")
    labels: list[str] = f.get("labels", [])
    description: Any = f.get("description")
    parent: dict[str, Any] | None = f.get("parent")
    subtasks: list[dict[str, Any]] = f.get("subtasks") or []
    issuelinks: list[dict[str, Any]] = f.get("issuelinks") or []
    fix_versions: list[dict[str, Any]] = f.get("fixVersions") or []
    components: list[dict[str, Any]] = f.get("components") or []
    resolution: dict[str, Any] | None = f.get("resolution")
    attachments: list[dict[str, Any]] = f.get("attachment") or []
    comments_data: Any = f.get("comment", {})

    url = f"{base_url}/browse/{key}"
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
        f"  {type_icon(issuetype)} {C.BOLD}{C.CYAN}{key}{C.RESET}  {C.BOLD}{summary}{C.RESET}"
    )
    lines.append(f"  {C.DIM}{'━' * box_width}{C.RESET}")

    # ── Metadata ──
    lines.append("")
    _row("Type", f"{type_icon(issuetype)} {safe_get(issuetype, 'name')}")
    _row("Status", status_badge(status))
    _row("Priority", priority_fmt(priority))
    _row("Project", f"{safe_get(project, 'key')} — {safe_get(project, 'name')}")

    if parent:
        parent_key = safe_get(parent, "key")
        parent_summary = safe_get(parent, "fields", "summary", default="")
        _row("Parent", f"{C.CYAN}{parent_key}{C.RESET} {parent_summary}")

    assignee_str = safe_get(assignee, "displayName") if assignee else f"{C.DIM}Unassigned{C.RESET}"
    _row("Assignee", assignee_str)
    _row("Reporter", safe_get(reporter, "displayName") if reporter else "N/A")

    created_dt = parse_date(created)
    updated_dt = parse_date(updated)
    _row("Created", smart_date(created_dt))
    _row("Updated", smart_date(updated_dt))

    if resolution:
        _row("Resolution", safe_get(resolution, "name"))

    if labels:
        label_str = " ".join(f"{C.BG_GRAY}{C.WHITE} {lbl} {C.RESET}" for lbl in labels)
        _row("Labels", label_str)

    if components:
        comp_str = ", ".join(safe_get(comp, "name") for comp in components)
        _row("Components", comp_str)

    if fix_versions:
        ver_str = ", ".join(safe_get(v, "name") for v in fix_versions)
        _row("Fix Versions", ver_str)

    _row("URL", f"{C.UNDERLINE}{url}{C.RESET}")

    # ── Links ──
    if issuelinks:
        lines.append("")
        lines.append(f"  {C.BOLD}Links{C.RESET}")
        for link in issuelinks:
            link_type: dict[str, Any] = link.get("type", {})
            if "outwardIssue" in link:
                direction = link_type.get("outward", "relates to")
                linked = link["outwardIssue"]
            elif "inwardIssue" in link:
                direction = link_type.get("inward", "relates to")
                linked = link["inwardIssue"]
            else:
                continue
            linked_key = linked.get("key", "???")
            linked_summary = safe_get(linked, "fields", "summary", default="")
            linked_status = safe_get(linked, "fields", "status", "name", default="")
            lines.append(
                f"    {C.DIM}{direction}{C.RESET} "
                f"{C.CYAN}{linked_key}{C.RESET} "
                f"{linked_summary}"
                f" {C.DIM}[{linked_status}]{C.RESET}"
            )

    # ── Subtasks ──
    if subtasks:
        lines.append("")
        lines.append(f"  {C.BOLD}Subtasks{C.RESET}")
        for sub in subtasks:
            sub_key = sub.get("key", "???")
            sub_summary = safe_get(sub, "fields", "summary", default="")
            sub_status = safe_get(sub, "fields", "status", "name", default="")
            lines.append(
                f"    ↳ {C.CYAN}{sub_key}{C.RESET} {sub_summary} {C.DIM}[{sub_status}]{C.RESET}"
            )

    # ── Attachments ──
    if attachments:
        lines.append("")
        lines.append(f"  {C.BOLD}Attachments ({len(attachments)}){C.RESET}")
        for att in attachments:
            filename: str = att.get("filename", "unknown")
            size: int = att.get("size", 0)
            author_name: str = safe_get(att, "author", "displayName", default="Unknown")
            att_created = relative_time(parse_date(att.get("created")))
            lines.append(
                f"    📎 {C.CYAN}{filename}{C.RESET}"
                f"  {C.DIM}{_format_file_size(size)}"
                f"  {author_name}  {att_created}{C.RESET}"
            )

    # ── Web Links ──
    if remote_links:
        lines.append("")
        lines.append(f"  {C.BOLD}Web Links ({len(remote_links)}){C.RESET}")
        for rlink in remote_links:
            obj: dict[str, Any] = rlink.get("object", {})
            link_title: str = obj.get("title", "")
            link_url: str = obj.get("url", "")
            if not link_url:
                continue
            if link_title:
                lines.append(
                    f"    🔗 {link_title}  {C.UNDERLINE}{link_url}{C.RESET}"
                )
            else:
                lines.append(f"    🔗 {C.UNDERLINE}{link_url}{C.RESET}")

    # ── Description ──
    lines.extend(
        _format_description_section(
            description,
            show_full=show_full,
            show_comments=show_comments,
            box_width=box_width,
        )
    )

    # ── Comments ──
    comments: list[dict[str, Any]] = (
        comments_data.get("comments", []) if isinstance(comments_data, dict) else []
    )
    lines.extend(
        _format_comments_section(
            comments,
            show_comments=show_comments,
            show_full=show_full,
            box_width=box_width,
        )
    )

    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Section renderers (description & comments)
# ---------------------------------------------------------------------------


def _format_description_section(
    description: Any,
    *,
    show_full: bool,
    show_comments: bool,
    box_width: int,
) -> list[str]:
    """Render the description section as a list of lines."""
    lines: list[str] = []

    if not description:
        return lines

    if show_full or show_comments:
        lines.append("")
        lines.append(f"  {C.BOLD}Description{C.RESET}")
        lines.append(f"  {C.DIM}{'─' * (box_width - 2)}{C.RESET}")
        desc_text = adf_to_text(description)
        for line in desc_text.rstrip("\n").split("\n"):
            lines.append(f"  {line}")
        lines.append(f"  {C.DIM}{'─' * (box_width - 2)}{C.RESET}")
    else:
        desc_text = adf_to_text(description).strip()
        preview_lines = desc_text.split("\n")[:3]
        if preview_lines:
            lines.append("")
            lines.append(
                f"  {C.BOLD}Description{C.RESET} "
                f"{C.DIM}(use --full or --comments to expand){C.RESET}"
            )
            for line in preview_lines:
                if len(line) > box_width:
                    line = line[: box_width - 1] + "…"
                lines.append(f"  {C.DIM}{line}{C.RESET}")
            if len(desc_text.split("\n")) > 3:
                lines.append(f"  {C.DIM}  …{C.RESET}")

    return lines


def _format_comments_section(
    comments: list[dict[str, Any]],
    *,
    show_comments: bool,
    show_full: bool,
    box_width: int,
) -> list[str]:
    """Render the comments section as a list of lines."""
    lines: list[str] = []

    if not comments:
        return lines

    if show_comments or show_full:
        lines.append("")
        lines.append(f"  {C.BOLD}Comments ({len(comments)}){C.RESET}")
        lines.append(f"  {C.DIM}{'─' * (box_width - 2)}{C.RESET}")
        for i, comment in enumerate(comments):
            author = safe_get(comment, "author", "displayName", default="Unknown")
            created_str = relative_time(parse_date(comment.get("created")))
            body = adf_to_text(comment.get("body"))

            lines.append(f"  {C.BOLD}{author}{C.RESET}  {C.DIM}{created_str}{C.RESET}")
            for line in body.rstrip("\n").split("\n"):
                lines.append(f"    {line}")
            if i < len(comments) - 1:
                lines.append(f"  {C.DIM}{'· ' * ((box_width - 2) // 2)}{C.RESET}")
        lines.append(f"  {C.DIM}{'─' * (box_width - 2)}{C.RESET}")
    else:
        lines.append("")
        count = len(comments)
        lines.append(
            f"  {C.DIM}{count} comment{'s' if count != 1 else ''} (use --comments to show){C.RESET}"
        )

    return lines
