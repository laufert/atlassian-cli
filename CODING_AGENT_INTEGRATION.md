# Jira Integration via `acli`

> This file is designed to be linked or copy-pasted into any `AGENT.md` (or
> equivalent agent rules file) to teach a coding agent how to interact with
> Jira using the `acli` CLI tool.

---

## Prerequisites

| Requirement | Why |
|---|---|
| `acli` installed and on your `PATH` | The agent invokes it as a subprocess via the terminal tool |
| Firefox with an active Atlassian session | `acli` authenticates via Firefox session cookies |
| `ATLASSIAN_BASE_URL` set (env var or `.env`) | Tells `acli` which Atlassian instance to target |

Verify everything is working before relying on it in the agent:

```bash
acli --no-color whoami --json
```

You should see your Jira/Confluence user details as JSON.

---

## Agent Rules (copy-paste into AGENT.md)

The section below is self-contained and ready to drop into any agent rules
file as-is.

---

## Jira Integration via `acli`

You have access to Jira via the `acli` CLI tool installed on this system.
Always pass `--no-color` to suppress ANSI escape codes and `--json` for
machine-readable output unless you are explicitly asked to display formatted
output to the user.

### Available Commands

| Task | Command |
|---|---|
| List my open tickets | `acli --no-color tickets --json` |
| Custom JQL query | `acli --no-color tickets --jql "project = PROJ AND status = 'In Progress'" --json` |
| View a single ticket | `acli --no-color ticket PROJ-123 --full --json` |
| View a ticket with comments | `acli --no-color ticket PROJ-123 --comments --json` |
| List boards | `acli --no-color boards --json` |
| List boards for a project | `acli --no-color boards --project PROJ --json` |
| View a board detail | `acli --no-color board 42 --full --json` |
| View a board (Kanban view) | `acli --no-color board 42 --view --json` |
| View a board filtered by sprint | `acli --no-color board 42 --view --sprint 7 --json` |
| Update ticket description | `acli --no-color update PROJ-123 --description "new description" --json` |
| Change ticket status | `acli --no-color update PROJ-123 --status "In Progress" --json` |
| Add labels | `acli --no-color update PROJ-123 --add-label bug --add-label urgent --json` |
| Remove labels | `acli --no-color update PROJ-123 --remove-label stale --json` |
| Assign a ticket | `acli --no-color update PROJ-123 --assign "Jane Doe" --json` |
| Unassign a ticket | `acli --no-color update PROJ-123 --unassign --json` |
| Clone a ticket | `acli --no-color clone PROJ-123 --json` |
| Clone into another project | `acli --no-color clone PROJ-123 --project OTHER --json` |
| Check authentication | `acli --no-color whoami --json` |

### Guidelines

- Always use `--no-color` to avoid ANSI escape codes in output.
- Always use `--json` so you can parse the structured response.
- When the user says "my tickets" or "my open tickets", run `acli --no-color tickets --json`.
- When the user asks to update a ticket, use the `update` command. Multiple
  flags can be combined in one call:
  `acli --no-color update PROJ-42 --status Done --add-label shipped --json`
- The `--status` option matches **transition** names, not status names. If a
  transition fails, the error output lists the available transitions — use that
  list to retry with the correct name.
- `--description` accepts Markdown, which is automatically converted to
  Atlassian Document Format (ADF).
- `--assign` searches by display name or email and picks the first match.
- `--assign` and `--unassign` cannot be used together in the same call.
- When cloning, the clone gets a "Clone of KEY: ..." summary by default. Use
  `--summary` to override it.

### Git Branch Naming Convention

All git branches MUST be prefixed with a Jira issue key. The branch name
must match the following pattern:

```
(METAL|KAC|KAR|SUSC|SUSR|APP[1-9][0-9]{1,3}|SAL[1-9][0-9]{1,3}|BOP[1-9][0-9]{1,3}|IDPR)-[1-9][0-9]{0,6}.*
```

#### Valid project prefixes

| Prefix | Format | Examples |
|---|---|---|
| `METAL` | Exact | `METAL-42` |
| `KAC` | Exact | `KAC-7` |
| `KAR` | Exact | `KAR-123` |
| `SUSC` | Exact | `SUSC-1` |
| `SUSR` | Exact | `SUSR-99` |
| `APP` | Followed by 2–4 digits (first non-zero) | `APP12-5`, `APP1234-88` |
| `SAL` | Followed by 2–4 digits (first non-zero) | `SAL10-3`, `SAL999-17` |
| `BOP` | Followed by 2–4 digits (first non-zero) | `BOP33-24`, `BOP100-1` |
| `IDPR` | Exact | `IDPR-456` |

#### Rules

- The issue number after the `-` must start with a non-zero digit (1–9) and
  can be followed by up to 6 more digits.
- After the issue key, the branch name can contain any additional text
  (typically a short `snake_case` description).
- Always derive the prefix from the Jira ticket being worked on.

#### Examples

| ✅ Valid | ❌ Invalid | Why invalid |
|---|---|---|
| `METAL-42_add_login` | `feature/add-login` | Missing issue key prefix |
| `BOP33-24_fix_auth` | `BOP33-0_fix_auth` | Issue number starts with 0 |
| `KAC-7` | `kac-7_lowercase` | Prefix must be uppercase |
| `APP12-100_refactor` | `APP1-5_too_short` | APP prefix needs 2–4 trailing digits |
| `SAL999-3_update_deps` | `UNKNOWN-42_branch` | `UNKNOWN` is not a valid prefix |
| `IDPR-1234567_big` | `IDPR-12345678_too_long` | Issue number exceeds 7 digits |

#### Agent behaviour for branch creation

- When the user asks you to create a branch, always use the Jira ticket key
  as the prefix.
- If no ticket key is apparent from the conversation, ask the user which
  ticket the work relates to, or run `acli --no-color tickets --json` to list
  their open tickets and let them pick one.
- Append a short `snake_case` description after the issue key, e.g.
  `BOP33-24_fix_cookie_extraction`.
- Before creating the branch, validate the name against the pattern above.

---

## Troubleshooting

### `acli` not found

Make sure `acli` is on the `PATH`. If installed via `pipx`, the binary is at
`~/.local/bin/acli`. Add that directory to `PATH` if needed, or use the full
path when invoking it.

### 401 / authentication errors

Your Firefox session has expired. Log in to your Atlassian instance in
Firefox and retry.

### JSON parsing errors

Make sure `acli` is up to date. Reinstall with:

```bash
pipx install /path/to/atlassian-cli --force
```
