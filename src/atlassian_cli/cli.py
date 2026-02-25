"""Click CLI entry point for ``acli``.

Commands
--------
``acli tickets``
    List your open / unresolved Jira tickets (or run a custom JQL query).

``acli ticket TICKET_KEY``
    Show detailed information about a single Jira ticket.

``acli update TICKET_KEY``
    Update a Jira ticket (description, status, labels, assignee).

``acli clone TICKET_KEY``
    Clone a Jira ticket into a new issue.

``acli boards``
    List Jira boards (Scrum, Kanban, etc.).

``acli board BOARD_ID``
    Show details for a single Jira board (sprints, active sprint issues).

``acli whoami``
    Print the currently authenticated user (Jira + Confluence).
"""

from __future__ import annotations

import json
import sys
from typing import TYPE_CHECKING, Any

import click

if TYPE_CHECKING:
    import requests

# ---------------------------------------------------------------------------
# .env loading (best-effort)
# ---------------------------------------------------------------------------

try:
    from dotenv import find_dotenv, load_dotenv

    # find_dotenv() walks up from CWD looking for a .env file, which works
    # regardless of how the package was installed (editable, pip, pipx, …).
    _dotenv_path = find_dotenv(usecwd=True)
    if _dotenv_path:
        load_dotenv(_dotenv_path)
except ImportError:  # pragma: no cover
    pass


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_BASE_URL = "https://your-instance.atlassian.net"
"""Fallback base URL when neither ``--base-url`` nor ``ATLASSIAN_BASE_URL`` is set."""

# ---------------------------------------------------------------------------
# Shared options
# ---------------------------------------------------------------------------


class SharedState:
    """Bag of state threaded through Click's ``obj`` context."""

    def __init__(
        self,
        base_url: str | None,
        profile: str | None,
        no_color: bool,
    ) -> None:
        """Store shared CLI options for downstream commands."""
        self.base_url = base_url
        self.profile = profile
        self.no_color = no_color


@click.group(
    context_settings={"help_option_names": ["-h", "--help"]},
    invoke_without_command=True,
)
@click.option(
    "--base-url",
    default=DEFAULT_BASE_URL,
    envvar="ATLASSIAN_BASE_URL",
    show_default=True,
    help="Atlassian Cloud base URL.",
)
@click.option(
    "--profile",
    default=None,
    help="Firefox profile directory name for cookie extraction.",
)
@click.option(
    "--no-color",
    is_flag=True,
    default=False,
    help="Disable coloured output.",
)
@click.pass_context
def cli(
    ctx: click.Context,
    base_url: str | None,
    profile: str | None,
    no_color: bool,
) -> None:
    """Atlassian CLI — interact with Jira from the terminal."""
    from atlassian_cli.formatting.colors import Colors

    if no_color or not sys.stdout.isatty():
        Colors.disable()
    else:
        Colors.enable()

    ctx.ensure_object(dict)
    ctx.obj = SharedState(
        base_url=base_url,
        profile=profile,
        no_color=no_color,
    )

    # When invoked without a subcommand, default to ``tickets``.
    if ctx.invoked_subcommand is None:
        ctx.invoke(tickets)


# ---------------------------------------------------------------------------
# Helper: build an authenticated session (shared by all commands)
# ---------------------------------------------------------------------------


def _get_session(state: SharedState) -> tuple[requests.Session, str]:
    """Build an authenticated ``requests.Session`` from Firefox cookies."""
    from atlassian_cli.auth.firefox import atlassian_session as _atlassian_session

    try:
        session, base_url = _atlassian_session(
            base_url=state.base_url,
            profile=state.profile,
        )
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        raise click.ClickException(str(exc)) from exc

    return session, base_url


# ---------------------------------------------------------------------------
# tickets
# ---------------------------------------------------------------------------


@cli.command()
@click.option(
    "--jql",
    default=None,
    help=(
        "Custom JQL query.  "
        "Default: assignee = currentUser() AND resolution = Unresolved "
        "ORDER BY updated DESC"
    ),
)
@click.option(
    "--limit",
    default=50,
    show_default=True,
    type=int,
    help="Maximum number of tickets to return.",
)
@click.option(
    "--json",
    "output_json",
    is_flag=True,
    default=False,
    help="Output raw JSON instead of a formatted table.",
)
@click.pass_obj
def tickets(
    state: SharedState,
    jql: str | None,
    limit: int,
    output_json: bool,
) -> None:
    """List your open / unresolved Jira tickets."""
    from atlassian_cli.jira.api import DEFAULT_JQL, jira_search
    from atlassian_cli.jira.formatter import format_ticket_list

    session, base_url = _get_session(state)
    effective_jql = jql or DEFAULT_JQL

    issues = jira_search(session, base_url, jql=effective_jql, max_results=limit)

    if output_json:
        click.echo(json.dumps(issues, indent=2, ensure_ascii=False))
    else:
        click.echo(format_ticket_list(issues, base_url, jql=effective_jql))


# ---------------------------------------------------------------------------
# ticket
# ---------------------------------------------------------------------------


@cli.command()
@click.argument("ticket_key")
@click.option(
    "--comments",
    is_flag=True,
    default=False,
    help="Show the comments section.",
)
@click.option(
    "--full",
    is_flag=True,
    default=False,
    help="Show the full description and all comments.",
)
@click.option(
    "--json",
    "output_json",
    is_flag=True,
    default=False,
    help="Output raw JSON instead of formatted output.",
)
@click.pass_obj
def ticket(
    state: SharedState,
    ticket_key: str,
    comments: bool,
    full: bool,
    output_json: bool,
) -> None:
    """Show details for a single Jira ticket.

    Example: acli ticket BOP33-24
    """
    from atlassian_cli.jira.api import jira_get_issue, jira_get_remote_links
    from atlassian_cli.jira.formatter import format_ticket_detail

    session, base_url = _get_session(state)
    upper_key = ticket_key.upper()
    issue = jira_get_issue(session, base_url, upper_key)

    if issue is None:
        raise SystemExit(1)

    remote_links = jira_get_remote_links(session, base_url, upper_key)

    if output_json:
        data = {**issue, "remoteLinks": remote_links}
        click.echo(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        click.echo(
            format_ticket_detail(
                issue,
                base_url,
                show_comments=comments or full,
                show_full=full,
                remote_links=remote_links,
            )
        )


# ---------------------------------------------------------------------------
# boards
# ---------------------------------------------------------------------------


@cli.command()
@click.option(
    "--project",
    default=None,
    help="Filter boards by project key (e.g. PROJ).",
)
@click.option(
    "--type",
    "board_type",
    default=None,
    type=click.Choice(["scrum", "kanban", "simple"], case_sensitive=False),
    help="Filter boards by type.",
)
@click.option(
    "--name",
    default=None,
    help="Filter boards whose name contains this text.",
)
@click.option(
    "--limit",
    default=50,
    show_default=True,
    type=int,
    help="Maximum number of boards to return.",
)
@click.option(
    "--json",
    "output_json",
    is_flag=True,
    default=False,
    help="Output raw JSON instead of a formatted table.",
)
@click.pass_obj
def boards(
    state: SharedState,
    project: str | None,
    board_type: str | None,
    name: str | None,
    limit: int,
    output_json: bool,
) -> None:
    """List Jira boards."""
    from atlassian_cli.jira.board_api import board_list
    from atlassian_cli.jira.board_formatter import format_board_list

    session, base_url = _get_session(state)

    results = board_list(
        session,
        base_url,
        project_key=project,
        board_type=board_type,
        name=name,
        max_results=limit,
    )

    if output_json:
        click.echo(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        click.echo(format_board_list(results, base_url))


# ---------------------------------------------------------------------------
# board
# ---------------------------------------------------------------------------


@cli.command()
@click.argument("board_id", type=int)
@click.option(
    "--sprints",
    is_flag=True,
    default=False,
    help="Show sprints for this board.",
)
@click.option(
    "--issues",
    is_flag=True,
    default=False,
    help="Show issues from the active sprint.",
)
@click.option(
    "--full",
    is_flag=True,
    default=False,
    help="Show sprints and active sprint issues.",
)
@click.option(
    "--view",
    is_flag=True,
    default=False,
    help="Show Kanban-style board view (active sprint for Scrum, all issues for Kanban).",
)
@click.option(
    "--sprint",
    "sprint_id",
    default=None,
    type=int,
    help="Filter board view by sprint ID (use with --view).",
)
@click.option(
    "--json",
    "output_json",
    is_flag=True,
    default=False,
    help="Output raw JSON instead of formatted output.",
)
@click.pass_obj
def board(
    state: SharedState,
    board_id: int,
    sprints: bool,
    issues: bool,
    full: bool,
    view: bool,
    sprint_id: int | None,
    output_json: bool,
) -> None:
    """Show details for a single Jira board.

    Example: acli board 42
    Use --view for a Kanban-style column layout.
    Scrum boards default to the active sprint; Kanban boards show all issues.
    Use --view --sprint 123 to filter by a specific sprint.
    """
    from atlassian_cli.jira.board_api import (
        board_configuration,
        board_get,
        board_issues,
        board_sprints,
        sprint_issues,
    )
    from atlassian_cli.jira.board_formatter import format_board_detail, format_board_view

    session, base_url = _get_session(state)
    board_data = board_get(session, base_url, board_id)

    if board_data is None:
        raise SystemExit(1)

    # ── Board view mode ──
    if view:
        view_sprint_names: list[str] = []
        view_sprint_data: list[dict[str, Any]] = []
        view_issues: list[dict[str, Any]] = []

        if sprint_id is not None:
            # Filter by specific sprint
            view_issues = sprint_issues(session, base_url, board_id, sprint_id, max_results=10_000)
            # Try to find the sprint name
            all_sprints = board_sprints(session, base_url, board_id)
            for s in all_sprints:
                if s.get("id") == sprint_id:
                    view_sprint_names.append(s.get("name", ""))
                    view_sprint_data.append(s)
                    break
        elif board_data.get("type", "").lower() == "scrum":
            # Scrum boards: default to all active sprint issues (matches browser UI)
            fetched = board_sprints(session, base_url, board_id, state="active")
            active = [s for s in fetched if s.get("state") == "active"]
            seen_issue_ids: set[str] = set()
            for sp in active:
                sp_issues = sprint_issues(session, base_url, board_id, sp["id"], max_results=10_000)
                for iss in sp_issues:
                    iid = iss.get("id", "")
                    if iid not in seen_issue_ids:
                        seen_issue_ids.add(iid)
                        view_issues.append(iss)
                view_sprint_names.append(sp.get("name", ""))
                view_sprint_data.append(sp)
        else:
            # Kanban / simple boards: show all board issues
            view_issues = board_issues(session, base_url, board_id, max_results=10_000)

        config = board_configuration(session, base_url, board_id)
        col_config = config.get("columnConfig", {}).get("columns", []) if config else []

        if output_json:
            result: dict[str, Any] = {
                "board": board_data,
                "columns": col_config,
                "sprints": view_sprint_data,
                "issues": view_issues,
            }
            click.echo(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            click.echo(
                format_board_view(
                    board_data,
                    base_url,
                    columns=col_config,
                    issues=view_issues,
                    sprint_names=view_sprint_names or None,
                )
            )
        return

    if output_json:
        result_json: dict[str, Any] = {"board": board_data}
        if sprints or full:
            result_json["sprints"] = board_sprints(session, base_url, board_id)
        if issues or full:
            sprint_list = result_json.get("sprints") or board_sprints(
                session, base_url, board_id, state="active"
            )
            active = [s for s in sprint_list if s.get("state") == "active"]
            if active:
                result_json["active_sprint_issues"] = sprint_issues(
                    session, base_url, board_id, active[0]["id"], max_results=10_000
                )
            else:
                result_json["active_sprint_issues"] = []
        click.echo(json.dumps(result_json, indent=2, ensure_ascii=False))
        return

    # Fetch optional data for formatted output
    sprint_data_opt: list[dict[str, Any]] | None = None
    active_issues_opt: list[dict[str, Any]] | None = None

    if sprints or full:
        sprint_data_opt = board_sprints(session, base_url, board_id)

    if issues or full:
        if sprint_data_opt is None:
            sprint_data_opt = board_sprints(session, base_url, board_id, state="active")
        active = [s for s in sprint_data_opt if s.get("state") == "active"]
        if active:
            active_issues_opt = sprint_issues(
                session, base_url, board_id, active[0]["id"], max_results=10_000
            )
        else:
            active_issues_opt = []

    click.echo(
        format_board_detail(
            board_data,
            base_url,
            sprints=sprint_data_opt,
            active_sprint_issues=active_issues_opt,
        )
    )


# ---------------------------------------------------------------------------
# clone
# ---------------------------------------------------------------------------


@cli.command()
@click.argument("ticket_key")
@click.option(
    "--summary",
    "summary_override",
    default=None,
    help="Override the cloned issue's summary (default: 'Clone of KEY: …').",
)
@click.option(
    "--project",
    "target_project",
    default=None,
    help="Clone into a different project (by key). Default: same project.",
)
@click.option(
    "--no-link",
    is_flag=True,
    default=False,
    help="Do not create a 'Cloners' link to the original issue.",
)
@click.option(
    "--json",
    "output_json",
    is_flag=True,
    default=False,
    help="Output the created issue as JSON.",
)
@click.pass_obj
def clone(
    state: SharedState,
    ticket_key: str,
    summary_override: str | None,
    target_project: str | None,
    no_link: bool,
    output_json: bool,
) -> None:
    """Clone a Jira ticket into a new issue.

    Copies summary, description, issue type, priority, labels,
    components, fix versions, and assignee from the source ticket.
    A "Cloners" link is created by default (use --no-link to skip).

    Examples:
      acli clone PROJ-42
      acli clone PROJ-42 --summary "My custom summary"
      acli clone PROJ-42 --project OTHER
      acli clone PROJ-42 --no-link

    """
    from atlassian_cli.formatting.colors import C
    from atlassian_cli.jira.api import jira_clone_issue

    session, base_url = _get_session(state)
    issue_key = ticket_key.upper()

    created = jira_clone_issue(
        session,
        base_url,
        issue_key,
        summary_override=summary_override,
        target_project=target_project,
        link=not no_link,
    )

    if created is None:
        raise SystemExit(1)

    if output_json:
        click.echo(json.dumps(created, indent=2, ensure_ascii=False))
        return

    new_key = created.get("key", "unknown")
    click.echo()
    click.echo(
        f"{C.GREEN}✓{C.RESET} Cloned {C.BOLD}{issue_key}{C.RESET}"
        f" → {C.BOLD}{new_key}{C.RESET}"
    )
    link_msg = " (linked)" if not no_link else ""
    click.echo(f"  {base_url}/browse/{new_key}{link_msg}")
    click.echo()


# ---------------------------------------------------------------------------
# update
# ---------------------------------------------------------------------------


@cli.command()
@click.argument("ticket_key")
@click.option(
    "--description",
    default=None,
    help="Set the issue description (plain text, converted to ADF).",
)
@click.option(
    "--status",
    "new_status",
    default=None,
    help="Transition the issue to this status (matched case-insensitively).",
)
@click.option(
    "--add-label",
    multiple=True,
    help="Add a label to the issue (repeatable).",
)
@click.option(
    "--remove-label",
    multiple=True,
    help="Remove a label from the issue (repeatable).",
)
@click.option(
    "--assign",
    default=None,
    help="Assign the issue to a user (search by name or email).",
)
@click.option(
    "--unassign",
    is_flag=True,
    default=False,
    help="Remove the current assignee from the issue.",
)
@click.option(
    "--json",
    "output_json",
    is_flag=True,
    default=False,
    help="Output the updated issue as JSON after applying changes.",
)
@click.pass_obj
def update(
    state: SharedState,
    ticket_key: str,
    description: str | None,
    new_status: str | None,
    add_label: tuple[str, ...],
    remove_label: tuple[str, ...],
    assign: str | None,
    unassign: bool,
    output_json: bool,
) -> None:
    """Update a Jira ticket's fields.

    Supports changing the description, transitioning the status,
    adding/removing labels, and assigning/unassigning users.
    Multiple options can be combined in a single invocation.

    Examples:
      acli update PROJ-42 --description "New description text"
      acli update PROJ-42 --status "In Progress"
      acli update PROJ-42 --add-label urgent --add-label backend
      acli update PROJ-42 --remove-label stale
      acli update PROJ-42 --assign "Jane Doe"
      acli update PROJ-42 --unassign

    """
    from atlassian_cli.formatting.adf import text_to_adf
    from atlassian_cli.formatting.colors import C
    from atlassian_cli.jira.api import (
        jira_assign_issue,
        jira_get_issue,
        jira_get_transitions,
        jira_search_assignable_users,
        jira_transition_issue,
        jira_update_issue,
    )

    if assign and unassign:
        raise click.UsageError("Cannot use --assign and --unassign together.")

    has_work = (
        description is not None
        or new_status is not None
        or add_label
        or remove_label
        or assign is not None
        or unassign
    )
    if not has_work:
        raise click.UsageError(
            "Nothing to update. Provide at least one of: "
            "--description, --status, --add-label, --remove-label, "
            "--assign, --unassign."
        )

    session, base_url = _get_session(state)
    issue_key = ticket_key.upper()

    # Track what succeeded for the summary message.
    changes: list[str] = []
    errors: list[str] = []

    # ── 1. Field updates (description, labels) ──
    fields: dict[str, Any] = {}
    update_ops: dict[str, Any] = {}

    if description is not None:
        fields["description"] = text_to_adf(description)

    if add_label or remove_label:
        label_ops: list[dict[str, str]] = []
        for lbl in add_label:
            label_ops.append({"add": lbl})
        for lbl in remove_label:
            label_ops.append({"remove": lbl})
        update_ops["labels"] = label_ops

    if fields or update_ops:
        ok = jira_update_issue(session, base_url, issue_key, fields=fields, update=update_ops)
        if ok:
            if description is not None:
                changes.append("description updated")
            if add_label:
                changes.append(f"label(s) added: {', '.join(add_label)}")
            if remove_label:
                changes.append(f"label(s) removed: {', '.join(remove_label)}")
        else:
            if description is not None:
                errors.append("failed to update description")
            if add_label or remove_label:
                errors.append("failed to update labels")

    # ── 2. Status transition ──
    if new_status is not None:
        transitions = jira_get_transitions(session, base_url, issue_key)
        # Match case-insensitively.
        match = None
        for t in transitions:
            if t.get("name", "").lower() == new_status.lower():
                match = t
                break

        if match is None:
            available = ", ".join(t.get("name", "?") for t in transitions) or "(none)"
            errors.append(
                f"no transition to '{new_status}' found. Available transitions: {available}"
            )
        else:
            ok = jira_transition_issue(session, base_url, issue_key, match["id"])
            if ok:
                changes.append(f"status → {match['name']}")
            else:
                errors.append(f"failed to transition to '{match['name']}'")

    # ── 3. Assignee ──
    if unassign:
        ok = jira_assign_issue(session, base_url, issue_key, None)
        if ok:
            changes.append("assignee removed")
        else:
            errors.append("failed to unassign")

    if assign is not None:
        users = jira_search_assignable_users(session, base_url, issue_key, assign)
        if not users:
            errors.append(f"no assignable user found matching '{assign}'")
        else:
            user = users[0]
            ok = jira_assign_issue(session, base_url, issue_key, user["accountId"])
            if ok:
                changes.append(f"assigned to {user.get('displayName', user['accountId'])}")
            else:
                errors.append(f"failed to assign to {user.get('displayName', user['accountId'])}")

    # ── 4. Output ──
    if output_json:
        from atlassian_cli.jira.api import DETAIL_FIELDS

        updated = jira_get_issue(session, base_url, issue_key, fields=DETAIL_FIELDS)
        click.echo(json.dumps(updated, indent=2, ensure_ascii=False))
        return

    # Print a human-readable summary.
    if changes:
        click.echo(f"\n{C.GREEN}✓{C.RESET} {C.BOLD}{issue_key}{C.RESET} updated successfully:")
        for c in changes:
            click.echo(f"  • {c}")

    if errors:
        click.echo(
            f"\n{C.RED}✗{C.RESET} Some updates failed for {C.BOLD}{issue_key}{C.RESET}:",
            err=True,
        )
        for e in errors:
            click.echo(f"  • {e}", err=True)
        raise SystemExit(1)

    click.echo()


# ---------------------------------------------------------------------------
# whoami
# ---------------------------------------------------------------------------


@cli.command()
@click.option(
    "--json",
    "output_json",
    is_flag=True,
    default=False,
    help="Output raw JSON.",
)
@click.pass_obj
def whoami(state: SharedState, output_json: bool) -> None:
    """Print the currently authenticated Atlassian user."""
    session, base_url = _get_session(state)

    results: dict[str, object] = {}

    # -- Jira ----------------------------------------------------------------
    jira_data: dict[str, object] | None = None
    try:
        jira_resp = session.get(f"{base_url}/rest/api/3/myself", timeout=15)
        if jira_resp.status_code == 200:
            jira_data = jira_resp.json()
    except Exception:
        pass

    # -- Confluence ----------------------------------------------------------
    confluence_data: dict[str, object] | None = None
    try:
        conf_resp = session.get(f"{base_url}/wiki/rest/api/user/current", timeout=15)
        if conf_resp.status_code == 200:
            confluence_data = conf_resp.json()
    except Exception:
        pass

    if output_json:
        results["jira"] = jira_data
        results["confluence"] = confluence_data
        click.echo(json.dumps(results, indent=2, ensure_ascii=False))
        return

    click.echo()
    click.echo("=== Who Am I? ===")
    click.echo()

    click.echo("Jira (/rest/api/3/myself):")
    if jira_data:
        click.echo(f"  Display Name : {jira_data.get('displayName', 'N/A')}")
        click.echo(f"  Email        : {jira_data.get('emailAddress', 'N/A')}")
        click.echo(f"  Account ID   : {jira_data.get('accountId', 'N/A')}")
        click.echo(f"  Active       : {jira_data.get('active', 'N/A')}")
    else:
        click.echo("  (not available)")

    click.echo()
    click.echo("Confluence (/wiki/rest/api/user/current):")
    if confluence_data:
        click.echo(f"  Display Name : {confluence_data.get('displayName', 'N/A')}")
        username = confluence_data.get("username", confluence_data.get("publicName", "N/A"))
        click.echo(f"  Username     : {username}")
        click.echo(f"  Account ID   : {confluence_data.get('accountId', 'N/A')}")
        click.echo(f"  Type         : {confluence_data.get('type', 'N/A')}")
    else:
        click.echo("  (not available)")

    click.echo()
