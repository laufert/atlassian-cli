"""Atlassian Document Format (ADF) utilities.

This module provides two complementary converters:

- **``adf_to_text``** — render an ADF JSON tree as human-readable
  terminal output with ANSI formatting.
- **``text_to_adf``** — convert a Markdown-formatted string into an ADF
  ``doc`` node suitable for the Jira Cloud v3 ``description`` field.
- **``adf_replace_media_inline``** — walk an ADF tree and replace every
  ``mediaInline`` node with a plain ``text`` node containing the alt
  text (or a generic ``[attachment]`` placeholder).  Use this before
  copying a description into a cloned issue, where the original media
  file IDs will not be valid.

ADF is a JSON-based document format used by Jira Cloud (API v3) and
Confluence for rich-text fields such as issue descriptions and comments.

Reference
---------
https://developer.atlassian.com/cloud/jira/platform/apis/document/structure/
"""

from __future__ import annotations

import re
from typing import Any

from atlassian_cli.formatting.colors import C

# ---------------------------------------------------------------------------
# Markdown → ADF  (text_to_adf)
# ---------------------------------------------------------------------------

# Inline patterns - order matters: longer/more-specific patterns first.
_INLINE_RE: re.Pattern[str] = re.compile(
    r"\*\*\*(.+?)\*\*\*"  # group 1 - bold+italic
    r"|\*\*(.+?)\*\*"  # group 2 - bold
    r"|\*(.+?)\*"  # group 3 - italic
    r"|~~(.+?)~~"  # group 4 - strikethrough
    r"|`([^`]+)`"  # group 5 - inline code
    r"|\[([^\]]+)\]\(([^)]+)\)",  # group 6,7 - link text, href
)

# Block-level matchers (compiled once).
_HEADING_RE: re.Pattern[str] = re.compile(r"^(#{1,6})\s+(.*)")
_HRULE_RE: re.Pattern[str] = re.compile(r"^(\s*[-*_]\s*){3,}$")
_BULLET_RE: re.Pattern[str] = re.compile(r"^[-*+]\s+(.*)")
_ORDERED_RE: re.Pattern[str] = re.compile(r"^\d+\.\s+(.*)")
_BQUOTE_RE: re.Pattern[str] = re.compile(r"^>\s?(.*)")
_FENCE_RE: re.Pattern[str] = re.compile(r"^```(.*)")
_TABLE_ROW_RE: re.Pattern[str] = re.compile(r"^\|(.+)")
_TABLE_SEP_RE: re.Pattern[str] = re.compile(r"^\|[-:| ]+\|?\s*$")


def text_to_adf(text: str) -> dict[str, Any]:
    """Convert a Markdown string to an ADF document.

    Supported Markdown features:

    *Block-level:*
    headings (``#`` to ``######``), fenced code blocks
    (triple-backtick with optional language), bullet lists
    (``-`` / ``*`` / ``+``), ordered lists (``1.``),
    blockquotes (``>``), horizontal rules (``---``), and
    pipe tables (``| col | col |`` with a separator row).

    *Inline:*
    ``**bold**``, ``*italic*``, ``***bold-italic***``,
    `` `code` ``, ``~~strikethrough~~``,
    and ``[text](url)`` links.

    Each non-blank line that is not part of a multi-line block
    construct (e.g. a fenced code block) is treated as its own
    paragraph -- this preserves the line-per-line visual layout
    that CLI users typically expect.

    Parameters
    ----------
    text:
        The Markdown input string.

    Returns
    -------
    dict[str, Any]
        An ADF ``doc`` node suitable for the Jira Cloud v3
        ``description`` field.

    """
    lines = text.split("\n")
    blocks = _md_parse_blocks(lines)
    if not blocks:
        blocks = [{"type": "paragraph", "content": []}]
    return {"type": "doc", "version": 1, "content": blocks}


# ---------------------------------------------------------------------------
# Block-level parser
# ---------------------------------------------------------------------------


def _md_parse_blocks(lines: list[str]) -> list[dict[str, Any]]:
    """Walk *lines* and return a list of ADF block nodes."""
    blocks: list[dict[str, Any]] = []
    idx = 0
    while idx < len(lines):
        line = lines[idx]

        # ── Fenced code block ──────────────────────────────────────────
        fence = _FENCE_RE.match(line)
        if fence is not None:
            lang = fence.group(1).strip()
            code_lines: list[str] = []
            idx += 1
            while idx < len(lines) and not lines[idx].strip().startswith("```"):
                code_lines.append(lines[idx])
                idx += 1
            if idx < len(lines):
                idx += 1  # skip closing fence
            node: dict[str, Any] = {
                "type": "codeBlock",
                "content": [{"type": "text", "text": "\n".join(code_lines)}],
            }
            if lang:
                node["attrs"] = {"language": lang}
            blocks.append(node)
            continue

        # ── Heading ────────────────────────────────────────────────────
        heading = _HEADING_RE.match(line)
        if heading is not None:
            level = len(heading.group(1))
            blocks.append(
                {
                    "type": "heading",
                    "attrs": {"level": level},
                    "content": _md_parse_inline(heading.group(2)),
                }
            )
            idx += 1
            continue

        # ── Horizontal rule ────────────────────────────────────────────
        if _HRULE_RE.match(line):
            blocks.append({"type": "rule"})
            idx += 1
            continue

        # ── Blockquote (consecutive > lines) ───────────────────────────
        bq = _BQUOTE_RE.match(line)
        if bq is not None:
            quote_lines: list[str] = []
            while idx < len(lines):
                bq_m = _BQUOTE_RE.match(lines[idx])
                if bq_m is None:
                    break
                quote_lines.append(bq_m.group(1))
                idx += 1
            inner = _md_parse_blocks(quote_lines)
            if not inner:
                inner = [{"type": "paragraph", "content": []}]
            blocks.append({"type": "blockquote", "content": inner})
            continue

        # ── Bullet list (consecutive - / * / + lines) ─────────────────
        bl = _BULLET_RE.match(line)
        if bl is not None:
            items: list[dict[str, Any]] = []
            while idx < len(lines):
                bl_m = _BULLET_RE.match(lines[idx])
                if bl_m is None:
                    break
                items.append(_md_list_item(bl_m.group(1)))
                idx += 1
            blocks.append({"type": "bulletList", "content": items})
            continue

        # ── Ordered list (consecutive N. lines) ───────────────────────
        ol = _ORDERED_RE.match(line)
        if ol is not None:
            oitems: list[dict[str, Any]] = []
            while idx < len(lines):
                ol_m = _ORDERED_RE.match(lines[idx])
                if ol_m is None:
                    break
                oitems.append(_md_list_item(ol_m.group(1)))
                idx += 1
            blocks.append({"type": "orderedList", "content": oitems})
            continue

        # ── Blank line → empty paragraph (preserves visual spacing) ───
        if not line.strip():
            blocks.append({"type": "paragraph", "content": []})
            idx += 1
            continue

        # ── Markdown pipe table ────────────────────────────────────────
        if (
            _TABLE_ROW_RE.match(line)
            and idx + 1 < len(lines)
            and _TABLE_SEP_RE.match(lines[idx + 1])
        ):
            table_lines: list[str] = []
            while idx < len(lines) and _TABLE_ROW_RE.match(lines[idx]):
                table_lines.append(lines[idx])
                idx += 1
            # table_lines[0] = header row
            # table_lines[1] = separator row  (skip it)
            # table_lines[2:] = data rows
            header_cells = _split_table_row(table_lines[0])
            adf_table_rows: list[dict[str, Any]] = [
                {
                    "type": "tableRow",
                    "content": [_md_table_cell(c, header=True) for c in header_cells],
                }
            ]
            for row_str in table_lines[2:]:
                cells = _split_table_row(row_str)
                adf_table_rows.append(
                    {
                        "type": "tableRow",
                        "content": [_md_table_cell(c) for c in cells],
                    }
                )
            blocks.append(
                {
                    "type": "table",
                    "attrs": {"isNumberColumnEnabled": False, "layout": "default"},
                    "content": adf_table_rows,
                }
            )
            continue

        # ── Regular paragraph (single line with inline formatting) ────
        blocks.append(
            {"type": "paragraph", "content": _md_parse_inline(line)}
        )
        idx += 1

    return blocks


def _md_list_item(text: str) -> dict[str, Any]:
    """Wrap *text* in an ADF ``listItem`` → ``paragraph`` structure."""
    return {
        "type": "listItem",
        "content": [{"type": "paragraph", "content": _md_parse_inline(text)}],
    }


def _split_table_row(line: str) -> list[str]:
    """Split a Markdown table row string into a list of cell text values.

    Leading and trailing pipe characters are stripped before splitting so
    that ``| a | b |`` and ``a | b`` both yield ``["a", "b"]``.

    Parameters
    ----------
    line:
        A single Markdown table row, e.g. ``"| foo | bar |"``.

    Returns
    -------
    list[str]
        Stripped cell strings in column order.

    """
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _md_table_cell(text: str, *, header: bool = False) -> dict[str, Any]:
    """Build an ADF ``tableCell`` or ``tableHeader`` node.

    Parameters
    ----------
    text:
        Markdown text for the cell content (inline formatting is parsed).
    header:
        When ``True`` the node type is ``tableHeader``; otherwise
        ``tableCell``.

    Returns
    -------
    dict[str, Any]
        An ADF table cell node.

    """
    cell_type = "tableHeader" if header else "tableCell"
    return {
        "type": cell_type,
        "attrs": {},
        "content": [{"type": "paragraph", "content": _md_parse_inline(text)}],
    }


# ---------------------------------------------------------------------------
# Inline parser
# ---------------------------------------------------------------------------


def _md_parse_inline(text: str) -> list[dict[str, Any]]:
    """Parse Markdown inline formatting into a list of ADF inline nodes."""
    nodes: list[dict[str, Any]] = []
    last_end = 0

    for m in _INLINE_RE.finditer(text):
        # Plain text before this match.
        if m.start() > last_end:
            nodes.append({"type": "text", "text": text[last_end : m.start()]})

        if m.group(1) is not None:  # ***bold-italic***
            nodes.append(
                {
                    "type": "text",
                    "text": m.group(1),
                    "marks": [{"type": "strong"}, {"type": "em"}],
                }
            )
        elif m.group(2) is not None:  # **bold**
            nodes.append(
                {
                    "type": "text",
                    "text": m.group(2),
                    "marks": [{"type": "strong"}],
                }
            )
        elif m.group(3) is not None:  # *italic*
            nodes.append(
                {
                    "type": "text",
                    "text": m.group(3),
                    "marks": [{"type": "em"}],
                }
            )
        elif m.group(4) is not None:  # ~~strikethrough~~
            nodes.append(
                {
                    "type": "text",
                    "text": m.group(4),
                    "marks": [{"type": "strike"}],
                }
            )
        elif m.group(5) is not None:  # `code`
            nodes.append(
                {
                    "type": "text",
                    "text": m.group(5),
                    "marks": [{"type": "code"}],
                }
            )
        elif m.group(6) is not None:  # [text](url)
            nodes.append(
                {
                    "type": "text",
                    "text": m.group(6),
                    "marks": [
                        {"type": "link", "attrs": {"href": m.group(7)}},
                    ],
                }
            )

        last_end = m.end()

    # Trailing plain text.
    if last_end < len(text):
        nodes.append({"type": "text", "text": text[last_end:]})

    # Ensure we never return an empty list for non-empty input.
    if not nodes and text:
        nodes.append({"type": "text", "text": text})

    return nodes


# ---------------------------------------------------------------------------
# ADF → text  (adf_to_text)
# ---------------------------------------------------------------------------


def adf_to_text(node: Any, indent: int = 0) -> str:
    """Convert an ADF node tree to a plain-text string.

    Parameters
    ----------
    node:
        A parsed ADF JSON value — typically a ``dict`` with at least a
        ``"type"`` key, but *None*, bare strings, and other scalars are
        handled gracefully.
    indent:
        Current nesting depth (used for list indentation).

    Returns
    -------
    str
        A human-readable plain-text rendering of the document.

    """
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if not isinstance(node, dict):
        return str(node)

    node_type: str = node.get("type", "")
    content: list[Any] = node.get("content", [])
    text_val: str = node.get("text", "")

    # -- Leaf nodes ----------------------------------------------------------

    if node_type == "text":
        return _render_text_marks(text_val, node.get("marks", []))

    if node_type == "inlineCard":
        url = node.get("attrs", {}).get("url", "")
        return f"[{C.UNDERLINE}{url}{C.RESET}]"

    if node_type == "mention":
        mention_text = node.get("attrs", {}).get("text", text_val)
        return f"@{mention_text}"

    if node_type == "emoji":
        return str(node.get("attrs", {}).get("shortName", ""))

    if node_type == "hardBreak":
        return "\n"

    # -- Recursive children --------------------------------------------------

    parts: list[str] = [adf_to_text(child, indent=indent) for child in content]
    joined = "".join(parts)

    # -- Block wrappers ------------------------------------------------------

    if node_type == "doc":
        return joined

    if node_type == "paragraph":
        return joined + "\n"

    if node_type == "heading":
        level = int(node.get("attrs", {}).get("level", 1))
        prefix = "#" * level
        return f"\n{C.BOLD}{prefix} {joined}{C.RESET}\n"

    if node_type == "blockquote":
        lines = joined.strip().split("\n")
        return "\n".join(f"  {C.DIM}│{C.RESET} {line}" for line in lines) + "\n"

    if node_type == "codeBlock":
        lang = node.get("attrs", {}).get("language", "")
        header = f"  {C.DIM}┌── {lang}{C.RESET}\n" if lang else f"  {C.DIM}┌──{C.RESET}\n"
        body_lines = joined.strip().split("\n")
        body = "\n".join(f"  {C.DIM}│{C.RESET} {C.CYAN}{line}{C.RESET}" for line in body_lines)
        footer = f"\n  {C.DIM}└──{C.RESET}\n"
        return header + body + footer

    if node_type == "bulletList":
        items: list[str] = []
        for child in content:
            item_text = adf_to_text(child, indent=indent + 1).strip()
            items.append(f"{'  ' * indent}  • {item_text}")
        return "\n".join(items) + "\n"

    if node_type == "orderedList":
        ordered_items: list[str] = []
        for i, child in enumerate(content, 1):
            item_text = adf_to_text(child, indent=indent + 1).strip()
            ordered_items.append(f"{'  ' * indent}  {i}. {item_text}")
        return "\n".join(ordered_items) + "\n"

    if node_type == "listItem":
        return joined

    if node_type == "rule":
        return f"  {'─' * 40}\n"

    if node_type == "mediaInline":
        attrs = node.get("attrs", {}) or {}
        alt = attrs.get("alt", "")
        media_type = attrs.get("type", "")
        label = alt or media_type or "attachment"
        return f"[{C.DIM}media: {label}{C.RESET}]"

    if node_type in ("mediaSingle", "media", "mediaGroup"):
        media_type = node.get("attrs", {}).get("type", "")
        alt = node.get("attrs", {}).get("alt", "")
        suffix = f" — {alt}" if alt else ""
        return f"  [{C.DIM}media: {media_type or 'attachment'}{suffix}{C.RESET}]\n"

    if node_type == "table":
        return _render_table(node) + "\n"

    if node_type in ("tableRow", "tableHeader", "tableCell"):
        return joined

    if node_type == "panel":
        panel_type = node.get("attrs", {}).get("panelType", "info")
        icons = {
            "info": "ℹ️",  # noqa: RUF001
            "note": "📝",
            "warning": "⚠️",
            "error": "❌",
            "success": "✅",
        }
        icon = icons.get(panel_type, "ℹ️")  # noqa: RUF001
        lines = joined.strip().split("\n")
        return "\n".join(f"  {icon} {line}" for line in lines) + "\n"

    if node_type == "expand":
        title = node.get("attrs", {}).get("title", "")
        header = f"  {C.DIM}▸ {title}{C.RESET}\n" if title else ""
        return header + joined

    if node_type == "status":
        status_text = node.get("attrs", {}).get("text", "")
        return f"[{status_text}]"

    # -- Fallback: pass children through ------------------------------------
    return joined


# ---------------------------------------------------------------------------
# ADF tree sanitisation
# ---------------------------------------------------------------------------


def adf_replace_media_inline(node: Any) -> Any:
    """Recursively replace ``mediaInline`` nodes in an ADF tree with text nodes.

    ``mediaInline`` nodes reference media by an internal file ID that is only
    valid for the original issue's attachment.  When cloning an issue the
    description is copied as-is, which would leave dangling media references
    in the clone.  This function walks the ADF tree and substitutes every
    ``mediaInline`` node with a plain ``{"type": "text", "text": "…"}`` node
    whose content is the ``alt`` attribute value, falling back to the media
    ``type``, and finally to the literal string ``"attachment"``.

    All other node types are left unchanged; the function returns a *new*
    dict (shallow-copy of the original) so the source document is not mutated.

    Parameters
    ----------
    node:
        Any ADF value — typically a ``dict``, but *None*, strings, and other
        scalars are returned unchanged.

    Returns
    -------
    Any
        A new ADF value with ``mediaInline`` nodes replaced by ``text`` nodes.

    """
    if not isinstance(node, dict):
        return node

    node_type: str = node.get("type", "")

    if node_type == "mediaInline":
        attrs: dict[str, Any] = node.get("attrs", {}) or {}
        alt: str = attrs.get("alt", "")
        media_type: str = attrs.get("type", "")
        label: str = alt or media_type or "attachment"
        return {"type": "text", "text": f"[{label}]"}

    content: list[Any] | None = node.get("content")
    if content is None:
        return node

    return {**node, "content": [adf_replace_media_inline(child) for child in content]}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _render_text_marks(text: str, marks: list[Any]) -> str:
    """Apply ADF *marks* (bold, italic, code, link, …) to a text fragment."""
    result = text
    for mark in marks:
        mark_type: str = mark.get("type", "")
        if mark_type == "strong":
            result = f"{C.BOLD}{result}{C.RESET}"
        elif mark_type == "em":
            result = f"{C.ITALIC}{result}{C.RESET}"
        elif mark_type == "code":
            result = f"{C.CYAN}`{result}`{C.RESET}"
        elif mark_type == "link":
            href = mark.get("attrs", {}).get("href", "")
            result = f"{result} ({C.UNDERLINE}{href}{C.RESET})"
        elif mark_type == "strike":
            result = f"{C.DIM}~~{result}~~{C.RESET}"
        elif mark_type == "underline":
            result = f"{C.UNDERLINE}{result}{C.RESET}"
    return result


def _render_table(table_node: dict[str, Any]) -> str:
    """Render an ADF ``table`` node as a simple ASCII-art table."""
    rows: list[list[str]] = []
    for row_node in table_node.get("content", []):
        cells: list[str] = []
        for cell_node in row_node.get("content", []):
            cell_text = adf_to_text(cell_node).strip().replace("\n", " ")
            cells.append(cell_text)
        rows.append(cells)

    if not rows:
        return ""

    max_cols = max(len(r) for r in rows)
    col_widths = [0] * max_cols
    for row in rows:
        for i, cell in enumerate(row):
            col_widths[i] = max(col_widths[i], len(cell))

    lines: list[str] = []
    separator = "  +" + "+".join("-" * (w + 2) for w in col_widths) + "+"
    lines.append(separator)
    for row in rows:
        row_cells: list[str] = []
        for i in range(max_cols):
            val = row[i] if i < len(row) else ""
            row_cells.append(f" {val:<{col_widths[i]}} ")
        lines.append("  |" + "|".join(row_cells) + "|")
        lines.append(separator)

    return "\n".join(lines)
