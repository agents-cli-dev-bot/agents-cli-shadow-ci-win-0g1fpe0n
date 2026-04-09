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

"""Authentication module for agents-cli.

Supports 3 authentication methods:
- Google Cloud credentials (Application Default Credentials)
- Gemini API Key from AI Studio (GEMINI_API_KEY)
- Express Mode / Vertex AI API key (GOOGLE_API_KEY)

Authentication is based on environment variables and gcloud ADC.
For API key methods, the key is persisted by appending an export
line to the user's shell profile (~/.bashrc, ~/.zshrc, etc.).
"""

import enum
import os
import re
import shutil
import subprocess
import webbrowser
from pathlib import Path

import click

API_KEY_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")


class AuthType(enum.Enum):
    """Supported authentication methods."""

    GOOGLE_CLOUD = "google_cloud"
    GEMINI_API_KEY = "gemini_api_key"
    EXPRESS_MODE = "express_mode"


def _detect_shell_profile():
    """Detect the user's shell profile file.

    Returns:
        Path to the shell profile, or None if unknown.
    """
    shell = os.environ.get("SHELL", "")
    home = Path.home()

    if "zsh" in shell:
        return home / ".zshrc"
    elif "bash" in shell:
        # Prefer .bashrc, fall back to .bash_profile
        bashrc = home / ".bashrc"
        if bashrc.exists():
            return bashrc
        return home / ".bash_profile"
    elif "fish" in shell:
        return home / ".config" / "fish" / "config.fish"

    # Default to .profile
    return home / ".profile"


def _persist_env_var(var_name, value):
    """Offer to append an export line to the user's shell profile.

    Args:
        var_name: Environment variable name (e.g. GEMINI_API_KEY).
        value: The value to export.
    """
    profile = _detect_shell_profile()
    export_line = f"export {var_name}={value}"

    click.echo()
    click.echo(
        "  To persist GEMINI_API_KEY across sessions, add it to your shell profile."
    )

    if profile and click.confirm(f"  Append to {profile} now?", default=True):
        # Check if it's already there
        if profile.exists():
            content = profile.read_text(encoding="utf-8")
            if f"export {var_name}=" in content:
                click.echo()
                click.secho(
                    f"  {var_name} is already in {profile}."
                    " Update it manually if needed.",
                    fg="yellow",
                )
                return

        with open(profile, "a", encoding="utf-8") as f:
            f.write(f"\n# Added by agents-cli setup\n{export_line}\n")

        click.echo()
        click.secho(f"  Added to {profile}", fg="green")
        click.echo(f"  Run 'source {profile}' or open a new terminal to apply.")
    else:
        click.echo(
            "  Run the export command above, or add it to your shell profile manually."
        )


# ── Google Cloud (ADC) ──────────────────────────────────────────────


def setup_google_cloud_adc():
    """Guide the user through Google Cloud ADC setup.

    Checks for existing ADC. If not found, checks for gcloud CLI
    and offers to run ``gcloud auth application-default login``.

    Returns:
        Dict with project and account info on success, or None
        if the user needs to retry after manual setup.
    """
    import google.auth
    import google.auth.exceptions

    # First, check if ADC already exists
    try:
        _credentials, project = google.auth.default()
        account = _get_gcloud_account()
        return {"project": project, "account": account}
    except google.auth.exceptions.DefaultCredentialsError:
        pass

    # No ADC found — guide the user
    click.echo()
    click.echo("  No Application Default Credentials found.")
    click.echo()

    # Check if gcloud is installed
    if not shutil.which("gcloud"):
        click.echo("  The Google Cloud CLI (gcloud) is not installed.")
        click.echo()
        click.echo("  To install it:")
        click.echo()
        click.secho(
            "    https://cloud.google.com/sdk/docs/install",
            fg="cyan",
        )
        click.echo()
        click.echo("  After installing, run:")
        click.echo()
        click.secho(
            "    gcloud auth application-default login",
            bold=True,
        )
        click.echo()
        click.echo("  Then re-run setup.")
        return None

    # gcloud is installed — offer to run login
    click.echo(
        "  This will open a browser window to authenticate with your Google account."
    )
    click.echo()

    if not click.confirm(
        "  Run 'gcloud auth application-default login' now",
        default=True,
    ):
        click.echo()
        click.echo("  Run this command manually when ready:")
        click.echo()
        click.secho(
            "    gcloud auth application-default login",
            bold=True,
        )
        return None

    click.echo()
    click.echo("  Opening browser for authentication...")
    click.echo()

    try:
        result = subprocess.run(
            ["gcloud", "auth", "application-default", "login"],
            timeout=120,
        )
        if result.returncode != 0:
            click.secho(
                "  gcloud login did not complete successfully.",
                fg="red",
            )
            return None
    except subprocess.TimeoutExpired:
        click.secho(
            "  Authentication timed out. Run the command manually.",
            fg="red",
        )
        return None
    except Exception as e:
        click.secho(f"  Failed to run gcloud: {e}", fg="red")
        return None

    # Verify ADC is now available
    try:
        _credentials, project = google.auth.default()
        account = _get_gcloud_account()
        return {"project": project, "account": account}
    except google.auth.exceptions.DefaultCredentialsError:
        click.secho(
            "  Authentication completed but credentials could not be verified.",
            fg="red",
        )
        return None


def _get_gcloud_account():
    """Get the active gcloud account, if available."""
    try:
        result = subprocess.run(
            ["gcloud", "config", "get-value", "account"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except Exception:
        pass
    return None


# ── Gemini API Key ──────────────────────────────────────────────────


def setup_gemini_api_key():
    """Guide the user through Gemini API key setup.

    Checks for GEMINI_API_KEY env var. If not set, opens AI Studio
    in the browser and prompts the user to paste a key. Persists
    the key by appending to the user's shell profile.

    Returns:
        Dict on success, or None if cancelled.
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    if api_key:
        return {"env_var": "GEMINI_API_KEY", "from_env": True}

    # Not set — guide the user
    click.echo()
    click.echo("  GEMINI_API_KEY is not set in your environment.")
    click.echo()

    url = "https://aistudio.google.com/apikey"
    click.echo("  We'll open Google AI Studio in your browser.")
    click.echo("  Create or copy an API key, then come back here to paste it.")
    click.echo()
    click.secho(f"  {url}", fg="cyan")
    click.echo()

    click.pause("  Press Enter to open the browser...")
    webbrowser.open(url)

    click.echo()

    api_key = _prompt_for_key()
    if not api_key:
        return None

    os.environ["GEMINI_API_KEY"] = api_key
    _persist_env_var("GEMINI_API_KEY", api_key)

    return {"env_var": "GEMINI_API_KEY", "from_env": False}


# ── Express Mode ────────────────────────────────────────────────────


# TODO(b/495501218): Re-enable Express Mode in the login menu once launched.
def setup_express_mode():
    """Guide the user through Vertex AI Express Mode setup.

    Checks for GOOGLE_API_KEY env var. If not set, opens the
    Vertex AI API keys page and prompts the user to paste a key.
    Persists the key by appending to the user's shell profile.

    Returns:
        Dict on success, or None if cancelled.
    """
    api_key = os.environ.get("GOOGLE_API_KEY")
    if api_key:
        return {"env_var": "GOOGLE_API_KEY", "from_env": True}

    # Not set — guide the user
    click.echo()
    click.echo("  GOOGLE_API_KEY is not set in your environment.")
    click.echo()

    url = "https://cloud.google.com/vertex-ai/generative-ai/docs/start/api-keys"
    click.echo("  We'll open the Vertex AI API keys page in your browser.")
    click.echo("  Create or copy an API key, then come back here to paste it.")
    click.echo()
    click.secho(f"  {url}", fg="cyan")
    click.echo()

    click.pause("  Press Enter to open the browser...")
    webbrowser.open(url)

    click.echo()

    api_key = _prompt_for_key()
    if not api_key:
        return None

    os.environ["GOOGLE_API_KEY"] = api_key
    _persist_env_var("GOOGLE_API_KEY", api_key)

    return {"env_var": "GOOGLE_API_KEY", "from_env": False}


# ── Shared Helpers ──────────────────────────────────────────────────


def _prompt_for_key():
    """Prompt for an API key with retry on empty input.

    Returns:
        Validated API key string, or None if skipped.
    """
    api_key = click.prompt(
        "  Paste your API key here", default="", show_default=False, hide_input=True
    )
    api_key = api_key.strip()

    if not api_key:
        if not click.confirm(
            "  No key entered. Skip authentication?",
            default=False,
        ):
            api_key = click.prompt(
                "  Paste your API key here",
                default="",
                show_default=False,
                hide_input=True,
            )
            api_key = api_key.strip()
        if not api_key:
            return None

    if not API_KEY_PATTERN.match(api_key):
        click.secho(
            "  Invalid key format. Keys should contain only"
            " letters, numbers, hyphens, and underscores.",
            fg="red",
        )
        return None

    return api_key


def is_authenticated(check_adc=True):
    """Check if valid credentials exist by inspecting env vars and ADC.

    Args:
        check_adc: Whether to check Application Default Credentials.
            Set to False for fast checks (env vars only).

    Returns:
        Tuple of (bool, str_or_None) — authenticated status and
        a human-readable display string.
    """
    # Check GEMINI_API_KEY (instant)
    if os.environ.get("GEMINI_API_KEY"):
        return True, "Gemini API Key (GEMINI_API_KEY)"

    # Check GOOGLE_API_KEY (instant)
    if os.environ.get("GOOGLE_API_KEY"):
        return True, "Express Mode (GOOGLE_API_KEY)"

    if not check_adc:
        return False, None

    # Check ADC (can be slow — metadata server, file lookups)
    try:
        import google.auth

        _credentials, project = google.auth.default()
        account = _get_gcloud_account()
        if account:
            display = account
            if project:
                display += f" ({project})"
        elif project:
            display = f"Google Cloud ({project})"
        else:
            display = "Google Cloud"
        return True, display
    except Exception:
        pass

    return False, None


def logout():
    """Remove credentials from env vars, shell profile, and ADC.

    Checks both live environment and shell profile for API keys.
    """
    found = False
    profile = _detect_shell_profile()
    profile_content = ""
    if profile and profile.exists():
        profile_content = profile.read_text(encoding="utf-8")

    # Check for GEMINI_API_KEY
    in_env = bool(os.environ.get("GEMINI_API_KEY"))
    in_profile = "export GEMINI_API_KEY=" in profile_content
    if in_env or in_profile:
        found = True
        if in_profile:
            _remove_from_profile(profile, "GEMINI_API_KEY")
        if in_env:
            click.echo("  To clear from this session, run:")
            click.echo()
            click.secho("    unset GEMINI_API_KEY", bold=True)
            click.echo()

    # Check for GOOGLE_API_KEY
    in_env = bool(os.environ.get("GOOGLE_API_KEY"))
    in_profile = "export GOOGLE_API_KEY=" in profile_content
    if in_env or in_profile:
        found = True
        if in_profile:
            _remove_from_profile(profile, "GOOGLE_API_KEY")
        if in_env:
            click.echo("  To clear from this session, run:")
            click.echo()
            click.secho("    unset GOOGLE_API_KEY", bold=True)
            click.echo()

    # Check for ADC
    adc_path = Path.home() / ".config" / "gcloud" / "application_default_credentials.json"
    if adc_path.exists():
        click.echo("  Application Default Credentials found at:")
        click.echo(f"  {adc_path}")
        click.echo()
        if click.confirm(
            "  Delete this file to remove ADC?",
            default=False,
        ):
            adc_path.unlink()
            click.secho("  ADC credentials removed.", fg="green")
        else:
            click.echo("  To remove manually:")
            click.echo()
            click.secho(
                f"    rm {adc_path}",
                bold=True,
            )
        click.echo()
        found = True

    return found


def _remove_from_profile(profile, var_name):
    """Remove an export line and its comment from a shell profile.

    Args:
        profile: Path to the shell profile file.
        var_name: The env var name to remove.
    """
    lines = profile.read_text(encoding="utf-8").splitlines(keepends=True)
    new_lines = []
    skip_comment = False
    for line in lines:
        stripped = line.strip()
        # Skip "# Added by agents-cli setup" comment before the export
        if stripped == "# Added by agents-cli setup":
            skip_comment = True
            continue
        if f"export {var_name}=" in stripped:
            skip_comment = False
            continue
        if skip_comment:
            # The comment wasn't followed by our export, keep it
            new_lines.append("# Added by agents-cli setup\n")
            skip_comment = False
        new_lines.append(line)

    profile.write_text("".join(new_lines), encoding="utf-8")
    click.secho(
        f"  Removed {var_name} from {profile}",
        fg="green",
    )
