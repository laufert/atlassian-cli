# Atlassian CLI (`acli`)

A terminal-first CLI tool to interact with Atlassian Cloud (Jira, Confluence) using session cookies extracted from Firefox — no API token required.

## Why?

Sometimes you can't get an API token: maybe your organisation restricts token creation, maybe app registration is locked down. But you **can** log in via the browser. This tool extracts your Firefox session cookies and uses them to authenticate against the Atlassian REST API, giving you a fully functional CLI.

## Features

- **List your Jira tickets** — see all open/unresolved tickets assigned to you at a glance
- **View ticket details** — summary, status, priority, assignee, description, comments, links, subtasks
- **Custom JQL queries** — filter tickets however you like
- **List Jira boards** — browse Scrum, Kanban, and simple boards across projects
- **View board details** — sprints, active sprint issues, goals, and date ranges
- **Update tickets** — change description, status, labels, and assignee from the terminal
- **Clone tickets** — duplicate a Jira ticket into a new issue, optionally into a different project
- **`whoami`** — verify your authenticated identity across Jira and Confluence
- **JSON output** — pipe structured data into `jq`, scripts, or other tools
- **Colour-coded terminal output** — status badges, priority highlighting, issue type icons

## Installation

```bash
# Clone the repository
git clone <repo-url>
cd atlassian-cli

# Install with Poetry
poetry install
```

This installs the `acli` command and all runtime dependencies into a Poetry-managed virtualenv. Commands must be run via `poetry run acli` or after activating the virtualenv with `eval "$(poetry env activate)"`.

### Global Install (recommended)

To make `acli` available globally without `poetry run`:

```bash
pipx install .
```

This installs `acli` into an isolated virtualenv and links it onto your `PATH` (`~/.local/bin/acli`). After making changes to the code, reinstall with:

```bash
pipx install . --force
```

### Prerequisites

- Python ≥ 3.10
- [Poetry](https://python-poetry.org/) ≥ 1.8 (for development)
- [pipx](https://pipx.pypa.io/) (optional, for global install)
- Firefox (or Firefox ESR) with an active Atlassian Cloud session
- The `ATLASSIAN_BASE_URL` environment variable (or `--base-url` flag)

## Quick Start

1. **Log in** to your Atlassian Cloud instance in Firefox (e.g. `https://mycompany.atlassian.net`)

2. **Set your base URL** — either in a `.env` file or as an environment variable:

   ```bash
   echo "ATLASSIAN_BASE_URL=https://mycompany.atlassian.net" > .env
   ```

3. **Run a command:**

   ```bash
   # Activate the Poetry virtualenv
   eval "$(poetry env activate)"

   # List your open tickets
   acli tickets

   # View a specific ticket
   acli ticket BOP33-24

   # List Jira boards
   acli boards

   # View a board with sprints and active sprint issues
   acli board 42 --full

   # Update a ticket
   acli update BOP33-24 --status "In Progress"
   acli update BOP33-24 --add-label urgent --assign "Jane Doe"

   # Clone a ticket
   acli clone BOP33-24
   acli clone BOP33-24 --summary "Custom summary" --project OTHER

   # Check who you are
   acli whoami
   ```

## Commands

### `acli tickets`

List your open / unresolved Jira tickets in a formatted table.

```bash
acli tickets                           # default: your open tickets
acli tickets --jql "project = PROJ"    # custom JQL
acli tickets --limit 10                # cap results
acli tickets --json                    # raw JSON output
```

| Option    | Default | Description |
|-----------|---------|-------------|
| `--jql`   | `assignee = currentUser() AND resolution = Unresolved ORDER BY updated DESC` | Custom JQL query |
| `--limit` | `50`    | Maximum number of tickets to return |
| `--json`  | off     | Output raw JSON instead of a formatted table |

### `acli ticket TICKET_KEY`

Show detailed information about a single Jira ticket.

```bash
acli ticket BOP33-24                   # summary + metadata
acli ticket BOP33-24 --comments        # include comments
acli ticket BOP33-24 --full            # full description + comments
acli ticket BOP33-24 --json            # raw JSON
```

| Option       | Description |
|--------------|-------------|
| `--comments` | Display the comments section |
| `--full`     | Display the full description **and** all comments |
| `--json`     | Output the raw JSON response from the API |

### `acli boards`

List Jira boards, optionally filtered by project, type, or name.

```bash
acli boards                            # all boards
acli boards --project PROJ             # boards for a specific project
acli boards --type scrum               # only Scrum boards
acli boards --name "Sprint"            # boards matching a name
acli boards --limit 10                 # cap results
acli boards --json                     # raw JSON output
```

| Option      | Default | Description |
|-------------|---------|-------------|
| `--project` | —       | Filter boards by project key (e.g. `PROJ`) |
| `--type`    | —       | Filter by board type: `scrum`, `kanban`, or `simple` |
| `--name`    | —       | Filter boards whose name contains this text |
| `--limit`   | `50`    | Maximum number of boards to return |
| `--json`    | off     | Output raw JSON instead of a formatted table |

### `acli board BOARD_ID`

Show details for a single Jira board, optionally including sprints and active sprint issues.

```bash
acli board 42                          # basic board info
acli board 42 --sprints                # include sprint list
acli board 42 --issues                 # include active sprint issues
acli board 42 --full                   # sprints + active sprint issues
acli board 42 --view                   # Kanban-style board view (columns with issues)
acli board 42 --view --sprint 7        # board view filtered to a specific sprint
acli board 42 --json                   # raw JSON
acli board 42 --full --json            # JSON with board, sprints, and issues
```

| Option      | Description |
|-------------|-------------|
| `--sprints` | Show the list of sprints for this board |
| `--issues`  | Show issues from the active sprint |
| `--full`    | Show sprints **and** active sprint issues |
| `--view`    | Render a Kanban-style columnar board view in the terminal |
| `--sprint`  | Filter the board view by a specific sprint ID (use with `--view`) |
| `--json`    | Output the raw JSON response from the API |

**Notes:**
- `--view` defaults to the active sprint for Scrum boards and all board issues for Kanban/simple boards.
- `--sprint N` overrides the default for any board type, explicitly filtering by that sprint ID.

### `acli update TICKET_KEY`

Update a Jira ticket's fields. Supports changing the description, transitioning the status, adding/removing labels, and assigning/unassigning users. Multiple options can be combined in a single invocation.

```bash
acli update PROJ-42 --description "New description text"
acli update PROJ-42 --status "In Progress"
acli update PROJ-42 --add-label urgent --add-label backend
acli update PROJ-42 --remove-label stale
acli update PROJ-42 --add-label urgent --remove-label stale
acli update PROJ-42 --assign "Jane Doe"
acli update PROJ-42 --unassign
acli update PROJ-42 --description "Fix it" --status Done --add-label shipped
acli update PROJ-42 --unassign --json
```

| Option           | Description |
|------------------|-------------|
| `--description`  | Set the issue description (plain text, automatically converted to ADF) |
| `--status`       | Transition the issue to this status (matched case-insensitively against available transitions) |
| `--add-label`    | Add a label to the issue (repeatable for multiple labels) |
| `--remove-label` | Remove a label from the issue (repeatable for multiple labels) |
| `--assign`       | Assign the issue to a user (searches by display name or email, picks first match) |
| `--unassign`     | Remove the current assignee from the issue |
| `--json`         | Output the updated issue as JSON after applying changes |

**Notes:**
- `--assign` and `--unassign` cannot be used together.
- At least one update option must be provided.
- `--status` matches against **transition** names, not status names. If the desired status is not reachable from the current status, the command lists the available transitions.
- Multiple operations are independent — if one fails, others may still succeed. The command reports both successes and failures, exiting with code 1 if any errors occurred.

### `acli clone TICKET_KEY`

Clone a Jira ticket into a new issue. Copies summary, description, issue type, priority, labels, components, fix versions, and assignee from the source ticket. A "Cloners" link is created by default.

```bash
acli clone PROJ-42                                # basic clone
acli clone PROJ-42 --summary "My custom summary"  # override summary
acli clone PROJ-42 --project OTHER                 # clone into a different project
acli clone PROJ-42 --no-link                       # skip creating the "Cloners" link
acli clone PROJ-42 --json                          # output created issue as JSON
```

| Option      | Description |
|-------------|-------------|
| `--summary` | Override the cloned issue's summary (default: "Clone of KEY: original summary") |
| `--project` | Clone into a different project by key (default: same project as source) |
| `--no-link` | Do not create a "Cloners" link back to the original issue |
| `--json`    | Output the created issue as JSON |

**Notes:**
- The clone copies the ADF description as-is (no conversion or loss of formatting).
- Fields that are empty or absent on the source issue are omitted from the clone.
- If the "Cloners" link creation fails (e.g. the link type doesn't exist), the clone itself still succeeds.
- Issue type, priority, components, and fix versions are referenced by ID, so cross-project cloning works as long as the target project has matching configurations.

### `acli whoami`

Print the currently authenticated user for both Jira and Confluence.

```bash
acli whoami                            # formatted output
acli whoami --json                     # JSON with both service responses
```

### Global Options

These options apply to all commands and must be placed **before** the subcommand:

```bash
acli --base-url https://mycompany.atlassian.net tickets
acli --profile abc123.default-esr128 ticket BOP33-24
acli --no-color tickets --json
```

| Option       | Description |
|--------------|-------------|
| `--base-url` | Atlassian Cloud base URL. Falls back to `ATLASSIAN_BASE_URL` env var. |
| `--profile`  | Firefox profile directory name (auto-detected if omitted). |
| `--no-color` | Disable ANSI colour output. Also auto-disabled when piping. |

## Configuration

### Environment Variables

| Variable              | Required | Description |
|-----------------------|----------|-------------|
| `ATLASSIAN_BASE_URL`  | Yes      | Your Atlassian Cloud instance URL (e.g. `https://mycompany.atlassian.net`) |

You can place these in a `.env` file in the project root or working directory. The tool loads it automatically via `python-dotenv`.

### Firefox Session

The tool reads cookies from your Firefox (or Firefox ESR) profile. It:

1. Locates the Firefox cookie store (`cookies.sqlite`) automatically
2. Copies it to a temporary directory to avoid SQLite locking conflicts
3. Extracts cookies matching your Atlassian instance hostname
4. Injects them into a `requests.Session` with browser-like headers

The critical cookie is **`tenant.session.token`** — a JWT issued when you log in. It typically expires in ~30 days.

> **If you start getting 401 errors**, simply log in again in Firefox and re-run the command.

### Supported Platforms

| Platform | Firefox Location |
|----------|-----------------|
| Linux    | `~/.mozilla/firefox/` and `~/.mozilla/firefox-esr/` |
| macOS    | `~/Library/Application Support/Firefox/Profiles/` |
| Windows  | `%APPDATA%\Mozilla\Firefox\Profiles\` |

## Development

### Setup

```bash
poetry install
```

This installs the package in editable mode along with all development dependencies: `ruff`, `mypy`, `pytest`, `pytest-cov`, and `types-requests`. The legacy dependency group (`atlassian-python-api`) is optional and can be added with:

```bash
poetry install --with legacy
```

### Project Structure

```
atlassian-cli/
├── pyproject.toml                 # project config (ruff, mypy, pytest, etc.)
├── README.md                      # this file
├── AGENT.md                       # AI agent documentation
├── CODING_AGENT_INTEGRATION.md    # agent rules snippet for Jira integration via acli
├── src/
│   └── atlassian_cli/
│       ├── __init__.py
│       ├── cli.py                 # Click CLI entry point
│       ├── auth/
│       │   ├── __init__.py
│       │   └── firefox.py         # cookie extraction & session building
│       ├── jira/
│       │   ├── __init__.py
│       │   ├── api.py             # Jira REST API v3 client
│       │   ├── board_api.py       # Jira Agile REST API client (boards, sprints)
│       │   ├── board_formatter.py # terminal formatters (board list & detail)
│       │   └── formatter.py       # terminal formatters (ticket list & detail)
│       └── formatting/
│           ├── __init__.py
│           ├── adf.py             # ADF → plain text converter
│           ├── colors.py          # ANSI colour codes
│           └── dates.py           # date parsing & formatting
└── tests/
    ├── __init__.py
    ├── conftest.py                # shared fixtures
    ├── test_adf.py
    ├── test_board_api.py
    ├── test_board_formatter.py
    ├── test_cli.py
    ├── test_colors.py
    ├── test_dates.py
    ├── test_firefox.py
    ├── test_jira_api.py
    └── test_jira_formatter.py
```

### Linting & Formatting

```bash
poetry run ruff check src/ tests/  # lint
poetry run ruff format src/ tests/ # format
```

Ruff is configured in `pyproject.toml` with strict rules including annotations, docstrings, and import sorting.

### Type Checking

```bash
poetry run mypy src/
```

Strict mode is enabled: all functions require type annotations, no implicit `Any`, no untyped definitions.

### Testing

```bash
poetry run pytest                             # run all tests with coverage
poetry run pytest -x                          # stop on first failure
poetry run pytest tests/test_adf.py           # run a specific test file
poetry run pytest -k "test_parse_date"        # run tests matching a pattern
```

Coverage is enforced at **95%** via `--cov-fail-under=95` in `pyproject.toml`.

### Running Without Installing

If you prefer not to install the package:

```bash
poetry run python -m atlassian_cli.cli tickets
```

## Coding Agent Integration

[`CODING_AGENT_INTEGRATION.md`](CODING_AGENT_INTEGRATION.md) is a self-contained rules snippet that teaches any coding agent (Zed, Claude, Cursor, etc.) how to interact with Jira using `acli`. It covers the full command reference, usage guidelines, and git branch naming conventions.

To use it, either link to it from your `AGENT.md` or copy-paste its contents directly — no code or additional tooling required. The agent will use its built-in terminal tool to run `acli` commands and parse the JSON output.

See [`CODING_AGENT_INTEGRATION.md`](CODING_AGENT_INTEGRATION.md) for the full rules snippet and troubleshooting tips.

## Security Notes

- The `tenant.session.token` is your personal session — treat it like a password
- Never commit `.env` files or cookie databases to version control
- The tool only **reads** cookies; it never writes to the Firefox profile
- Temporary cookie DB copies are cleaned up immediately after extraction

## Troubleshooting

### "No base URL supplied"

Set `ATLASSIAN_BASE_URL` in your environment or `.env` file, or pass `--base-url`.

### "Could not locate any Firefox profile directory"

Make sure Firefox (or Firefox ESR) is installed and has been run at least once.

### "No cookies found for host 'example.atlassian.net'"

Log in to your Atlassian instance in Firefox, then try again.

### "tenant.session.token cookie not found" (warning)

You're logged in to Atlassian but the session cookie wasn't found. This usually means the login session has expired — log in again in Firefox.

### HTTP 401 / 403 errors

Your session has expired. Log in again in Firefox and re-run the command.

## Legal & Disclaimer

### Trademark Notices

**Atlassian®**, **Jira®**, and **Confluence®** are registered trademarks of
[Atlassian Pty Ltd](https://www.atlassian.com). **Firefox®** is a registered
trademark of the [Mozilla Foundation](https://www.mozilla.org). This project is
not affiliated with, endorsed by, or sponsored by Atlassian or Mozilla. All
trademarks are the property of their respective owners.

### No Affiliation

This is an independent, community-developed tool. It is not an official
Atlassian or Mozilla product and has no official relationship with either
company.

### Atlassian Terms of Service

This tool interacts with the Atlassian Cloud REST API by extracting session
cookies from a local Firefox browser profile. This approach is outside the
official authentication mechanisms (OAuth 2.0 / API tokens) described in
[Atlassian's developer documentation](https://developer.atlassian.com/). Using
this tool may not comply with
[Atlassian's Terms of Service](https://www.atlassian.com/legal/cloud-terms-of-service).
**You use this tool at your own risk.** The author accepts no liability for any
consequences arising from its use, including but not limited to account
suspension or data loss.

### Warranty Disclaimer

This software is provided **"as is"**, without warranty of any kind, express or
implied. See the [MIT License](#license) below for the full terms.

## License

MIT