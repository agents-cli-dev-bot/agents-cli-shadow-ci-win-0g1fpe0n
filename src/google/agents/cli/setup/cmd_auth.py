# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""google-agents login / logout / status commands."""

import click

from google.agents.cli.auth import (
    is_authenticated,
    logout,
    setup_express_mode,
    setup_gemini_api_key,
    setup_google_cloud_adc,
)


def _run_auth_step(show_header=True):
    """Run the interactive authentication step.

    Checks if already authenticated; if so, displays status.
    Otherwise, presents auth method selection menu and guides
    the user through the chosen method.

    Args:
        show_header: If True, print the "Authentication" header.
            Set to False when the caller already provides a section header.

    Returns:
        True if authenticated (or skipped), False on hard failure.
    """
    # Fast check (env vars only, no slow ADC probe)
    authed, display = is_authenticated(check_adc=False)
    if authed:
        if show_header:
            click.secho("Authentication", bold=True)
            click.echo()
        click.secho(f"  Authenticated as {display}", fg="green")
        click.echo()
        return True

    if show_header:
        click.secho("Authentication", bold=True)
        click.echo()
    click.echo("  Choose an authentication method:")
    click.echo()
    click.secho("  1. Google Cloud (ADC)", bold=True)
    click.echo("     Use gcloud Application Default Credentials.")
    click.echo("     Best for: production workloads, full GCP access")
    click.echo()
    click.secho("  2. Gemini API Key", bold=True)
    click.echo("     Enter an API key from AI Studio (aistudio.google.com).")
    click.echo("     Best for: getting started, personal projects")
    click.echo()
    click.secho("  3. Express Mode", bold=True)
    click.echo("     Use a Vertex AI API key (GOOGLE_API_KEY).")
    click.echo("     Best for: quick prototyping, no GCP project needed")
    click.echo()
    click.secho("  4. Skip", dim=True)
    click.echo()

    choice = click.prompt("  Enter your choice", type=click.IntRange(1, 4), default=1)

    if choice == 4:
        click.echo()
        click.secho(
            "  Skipped. Run 'google-agents login' later to authenticate.",
            fg="yellow",
        )
        click.echo()
        return True

    # Each method handles its own guided flow and UI
    result = None
    try:
        if choice == 1:
            result = setup_google_cloud_adc()
        elif choice == 2:
            result = setup_gemini_api_key()
        elif choice == 3:
            result = setup_express_mode()
    except Exception as e:
        click.echo()
        click.secho(f"  {e}", fg="red")

    click.echo()

    if result is not None:
        # Show success — re-read the saved display string
        _, display = is_authenticated()
        if display:
            click.secho(f"  Authenticated as {display}", fg="green")
        else:
            click.secho("  Credentials saved", fg="green")
    else:
        click.secho(
            "  Continuing without authentication. Run 'google-agents login' later.",
            fg="yellow",
        )

    click.echo()
    return True


@click.command("login")
@click.option(
    "--interactive",
    "-i",
    is_flag=True,
    default=False,
    help="Enable interactive authentication (required for login).",
)
def cmd_login(interactive: bool):
    """Authenticate with Google Cloud or AI Studio. Requires --interactive (-i)."""
    if not interactive:
        raise click.UsageError(
            "'login' requires interactive mode. Pass -i / --interactive to authenticate."
        )
    click.echo()
    click.secho("Authentication", fg="cyan", bold=True)
    click.echo()
    _run_auth_step()


@click.command("logout")
def cmd_logout():
    """Remove authentication credentials."""
    click.echo()
    click.secho("Logout", fg="cyan", bold=True)
    click.echo()

    found = logout()
    if not found:
        click.secho("  No credentials detected.", fg="yellow")
    click.echo()


@click.command("status")
def cmd_status():
    """Show authentication status."""
    click.echo()
    click.secho("Status", fg="cyan", bold=True)
    click.echo()

    click.secho("Authentication", bold=True)
    click.echo()
    authed, display = is_authenticated()
    if authed:
        click.secho(f"  Authenticated as {display}", fg="green")
    else:
        click.secho("  Not authenticated", fg="yellow")
        click.echo("    Run 'google-agents login' to authenticate.")
    click.echo()
