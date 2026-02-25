# AGENT.md — AI Agent Guide

> This file contains everything an AI coding agent needs to work effectively
> in the `atlassian-cli` project. Keep it up to date with every structural,
> architectural, or workflow change.

---

## Project Overview

`atlassian-cli` (command name: `acli`) is a terminal-first CLI tool for
interacting with Atlassian Cloud (Jira, Confluence) using session cookies
extracted from a local Firefox browser — no API token required.

- **Language:** Python ≥ 3.10
- **Package layout:** `src/` layout (`src/atlassian_cli/`)
- **Build system:** Poetry (poetry-core)
- **CLI framework:** Click
- **HTTP client:** `requests`
- **Entry point:** `acli` → `atlassian_cli.cli:cli`

---

## Repository Structure

```
atlassian-cli/
├── pyproject.toml                 # Poetry config, tool settings (ruff, mypy, pytest, coverage)
├── poetry.lock                    # pinned dependency versions (committed to VCS)
├── README.md                      # user-facing documentation
├── AGENT.md                       # this file — AI agent documentation
├── CODING_AGENT_INTEGRATION.md    # agent rules snippet for Jira integration via acli (link or copy into AGENT.md)
├── .python-version                # pyenv virtualenv name
├── src/
│   └── atlassian_cli/
│       ├── __init__.py            # package root, exports __version__
│       ├── cli.py                 # Click CLI entry point & command definitions
│       ├── auth/
│       │   ├── __init__.py        # re-exports public symbols
│       │   └── firefox.py         # Firefox cookie extraction & session building
│       ├── jira/
│       │   ├── __init__.py        # re-exports public symbols
│       │   ├── api.py             # Jira REST API v3 client (search, get, update, transition, assign, clone, remote links)
│       │   ├── board_api.py       # Jira Agile REST API client (boards, sprints, config)
│       │   ├── board_formatter.py # terminal formatters (board list, detail & board view)
│       │   └── formatter.py       # terminal formatters (ticket list & detail)
│       └── formatting/
│           ├── __init__.py        # re-exports public symbols
│           ├── adf.py             # ADF utilities: adf_to_text (ADF → terminal) & text_to_adf (Markdown → ADF)
│           ├── colors.py          # ANSI colour codes with global enable/disable
│           └── dates.py           # ISO-8601 parsing, formatting, relative time
└── tests/
    ├── __init__.py
    ├── conftest.py                # shared fixtures (colours disabled, sample issues/boards, mock cookies)
    ├── test_adf.py                # ADF renderer & text_to_adf tests
    ├── test_board_api.py          # Board API client tests
    ├── test_board_formatter.py    # Board formatter tests
    ├── test_cli.py                # CLI integration tests (Click CliRunner)
    ├── test_colors.py             # Colors enable/disable tests
    ├── test_dates.py              # Date parsing & formatting tests
    ├── test_firefox.py            # Firefox cookie extraction tests
    ├── test_jira_api.py           # Jira API client tests
    └── test_jira_formatter.py     # Ticket formatter tests
```

---

## Architecture

### Module Dependency Graph

```
cli.py
 ├── auth/firefox.py          (session building)
 ├── jira/api.py              (REST API calls — issues, update, transition, assign, clone, remote links)
 ├── jira/board_api.py        (REST API calls — boards, sprints & config)
 ├── jira/formatter.py        (terminal output — tickets)
 ├── jira/board_formatter.py  (terminal output — boards & board view)
 ├── formatting/adf.py        (text → ADF for update command)
 └── formatting/colors.py     (colour enable/disable)

jira/formatter.py
 ├── formatting/adf.py        (ADF → text)
 ├── formatting/colors.py     (ANSI codes)
 └── formatting/dates.py      (date helpers)

jira/board_formatter.py
 ├── formatting/colors.py     (ANSI codes)
 ├── formatting/dates.py      (date helpers)
 └── jira/formatter.py        (reuses safe_get, status_badge, priority_fmt, type_icon)

jira/api.py
 └── formatting/colors.py     (error messages)

jira/board_api.py
 └── formatting/colors.py     (error messages)

auth/firefox.py
 └── (stdlib only + requests)
```

---

## Architecture



### Key Design Decisions

1. **Cookie-based auth** — The tool reads Firefox's `cookies.sqlite` directly.
   No API tokens or OAuth. The cookie DB is copied to a temp directory before
   reading to avoid SQLite locking conflicts.

2. **`src/` layout** — All production code lives under `src/atlassian_cli/`.
   This prevents accidental imports of the local directory during testing.

3. **Global colour state** — `Colors` (aliased as `C`) is a class with
   class-level attributes. Call `Colors.disable()` to replace all ANSI codes
   with empty strings. Tests auto-disable colours via an `autouse` fixture in
   `conftest.py`.

4. **ADF rendering & generation** — Jira Cloud v3 uses Atlassian Document
   Format (a JSON AST) for rich text. `adf.py` provides two complementary
   converters: `adf_to_text()` recursively renders ADF nodes as
   ANSI-formatted terminal output, and `text_to_adf()` parses Markdown
   input into an ADF document suitable for the Jira v3 description field.

5. **Click CLI** — The CLI uses a Click group with subcommands. When invoked
   without a subcommand, it defaults to `tickets`.

6. **Attachments & web links in ticket detail** — The `ticket` command
   fetches the `attachment` field (included in `DETAIL_FIELDS`) and
   remote links (web links) via a separate
   `GET /rest/api/3/issue/{key}/remotelink` call.  Both are rendered
   as dedicated sections in the detail view.  The `--json` output
   merges remote links into the issue dict under a `remoteLinks` key.

7. **Board view** — The `board --view` flag renders a Kanban-style columnar
   board view in the terminal, mimicking the Jira browser board.  The
   default issue set depends on the board type: **Scrum** boards show the
   active sprint's issues (matching the browser UI), while **Kanban** and
   **simple** boards show all board issues.  Use `--sprint N` to explicitly
   filter by a specific sprint ID (overrides the default for any board
   type).  It fetches the board's column configuration (status-to-column
   mapping) via the Agile configuration endpoint and groups issues into
   columns using Unicode box-drawing characters.  Each issue card shows the
   type icon, key, priority, summary, and assignee.

---

## CLI Commands

| Command                  | Description                              |
|--------------------------|------------------------------------------|
| `acli tickets`           | List open/unresolved Jira tickets        |
| `acli ticket TICKET_KEY` | Show details for a single Jira ticket    |
| `acli update TICKET_KEY` | Update a ticket (description, status, labels, assignee) |
| `acli clone TICKET_KEY`  | Clone a Jira ticket into a new issue     |
| `acli boards`            | List Jira boards (Scrum, Kanban, etc.)   |
| `acli board BOARD_ID`    | Show details for a single Jira board     |
| `acli board BOARD_ID --view` | Board view (active sprint for Scrum, all issues for Kanban) |
| `acli board BOARD_ID --view --sprint N` | Board view filtered by sprint ID |
| `acli whoami`            | Print authenticated user (Jira + Confluence) |

### Global Options (before subcommand)

| Option       | Description                                                                                              |
|--------------|----------------------------------------------------------------------------------------------------------|
| `--base-url` | Atlassian Cloud URL; falls back to `ATLASSIAN_BASE_URL` env var, then `DEFAULT_BASE_URL` in `cli.py`     |
| `--profile`  | Firefox profile directory name (auto-detected if omitted)       |
| `--no-color` | Disable ANSI colours; also auto-disabled when piping            |

### Subcommand Options

**`tickets`**: `--jql`, `--limit` (default 50), `--json`

**`ticket`**: `--comments`, `--full`, `--json`

**`boards`**: `--project`, `--type` (scrum/kanban/simple), `--name`, `--limit` (default 50), `--json`

**`board`**: `--sprints`, `--issues`, `--full`, `--view`, `--sprint` (int, use with `--view`), `--json`

**`update`**: `--description` (plain text → ADF), `--status` (case-insensitive transition name), `--add-label` (repeatable), `--remove-label` (repeatable), `--assign` (user search query), `--unassign`, `--json`

**`clone`**: `--summary` (override cloned summary), `--project` (clone into different project), `--no-link` (skip "Cloners" link), `--json`

**`whoami`**: `--json`

---

## Development Workflow

### Setup

```bash
poetry install
```

This installs the `acli` command in a Poetry-managed virtualenv plus dev
tools: `ruff`, `mypy`, `pytest`, `pytest-cov`, `types-requests`.

To also install the optional legacy dependency group (`atlassian-python-api`):

```bash
poetry install --with legacy
```

### Global Install (recommended for daily use)

To make `acli` available system-wide without `poetry run` or activating
a virtualenv:

```bash
pipx install .
```

This installs `acli` into an isolated virtualenv and links it onto your
`PATH` (`~/.local/bin/acli`).  After making code changes, reinstall with:

```bash
pipx install . --force
```

### Running Commands

```bash
# If installed globally via pipx
acli tickets

# Via Poetry virtualenv
poetry run acli tickets

# Or activate the virtualenv first
eval "$(poetry env activate)"
acli tickets
```

### Linting & Formatting

```bash
poetry run ruff check src/ tests/
poetry run ruff format src/ tests/
```

Ruff is configured in `pyproject.toml` with strict rules including:
- `D` (pydocstyle) — docstrings required for production code (not tests)
- `ANN` (annotations) — type annotations required for production code (not tests)
- `I` (isort) — import sorting
- Line length: 100

Tests (`tests/**/*.py`) are exempt from `D` and `ANN` rules via
`per-file-ignores`.

### Type Checking

```bash
poetry run mypy src/
```

Strict mode is enabled: all functions require type annotations, no implicit
`Any`, no untyped definitions. Tests have relaxed rules (see
`[[tool.mypy.overrides]]` in `pyproject.toml`).

### Testing

```bash
poetry run pytest                             # all tests with coverage
poetry run pytest -x                          # stop on first failure
poetry run pytest tests/test_adf.py           # specific file
poetry run pytest -k "test_parse_date"        # pattern match
```

- **Framework:** pytest ≥ 8.0
- **Coverage target:** 95% (`--cov-fail-under=95`)
- **Coverage scope:** `src/atlassian_cli` with branch coverage
- **Markers:** `--strict-markers` enforced

### Test Patterns

- All tests use the `_disable_colors` autouse fixture from `conftest.py`
- External HTTP calls are mocked — never make real API calls in tests
- `click.testing.CliRunner` is used for CLI integration tests
- Session/auth is mocked via `unittest.mock.patch` on
  `atlassian_cli.cli._get_session` or `atlassian_cli.auth.firefox.*`
- Shared fixtures for sample Jira issues: `sample_issue_minimal`,
  `sample_issue_full`, `adf_doc_simple`, `adf_doc_complex`, `mock_cookies`
- Shared fixtures for boards: `sample_board_scrum`, `sample_board_kanban`,
  `sample_sprints`, `sample_sprint_issues`, `sample_board_config`,
  `sample_board_view_issues`

---

## Configuration

### Environment Variables

| Variable             | Required | Description                                                                      |
|----------------------|----------|----------------------------------------------------------------------------------|
| `ATLASSIAN_BASE_URL` | No       | Atlassian Cloud instance URL (defaults to `https://your-instance.atlassian.net` if unset) |

The tool uses `find_dotenv(usecwd=True)` from `python-dotenv` to locate a
`.env` file by walking up the directory tree from CWD.  This works regardless
of how the package is installed (editable, pip, pipx, etc.).

### pyproject.toml Sections

| Section                              | Purpose                                    |
|--------------------------------------|--------------------------------------------|
| `[build-system]`                     | poetry-core build backend                  |
| `[tool.poetry]`                      | Package metadata, src layout, entry point  |
| `[tool.poetry.dependencies]`         | Runtime dependencies                       |
| `[tool.poetry.group.dev.dependencies]` | Dev dependencies (installed by default)  |
| `[tool.poetry.group.legacy]`         | Optional legacy dependency group           |
| `[tool.ruff]`                        | Linter/formatter config                    |
| `[tool.mypy]`                        | Type checker config (strict)               |
| `[tool.pytest.ini_options]`          | Test runner config                         |
| `[tool.coverage.*]`                  | Coverage settings                          |

---

## Important Conventions

### Code Style

- **Docstrings:** NumPy-style (`Parameters`, `Returns`, `Raises` sections).
  Required on all public functions/classes in production code.
- **Type annotations:** Required on all function signatures in `src/`.
  Use `from __future__ import annotations` at the top of every module.
- **Imports:** Sort with isort (via ruff). First-party package:
  `atlassian_cli`.
- **String formatting:** f-strings preferred.
- **Error output:** Use `file=sys.stderr` for error/warning messages.
- **Line length:** 100 characters max.

### Naming

- Module-level constants: `UPPER_SNAKE_CASE`
- Private helpers: `_leading_underscore`
- Click commands: lowercase (match the CLI subcommand name)
- Test classes: `TestDescriptiveGroupName`
- Test functions: `test_descriptive_behaviour_name`

### Package `__init__.py` Files

Each sub-package re-exports its public symbols via `__init__.py` with an
explicit `__all__` list. When adding new public functions or classes, update
the corresponding `__init__.py`.

---

## Common Tasks for Agents

### Adding a New CLI Command

1. Define a new function in `cli.py` decorated with `@cli.command()`
2. Use `@click.pass_obj` to receive the `SharedState`
3. Call `_get_session(state)` to get an authenticated session
4. Add tests in `tests/test_cli.py` using `CliRunner` and mocked sessions
5. Document the command in `README.md` (Commands section) and this file

### Adding a New API Endpoint

1. Add a function in the appropriate `api.py` (e.g. `jira/api.py` for
   issue endpoints, `jira/board_api.py` for Agile board/sprint endpoints)
2. Follow the pattern: accept `session`, `base_url`, return typed data
3. Handle errors with `_print_api_error()`
4. Export from the package `__init__.py`
5. Add tests with mocked HTTP responses
6. For mutation endpoints (PUT/POST), return `bool` indicating success
   (HTTP 204) or failure — see `jira_update_issue`, `jira_transition_issue`,
   `jira_assign_issue` for examples

### Adding a New Formatter

1. Add formatting functions in the appropriate `formatter.py`
2. Use `C.BOLD`, `C.RED`, etc. for colours (they become empty strings when
   disabled)
3. Use `safe_get()` for defensive field access on API responses
4. Export from the package `__init__.py`
5. Test with colours disabled (the autouse fixture handles this)

### Adding a New ADF Node Type

1. Add a handler in the `adf_to_text()` function in `formatting/adf.py`
2. Follow the existing pattern: check `node_type`, render content, return string
3. Add test cases in `tests/test_adf.py`

### Modifying Dependencies

- **Runtime deps:** `poetry add <package>` (updates `[tool.poetry.dependencies]`)
- **Dev deps:** `poetry add --group dev <package>` (updates `[tool.poetry.group.dev.dependencies]`)
- **Lock file:** Always commit `poetry.lock` after dependency changes
- Run `poetry lock` to regenerate the lock file without installing

---

## API Mutation Endpoints

The `update` and `clone` commands use several Jira REST API v3 mutation endpoints:

| Function                        | HTTP Method | Endpoint                                               | Purpose                              |
|---------------------------------|-------------|--------------------------------------------------------|--------------------------------------|
| `jira_update_issue()`           | PUT         | `/rest/api/3/issue/{key}`                              | Update fields (description, labels)  |
| `jira_get_transitions()`        | GET         | `/rest/api/3/issue/{key}/transitions`                  | List available status transitions    |
| `jira_transition_issue()`       | POST        | `/rest/api/3/issue/{key}/transitions`                  | Perform a status transition          |
| `jira_search_assignable_users()`| GET         | `/rest/api/3/user/assignable/search`                   | Search users assignable to an issue  |
| `jira_assign_issue()`           | PUT         | `/rest/api/3/issue/{key}/assignee`                     | Assign/unassign a user               |
| `jira_create_issue()`           | POST        | `/rest/api/3/issue`                                    | Create a new issue                   |
| `jira_create_issue_link()`      | POST        | `/rest/api/3/issueLink`                                | Create a link between two issues     |
| `jira_get_remote_links()`       | GET         | `/rest/api/3/issue/{key}/remotelink`                   | Fetch remote links (web links)         |
| `jira_clone_issue()`            | (composite) | GET issue + POST create + POST link                    | Clone an issue (fetch → create → link) |

### Update command design

- **Field updates** (description, labels) are batched into a single
  `PUT /rest/api/3/issue/{key}` call using `fields` (set) and `update`
  (add/remove) payloads.
- **Status transitions** use a two-step flow: first `GET transitions` to
  find the matching transition by name (case-insensitive), then
  `POST transitions` with the transition ID.
- **Assignee** changes use `PUT .../assignee` with `accountId` (string)
  to assign or `null` to unassign.  The `--assign` option first searches
  for assignable users and picks the first match.
- **Partial failures** are supported: each operation is independent, so
  description+label updates can succeed even if the transition fails.
  The command reports both successes and failures, exiting with code 1
  if any errors occurred.
- **`text_to_adf()`** converts Markdown to ADF format for the
  description field.  Supported block-level syntax: headings (`#`–`######`),
  fenced code blocks (triple-backtick with optional language), bullet
  lists (`-`/`*`/`+`), ordered lists (`1.`), blockquotes (`>`),
  horizontal rules (`---`), and pipe tables (`| col | col |` with a
  separator row).  Supported inline syntax: `**bold**`,
  `*italic*`, `***bold-italic***`, `` `code` ``, `~~strikethrough~~`,
  and `[text](url)` links.  Each non-blank line that is not part of a
  multi-line block construct is treated as its own paragraph, preserving
  the line-per-line layout CLI users expect.

### Clone command design

- **Fetch → create → link** — `jira_clone_issue()` is a composite
  operation that first fetches the source issue (with `DETAIL_FIELDS`),
  builds a create payload copying supported fields, creates the new
  issue via `POST /rest/api/3/issue`, and optionally creates a
  "Cloners" link via `POST /rest/api/3/issueLink`.
- **Copied fields** — summary (prefixed "Clone of KEY: …" by default),
  description (ADF copied with `mediaInline` nodes converted to plain
  text via `adf_replace_media_inline()`), issuetype (by ID), priority
  (by ID), labels (list), components (by ID), fixVersions (by ID),
  assignee (by accountId), and parent (by key).  Fields that are `None`
  or empty are omitted from the create payload.
- **Summary override** — `--summary` replaces the default "Clone of …"
  prefix with a custom summary.
- **Target project** — `--project` overrides the source issue's project
  key, allowing cross-project cloning.
- **Link** — By default a "Cloners" link (inward = clone, outward =
  original) is created.  `--no-link` skips this step.  A link failure
  does not fail the overall clone — the created issue is still returned.
- **`jira_create_issue()`** returns the created issue dict (`id`, `key`,
  `self`) on HTTP 201, or `None` on failure.
- **`jira_create_issue_link()`** returns `True` on HTTP 201, `False`
  otherwise.

---

## Gotchas & Pitfalls

1. **Never make real HTTP requests in tests.** Always mock `session.get()` or
   patch `_get_session`.

2. **Colour assertions.** Tests run with colours disabled. Don't assert on
   ANSI escape codes in test output — they won't be there.

3. **Date parsing.** Jira returns ISO-8601 with bare offsets like `+0100`.
   Python < 3.11 can't parse these natively. Always use `parse_date()` from
   `formatting/dates.py`.

4. **`cookies.sqlite` locking.** Never open the real Firefox cookie DB
   directly — always copy it first (see `_copy_cookie_db()` in
   `auth/firefox.py`).

5. **`src/` layout.** Imports must use the full package path
   (`from atlassian_cli.jira.api import ...`). Relative imports within the
   package are acceptable but not currently used.

6. **Click's `--json` flag.** The parameter is named `output_json` in Python
   (to avoid shadowing the `json` stdlib module) but `--json` on the CLI.

7. **Default subcommand.** When `acli` is invoked with no subcommand, it
   auto-invokes `tickets`. This is handled in the `cli()` group function.

8. **Coverage threshold.** Tests must maintain ≥ 95% branch coverage or the
   CI/test run will fail.

9. **Click short help truncation.** Click uses only the **first line** of a
   command's docstring as the short description shown in `acli --help`.  Keep
   the first line concise (≤ ~60 chars).  Put examples and details on
   subsequent lines — they'll appear in `acli <command> --help` but won't
   clutter the top-level listing.

10. **`format_ticket_list` accepts `jql`.** Pass the JQL query string so the
    footer's "View in browser" link contains the actual encoded query instead
    of a placeholder.

11. **Board API uses Agile REST API v1.**  Board endpoints live under
    `/rest/agile/1.0/board` (not the v3 REST API used for issues).  The
    pagination model uses `startAt` / `isLast` instead of `nextPageToken`.
    The board configuration endpoint
    (`/rest/agile/1.0/board/{id}/configuration`) returns the column-to-status
    mapping used by the `--view` board view.

12. **`board_api.py` has its own `_print_api_error`.** It is a copy of the
    one in `api.py`. They are intentionally separate to keep the two API
    modules independent.

13. **`board_formatter.py` reuses ticket helpers.**  It imports `safe_get`,
    `status_badge`, `priority_fmt`, and `type_icon` from `jira/formatter.py`
    to render issue rows inside the board detail view and board view cards.

14. **Board view column mapping.**  The `--view` flag groups issues into
    columns by matching issue `status.id` against the board configuration's
    `columnConfig.columns[].statuses[].id`.  If no ID match is found it
    falls back to matching the status name against the column name, and
    finally to placing the issue in the first column.

15. **`update` command `--assign` picks the first match.**  When
    `--assign "Jane"` is used, the CLI searches for assignable users
    matching that query and assigns the **first** result.  If multiple
    users match, only the first is used.  If none match, the command
    reports an error.

16. **`update` command `--status` matches transition names.**  Jira
    transitions (not status names) are what the API uses.  The
    `--status` option matches against transition `name` fields
    case-insensitively.  If the desired status is not reachable from the
    current status, the transition won't be available and the command
    will list what transitions are possible.

17. **`text_to_adf` vs `adf_to_text`.**  `text_to_adf` lives in
    `formatting/adf.py` alongside `adf_to_text`.  It parses Markdown
    into ADF for the Jira v3 description field, supporting headings,
    fenced code blocks, bullet/ordered lists, blockquotes, horizontal
    rules, pipe tables (`| col | col |` with a separator row), and
    inline formatting (bold, italic, code, strikethrough, links).
    The CLI `update` command imports it directly from `formatting/adf.py`.

28. **`adf_replace_media_inline` sanitises descriptions before cloning.**
    `mediaInline` nodes embed media by an internal file ID that is only
    valid for the original issue's attachments.  Copying such nodes into
    a cloned issue would leave dangling references.  `jira_clone_issue()`
    therefore passes the source description through
    `adf_replace_media_inline()` (from `formatting/adf.py`) before
    including it in the create payload.  The function recursively walks
    the ADF tree and replaces every `mediaInline` node with a
    `{"type": "text", "text": "[<alt or type or 'attachment'>]"}` node.
    It is a pure function — it does not mutate the original tree.
    `adf_to_text()` also handles `mediaInline` for terminal display,
    rendering it as `[media: <label>]` inline (no trailing newline).

18. **`_patch_session` supports PUT and POST.**  The test helper in
    `test_cli.py` dispatches `put` and `post` methods in addition to
    `get`.  When adding new mutation endpoints, add the URL pattern to
    `_fake_put` or `_fake_post` and corresponding status/response
    parameters to `_patch_session`.

19. **Board view default depends on board type.** For **Scrum** boards,
    `--view` fetches **all** active sprints via
    `board_sprints(state="active")` and collects issues from each one
    (deduplicating by issue ID).  Multiple active sprints are supported
    and their names are shown comma-separated in the header.  For
    **Kanban** and **simple** boards it calls `board_issues()` to fetch
    all board issues.  The `--sprint N` option overrides this for any
    board type, explicitly filtering by that sprint ID.  The JSON output
    keys are `"sprints"` (list of sprint dicts, may be empty) and
    `"issues"` (list).

20. **`clone` command link failures are non-fatal.**  If the "Cloners"
    link creation fails (e.g. the link type name doesn't exist on the
    instance), `jira_clone_issue()` still returns the created issue.
    The CLI prints the new issue key and URL regardless.  The link
    failure error is printed to stderr by `_print_api_error`.

21. **`_patch_session` supports `create_issue` and `create_issue_link`
    POST routes.**  The test helper dispatches `POST /rest/api/3/issue`
    (exact, no trailing path) → `create_issue_response` and
    `POST /rest/api/3/issueLink` → status-only response.  The order
    of regex checks in `_fake_post` matters: transition URL (which
    contains `/issue/{key}/transitions`) is checked before the bare
    `/issue` endpoint.

22. **`DETAIL_FIELDS` includes `attachment`.**  The `attachment` field
    is fetched alongside other detail fields.  Web links (remote links)
    are **not** a regular issue field — they require a separate API call
    to `/rest/api/3/issue/{key}/remotelink` via `jira_get_remote_links()`.
    The `ticket` CLI command makes this call automatically and passes
    the result to `format_ticket_detail()` via the `remote_links`
    parameter.

23. **`jira_get_remote_links` silently ignores 404.**  A 404 response
    (e.g. the issue exists but the user lacks permission for remote
    links) returns an empty list without printing an error.  Other HTTP
    errors (401, 403, 500) are reported via `_print_api_error`.

24. **`format_ticket_detail` accepts `remote_links`.**  The optional
    `remote_links` parameter (default `None`) supplies the web links
    section.  When `None` or empty, the "Web Links" section is omitted.
    Each remote link's `object.url` is required — entries without a URL
    are silently skipped.

25. **`_format_file_size` helper.**  A small helper in `formatter.py`
    converts byte counts to human-readable strings (B / KB / MB / GB)
    for the attachments section.

26. **`jira_clone_issue` copies field IDs, not names.**  When building
    the create payload, issuetype, priority, components, and fixVersions
    are referenced by their `id` (not `name`) to avoid ambiguity across
    projects.  Assignee uses `accountId`.

---

## Changelog Protocol

When making changes to this project, always update `AGENT.md` to reflect:

- New or changed API functions (update the API Mutation Endpoints table)
- New or removed files (update the Repository Structure tree)
- New or changed CLI commands/options
- New or changed environment variables
- Architecture changes (module dependencies, design decisions)
- New conventions or gotchas
- Changes to the dev workflow (new tools, changed commands, thresholds)