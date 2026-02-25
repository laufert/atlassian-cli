"""ANSI colour helpers with global enable/disable support."""

from __future__ import annotations

import sys


class Colors:
    """ANSI escape codes for terminal colouring.

    All attributes are plain strings.  Call :meth:`disable` to replace every
    code with an empty string so that downstream formatting produces
    undecorated output (e.g. when piping to a file).
    """

    RESET: str = "\033[0m"
    BOLD: str = "\033[1m"
    DIM: str = "\033[2m"
    ITALIC: str = "\033[3m"
    UNDERLINE: str = "\033[4m"

    RED: str = "\033[31m"
    GREEN: str = "\033[32m"
    YELLOW: str = "\033[33m"
    BLUE: str = "\033[34m"
    MAGENTA: str = "\033[35m"
    CYAN: str = "\033[36m"
    WHITE: str = "\033[37m"
    GRAY: str = "\033[90m"

    BG_BLUE: str = "\033[44m"
    BG_GREEN: str = "\033[42m"
    BG_YELLOW: str = "\033[43m"
    BG_RED: str = "\033[41m"
    BG_GRAY: str = "\033[100m"
    BG_MAGENTA: str = "\033[45m"

    _enabled: bool = True

    @classmethod
    def is_enabled(cls) -> bool:
        """Return whether colour output is currently enabled."""
        return cls._enabled

    @classmethod
    def disable(cls) -> None:
        """Replace every colour code with an empty string."""
        for attr in list(vars(cls)):
            if attr.startswith("_") or callable(getattr(cls, attr)):
                continue
            setattr(cls, attr, "")
        cls._enabled = False

    @classmethod
    def enable(cls) -> None:
        """Restore the original ANSI escape codes."""
        cls.RESET = "\033[0m"
        cls.BOLD = "\033[1m"
        cls.DIM = "\033[2m"
        cls.ITALIC = "\033[3m"
        cls.UNDERLINE = "\033[4m"

        cls.RED = "\033[31m"
        cls.GREEN = "\033[32m"
        cls.YELLOW = "\033[33m"
        cls.BLUE = "\033[34m"
        cls.MAGENTA = "\033[35m"
        cls.CYAN = "\033[36m"
        cls.WHITE = "\033[37m"
        cls.GRAY = "\033[90m"

        cls.BG_BLUE = "\033[44m"
        cls.BG_GREEN = "\033[42m"
        cls.BG_YELLOW = "\033[43m"
        cls.BG_RED = "\033[41m"
        cls.BG_GRAY = "\033[100m"
        cls.BG_MAGENTA = "\033[45m"

        cls._enabled = True

    @classmethod
    def auto_detect(cls) -> None:
        """Enable colours only when *stdout* is a TTY."""
        if sys.stdout.isatty():
            cls.enable()
        else:
            cls.disable()


# Convenience alias so callers can write ``C.BOLD`` instead of
# ``Colors.BOLD``.
C = Colors
