"""Tests for :mod:`atlassian_cli.formatting.colors`."""

from __future__ import annotations

from atlassian_cli.formatting.colors import C, Colors


class TestColorsDisable:
    """Verify that ``Colors.disable()`` blanks all codes."""

    def test_all_codes_are_empty_when_disabled(self):
        Colors.disable()
        public_attrs = [
            a for a in vars(Colors) if not a.startswith("_") and not callable(getattr(Colors, a))
        ]
        for attr in public_attrs:
            assert getattr(Colors, attr) == "", f"{attr} should be empty after disable()"

    def test_enabled_flag_is_false_after_disable(self):
        Colors.disable()
        assert Colors.is_enabled() is False


class TestColorsEnable:
    """Verify that ``Colors.enable()`` restores ANSI codes."""

    def test_codes_are_nonempty_after_enable(self):
        Colors.disable()
        Colors.enable()
        assert Colors.RESET == "\033[0m"
        assert Colors.BOLD == "\033[1m"
        assert Colors.DIM == "\033[2m"
        assert Colors.ITALIC == "\033[3m"
        assert Colors.UNDERLINE == "\033[4m"
        assert Colors.RED == "\033[31m"
        assert Colors.GREEN == "\033[32m"
        assert Colors.YELLOW == "\033[33m"
        assert Colors.BLUE == "\033[34m"
        assert Colors.MAGENTA == "\033[35m"
        assert Colors.CYAN == "\033[36m"
        assert Colors.WHITE == "\033[37m"
        assert Colors.GRAY == "\033[90m"
        assert Colors.BG_BLUE == "\033[44m"
        assert Colors.BG_GREEN == "\033[42m"
        assert Colors.BG_YELLOW == "\033[43m"
        assert Colors.BG_RED == "\033[41m"
        assert Colors.BG_GRAY == "\033[100m"
        assert Colors.BG_MAGENTA == "\033[45m"

    def test_enabled_flag_is_true_after_enable(self):
        Colors.enable()
        assert Colors.is_enabled() is True


class TestColorsToggle:
    """Verify that enable → disable → enable round-trips correctly."""

    def test_round_trip(self):
        Colors.enable()
        assert Colors.BOLD == "\033[1m"

        Colors.disable()
        assert Colors.BOLD == ""

        Colors.enable()
        assert Colors.BOLD == "\033[1m"


class TestColorsAutoDetect:
    """Verify ``auto_detect`` behaviour (runs inside pytest, stdout is not a tty)."""

    def test_auto_detect_disables_when_not_tty(self):
        Colors.enable()
        Colors.auto_detect()
        # In a pytest run, stdout is captured and is not a tty.
        assert Colors.is_enabled() is False


class TestCAlias:
    """Verify that ``C`` is a convenience alias for ``Colors``."""

    def test_c_is_colors(self):
        assert C is Colors

    def test_c_reflects_enable_disable(self):
        Colors.disable()
        assert C.BOLD == ""
        Colors.enable()
        assert C.BOLD == "\033[1m"


class TestDisableDoesNotClobberMethods:
    """Ensure ``disable()`` does not remove class methods."""

    def test_methods_still_callable_after_disable(self):
        Colors.disable()
        # These should all still be callable
        assert callable(Colors.disable)
        assert callable(Colors.enable)
        assert callable(Colors.is_enabled)
        assert callable(Colors.auto_detect)


class TestAllPublicCodesAreStrings:
    """Every public non-method attribute must be a ``str``."""

    def test_all_attrs_are_str_when_enabled(self):
        Colors.enable()
        for attr in vars(Colors):
            if attr.startswith("_") or callable(getattr(Colors, attr)):
                continue
            assert isinstance(getattr(Colors, attr), str), f"{attr} should be str"

    def test_all_attrs_are_str_when_disabled(self):
        Colors.disable()
        for attr in vars(Colors):
            if attr.startswith("_") or callable(getattr(Colors, attr)):
                continue
            assert isinstance(getattr(Colors, attr), str), f"{attr} should be str"
