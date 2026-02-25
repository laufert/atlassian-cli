"""Extract Atlassian session cookies from a local Firefox profile.

This module locates the Firefox (or Firefox-ESR) cookie store, copies it
to a temporary directory (to avoid SQLite locking conflicts with a
running browser), extracts cookies matching a given host, and builds a
:class:`requests.Session` pre-loaded with those cookies.

The most important cookie is ``tenant.session.token``; without it the
session will almost certainly fail to authenticate against Atlassian
Cloud.

Notes
-----
*   Session cookies expire.  If you get 401s, log in again in Firefox
    and re-run the extraction.
*   Firefox must not be actively writing to the cookie DB to avoid
    ``SQLITE_BUSY`` errors.  The copy-then-read approach makes this
    unlikely but not impossible.

"""

from __future__ import annotations

import configparser
import http.cookiejar
import os
import platform
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import requests

# Columns returned by the Firefox ``moz_cookies`` table.
_COOKIE_COLUMNS: tuple[str, ...] = (
    "host",
    "name",
    "value",
    "path",
    "expiry",
    "isSecure",
    "isHttpOnly",
    "sameSite",
)

# Type alias for a single cookie row represented as a plain dict.
CookieDict = dict[str, object]


# ---------------------------------------------------------------------------
# Locate Firefox profiles
# ---------------------------------------------------------------------------


def _firefox_root_dirs() -> list[Path]:
    """Return candidate Firefox / Firefox-ESR root directories."""
    home = Path.home()
    system = platform.system()

    candidates: list[Path] = []
    if system == "Linux":
        candidates = [
            home / ".mozilla" / "firefox",
            home / ".mozilla" / "firefox-esr",
        ]
    elif system == "Darwin":
        candidates = [
            home / "Library" / "Application Support" / "Firefox" / "Profiles",
        ]
    elif system == "Windows":
        appdata = Path(os.environ.get("APPDATA", ""))
        candidates = [
            appdata / "Mozilla" / "Firefox" / "Profiles",
        ]

    return [p for p in candidates if p.is_dir()]


def _parse_profiles_ini(firefox_root: Path) -> list[Path]:
    """Parse ``profiles.ini`` and return a list of profile directories."""
    ini_path = firefox_root / "profiles.ini"
    if not ini_path.exists():
        return []

    cfg = configparser.ConfigParser()
    cfg.read(str(ini_path))

    profiles: list[Path] = []
    for section in cfg.sections():
        if not section.startswith("Profile"):
            continue
        path_val = cfg.get(section, "Path", fallback=None)
        is_relative = cfg.getboolean(section, "IsRelative", fallback=True)
        if path_val is None:
            continue
        if is_relative:
            profiles.append(firefox_root / path_val)
        else:
            profiles.append(Path(path_val))

    return [p for p in profiles if p.is_dir()]


def find_cookie_db(profile_hint: str | None = None) -> Path:
    """Return the path to ``cookies.sqlite`` inside a Firefox profile.

    Parameters
    ----------
    profile_hint:
        An optional profile *directory name* (e.g.
        ``kog1xx2k.default-esr128``).  When omitted the function picks
        the first profile that contains a ``cookies.sqlite`` file.

    Raises
    ------
    FileNotFoundError
        If no suitable cookie database can be found.

    """
    roots = _firefox_root_dirs()
    if not roots:
        raise FileNotFoundError("Could not locate any Firefox profile directory on this system.")

    all_profiles: list[Path] = []
    for root in roots:
        all_profiles.extend(_parse_profiles_ini(root))
        # Also pick up directories that are *not* listed in profiles.ini.
        for child in root.iterdir():
            if child.is_dir() and child not in all_profiles:
                all_profiles.append(child)

    if profile_hint:
        matching = [p for p in all_profiles if p.name == profile_hint]
        if not matching:
            available = [p.name for p in all_profiles]
            raise FileNotFoundError(f"Profile '{profile_hint}' not found.  Available: {available}")
        db = matching[0] / "cookies.sqlite"
        if not db.exists():
            raise FileNotFoundError(f"cookies.sqlite not found inside profile '{profile_hint}'.")
        return db

    # Auto-detect: prefer the first profile that has a cookies.sqlite.
    for prof in all_profiles:
        db = prof / "cookies.sqlite"
        if db.exists():
            return db

    searched = [str(p) for p in all_profiles]
    raise FileNotFoundError(
        f"No cookies.sqlite found in any Firefox profile.  Searched: {searched}"
    )


# ---------------------------------------------------------------------------
# Cookie extraction
# ---------------------------------------------------------------------------


def _copy_cookie_db(original: Path) -> Path:
    """Copy the cookie DB (and WAL/SHM) to a temp dir to avoid locking."""
    tmp_dir = tempfile.mkdtemp(prefix="ff_cookies_")
    dst = Path(tmp_dir) / "cookies.sqlite"
    shutil.copy2(str(original), str(dst))

    for suffix in ("-wal", "-shm"):
        src = original.parent / (original.name + suffix)
        if src.exists():
            shutil.copy2(str(src), str(dst) + suffix)

    return dst


def extract_cookies(
    db_path: Path,
    host_filter: str | None = None,
) -> list[CookieDict]:
    """Read cookies from a Firefox ``cookies.sqlite`` database.

    Parameters
    ----------
    db_path:
        Path to the *original* ``cookies.sqlite`` file (it will be
        copied before reading).
    host_filter:
        Optional hostname (e.g. ``your-instance.atlassian.net``).  When given,
        only cookies whose ``host`` column matches this value (with or
        without a leading dot) are returned.  When *None*, all
        ``atlassian.net`` and ``atlassian.com`` cookies are returned.

    Returns
    -------
    list[CookieDict]
        A list of cookie dicts with keys matching :data:`_COOKIE_COLUMNS`.

    """
    tmp_db = _copy_cookie_db(db_path)
    try:
        con = sqlite3.connect(str(tmp_db))
        con.row_factory = sqlite3.Row
        cur = con.cursor()

        columns = ", ".join(_COOKIE_COLUMNS)
        if host_filter:
            bare = host_filter.lstrip(".")
            cur.execute(
                f"SELECT {columns} FROM moz_cookies WHERE host = ? OR host = ?",
                (bare, f".{bare}"),
            )
        else:
            cur.execute(
                f"SELECT {columns} FROM moz_cookies "
                "WHERE host LIKE '%atlassian.net' OR host LIKE '%atlassian.com'",
            )

        rows: list[CookieDict] = [dict(row) for row in cur.fetchall()]
        con.close()
        return rows
    finally:
        shutil.rmtree(Path(tmp_db).parent, ignore_errors=True)


# ---------------------------------------------------------------------------
# Build a requests.Session from extracted cookies
# ---------------------------------------------------------------------------


def _host_to_domain(host: str) -> str:
    """Normalise a Firefox ``host`` value to a cookie domain string."""
    return host


def build_session(
    cookies: list[CookieDict],
    base_url: str | None = None,
) -> requests.Session:
    """Create a :class:`requests.Session` pre-loaded with *cookies*.

    The session also gets a ``User-Agent`` header that mimics a real
    browser (Atlassian Cloud sometimes blocks the default
    ``python-requests`` UA) and a few other headers that the Atlassian
    front-end normally sends.
    """
    session = requests.Session()

    for c in cookies:
        expiry_raw = c.get("expiry")
        expires: int | None = int(str(expiry_raw)) if expiry_raw else None
        cookie = http.cookiejar.Cookie(
            version=0,
            name=str(c["name"]),
            value=str(c["value"]),
            port=None,
            port_specified=False,
            domain=_host_to_domain(str(c["host"])),
            domain_specified=True,
            domain_initial_dot=str(c["host"]).startswith("."),
            path=str(c.get("path", "/")),
            path_specified=True,
            secure=bool(c.get("isSecure", True)),
            expires=expires,
            discard=False,
            comment=None,
            comment_url=None,
            rest={"HttpOnly": str(c.get("isHttpOnly", False))},
        )
        session.cookies.set_cookie(cookie)

    session.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"
            ),
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Accept-Language": "en-US,en;q=0.5",
            "X-Requested-With": "XMLHttpRequest",
        }
    )

    if base_url:
        stripped = base_url.rstrip("/")
        session.headers["Origin"] = stripped
        session.headers["Referer"] = stripped + "/"

    return session


# ---------------------------------------------------------------------------
# High-level convenience
# ---------------------------------------------------------------------------


def atlassian_session(
    base_url: str | None = None,
    profile: str | None = None,
) -> tuple[requests.Session, str]:
    """One-call convenience: find cookies → build session → return it.

    Parameters
    ----------
    base_url:
        The Atlassian Cloud base URL (e.g.
        ``https://your-instance.atlassian.net``).  Falls back to the
        ``ATLASSIAN_BASE_URL`` environment variable.
    profile:
        Optional Firefox profile directory name.

    Returns
    -------
    tuple[requests.Session, str]
        A ``requests.Session`` ready to talk to Atlassian Cloud, and
        the resolved base URL.

    Raises
    ------
    ValueError
        If no base URL can be determined.
    RuntimeError
        If no cookies are found for the target host.
    FileNotFoundError
        If the Firefox cookie database cannot be located.

    """
    if base_url is None:
        base_url = os.getenv("ATLASSIAN_BASE_URL", "").rstrip("/")
    else:
        base_url = base_url.rstrip("/")

    if not base_url:
        raise ValueError(
            "No base URL supplied.  Pass --base-url or set "
            "ATLASSIAN_BASE_URL in .env / environment."
        )

    host = urlparse(base_url).hostname
    if not host:
        raise ValueError(f"Cannot parse hostname from base URL: {base_url}")

    db = find_cookie_db(profile_hint=profile)
    cookies = extract_cookies(db, host_filter=host)

    if not cookies:
        raise RuntimeError(
            f"No cookies found for host '{host}'.  "
            "Make sure you are logged in via Firefox and try again."
        )

    # Warn if the critical cookie is missing.
    names = {c["name"] for c in cookies}
    if "tenant.session.token" not in names:
        print(
            "WARNING: 'tenant.session.token' cookie not found.  "
            "The session will probably fail to authenticate.",
            file=sys.stderr,
        )

    session = build_session(cookies, base_url=base_url)
    return session, base_url
