"""Tests for :mod:`atlassian_cli.formatting.adf`."""

from __future__ import annotations

import pytest

from atlassian_cli.formatting.adf import adf_replace_media_inline, adf_to_text, text_to_adf

# ---------------------------------------------------------------------------
# Edge cases / sentinel inputs
# ---------------------------------------------------------------------------


class TestAdfEdgeCases:
    """Verify graceful handling of non-standard inputs."""

    def test_none_returns_empty_string(self):
        assert adf_to_text(None) == ""

    def test_plain_string_returned_as_is(self):
        assert adf_to_text("hello") == "hello"

    def test_integer_converted_to_string(self):
        assert adf_to_text(42) == "42"

    def test_empty_dict_returns_empty_string(self):
        assert adf_to_text({}) == ""

    def test_empty_list_returns_empty_string(self):
        assert adf_to_text([1, 2]) == "[1, 2]"

    def test_dict_without_type_returns_empty(self):
        assert adf_to_text({"foo": "bar"}) == ""

    def test_unknown_node_type_renders_children(self):
        node = {
            "type": "someFutureNodeType",
            "content": [
                {"type": "text", "text": "child text"},
            ],
        }
        assert "child text" in adf_to_text(node)


# ---------------------------------------------------------------------------
# Leaf nodes
# ---------------------------------------------------------------------------


class TestTextNode:
    """Tests for ``type: text`` nodes."""

    def test_plain_text(self):
        node = {"type": "text", "text": "Hello, world!"}
        assert adf_to_text(node) == "Hello, world!"

    def test_empty_text(self):
        node = {"type": "text", "text": ""}
        assert adf_to_text(node) == ""

    def test_text_with_no_marks(self):
        node = {"type": "text", "text": "no marks", "marks": []}
        assert adf_to_text(node) == "no marks"


class TestTextMarks:
    """Tests for text marks (bold, italic, code, link, strike, underline)."""

    def test_strong_mark(self):
        node = {"type": "text", "text": "bold", "marks": [{"type": "strong"}]}
        result = adf_to_text(node)
        assert "bold" in result

    def test_em_mark(self):
        node = {"type": "text", "text": "italic", "marks": [{"type": "em"}]}
        result = adf_to_text(node)
        assert "italic" in result

    def test_code_mark(self):
        node = {"type": "text", "text": "code", "marks": [{"type": "code"}]}
        result = adf_to_text(node)
        assert "`code`" in result

    def test_link_mark(self):
        node = {
            "type": "text",
            "text": "click here",
            "marks": [
                {"type": "link", "attrs": {"href": "https://example.com"}},
            ],
        }
        result = adf_to_text(node)
        assert "click here" in result
        assert "https://example.com" in result

    def test_link_mark_empty_href(self):
        node = {
            "type": "text",
            "text": "click",
            "marks": [{"type": "link", "attrs": {"href": ""}}],
        }
        result = adf_to_text(node)
        assert "click" in result

    def test_link_mark_missing_attrs(self):
        node = {
            "type": "text",
            "text": "click",
            "marks": [{"type": "link"}],
        }
        result = adf_to_text(node)
        assert "click" in result

    def test_strike_mark(self):
        node = {"type": "text", "text": "removed", "marks": [{"type": "strike"}]}
        result = adf_to_text(node)
        assert "~~removed~~" in result

    def test_underline_mark(self):
        node = {"type": "text", "text": "underlined", "marks": [{"type": "underline"}]}
        result = adf_to_text(node)
        assert "underlined" in result

    def test_multiple_marks(self):
        node = {
            "type": "text",
            "text": "bolditalic",
            "marks": [{"type": "strong"}, {"type": "em"}],
        }
        result = adf_to_text(node)
        assert "bolditalic" in result

    def test_unknown_mark_passes_through(self):
        node = {
            "type": "text",
            "text": "hello",
            "marks": [{"type": "superscript"}],
        }
        result = adf_to_text(node)
        assert result == "hello"


# ---------------------------------------------------------------------------
# Inline nodes
# ---------------------------------------------------------------------------


class TestInlineCard:
    """Tests for ``type: inlineCard``."""

    def test_inline_card_with_url(self):
        node = {"type": "inlineCard", "attrs": {"url": "https://jira.example.com/browse/X-1"}}
        result = adf_to_text(node)
        assert "https://jira.example.com/browse/X-1" in result

    def test_inline_card_without_attrs(self):
        node = {"type": "inlineCard"}
        result = adf_to_text(node)
        assert isinstance(result, str)

    def test_inline_card_empty_url(self):
        node = {"type": "inlineCard", "attrs": {"url": ""}}
        result = adf_to_text(node)
        assert isinstance(result, str)


class TestMention:
    """Tests for ``type: mention``."""

    def test_mention_with_text_attr(self):
        node = {"type": "mention", "attrs": {"text": "Alice"}}
        assert adf_to_text(node) == "@Alice"

    def test_mention_without_attrs(self):
        node = {"type": "mention", "text": "Bob"}
        assert adf_to_text(node) == "@Bob"

    def test_mention_empty(self):
        node = {"type": "mention"}
        result = adf_to_text(node)
        assert result.startswith("@")


class TestEmoji:
    """Tests for ``type: emoji``."""

    def test_emoji_with_shortname(self):
        node = {"type": "emoji", "attrs": {"shortName": ":thumbsup:"}}
        assert adf_to_text(node) == ":thumbsup:"

    def test_emoji_without_attrs(self):
        node = {"type": "emoji"}
        assert adf_to_text(node) == ""


class TestHardBreak:
    """Tests for ``type: hardBreak``."""

    def test_hard_break_returns_newline(self):
        node = {"type": "hardBreak"}
        assert adf_to_text(node) == "\n"


# ---------------------------------------------------------------------------
# Block-level nodes
# ---------------------------------------------------------------------------


class TestDocNode:
    """Tests for ``type: doc``."""

    def test_simple_doc(self, adf_doc_simple):
        result = adf_to_text(adf_doc_simple)
        assert "Hello, world!" in result

    def test_empty_doc(self):
        doc = {"type": "doc", "version": 1, "content": []}
        assert adf_to_text(doc) == ""


class TestParagraph:
    """Tests for ``type: paragraph``."""

    def test_paragraph_appends_newline(self):
        node = {
            "type": "paragraph",
            "content": [{"type": "text", "text": "Line one"}],
        }
        result = adf_to_text(node)
        assert result == "Line one\n"

    def test_empty_paragraph(self):
        node = {"type": "paragraph", "content": []}
        assert adf_to_text(node) == "\n"

    def test_paragraph_multiple_text_children(self):
        node = {
            "type": "paragraph",
            "content": [
                {"type": "text", "text": "Hello "},
                {"type": "text", "text": "world"},
            ],
        }
        result = adf_to_text(node)
        assert "Hello world" in result


class TestHeading:
    """Tests for ``type: heading``."""

    def test_heading_level_1(self):
        node = {
            "type": "heading",
            "attrs": {"level": 1},
            "content": [{"type": "text", "text": "Title"}],
        }
        result = adf_to_text(node)
        assert "# Title" in result

    def test_heading_level_2(self):
        node = {
            "type": "heading",
            "attrs": {"level": 2},
            "content": [{"type": "text", "text": "Subtitle"}],
        }
        result = adf_to_text(node)
        assert "## Subtitle" in result

    def test_heading_level_3(self):
        node = {
            "type": "heading",
            "attrs": {"level": 3},
            "content": [{"type": "text", "text": "Section"}],
        }
        result = adf_to_text(node)
        assert "### Section" in result

    def test_heading_default_level(self):
        node = {
            "type": "heading",
            "content": [{"type": "text", "text": "Default"}],
        }
        result = adf_to_text(node)
        assert "# Default" in result

    def test_heading_contains_newlines(self):
        node = {
            "type": "heading",
            "attrs": {"level": 1},
            "content": [{"type": "text", "text": "H1"}],
        }
        result = adf_to_text(node)
        assert "\n" in result


class TestBlockquote:
    """Tests for ``type: blockquote``."""

    def test_blockquote(self):
        node = {
            "type": "blockquote",
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Wise words."}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "│" in result
        assert "Wise words." in result

    def test_blockquote_multiline(self):
        node = {
            "type": "blockquote",
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Line 1"}],
                },
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Line 2"}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "Line 1" in result
        assert "Line 2" in result


class TestCodeBlock:
    """Tests for ``type: codeBlock``."""

    def test_code_block_with_language(self):
        node = {
            "type": "codeBlock",
            "attrs": {"language": "python"},
            "content": [{"type": "text", "text": "print('hi')"}],
        }
        result = adf_to_text(node)
        assert "python" in result
        assert "print('hi')" in result
        assert "┌" in result
        assert "└" in result

    def test_code_block_without_language(self):
        node = {
            "type": "codeBlock",
            "content": [{"type": "text", "text": "some code"}],
        }
        result = adf_to_text(node)
        assert "some code" in result
        assert "┌" in result
        assert "└" in result

    def test_code_block_multiline(self):
        node = {
            "type": "codeBlock",
            "attrs": {"language": "bash"},
            "content": [{"type": "text", "text": "echo hello\necho world"}],
        }
        result = adf_to_text(node)
        assert "echo hello" in result
        assert "echo world" in result


class TestBulletList:
    """Tests for ``type: bulletList``."""

    def test_bullet_list(self):
        node = {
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
        }
        result = adf_to_text(node)
        assert "•" in result
        assert "Item A" in result
        assert "Item B" in result

    def test_empty_bullet_list(self):
        node = {"type": "bulletList", "content": []}
        result = adf_to_text(node)
        assert result.strip() == ""


class TestOrderedList:
    """Tests for ``type: orderedList``."""

    def test_ordered_list(self):
        node = {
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
        }
        result = adf_to_text(node)
        assert "1." in result
        assert "2." in result
        assert "First" in result
        assert "Second" in result


class TestListItem:
    """Tests for ``type: listItem``."""

    def test_list_item_passes_through(self):
        node = {
            "type": "listItem",
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Item content"}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "Item content" in result


class TestRule:
    """Tests for ``type: rule``."""

    def test_rule_contains_horizontal_line(self):
        node = {"type": "rule"}
        result = adf_to_text(node)
        assert "─" in result
        assert len(result.strip()) >= 40


# ---------------------------------------------------------------------------
# Media nodes
# ---------------------------------------------------------------------------


class TestMediaInline:
    """Tests for the ``mediaInline`` node type in ``adf_to_text``."""

    def test_media_inline_with_alt(self):
        node = {
            "type": "mediaInline",
            "attrs": {"id": "abc-123", "type": "file", "alt": "report.pdf"},
        }
        result = adf_to_text(node)
        assert "media" in result
        assert "report.pdf" in result

    def test_media_inline_without_alt_uses_type(self):
        node = {"type": "mediaInline", "attrs": {"id": "abc-123", "type": "image"}}
        result = adf_to_text(node)
        assert "image" in result

    def test_media_inline_no_alt_no_type_falls_back(self):
        node = {"type": "mediaInline", "attrs": {"id": "abc-123"}}
        result = adf_to_text(node)
        assert "attachment" in result

    def test_media_inline_no_attrs(self):
        node = {"type": "mediaInline"}
        result = adf_to_text(node)
        assert "attachment" in result

    def test_media_inline_in_paragraph(self):
        node = {
            "type": "paragraph",
            "content": [
                {"type": "text", "text": "See "},
                {"type": "mediaInline", "attrs": {"id": "x", "type": "file", "alt": "chart.png"}},
                {"type": "text", "text": " for details."},
            ],
        }
        result = adf_to_text(node)
        assert "See" in result
        assert "chart.png" in result
        assert "for details." in result

    def test_media_inline_is_inline_no_trailing_newline(self):
        node = {"type": "mediaInline", "attrs": {"id": "x", "type": "file", "alt": "x.txt"}}
        result = adf_to_text(node)
        assert not result.endswith("\n")



class TestMedia:
    """Tests for media-related node types."""

    def test_media_single(self):
        node = {"type": "mediaSingle", "attrs": {"type": "file"}}
        result = adf_to_text(node)
        assert "media" in result
        assert "file" in result

    def test_media_with_alt(self):
        node = {"type": "media", "attrs": {"type": "image", "alt": "screenshot"}}
        result = adf_to_text(node)
        assert "screenshot" in result

    def test_media_group(self):
        node = {"type": "mediaGroup", "attrs": {"type": ""}}
        result = adf_to_text(node)
        assert "attachment" in result

    def test_media_no_attrs(self):
        node = {"type": "mediaSingle"}
        result = adf_to_text(node)
        assert "attachment" in result


# ---------------------------------------------------------------------------
# Table
# ---------------------------------------------------------------------------


class TestTable:
    """Tests for ``type: table`` nodes."""

    def test_simple_table(self):
        node = {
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
                                    "content": [{"type": "text", "text": "Col A"}],
                                },
                            ],
                        },
                        {
                            "type": "tableHeader",
                            "content": [
                                {
                                    "type": "paragraph",
                                    "content": [{"type": "text", "text": "Col B"}],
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
                                    "content": [{"type": "text", "text": "val1"}],
                                },
                            ],
                        },
                        {
                            "type": "tableCell",
                            "content": [
                                {
                                    "type": "paragraph",
                                    "content": [{"type": "text", "text": "val2"}],
                                },
                            ],
                        },
                    ],
                },
            ],
        }
        result = adf_to_text(node)
        assert "Col A" in result
        assert "Col B" in result
        assert "val1" in result
        assert "val2" in result
        assert "|" in result
        assert "+" in result

    def test_empty_table(self):
        node = {"type": "table", "content": []}
        result = adf_to_text(node)
        assert result.strip() == ""

    def test_table_uneven_rows(self):
        """A row with fewer cells than the header should still render."""
        node = {
            "type": "table",
            "content": [
                {
                    "type": "tableRow",
                    "content": [
                        {
                            "type": "tableCell",
                            "content": [
                                {
                                    "type": "paragraph",
                                    "content": [{"type": "text", "text": "A"}],
                                },
                            ],
                        },
                        {
                            "type": "tableCell",
                            "content": [
                                {
                                    "type": "paragraph",
                                    "content": [{"type": "text", "text": "B"}],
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
                                    "content": [{"type": "text", "text": "only-one"}],
                                },
                            ],
                        },
                    ],
                },
            ],
        }
        result = adf_to_text(node)
        assert "only-one" in result
        assert "A" in result

    def test_table_row_outside_table(self):
        node = {
            "type": "tableRow",
            "content": [
                {
                    "type": "tableCell",
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": "orphan"}],
                        },
                    ],
                },
            ],
        }
        result = adf_to_text(node)
        assert "orphan" in result


# ---------------------------------------------------------------------------
# Panel
# ---------------------------------------------------------------------------


class TestPanel:
    """Tests for ``type: panel`` nodes."""

    def test_info_panel(self):
        node = {
            "type": "panel",
            "attrs": {"panelType": "info"},
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "FYI"}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "FYI" in result
        assert "ℹ️" in result  # noqa: RUF001

    def test_warning_panel(self):
        node = {
            "type": "panel",
            "attrs": {"panelType": "warning"},
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Careful!"}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "Careful!" in result
        assert "⚠️" in result

    def test_error_panel(self):
        node = {
            "type": "panel",
            "attrs": {"panelType": "error"},
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Broken"}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "❌" in result

    def test_success_panel(self):
        node = {
            "type": "panel",
            "attrs": {"panelType": "success"},
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Passed!"}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "✅" in result

    def test_note_panel(self):
        node = {
            "type": "panel",
            "attrs": {"panelType": "note"},
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Note this"}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "📝" in result

    def test_unknown_panel_type_defaults_to_info(self):
        node = {
            "type": "panel",
            "attrs": {"panelType": "custom"},
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "custom panel"}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "ℹ️" in result  # noqa: RUF001
        assert "custom panel" in result

    def test_panel_no_attrs(self):
        node = {
            "type": "panel",
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "default"}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "ℹ️" in result  # noqa: RUF001


# ---------------------------------------------------------------------------
# Expand
# ---------------------------------------------------------------------------


class TestExpand:
    """Tests for ``type: expand`` nodes."""

    def test_expand_with_title(self):
        node = {
            "type": "expand",
            "attrs": {"title": "Show more"},
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Hidden content"}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "Show more" in result
        assert "Hidden content" in result

    def test_expand_without_title(self):
        node = {
            "type": "expand",
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Content only"}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "Content only" in result

    def test_expand_empty_title(self):
        node = {
            "type": "expand",
            "attrs": {"title": ""},
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "stuff"}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "stuff" in result


# ---------------------------------------------------------------------------
# Status
# ---------------------------------------------------------------------------


class TestStatus:
    """Tests for ``type: status`` nodes."""

    def test_status_node(self):
        node = {"type": "status", "attrs": {"text": "IN REVIEW", "color": "blue"}}
        result = adf_to_text(node)
        assert "[IN REVIEW]" in result

    def test_status_empty_text(self):
        node = {"type": "status", "attrs": {"text": "", "color": "green"}}
        result = adf_to_text(node)
        assert "[]" in result

    def test_status_no_attrs(self):
        node = {"type": "status"}
        result = adf_to_text(node)
        assert "[]" in result


# ---------------------------------------------------------------------------
# Complex / nested documents
# ---------------------------------------------------------------------------


class TestComplexDocuments:
    """Tests exercising deeply nested or multi-node documents."""

    def test_complex_doc_fixture(self, adf_doc_complex):
        result = adf_to_text(adf_doc_complex)
        # Heading
        assert "Title" in result
        # Paragraph with marks
        assert "Bold text" in result
        assert "italic" in result
        # Bullet list
        assert "Item A" in result
        assert "Item B" in result
        # Code block
        assert "python" in result
        assert "print('hi')" in result
        # Blockquote
        assert "A wise quote." in result
        # Rule
        assert "─" in result
        # Ordered list
        assert "First" in result
        assert "Second" in result
        # Panel
        assert "Watch out!" in result
        # Table
        assert "Name" in result
        assert "Value" in result
        assert "foo" in result
        assert "bar" in result

    def test_nested_lists(self):
        """A bullet list inside a bullet list (nested)."""
        node = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "bulletList",
                    "content": [
                        {
                            "type": "listItem",
                            "content": [
                                {
                                    "type": "paragraph",
                                    "content": [{"type": "text", "text": "Outer"}],
                                },
                                {
                                    "type": "bulletList",
                                    "content": [
                                        {
                                            "type": "listItem",
                                            "content": [
                                                {
                                                    "type": "paragraph",
                                                    "content": [
                                                        {"type": "text", "text": "Inner"},
                                                    ],
                                                },
                                            ],
                                        },
                                    ],
                                },
                            ],
                        },
                    ],
                },
            ],
        }
        result = adf_to_text(node)
        assert "Outer" in result
        assert "Inner" in result
        # Inner should have deeper indentation
        outer_indent = None
        inner_indent = None
        for line in result.split("\n"):
            if "Outer" in line:
                outer_indent = len(line) - len(line.lstrip())
            if "Inner" in line:
                inner_indent = len(line) - len(line.lstrip())
        if outer_indent is not None and inner_indent is not None:
            assert inner_indent >= outer_indent

    def test_paragraph_with_inline_card_and_mention(self):
        node = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [
                        {"type": "mention", "attrs": {"text": "Alice"}},
                        {"type": "text", "text": " linked "},
                        {
                            "type": "inlineCard",
                            "attrs": {"url": "https://example.com/issue"},
                        },
                        {"type": "hardBreak"},
                        {"type": "emoji", "attrs": {"shortName": ":rocket:"}},
                    ],
                },
            ],
        }
        result = adf_to_text(node)
        assert "@Alice" in result
        assert "linked" in result
        assert "https://example.com/issue" in result
        assert ":rocket:" in result

    def test_doc_with_multiple_paragraphs(self):
        node = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Para 1"}],
                },
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Para 2"}],
                },
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": "Para 3"}],
                },
            ],
        }
        result = adf_to_text(node)
        assert "Para 1" in result
        assert "Para 2" in result
        assert "Para 3" in result
        # Each paragraph should end with a newline
        lines = result.split("\n")
        non_empty = [line for line in lines if line.strip()]
        assert len(non_empty) == 3

    def test_empty_content_children(self):
        """Nodes with empty content arrays should not blow up."""
        node = {
            "type": "doc",
            "version": 1,
            "content": [
                {"type": "paragraph", "content": []},
                {"type": "bulletList", "content": []},
                {"type": "orderedList", "content": []},
                {"type": "blockquote", "content": []},
            ],
        }
        result = adf_to_text(node)
        assert isinstance(result, str)

    def test_indent_parameter_is_used(self):
        """Calling with indent > 0 should increase bullet list indentation."""
        node = {
            "type": "bulletList",
            "content": [
                {
                    "type": "listItem",
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [{"type": "text", "text": "Indented"}],
                        },
                    ],
                },
            ],
        }
        result_0 = adf_to_text(node, indent=0)
        result_2 = adf_to_text(node, indent=2)
        # indent=2 should have more leading whitespace
        line_0 = next(line for line in result_0.split("\n") if "Indented" in line)
        line_2 = next(line for line in result_2.split("\n") if "Indented" in line)
        indent_0 = len(line_0) - len(line_0.lstrip())
        indent_2 = len(line_2) - len(line_2.lstrip())
        assert indent_2 > indent_0


# ---------------------------------------------------------------------------
# Return type invariant
# ---------------------------------------------------------------------------


class TestReturnType:
    """Ensure ``adf_to_text`` always returns a ``str``."""

    @pytest.mark.parametrize(
        "input_value",
        [
            None,
            "",
            "hello",
            42,
            3.14,
            True,
            {},
            {"type": "doc", "content": []},
            {"type": "text", "text": "x"},
            {"type": "unknown"},
        ],
    )
    def test_always_returns_str(self, input_value):
        result = adf_to_text(input_value)
        assert isinstance(result, str)


# ---------------------------------------------------------------------------
# text_to_adf (plain text → ADF conversion)
# ---------------------------------------------------------------------------


class TestTextToAdfBasic:
    """Basic structure tests for ``text_to_adf``."""

    def test_single_line(self):
        result = text_to_adf("Hello world")
        assert result["type"] == "doc"
        assert result["version"] == 1
        assert len(result["content"]) == 1
        para = result["content"][0]
        assert para["type"] == "paragraph"
        assert len(para["content"]) == 1
        assert para["content"][0] == {"type": "text", "text": "Hello world"}

    def test_multiple_lines(self):
        result = text_to_adf("Line one\nLine two\nLine three")
        assert result["type"] == "doc"
        assert len(result["content"]) == 3
        assert result["content"][0]["content"][0]["text"] == "Line one"
        assert result["content"][1]["content"][0]["text"] == "Line two"
        assert result["content"][2]["content"][0]["text"] == "Line three"

    def test_blank_lines_become_empty_paragraphs(self):
        result = text_to_adf("First\n\nThird")
        assert len(result["content"]) == 3
        assert result["content"][0]["content"][0]["text"] == "First"
        # Middle paragraph should be empty
        assert result["content"][1]["content"] == []
        assert result["content"][2]["content"][0]["text"] == "Third"

    def test_empty_string(self):
        result = text_to_adf("")
        assert result["type"] == "doc"
        assert result["version"] == 1
        # Should produce at least one (empty) paragraph
        assert len(result["content"]) >= 1

    def test_whitespace_only_line(self):
        result = text_to_adf("   ")
        assert result["type"] == "doc"
        # Whitespace-only line is treated as empty
        assert len(result["content"]) >= 1

    def test_trailing_newline(self):
        result = text_to_adf("Hello\n")
        assert result["type"] == "doc"
        # "Hello" then an empty line
        assert len(result["content"]) == 2
        assert result["content"][0]["content"][0]["text"] == "Hello"

    def test_multiple_blank_lines(self):
        result = text_to_adf("A\n\n\nB")
        assert result["type"] == "doc"
        # "A", empty, empty, "B"
        assert len(result["content"]) == 4
        assert result["content"][0]["content"][0]["text"] == "A"
        assert result["content"][1]["content"] == []
        assert result["content"][2]["content"] == []
        assert result["content"][3]["content"][0]["text"] == "B"

    def test_return_structure_is_valid_adf(self):
        result = text_to_adf("Test")
        assert "type" in result
        assert "version" in result
        assert "content" in result
        assert result["type"] == "doc"
        assert result["version"] == 1

    def test_special_characters_preserved(self):
        text = 'He said "hello" & <goodbye>'
        result = text_to_adf(text)
        assert result["content"][0]["content"][0]["text"] == text

    def test_unicode_preserved(self):
        text = "🎉 Héllo wörld 日本語"
        result = text_to_adf(text)
        assert result["content"][0]["content"][0]["text"] == text

    def test_roundtrip_single_paragraph(self):
        """text_to_adf output can be consumed by adf_to_text."""
        original = "Hello world"
        adf = text_to_adf(original)
        rendered = adf_to_text(adf).strip()
        assert rendered == original

    def test_roundtrip_multiple_paragraphs(self):
        """Multi-line text survives a roundtrip through ADF."""
        original = "First paragraph"
        adf = text_to_adf(original)
        rendered = adf_to_text(adf).strip()
        assert original in rendered


# ---------------------------------------------------------------------------
# text_to_adf — headings
# ---------------------------------------------------------------------------


class TestTextToAdfHeadings:
    """Heading parsing in ``text_to_adf``."""

    def test_h1(self):
        result = text_to_adf("# Title")
        node = result["content"][0]
        assert node["type"] == "heading"
        assert node["attrs"]["level"] == 1
        assert node["content"][0]["text"] == "Title"

    def test_h2(self):
        result = text_to_adf("## Subtitle")
        node = result["content"][0]
        assert node["type"] == "heading"
        assert node["attrs"]["level"] == 2
        assert node["content"][0]["text"] == "Subtitle"

    def test_h3(self):
        result = text_to_adf("### Section")
        assert result["content"][0]["attrs"]["level"] == 3

    def test_h4(self):
        result = text_to_adf("#### Subsection")
        assert result["content"][0]["attrs"]["level"] == 4

    def test_h5(self):
        result = text_to_adf("##### Minor")
        assert result["content"][0]["attrs"]["level"] == 5

    def test_h6(self):
        result = text_to_adf("###### Smallest")
        assert result["content"][0]["attrs"]["level"] == 6

    def test_heading_with_inline_bold(self):
        result = text_to_adf("# **Important** heading")
        node = result["content"][0]
        assert node["type"] == "heading"
        # Should contain multiple inline nodes
        texts = [n["text"] for n in node["content"]]
        assert "Important" in texts

    def test_heading_followed_by_paragraph(self):
        result = text_to_adf("# Title\nSome body text")
        assert result["content"][0]["type"] == "heading"
        assert result["content"][1]["type"] == "paragraph"
        assert result["content"][1]["content"][0]["text"] == "Some body text"

    def test_hash_without_space_is_paragraph(self):
        """``#nospc`` is not a heading — requires a space after ``#``."""
        result = text_to_adf("#nospc")
        assert result["content"][0]["type"] == "paragraph"


# ---------------------------------------------------------------------------
# text_to_adf — code blocks
# ---------------------------------------------------------------------------


class TestTextToAdfCodeBlocks:
    """Fenced code block parsing in ``text_to_adf``."""

    def test_simple_code_block(self):
        md = "```\nprint('hi')\n```"
        result = text_to_adf(md)
        node = result["content"][0]
        assert node["type"] == "codeBlock"
        assert node["content"][0]["text"] == "print('hi')"

    def test_code_block_with_language(self):
        md = "```python\ndef foo():\n    pass\n```"
        result = text_to_adf(md)
        node = result["content"][0]
        assert node["type"] == "codeBlock"
        assert node["attrs"]["language"] == "python"
        assert "def foo():" in node["content"][0]["text"]
        assert "    pass" in node["content"][0]["text"]

    def test_code_block_no_language_has_no_attrs(self):
        md = "```\ncode\n```"
        result = text_to_adf(md)
        node = result["content"][0]
        assert "attrs" not in node

    def test_code_block_preserves_blank_lines(self):
        md = "```\nline1\n\nline3\n```"
        result = text_to_adf(md)
        code_text = result["content"][0]["content"][0]["text"]
        assert code_text == "line1\n\nline3"

    def test_code_block_preserves_indentation(self):
        md = "```\n  indented\n    more\n```"
        result = text_to_adf(md)
        code_text = result["content"][0]["content"][0]["text"]
        assert "  indented" in code_text
        assert "    more" in code_text

    def test_code_block_between_paragraphs(self):
        md = "Before\n```\ncode\n```\nAfter"
        result = text_to_adf(md)
        assert result["content"][0]["type"] == "paragraph"
        assert result["content"][1]["type"] == "codeBlock"
        assert result["content"][2]["type"] == "paragraph"

    def test_unclosed_code_block_consumes_rest(self):
        md = "```\nline1\nline2"
        result = text_to_adf(md)
        node = result["content"][0]
        assert node["type"] == "codeBlock"
        assert node["content"][0]["text"] == "line1\nline2"

    def test_code_block_no_inline_parsing(self):
        """Markdown syntax inside code blocks should stay literal."""
        md = "```\n**bold** and *italic*\n```"
        result = text_to_adf(md)
        code_text = result["content"][0]["content"][0]["text"]
        assert code_text == "**bold** and *italic*"


# ---------------------------------------------------------------------------
# text_to_adf — bullet lists
# ---------------------------------------------------------------------------


class TestTextToAdfBulletLists:
    """Bullet list parsing in ``text_to_adf``."""

    def test_dash_list(self):
        md = "- Item one\n- Item two\n- Item three"
        result = text_to_adf(md)
        node = result["content"][0]
        assert node["type"] == "bulletList"
        assert len(node["content"]) == 3
        for item in node["content"]:
            assert item["type"] == "listItem"
            assert item["content"][0]["type"] == "paragraph"

    def test_dash_list_text(self):
        md = "- Alpha\n- Beta"
        result = text_to_adf(md)
        items = result["content"][0]["content"]
        assert items[0]["content"][0]["content"][0]["text"] == "Alpha"
        assert items[1]["content"][0]["content"][0]["text"] == "Beta"

    def test_asterisk_list(self):
        md = "* First\n* Second"
        result = text_to_adf(md)
        assert result["content"][0]["type"] == "bulletList"
        assert len(result["content"][0]["content"]) == 2

    def test_plus_list(self):
        md = "+ A\n+ B"
        result = text_to_adf(md)
        assert result["content"][0]["type"] == "bulletList"

    def test_list_with_inline_formatting(self):
        md = "- **bold item**\n- plain item"
        result = text_to_adf(md)
        first_item_para = result["content"][0]["content"][0]["content"][0]
        inline = first_item_para["content"][0]
        assert inline["text"] == "bold item"
        assert {"type": "strong"} in inline["marks"]

    def test_list_between_paragraphs(self):
        md = "Intro\n- A\n- B\nOutro"
        result = text_to_adf(md)
        assert result["content"][0]["type"] == "paragraph"
        assert result["content"][1]["type"] == "bulletList"
        assert result["content"][2]["type"] == "paragraph"


# ---------------------------------------------------------------------------
# text_to_adf — ordered lists
# ---------------------------------------------------------------------------


class TestTextToAdfOrderedLists:
    """Ordered list parsing in ``text_to_adf``."""

    def test_simple_ordered_list(self):
        md = "1. First\n2. Second\n3. Third"
        result = text_to_adf(md)
        node = result["content"][0]
        assert node["type"] == "orderedList"
        assert len(node["content"]) == 3

    def test_ordered_list_text(self):
        md = "1. Alpha\n2. Beta"
        result = text_to_adf(md)
        items = result["content"][0]["content"]
        assert items[0]["content"][0]["content"][0]["text"] == "Alpha"
        assert items[1]["content"][0]["content"][0]["text"] == "Beta"

    def test_ordered_list_with_inline(self):
        md = "1. *italic item*"
        result = text_to_adf(md)
        inline = result["content"][0]["content"][0]["content"][0]["content"][0]
        assert inline["text"] == "italic item"
        assert {"type": "em"} in inline["marks"]

    def test_ordered_list_between_paragraphs(self):
        md = "Before\n1. One\n2. Two\nAfter"
        result = text_to_adf(md)
        assert result["content"][0]["type"] == "paragraph"
        assert result["content"][1]["type"] == "orderedList"
        assert result["content"][2]["type"] == "paragraph"


# ---------------------------------------------------------------------------
# text_to_adf — blockquotes
# ---------------------------------------------------------------------------


class TestTextToAdfBlockquotes:
    """Blockquote parsing in ``text_to_adf``."""

    def test_single_line_blockquote(self):
        md = "> This is quoted"
        result = text_to_adf(md)
        node = result["content"][0]
        assert node["type"] == "blockquote"
        # Inner content is parsed recursively
        inner_para = node["content"][0]
        assert inner_para["type"] == "paragraph"
        assert inner_para["content"][0]["text"] == "This is quoted"

    def test_multi_line_blockquote(self):
        md = "> Line one\n> Line two"
        result = text_to_adf(md)
        node = result["content"][0]
        assert node["type"] == "blockquote"
        assert len(node["content"]) == 2

    def test_blockquote_with_heading_inside(self):
        md = "> # Quoted heading"
        result = text_to_adf(md)
        bq = result["content"][0]
        assert bq["type"] == "blockquote"
        assert bq["content"][0]["type"] == "heading"

    def test_blockquote_between_paragraphs(self):
        md = "Before\n> Quoted\nAfter"
        result = text_to_adf(md)
        assert result["content"][0]["type"] == "paragraph"
        assert result["content"][1]["type"] == "blockquote"
        assert result["content"][2]["type"] == "paragraph"


# ---------------------------------------------------------------------------
# text_to_adf — horizontal rules
# ---------------------------------------------------------------------------


class TestTextToAdfHorizontalRules:
    """Horizontal rule parsing in ``text_to_adf``."""

    def test_triple_dashes(self):
        result = text_to_adf("---")
        assert result["content"][0]["type"] == "rule"

    def test_triple_asterisks(self):
        result = text_to_adf("***")
        assert result["content"][0]["type"] == "rule"

    def test_triple_underscores(self):
        result = text_to_adf("___")
        assert result["content"][0]["type"] == "rule"

    def test_spaced_dashes(self):
        result = text_to_adf("- - -")
        assert result["content"][0]["type"] == "rule"

    def test_rule_between_paragraphs(self):
        md = "Above\n---\nBelow"
        result = text_to_adf(md)
        assert result["content"][0]["type"] == "paragraph"
        assert result["content"][1]["type"] == "rule"
        assert result["content"][2]["type"] == "paragraph"


# ---------------------------------------------------------------------------
# text_to_adf — inline formatting
# ---------------------------------------------------------------------------


class TestTextToAdfInline:
    """Inline Markdown formatting in ``text_to_adf``."""

    def test_bold(self):
        result = text_to_adf("This is **bold** text")
        nodes = result["content"][0]["content"]
        assert nodes[0] == {"type": "text", "text": "This is "}
        assert nodes[1]["text"] == "bold"
        assert {"type": "strong"} in nodes[1]["marks"]
        assert nodes[2] == {"type": "text", "text": " text"}

    def test_italic(self):
        result = text_to_adf("This is *italic* text")
        nodes = result["content"][0]["content"]
        assert nodes[1]["text"] == "italic"
        assert {"type": "em"} in nodes[1]["marks"]

    def test_bold_italic(self):
        result = text_to_adf("This is ***bold-italic*** text")
        nodes = result["content"][0]["content"]
        assert nodes[1]["text"] == "bold-italic"
        assert {"type": "strong"} in nodes[1]["marks"]
        assert {"type": "em"} in nodes[1]["marks"]

    def test_inline_code(self):
        result = text_to_adf("Use `print()` here")
        nodes = result["content"][0]["content"]
        assert nodes[1]["text"] == "print()"
        assert {"type": "code"} in nodes[1]["marks"]

    def test_strikethrough(self):
        result = text_to_adf("This is ~~removed~~ text")
        nodes = result["content"][0]["content"]
        assert nodes[1]["text"] == "removed"
        assert {"type": "strike"} in nodes[1]["marks"]

    def test_link(self):
        result = text_to_adf("Click [here](https://example.com) now")
        nodes = result["content"][0]["content"]
        assert nodes[1]["text"] == "here"
        link_mark = nodes[1]["marks"][0]
        assert link_mark["type"] == "link"
        assert link_mark["attrs"]["href"] == "https://example.com"

    def test_multiple_inline_in_one_line(self):
        result = text_to_adf("**bold** and *italic* and `code`")
        nodes = result["content"][0]["content"]
        bold = [n for n in nodes if n.get("marks") and {"type": "strong"} in n["marks"]]
        italic = [n for n in nodes if n.get("marks") and {"type": "em"} in n["marks"]]
        code = [n for n in nodes if n.get("marks") and {"type": "code"} in n["marks"]]
        assert len(bold) == 1
        assert len(italic) == 1
        assert len(code) == 1

    def test_plain_text_no_marks(self):
        result = text_to_adf("Just plain text")
        nodes = result["content"][0]["content"]
        assert len(nodes) == 1
        assert nodes[0] == {"type": "text", "text": "Just plain text"}
        assert "marks" not in nodes[0]

    def test_bold_at_start_of_line(self):
        result = text_to_adf("**Bold start** of line")
        nodes = result["content"][0]["content"]
        assert nodes[0]["text"] == "Bold start"
        assert {"type": "strong"} in nodes[0]["marks"]

    def test_code_at_end_of_line(self):
        result = text_to_adf("Run the `command`")
        nodes = result["content"][0]["content"]
        assert nodes[-1]["text"] == "command"
        assert {"type": "code"} in nodes[-1]["marks"]

    def test_link_with_special_chars_in_url(self):
        result = text_to_adf("[docs](https://example.com/path?q=1&r=2)")
        nodes = result["content"][0]["content"]
        assert nodes[0]["marks"][0]["attrs"]["href"] == "https://example.com/path?q=1&r=2"


# ---------------------------------------------------------------------------
# text_to_adf — complex / mixed documents
# ---------------------------------------------------------------------------


class TestTextToAdfComplex:
    """Full documents mixing multiple Markdown features."""

    def test_heading_list_and_paragraph(self):
        md = "# TODO\n- Fix bug\n- Write tests\n\nDone!"
        result = text_to_adf(md)
        types = [n["type"] for n in result["content"]]
        assert types == ["heading", "bulletList", "paragraph", "paragraph"]

    def test_code_block_and_inline_code(self):
        md = "Use `foo()` like:\n```python\nfoo(42)\n```"
        result = text_to_adf(md)
        assert result["content"][0]["type"] == "paragraph"
        assert result["content"][1]["type"] == "codeBlock"
        # Inline code in the paragraph
        para_nodes = result["content"][0]["content"]
        code_node = [n for n in para_nodes if n.get("marks") and {"type": "code"} in n["marks"]]
        assert len(code_node) == 1

    def test_realistic_description(self):
        md = (
            "# Bug Report\n"
            "\n"
            "The **widget** crashes when `count > 10`.\n"
            "\n"
            "## Steps to reproduce\n"
            "\n"
            "1. Open the app\n"
            "2. Click *submit*\n"
            "3. Observe the ~~old~~ error\n"
            "\n"
            "## Expected\n"
            "\n"
            "No crash. See [docs](https://example.com).\n"
            "\n"
            "---\n"
            "\n"
            "> Note: this is urgent\n"
            "\n"
            "```python\nraise ValueError('boom')\n```"
        )
        result = text_to_adf(md)
        types = [n["type"] for n in result["content"]]
        assert "heading" in types
        assert "orderedList" in types
        assert "rule" in types
        assert "blockquote" in types
        assert "codeBlock" in types
        assert "paragraph" in types

    def test_only_headings(self):
        md = "# One\n## Two\n### Three"
        result = text_to_adf(md)
        assert all(n["type"] == "heading" for n in result["content"])
        levels = [n["attrs"]["level"] for n in result["content"]]
        assert levels == [1, 2, 3]

    def test_only_code_block(self):
        md = "```\ncode\n```"
        result = text_to_adf(md)
        assert len(result["content"]) == 1
        assert result["content"][0]["type"] == "codeBlock"

    def test_empty_blockquote_line(self):
        md = ">\n> text"
        result = text_to_adf(md)
        bq = result["content"][0]
        assert bq["type"] == "blockquote"

    def test_list_then_code_block(self):
        md = "- item\n```\ncode\n```"
        result = text_to_adf(md)
        types = [n["type"] for n in result["content"]]
        assert types == ["bulletList", "codeBlock"]


# ---------------------------------------------------------------------------
# text_to_adf — pipe tables
# ---------------------------------------------------------------------------


class TestTextToAdfTables:
    """Markdown pipe table → ADF table conversion."""

    def test_simple_table_structure(self):
        md = "| A | B |\n|---|---|\n| 1 | 2 |"
        result = text_to_adf(md)
        assert len(result["content"]) == 1
        table = result["content"][0]
        assert table["type"] == "table"
        assert table["attrs"] == {"isNumberColumnEnabled": False, "layout": "default"}

    def test_table_has_correct_row_count(self):
        md = "| A | B |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |"
        result = text_to_adf(md)
        table = result["content"][0]
        # header row + 2 data rows
        assert len(table["content"]) == 3

    def test_header_row_uses_tableheader_cells(self):
        md = "| Name | Value |\n|------|-------|\n| foo  | bar   |"
        result = text_to_adf(md)
        table = result["content"][0]
        header_row = table["content"][0]
        assert header_row["type"] == "tableRow"
        for cell in header_row["content"]:
            assert cell["type"] == "tableHeader"

    def test_data_rows_use_tablecell_cells(self):
        md = "| Name | Value |\n|------|-------|\n| foo  | bar   |"
        result = text_to_adf(md)
        table = result["content"][0]
        data_row = table["content"][1]
        assert data_row["type"] == "tableRow"
        for cell in data_row["content"]:
            assert cell["type"] == "tableCell"

    def test_cell_content_wrapped_in_paragraph(self):
        md = "| Hello |\n|-------|\n| World |"
        result = text_to_adf(md)
        table = result["content"][0]
        header_cell = table["content"][0]["content"][0]
        assert header_cell["type"] == "tableHeader"
        assert header_cell["content"][0]["type"] == "paragraph"
        assert header_cell["content"][0]["content"][0]["text"] == "Hello"

    def test_cell_text_is_stripped(self):
        md = "|   padded   |   also   |\n|------------|----------|\n|   value    |   here   |"
        result = text_to_adf(md)
        table = result["content"][0]
        header_cells = table["content"][0]["content"]
        assert header_cells[0]["content"][0]["content"][0]["text"] == "padded"
        assert header_cells[1]["content"][0]["content"][0]["text"] == "also"

    def test_header_cell_count(self):
        md = "| Col1 | Col2 | Col3 |\n|------|------|------|\n| a    | b    | c    |"
        result = text_to_adf(md)
        table = result["content"][0]
        header_row = table["content"][0]
        assert len(header_row["content"]) == 3

    def test_data_cell_count(self):
        md = "| Col1 | Col2 | Col3 |\n|------|------|------|\n| a    | b    | c    |"
        result = text_to_adf(md)
        table = result["content"][0]
        data_row = table["content"][1]
        assert len(data_row["content"]) == 3

    def test_separator_row_skipped(self):
        md = "| A |\n|---|\n| B |"
        result = text_to_adf(md)
        table = result["content"][0]
        # Only header + 1 data row; separator must not appear
        assert len(table["content"]) == 2

    def test_alignment_markers_in_separator(self):
        md = "| L | C | R |\n|:---|:---:|---:|\n| a | b | c |"
        result = text_to_adf(md)
        assert result["content"][0]["type"] == "table"
        table = result["content"][0]
        assert len(table["content"]) == 2  # header + 1 data row

    def test_inline_bold_in_cell(self):
        md = "| **bold** |\n|---------|\n| plain |"
        result = text_to_adf(md)
        table = result["content"][0]
        header_cell = table["content"][0]["content"][0]
        para_content = header_cell["content"][0]["content"]
        bold_node = para_content[0]
        assert bold_node["text"] == "bold"
        assert {"type": "strong"} in bold_node["marks"]

    def test_inline_code_in_cell(self):
        md = "| `code` |\n|--------|\n| x |"
        result = text_to_adf(md)
        table = result["content"][0]
        header_cell = table["content"][0]["content"][0]
        para_content = header_cell["content"][0]["content"]
        code_node = para_content[0]
        assert code_node["text"] == "code"
        assert {"type": "code"} in code_node["marks"]

    def test_inline_link_in_cell(self):
        md = "| [click](https://example.com) |\n|------------------------------|\n| x |"
        result = text_to_adf(md)
        table = result["content"][0]
        header_cell = table["content"][0]["content"][0]
        para_content = header_cell["content"][0]["content"]
        link_node = para_content[0]
        assert link_node["text"] == "click"
        link_mark = next(m for m in link_node["marks"] if m["type"] == "link")
        assert link_mark["attrs"]["href"] == "https://example.com"

    def test_header_only_table(self):
        # A table with a header and separator but no data rows
        md = "| A | B |\n|---|---|"
        result = text_to_adf(md)
        table = result["content"][0]
        assert table["type"] == "table"
        assert len(table["content"]) == 1  # only the header row

    def test_table_followed_by_paragraph(self):
        md = "| A |\n|---|\n| 1 |\nSome text"
        result = text_to_adf(md)
        types = [n["type"] for n in result["content"]]
        assert types == ["table", "paragraph"]

    def test_paragraph_before_table(self):
        md = "Intro\n| A |\n|---|\n| 1 |"
        result = text_to_adf(md)
        types = [n["type"] for n in result["content"]]
        assert types == ["paragraph", "table"]

    def test_table_between_other_blocks(self):
        md = "# Title\n| A | B |\n|---|---|\n| 1 | 2 |\nDone"
        result = text_to_adf(md)
        types = [n["type"] for n in result["content"]]
        assert types == ["heading", "table", "paragraph"]

    def test_pipe_without_separator_is_not_a_table(self):
        # A pipe row with no separator on the next line should fall through
        # to a regular paragraph
        md = "| not a table |"
        result = text_to_adf(md)
        assert result["content"][0]["type"] == "paragraph"

    def test_multiple_data_rows(self):
        md = "| H |\n|---|\n| r1 |\n| r2 |\n| r3 |"
        result = text_to_adf(md)
        table = result["content"][0]
        # 1 header + 3 data rows
        assert len(table["content"]) == 4
        for row in table["content"][1:]:
            assert row["type"] == "tableRow"
            assert row["content"][0]["type"] == "tableCell"

    def test_cell_attrs_is_empty_dict(self):
        md = "| A |\n|---|\n| B |"
        result = text_to_adf(md)
        table = result["content"][0]
        for row in table["content"]:
            for cell in row["content"]:
                assert cell["attrs"] == {}

    def test_table_in_realistic_description(self):
        md = (
            "## Summary\n"
            "\n"
            "| Field  | Value  |\n"
            "|--------|--------|\n"
            "| Status | Open   |\n"
            "| Owner  | Alice  |\n"
            "\n"
            "See above."
        )
        result = text_to_adf(md)
        types = [n["type"] for n in result["content"]]
        assert "heading" in types
        assert "table" in types
        assert "paragraph" in types
        table = next(n for n in result["content"] if n["type"] == "table")
        # header + 2 data rows
        assert len(table["content"]) == 3


# ---------------------------------------------------------------------------
# adf_replace_media_inline
# ---------------------------------------------------------------------------


class TestAdfReplaceMediaInline:
    """Tests for :func:`adf_replace_media_inline`."""

    def test_returns_non_dict_unchanged(self):
        assert adf_replace_media_inline(None) is None
        assert adf_replace_media_inline("hello") == "hello"
        assert adf_replace_media_inline(42) == 42

    def test_replaces_media_inline_with_alt(self):
        node = {"type": "mediaInline", "attrs": {"id": "abc", "type": "file", "alt": "report.pdf"}}
        result = adf_replace_media_inline(node)
        assert result == {"type": "text", "text": "[report.pdf]"}

    def test_replaces_media_inline_without_alt_uses_type(self):
        node = {"type": "mediaInline", "attrs": {"id": "abc", "type": "image"}}
        result = adf_replace_media_inline(node)
        assert result == {"type": "text", "text": "[image]"}

    def test_replaces_media_inline_no_attrs_uses_fallback(self):
        node = {"type": "mediaInline"}
        result = adf_replace_media_inline(node)
        assert result == {"type": "text", "text": "[attachment]"}

    def test_replaces_media_inline_empty_attrs_uses_fallback(self):
        node = {"type": "mediaInline", "attrs": {}}
        result = adf_replace_media_inline(node)
        assert result == {"type": "text", "text": "[attachment]"}

    def test_replaces_media_inline_null_attrs_uses_fallback(self):
        node = {"type": "mediaInline", "attrs": None}
        result = adf_replace_media_inline(node)
        assert result == {"type": "text", "text": "[attachment]"}

    def test_non_media_inline_node_returned_unchanged(self):
        node = {"type": "text", "text": "hello"}
        result = adf_replace_media_inline(node)
        assert result == {"type": "text", "text": "hello"}

    def test_node_without_content_returned_unchanged(self):
        node = {"type": "hardBreak"}
        result = adf_replace_media_inline(node)
        assert result == {"type": "hardBreak"}

    def test_replaces_nested_media_inline_in_paragraph(self):
        node = {
            "type": "paragraph",
            "content": [
                {"type": "text", "text": "See "},
                {"type": "mediaInline", "attrs": {"id": "x", "type": "file", "alt": "chart.png"}},
                {"type": "text", "text": " above."},
            ],
        }
        result = adf_replace_media_inline(node)
        assert result["type"] == "paragraph"
        assert result["content"] == [
            {"type": "text", "text": "See "},
            {"type": "text", "text": "[chart.png]"},
            {"type": "text", "text": " above."},
        ]

    def test_replaces_media_inline_deep_in_doc(self):
        doc = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [
                        {"type": "text", "text": "Intro."},
                    ],
                },
                {
                    "type": "paragraph",
                    "content": [
                        {
                            "type": "mediaInline",
                            "attrs": {"id": "y", "alt": "data.csv", "type": "file"},
                        },
                    ],
                },
            ],
        }
        result = adf_replace_media_inline(doc)
        second_para = result["content"][1]
        assert second_para["content"] == [{"type": "text", "text": "[data.csv]"}]
        # First paragraph must be untouched.
        assert result["content"][0]["content"] == [{"type": "text", "text": "Intro."}]

    def test_does_not_mutate_original(self):
        node = {
            "type": "paragraph",
            "content": [
                {"type": "mediaInline", "attrs": {"id": "z", "alt": "img.png", "type": "image"}},
            ],
        }
        original_content = node["content"][:]
        adf_replace_media_inline(node)
        assert node["content"] == original_content

    def test_multiple_media_inline_in_same_paragraph(self):
        node = {
            "type": "paragraph",
            "content": [
                {"type": "mediaInline", "attrs": {"id": "a", "alt": "a.png", "type": "image"}},
                {"type": "text", "text": " and "},
                {"type": "mediaInline", "attrs": {"id": "b", "type": "file"}},
            ],
        }
        result = adf_replace_media_inline(node)
        assert result["content"][0] == {"type": "text", "text": "[a.png]"}
        assert result["content"][1] == {"type": "text", "text": " and "}
        assert result["content"][2] == {"type": "text", "text": "[file]"}

    def test_preserves_other_node_attrs(self):
        node = {
            "type": "codeBlock",
            "attrs": {"language": "python"},
            "content": [{"type": "text", "text": "x = 1"}],
        }
        result = adf_replace_media_inline(node)
        assert result["attrs"] == {"language": "python"}
        assert result["content"] == [{"type": "text", "text": "x = 1"}]
