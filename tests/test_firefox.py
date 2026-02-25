"""Tests for :mod:`atlassian_cli.auth.firefox`."""

from __future__ import annotations

import configparser
import os
import shutil
import sqlite3
import tempfile
from pathlib import Path
from typing import Any
from unittest import mock

import pytest
import requests

from atlassian_cli.auth.firefox import (
    CookieDict,
    _copy_cookie_db,
    _firefox_root_dirs,
    _host_to_domain,
    _parse_profiles_ini,
    atlassian_session,
    build_session,
    extract_cookies,
    find_cookie_db,
)

# ---------------------------------------------------------------------------
# Helpers — create fake Firefox profile trees on disk
# ---------------------------------------------------------------------------


def _create_profiles_ini(
    root: Path,
    profiles: list[dict[str, str]],
) -> Path:
    """Write a ``profiles.ini`` file and return its path."""
    cfg = configparser.ConfigParser()
    for i, prof in enumerate(profiles):
        section = f"Profile{i}"
        cfg[section] = prof
    ini_path = root / "profiles.ini"
    with open(ini_path, "w") as fh:
        cfg.write(fh)
    return ini_path


def _create_cookie_db(db_path: Path, cookies: list[dict[str, Any]] | None = None) -> Path:
    """Create a minimal Firefox-compatible ``cookies.sqlite``."""
    con = sqlite3.connect(str(db_path))
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS moz_cookies (
            id INTEGER PRIMARY KEY,
            host TEXT,
            name TEXT,
            value TEXT,
            path TEXT DEFAULT '/',
            expiry INTEGER DEFAULT 0,
            isSecure INTEGER DEFAULT 0,
            isHttpOnly INTEGER DEFAULT 0,
            sameSite INTEGER DEFAULT 0
        )
        """
    )
    if cookies:
        for c in cookies:
            con.execute(
                "INSERT INTO moz_cookies"
                " (host, name, value, path, expiry, isSecure, isHttpOnly, sameSite)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    c.get("host", ""),
                    c.get("name", ""),
                    c.get("value", ""),
                    c.get("path", "/"),
                    c.get("expiry", 0),
                    c.get("isSecure", 0),
                    c.get("isHttpOnly", 0),
                    c.get("sameSite", 0),
                ),
            )
    con.commit()
    con.close()
    return db_path


# ---------------------------------------------------------------------------
# _firefox_root_dirs
# ---------------------------------------------------------------------------


class TestFirefoxRootDirs:
    """Tests for ``_firefox_root_dirs``."""

    def test_returns_list(self):
        result = _firefox_root_dirs()
        assert isinstance(result, list)

    def test_all_items_are_paths(self):
        for item in _firefox_root_dirs():
            assert isinstance(item, Path)

    def test_only_existing_dirs_returned(self):
        for item in _firefox_root_dirs():
            assert item.is_dir()

    def test_linux_candidates_when_dirs_exist(self, tmp_path):
        ff_dir = tmp_path / ".mozilla" / "firefox"
        ff_dir.mkdir(parents=True)
        esr_dir = tmp_path / ".mozilla" / "firefox-esr"
        esr_dir.mkdir(parents=True)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            roots = _firefox_root_dirs()
        assert ff_dir in roots
        assert esr_dir in roots

    def test_linux_no_dirs(self, tmp_path):
        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            roots = _firefox_root_dirs()
        assert roots == []

    def test_darwin_candidate(self, tmp_path):
        ff_dir = tmp_path / "Library" / "Application Support" / "Firefox" / "Profiles"
        ff_dir.mkdir(parents=True)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Darwin"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            roots = _firefox_root_dirs()
        assert ff_dir in roots

    def test_windows_candidate(self, tmp_path):
        ff_dir = tmp_path / "Mozilla" / "Firefox" / "Profiles"
        ff_dir.mkdir(parents=True)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Windows"),
            mock.patch.dict(os.environ, {"APPDATA": str(tmp_path)}),
        ):
            roots = _firefox_root_dirs()
        assert ff_dir in roots

    def test_unknown_os_returns_empty(self, tmp_path):
        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="FreeBSD"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            roots = _firefox_root_dirs()
        assert roots == []


# ---------------------------------------------------------------------------
# _parse_profiles_ini
# ---------------------------------------------------------------------------


class TestParseProfilesIni:
    """Tests for ``_parse_profiles_ini``."""

    def test_no_ini_file_returns_empty(self, tmp_path):
        assert _parse_profiles_ini(tmp_path) == []

    def test_parses_relative_profiles(self, tmp_path):
        profile_dir = tmp_path / "abc123.default"
        profile_dir.mkdir()

        _create_profiles_ini(
            tmp_path,
            [
                {"Name": "default", "Path": "abc123.default", "IsRelative": "1"},
            ],
        )

        result = _parse_profiles_ini(tmp_path)
        assert len(result) == 1
        assert result[0] == profile_dir

    def test_parses_absolute_profiles(self, tmp_path):
        profile_dir = tmp_path / "abs_profile"
        profile_dir.mkdir()

        _create_profiles_ini(
            tmp_path,
            [
                {"Name": "absolute", "Path": str(profile_dir), "IsRelative": "0"},
            ],
        )

        result = _parse_profiles_ini(tmp_path)
        assert len(result) == 1
        assert result[0] == profile_dir

    def test_skips_nonexistent_profiles(self, tmp_path):
        _create_profiles_ini(
            tmp_path,
            [
                {"Name": "ghost", "Path": "does_not_exist", "IsRelative": "1"},
            ],
        )
        result = _parse_profiles_ini(tmp_path)
        assert result == []

    def test_skips_sections_without_path(self, tmp_path):
        ini_path = tmp_path / "profiles.ini"
        cfg = configparser.ConfigParser()
        cfg["General"] = {"StartWithLastProfile": "1"}
        cfg["Install123"] = {"Default": "someprofile", "Locked": "1"}
        with open(ini_path, "w") as fh:
            cfg.write(fh)

        result = _parse_profiles_ini(tmp_path)
        assert result == []

    def test_multiple_profiles(self, tmp_path):
        p1 = tmp_path / "profile1"
        p1.mkdir()
        p2 = tmp_path / "profile2"
        p2.mkdir()

        _create_profiles_ini(
            tmp_path,
            [
                {"Name": "one", "Path": "profile1", "IsRelative": "1"},
                {"Name": "two", "Path": "profile2", "IsRelative": "1"},
            ],
        )

        result = _parse_profiles_ini(tmp_path)
        assert len(result) == 2
        assert p1 in result
        assert p2 in result

    def test_defaults_to_relative_when_isrelative_missing(self, tmp_path):
        profile_dir = tmp_path / "someprofile"
        profile_dir.mkdir()

        # Write manually without IsRelative
        ini_path = tmp_path / "profiles.ini"
        cfg = configparser.ConfigParser()
        cfg["Profile0"] = {"Name": "test", "Path": "someprofile"}
        with open(ini_path, "w") as fh:
            cfg.write(fh)

        result = _parse_profiles_ini(tmp_path)
        assert len(result) == 1
        assert result[0] == profile_dir


# ---------------------------------------------------------------------------
# find_cookie_db
# ---------------------------------------------------------------------------


class TestFindCookieDb:
    """Tests for ``find_cookie_db``."""

    def _setup_firefox_tree(self, tmp_path: Path) -> Path:
        """Create a mock Firefox tree with one profile containing cookies.sqlite."""
        ff_root = tmp_path / ".mozilla" / "firefox-esr"
        ff_root.mkdir(parents=True)

        profile_dir = ff_root / "abc123.default-esr"
        profile_dir.mkdir()
        _create_cookie_db(profile_dir / "cookies.sqlite")

        _create_profiles_ini(
            ff_root,
            [
                {"Name": "default-esr", "Path": "abc123.default-esr", "IsRelative": "1"},
            ],
        )

        return ff_root

    def test_auto_detect_finds_cookie_db(self, tmp_path):
        self._setup_firefox_tree(tmp_path)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            db = find_cookie_db()

        assert db.name == "cookies.sqlite"
        assert db.exists()

    def test_profile_hint_finds_specific_profile(self, tmp_path):
        self._setup_firefox_tree(tmp_path)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            db = find_cookie_db(profile_hint="abc123.default-esr")

        assert "abc123.default-esr" in str(db)

    def test_profile_hint_not_found_raises(self, tmp_path):
        self._setup_firefox_tree(tmp_path)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
            pytest.raises(FileNotFoundError, match="not found"),
        ):
            find_cookie_db(profile_hint="nonexistent.profile")

    def test_profile_hint_without_cookies_raises(self, tmp_path):
        ff_root = tmp_path / ".mozilla" / "firefox-esr"
        ff_root.mkdir(parents=True)

        # Profile exists but has no cookies.sqlite
        profile_dir = ff_root / "empty.profile"
        profile_dir.mkdir()

        _create_profiles_ini(
            ff_root,
            [
                {"Name": "empty", "Path": "empty.profile", "IsRelative": "1"},
            ],
        )

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
            pytest.raises(FileNotFoundError, match=r"cookies\.sqlite not found"),
        ):
            find_cookie_db(profile_hint="empty.profile")

    def test_no_firefox_dirs_raises(self, tmp_path):
        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
            pytest.raises(FileNotFoundError, match="Could not locate"),
        ):
            find_cookie_db()

    def test_no_cookies_in_any_profile_raises(self, tmp_path):
        ff_root = tmp_path / ".mozilla" / "firefox"
        ff_root.mkdir(parents=True)

        profile_dir = ff_root / "empty.default"
        profile_dir.mkdir()

        _create_profiles_ini(
            ff_root,
            [
                {"Name": "empty", "Path": "empty.default", "IsRelative": "1"},
            ],
        )

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
            pytest.raises(FileNotFoundError, match=r"No cookies\.sqlite"),
        ):
            find_cookie_db()

    def test_picks_up_unlisted_profile_dirs(self, tmp_path):
        """Directories not in profiles.ini should still be found."""
        ff_root = tmp_path / ".mozilla" / "firefox"
        ff_root.mkdir(parents=True)

        # Don't write a profiles.ini at all, but put a profile dir in there
        unlisted = ff_root / "unlisted.profile"
        unlisted.mkdir()
        _create_cookie_db(unlisted / "cookies.sqlite")

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            db = find_cookie_db()

        assert db.exists()
        assert "unlisted.profile" in str(db)


# ---------------------------------------------------------------------------
# _copy_cookie_db
# ---------------------------------------------------------------------------


class TestCopyCookieDb:
    """Tests for ``_copy_cookie_db``."""

    def test_copies_db_to_temp_dir(self, tmp_path):
        original = tmp_path / "cookies.sqlite"
        _create_cookie_db(original)

        copied = _copy_cookie_db(original)
        try:
            assert copied.exists()
            assert copied.name == "cookies.sqlite"
            assert str(copied.parent) != str(tmp_path)
        finally:
            shutil.rmtree(copied.parent, ignore_errors=True)

    def test_copies_wal_and_shm_if_present(self, tmp_path):
        original = tmp_path / "cookies.sqlite"
        _create_cookie_db(original)

        # Create companion files
        wal = tmp_path / "cookies.sqlite-wal"
        wal.write_text("wal data")
        shm = tmp_path / "cookies.sqlite-shm"
        shm.write_text("shm data")

        copied = _copy_cookie_db(original)
        try:
            assert Path(str(copied) + "-wal").exists()
            assert Path(str(copied) + "-shm").exists()
        finally:
            shutil.rmtree(copied.parent, ignore_errors=True)

    def test_no_wal_shm_does_not_fail(self, tmp_path):
        original = tmp_path / "cookies.sqlite"
        _create_cookie_db(original)

        copied = _copy_cookie_db(original)
        try:
            assert copied.exists()
            assert not Path(str(copied) + "-wal").exists()
            assert not Path(str(copied) + "-shm").exists()
        finally:
            shutil.rmtree(copied.parent, ignore_errors=True)

    def test_copied_db_is_readable(self, tmp_path):
        original = tmp_path / "cookies.sqlite"
        _create_cookie_db(
            original,
            cookies=[{"host": "example.com", "name": "test", "value": "123"}],
        )

        copied = _copy_cookie_db(original)
        try:
            con = sqlite3.connect(str(copied))
            cur = con.execute("SELECT name, value FROM moz_cookies WHERE host='example.com'")
            rows = cur.fetchall()
            con.close()
            assert len(rows) == 1
            assert rows[0] == ("test", "123")
        finally:
            shutil.rmtree(copied.parent, ignore_errors=True)


# ---------------------------------------------------------------------------
# extract_cookies
# ---------------------------------------------------------------------------


class TestExtractCookies:
    """Tests for ``extract_cookies``."""

    def _create_db_with_cookies(self, tmp_path: Path) -> Path:
        db_path = tmp_path / "cookies.sqlite"
        _create_cookie_db(
            db_path,
            cookies=[
                {
                    "host": "your-instance.atlassian.net",
                    "name": "tenant.session.token",
                    "value": "tok1",
                    "expiry": 9999999999,
                    "isSecure": 1,
                    "isHttpOnly": 1,
                },
                {
                    "host": ".your-instance.atlassian.net",
                    "name": "ajs_anonymous_id",
                    "value": "uuid1",
                    "expiry": 9999999999,
                },
                {
                    "host": "other.atlassian.net",
                    "name": "other_cookie",
                    "value": "val1",
                    "expiry": 9999999999,
                },
                {
                    "host": ".atlassian.com",
                    "name": "global_cookie",
                    "value": "global1",
                    "expiry": 9999999999,
                },
                {"host": "notatlassian.example.com", "name": "irrelevant", "value": "nope"},
            ],
        )
        return db_path

    def test_host_filter_exact_match(self, tmp_path):
        db = self._create_db_with_cookies(tmp_path)
        cookies = extract_cookies(db, host_filter="your-instance.atlassian.net")
        hosts = {c["host"] for c in cookies}
        assert "your-instance.atlassian.net" in hosts
        assert ".your-instance.atlassian.net" in hosts
        assert "other.atlassian.net" not in hosts
        assert "notatlassian.example.com" not in hosts

    def test_host_filter_with_leading_dot(self, tmp_path):
        db = self._create_db_with_cookies(tmp_path)
        cookies = extract_cookies(db, host_filter=".your-instance.atlassian.net")
        hosts = {c["host"] for c in cookies}
        assert "your-instance.atlassian.net" in hosts
        assert ".your-instance.atlassian.net" in hosts

    def test_no_filter_returns_all_atlassian(self, tmp_path):
        db = self._create_db_with_cookies(tmp_path)
        cookies = extract_cookies(db, host_filter=None)
        names = {c["name"] for c in cookies}
        assert "tenant.session.token" in names
        assert "ajs_anonymous_id" in names
        assert "other_cookie" in names
        assert "global_cookie" in names
        assert "irrelevant" not in names

    def test_returns_list_of_dicts(self, tmp_path):
        db = self._create_db_with_cookies(tmp_path)
        cookies = extract_cookies(db, host_filter="your-instance.atlassian.net")
        assert isinstance(cookies, list)
        for c in cookies:
            assert isinstance(c, dict)
            assert "host" in c
            assert "name" in c
            assert "value" in c
            assert "path" in c
            assert "expiry" in c
            assert "isSecure" in c
            assert "isHttpOnly" in c
            assert "sameSite" in c

    def test_empty_db_returns_empty_list(self, tmp_path):
        db = tmp_path / "empty.sqlite"
        _create_cookie_db(db)
        cookies = extract_cookies(db, host_filter="your-instance.atlassian.net")
        assert cookies == []

    def test_cleans_up_temp_copy(self, tmp_path):
        db = self._create_db_with_cookies(tmp_path)

        # Track temp dirs created
        original_mkdtemp = tempfile.mkdtemp
        created_dirs: list[str] = []

        def tracking_mkdtemp(*args: Any, **kwargs: Any) -> str:
            d = original_mkdtemp(*args, **kwargs)
            created_dirs.append(d)
            return d

        with mock.patch(
            "atlassian_cli.auth.firefox.tempfile.mkdtemp",
            side_effect=tracking_mkdtemp,
        ):
            extract_cookies(db, host_filter="your-instance.atlassian.net")

        assert len(created_dirs) == 1
        assert not Path(created_dirs[0]).exists()

    def test_host_filter_no_match(self, tmp_path):
        db = self._create_db_with_cookies(tmp_path)
        cookies = extract_cookies(db, host_filter="nonexistent.atlassian.net")
        assert cookies == []

    def test_cookie_values_are_correct(self, tmp_path):
        db = self._create_db_with_cookies(tmp_path)
        cookies = extract_cookies(db, host_filter="your-instance.atlassian.net")
        token_cookies = [c for c in cookies if c["name"] == "tenant.session.token"]
        assert len(token_cookies) == 1
        assert token_cookies[0]["value"] == "tok1"
        assert token_cookies[0]["isSecure"] == 1
        assert token_cookies[0]["isHttpOnly"] == 1


# ---------------------------------------------------------------------------
# _host_to_domain
# ---------------------------------------------------------------------------


class TestHostToDomain:
    """Tests for ``_host_to_domain``."""

    def test_host_without_dot_unchanged(self):
        assert _host_to_domain("example.com") == "example.com"

    def test_host_with_leading_dot_unchanged(self):
        assert _host_to_domain(".example.com") == ".example.com"

    def test_empty_string(self):
        assert _host_to_domain("") == ""


# ---------------------------------------------------------------------------
# build_session
# ---------------------------------------------------------------------------


class TestBuildSession:
    """Tests for ``build_session``."""

    def test_returns_session(self, mock_cookies):
        session = build_session(mock_cookies)
        assert isinstance(session, requests.Session)

    def test_cookies_are_loaded(self, mock_cookies):
        session = build_session(mock_cookies)
        cookie_names = {c.name for c in session.cookies}
        assert "tenant.session.token" in cookie_names
        assert "ajs_anonymous_id" in cookie_names

    def test_cookie_values(self, mock_cookies):
        session = build_session(mock_cookies)
        for cookie in session.cookies:
            if cookie.name == "tenant.session.token":
                assert cookie.value == "eyJhbGciOiJIUzI1NiJ9.fake-token-payload.signature"
                assert cookie.domain == "your-instance.atlassian.net"
                assert cookie.secure is True
                break
        else:
            pytest.fail("tenant.session.token cookie not found in session")

    def test_cookie_domain_initial_dot(self, mock_cookies):
        session = build_session(mock_cookies)
        for cookie in session.cookies:
            if cookie.name == "ajs_anonymous_id":
                assert cookie.domain == ".your-instance.atlassian.net"
                assert cookie.domain_initial_dot is True
                break
        else:
            pytest.fail("ajs_anonymous_id cookie not found")

    def test_user_agent_header(self, mock_cookies):
        session = build_session(mock_cookies)
        ua = session.headers.get("User-Agent", "")
        assert "Firefox" in ua
        assert "Mozilla" in ua

    def test_accept_header(self, mock_cookies):
        session = build_session(mock_cookies)
        assert "application/json" in session.headers.get("Accept", "")

    def test_x_requested_with_header(self, mock_cookies):
        session = build_session(mock_cookies)
        assert session.headers.get("X-Requested-With") == "XMLHttpRequest"

    def test_base_url_sets_origin_and_referer(self, mock_cookies):
        session = build_session(mock_cookies, base_url="https://your-instance.atlassian.net")
        assert session.headers.get("Origin") == "https://your-instance.atlassian.net"
        assert session.headers.get("Referer") == "https://your-instance.atlassian.net/"

    def test_base_url_trailing_slash_stripped(self, mock_cookies):
        session = build_session(mock_cookies, base_url="https://your-instance.atlassian.net/")
        assert session.headers.get("Origin") == "https://your-instance.atlassian.net"

    def test_no_base_url_no_origin(self, mock_cookies):
        session = build_session(mock_cookies)
        assert "Origin" not in session.headers
        assert "Referer" not in session.headers

    def test_empty_cookies_list(self):
        session = build_session([])
        assert isinstance(session, requests.Session)
        assert len(list(session.cookies)) == 0

    def test_cookie_with_zero_expiry(self):
        cookies: list[CookieDict] = [
            {
                "host": "example.com",
                "name": "session_only",
                "value": "val",
                "path": "/",
                "expiry": 0,
                "isSecure": 0,
                "isHttpOnly": 0,
                "sameSite": 0,
            },
        ]
        session = build_session(cookies)
        for c in session.cookies:
            if c.name == "session_only":
                assert c.expires is None
                break
        else:
            pytest.fail("session_only cookie not found")

    def test_cookie_with_none_expiry(self):
        cookies: list[CookieDict] = [
            {
                "host": "example.com",
                "name": "no_expiry",
                "value": "val",
                "path": "/",
                "expiry": None,
                "isSecure": 0,
                "isHttpOnly": 0,
                "sameSite": 0,
            },
        ]
        session = build_session(cookies)
        for c in session.cookies:
            if c.name == "no_expiry":
                assert c.expires is None
                break
        else:
            pytest.fail("no_expiry cookie not found")

    def test_cookie_path_preserved(self):
        cookies: list[CookieDict] = [
            {
                "host": "example.com",
                "name": "pathed",
                "value": "val",
                "path": "/api/v2",
                "expiry": 9999999999,
                "isSecure": 0,
                "isHttpOnly": 0,
                "sameSite": 0,
            },
        ]
        session = build_session(cookies)
        for c in session.cookies:
            if c.name == "pathed":
                assert c.path == "/api/v2"
                break
        else:
            pytest.fail("pathed cookie not found")


# ---------------------------------------------------------------------------
# atlassian_session
# ---------------------------------------------------------------------------


class TestAtlassianSession:
    """Tests for the high-level ``atlassian_session`` helper."""

    def _setup_full_env(self, tmp_path: Path) -> Path:
        """Create a complete mock Firefox environment with Atlassian cookies."""
        ff_root = tmp_path / ".mozilla" / "firefox-esr"
        ff_root.mkdir(parents=True)

        profile_dir = ff_root / "test.default"
        profile_dir.mkdir()

        _create_profiles_ini(
            ff_root,
            [
                {"Name": "default", "Path": "test.default", "IsRelative": "1"},
            ],
        )

        _create_cookie_db(
            profile_dir / "cookies.sqlite",
            cookies=[
                {
                    "host": "mycompany.atlassian.net",
                    "name": "tenant.session.token",
                    "value": "jwt-token-here",
                    "path": "/",
                    "expiry": 9999999999,
                    "isSecure": 1,
                    "isHttpOnly": 1,
                },
                {
                    "host": ".mycompany.atlassian.net",
                    "name": "ajs_anonymous_id",
                    "value": "anon-id",
                    "path": "/",
                    "expiry": 9999999999,
                },
            ],
        )
        return ff_root

    def test_returns_session_and_base_url(self, tmp_path):
        self._setup_full_env(tmp_path)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            session, base_url = atlassian_session(base_url="https://mycompany.atlassian.net")

        assert isinstance(session, requests.Session)
        assert base_url == "https://mycompany.atlassian.net"

    def test_strips_trailing_slash(self, tmp_path):
        self._setup_full_env(tmp_path)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            _, base_url = atlassian_session(base_url="https://mycompany.atlassian.net/")

        assert base_url == "https://mycompany.atlassian.net"

    def test_uses_env_var_when_base_url_is_none(self, tmp_path):
        self._setup_full_env(tmp_path)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
            mock.patch.dict(
                os.environ,
                {"ATLASSIAN_BASE_URL": "https://mycompany.atlassian.net"},
            ),
        ):
            _session, base_url = atlassian_session()

        assert base_url == "https://mycompany.atlassian.net"

    def test_raises_when_no_base_url(self, tmp_path):
        self._setup_full_env(tmp_path)

        env = {k: v for k, v in os.environ.items() if k != "ATLASSIAN_BASE_URL"}
        with (
            mock.patch.dict(os.environ, env, clear=True),
            pytest.raises(ValueError, match="No base URL"),
        ):
            atlassian_session(base_url=None)

    def test_raises_when_base_url_is_empty_string(self, tmp_path):
        with (
            mock.patch.dict(os.environ, {"ATLASSIAN_BASE_URL": ""}),
            pytest.raises(ValueError, match="No base URL"),
        ):
            atlassian_session(base_url="")

    def test_raises_when_hostname_unparsable(self, tmp_path):
        with pytest.raises(ValueError, match="Cannot parse hostname"):
            atlassian_session(base_url="not-a-url")

    def test_raises_when_no_cookies_found(self, tmp_path):
        ff_root = tmp_path / ".mozilla" / "firefox"
        ff_root.mkdir(parents=True)

        profile_dir = ff_root / "empty.default"
        profile_dir.mkdir()

        _create_profiles_ini(
            ff_root,
            [
                {"Name": "default", "Path": "empty.default", "IsRelative": "1"},
            ],
        )
        _create_cookie_db(profile_dir / "cookies.sqlite")

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
            pytest.raises(RuntimeError, match="No cookies found"),
        ):
            atlassian_session(base_url="https://empty.atlassian.net")

    def test_warns_when_tenant_session_token_missing(self, tmp_path, capsys):
        ff_root = tmp_path / ".mozilla" / "firefox"
        ff_root.mkdir(parents=True)

        profile_dir = ff_root / "warn.default"
        profile_dir.mkdir()

        _create_profiles_ini(
            ff_root,
            [
                {"Name": "default", "Path": "warn.default", "IsRelative": "1"},
            ],
        )

        # Create cookies WITHOUT tenant.session.token
        _create_cookie_db(
            profile_dir / "cookies.sqlite",
            cookies=[
                {
                    "host": "warnco.atlassian.net",
                    "name": "some_other_cookie",
                    "value": "val",
                    "expiry": 9999999999,
                },
            ],
        )

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            _session, _base_url = atlassian_session(base_url="https://warnco.atlassian.net")

        captured = capsys.readouterr()
        assert "tenant.session.token" in captured.err
        assert "WARNING" in captured.err

    def test_session_has_cookies_loaded(self, tmp_path):
        self._setup_full_env(tmp_path)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            session, _ = atlassian_session(base_url="https://mycompany.atlassian.net")

        cookie_names = {c.name for c in session.cookies}
        assert "tenant.session.token" in cookie_names

    def test_profile_hint_passed_through(self, tmp_path):
        self._setup_full_env(tmp_path)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            session, _base_url = atlassian_session(
                base_url="https://mycompany.atlassian.net",
                profile="test.default",
            )

        assert isinstance(session, requests.Session)

    def test_profile_hint_invalid_raises(self, tmp_path):
        self._setup_full_env(tmp_path)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
            pytest.raises(FileNotFoundError, match="not found"),
        ):
            atlassian_session(
                base_url="https://mycompany.atlassian.net",
                profile="does-not-exist",
            )

    def test_session_headers_include_origin(self, tmp_path):
        self._setup_full_env(tmp_path)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            session, _ = atlassian_session(base_url="https://mycompany.atlassian.net")

        assert session.headers.get("Origin") == "https://mycompany.atlassian.net"
        assert session.headers.get("Referer") == "https://mycompany.atlassian.net/"


# ---------------------------------------------------------------------------
# Integration: full pipeline
# ---------------------------------------------------------------------------


class TestFullPipeline:
    """End-to-end tests: create Firefox tree → extract cookies → build session."""

    def test_complete_flow(self, tmp_path):
        ff_root = tmp_path / ".mozilla" / "firefox"
        ff_root.mkdir(parents=True)

        profile_dir = ff_root / "integration.default"
        profile_dir.mkdir()

        _create_profiles_ini(
            ff_root,
            [
                {"Name": "default", "Path": "integration.default", "IsRelative": "1"},
            ],
        )

        test_cookies = [
            {
                "host": "integ.atlassian.net",
                "name": "tenant.session.token",
                "value": "jwt-integration-test",
                "path": "/",
                "expiry": 9999999999,
                "isSecure": 1,
                "isHttpOnly": 1,
            },
            {
                "host": ".integ.atlassian.net",
                "name": "tracking",
                "value": "track-123",
                "path": "/",
                "expiry": 9999999999,
                "isSecure": 0,
                "isHttpOnly": 0,
            },
        ]
        _create_cookie_db(profile_dir / "cookies.sqlite", test_cookies)

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            # Step 1: find the DB
            db = find_cookie_db()
            assert db.exists()

            # Step 2: extract cookies
            cookies = extract_cookies(db, host_filter="integ.atlassian.net")
            assert len(cookies) == 2

            # Step 3: build a session
            session = build_session(cookies, base_url="https://integ.atlassian.net")
            assert isinstance(session, requests.Session)

            cookie_names = {c.name for c in session.cookies}
            assert "tenant.session.token" in cookie_names
            assert "tracking" in cookie_names

            # Verify the JWT value
            for c in session.cookies:
                if c.name == "tenant.session.token":
                    assert c.value == "jwt-integration-test"
                    break

    def test_atlassian_session_convenience(self, tmp_path):
        """Test the one-call ``atlassian_session`` convenience function end-to-end."""
        ff_root = tmp_path / ".mozilla" / "firefox-esr"
        ff_root.mkdir(parents=True)

        profile_dir = ff_root / "conv.default"
        profile_dir.mkdir()

        _create_profiles_ini(
            ff_root,
            [
                {"Name": "default", "Path": "conv.default", "IsRelative": "1"},
            ],
        )

        _create_cookie_db(
            profile_dir / "cookies.sqlite",
            cookies=[
                {
                    "host": "conv.atlassian.net",
                    "name": "tenant.session.token",
                    "value": "convenience-jwt",
                    "path": "/",
                    "expiry": 9999999999,
                    "isSecure": 1,
                    "isHttpOnly": 1,
                },
            ],
        )

        with (
            mock.patch("atlassian_cli.auth.firefox.platform.system", return_value="Linux"),
            mock.patch("atlassian_cli.auth.firefox.Path.home", return_value=tmp_path),
        ):
            session, base_url = atlassian_session(base_url="https://conv.atlassian.net")

        assert base_url == "https://conv.atlassian.net"
        assert isinstance(session, requests.Session)
        cookie_names = {c.name for c in session.cookies}
        assert "tenant.session.token" in cookie_names
