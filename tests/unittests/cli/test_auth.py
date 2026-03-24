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

"""Tests for auth module and login/logout/status commands."""

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import click as _click
from click.testing import CliRunner

from google.agents.cli.auth import (
    API_KEY_PATTERN,
    _detect_shell_profile,
    _persist_env_var,
    _prompt_for_key,
    _remove_from_profile,
    is_authenticated,
    logout,
)
from google.agents.cli.main import main


class TestIsAuthenticated:
    """Tests for is_authenticated()."""

    def test_gemini_api_key_set(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            authed, display = is_authenticated(check_adc=False)
            assert authed is True
            assert "GEMINI_API_KEY" in display

    def test_google_api_key_set(self):
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False):
            # Make sure GEMINI_API_KEY is not set
            env = os.environ.copy()
            env.pop("GEMINI_API_KEY", None)
            env["GOOGLE_API_KEY"] = "test-key"
            with patch.dict(os.environ, env, clear=True):
                authed, display = is_authenticated(check_adc=False)
                assert authed is True
                assert "GOOGLE_API_KEY" in display

    def test_no_credentials(self):
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("GEMINI_API_KEY", "GOOGLE_API_KEY")
        }
        with patch.dict(os.environ, env, clear=True):
            authed, display = is_authenticated(check_adc=False)
            assert authed is False
            assert display is None

    def test_gemini_takes_priority_over_google(self):
        with patch.dict(
            os.environ,
            {
                "GEMINI_API_KEY": "key1",
                "GOOGLE_API_KEY": "key2",
            },
        ):
            authed, display = is_authenticated(check_adc=False)
            assert authed is True
            assert "GEMINI_API_KEY" in display

    def test_adc_check_with_google_auth(self):
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("GEMINI_API_KEY", "GOOGLE_API_KEY")
        }
        with patch.dict(os.environ, env, clear=True):
            mock_creds = MagicMock()
            with patch(
                "google.auth.default",
                return_value=(mock_creds, "my-project"),
            ):
                with patch(
                    "google.agents.cli.auth._get_gcloud_account",
                    return_value="user@example.com",
                ):
                    authed, display = is_authenticated(check_adc=True)
                    assert authed is True
                    assert "user@example.com" in display

    def test_adc_check_disabled(self):
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("GEMINI_API_KEY", "GOOGLE_API_KEY")
        }
        with patch.dict(os.environ, env, clear=True):
            authed, _display = is_authenticated(check_adc=False)
            assert authed is False


class TestDetectShellProfile:
    """Tests for _detect_shell_profile()."""

    def test_zsh(self):
        with patch.dict(os.environ, {"SHELL": "/bin/zsh"}):
            result = _detect_shell_profile()
            assert result == Path.home() / ".zshrc"

    def test_bash_with_bashrc(self):
        with patch.dict(os.environ, {"SHELL": "/bin/bash"}):
            with patch.object(Path, "exists", return_value=True):
                result = _detect_shell_profile()
                assert result == Path.home() / ".bashrc"

    def test_bash_without_bashrc(self):
        with patch.dict(os.environ, {"SHELL": "/bin/bash"}):
            with patch.object(Path, "exists", return_value=False):
                result = _detect_shell_profile()
                assert result == Path.home() / ".bash_profile"

    def test_fish(self):
        with patch.dict(os.environ, {"SHELL": "/usr/bin/fish"}):
            result = _detect_shell_profile()
            assert result == Path.home() / ".config" / "fish" / "config.fish"

    def test_unknown_shell(self):
        with patch.dict(os.environ, {"SHELL": ""}):
            result = _detect_shell_profile()
            assert result == Path.home() / ".profile"


class TestPersistEnvVar:
    """Tests for _persist_env_var()."""

    def test_appends_to_profile(self, tmp_path):
        profile = tmp_path / ".zshrc"
        profile.write_text("# existing content\n")

        with patch(
            "google.agents.cli.auth._detect_shell_profile",
            return_value=profile,
        ):
            runner = CliRunner()
            runner.invoke(
                _make_persist_command("MY_KEY", "my-value"),
                input="y\n",
            )

        content = profile.read_text()
        assert "# Added by google-agents setup" in content
        assert 'export MY_KEY="my-value"' in content

    def test_skips_if_already_present(self, tmp_path):
        profile = tmp_path / ".zshrc"
        profile.write_text('export MY_KEY="old-value"\n')

        with patch(
            "google.agents.cli.auth._detect_shell_profile",
            return_value=profile,
        ):
            runner = CliRunner()
            runner.invoke(
                _make_persist_command("MY_KEY", "new-value"),
                input="y\n",
            )

        content = profile.read_text()
        assert content.count("export MY_KEY=") == 1
        assert "old-value" in content


class TestPromptForKey:
    """Tests for _prompt_for_key()."""

    def test_valid_key(self):
        runner = CliRunner()
        result = runner.invoke(
            _make_prompt_command(),
            input="abc123-key_value\n",
        )
        assert result.exit_code == 0
        assert "KEY=abc123-key_value" in result.output

    def test_empty_then_skip(self):
        runner = CliRunner()
        result = runner.invoke(
            _make_prompt_command(),
            input="\ny\n",  # empty, then yes to skip
        )
        assert result.exit_code == 0
        assert "KEY=None" in result.output

    def test_invalid_format(self):
        runner = CliRunner()
        result = runner.invoke(
            _make_prompt_command(),
            input="invalid key with spaces\n",
        )
        assert result.exit_code == 0
        assert "KEY=None" in result.output

    def test_api_key_pattern(self):
        assert API_KEY_PATTERN.match("abc123")
        assert API_KEY_PATTERN.match("key-with-hyphens")
        assert API_KEY_PATTERN.match("key_with_underscores")
        assert not API_KEY_PATTERN.match("key with spaces")
        assert not API_KEY_PATTERN.match("key@special")
        assert not API_KEY_PATTERN.match("")


class TestRemoveFromProfile:
    """Tests for _remove_from_profile()."""

    def test_removes_export_and_comment(self, tmp_path):
        profile = tmp_path / ".zshrc"
        profile.write_text(
            "# existing\n"
            "# Added by google-agents setup\n"
            'export GEMINI_API_KEY="abc123"\n'
            "# other stuff\n"
        )

        _remove_from_profile(profile, "GEMINI_API_KEY")

        content = profile.read_text()
        assert "GEMINI_API_KEY" not in content
        assert "# Added by google-agents setup" not in content
        assert "# existing" in content
        assert "# other stuff" in content

    def test_removes_only_target_var(self, tmp_path):
        profile = tmp_path / ".zshrc"
        profile.write_text(
            "# Added by google-agents setup\n"
            'export GEMINI_API_KEY="abc"\n'
            "# Added by google-agents setup\n"
            'export GOOGLE_API_KEY="def"\n'
        )

        _remove_from_profile(profile, "GEMINI_API_KEY")

        content = profile.read_text()
        assert "GEMINI_API_KEY" not in content
        assert "GOOGLE_API_KEY" in content


class TestLogout:
    """Tests for logout()."""

    def test_no_credentials(self):
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("GEMINI_API_KEY", "GOOGLE_API_KEY")
        }
        with patch.dict(os.environ, env, clear=True):
            with patch(
                "google.agents.cli.auth._detect_shell_profile",
                return_value=Path("/nonexistent/.zshrc"),
            ):
                with patch.object(Path, "exists", return_value=False):
                    found = logout()
                    assert found is False

    def test_finds_env_var(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test"}):
            with patch(
                "google.agents.cli.auth._detect_shell_profile",
                return_value=Path("/nonexistent/.zshrc"),
            ):
                with patch.object(Path, "exists", return_value=False):
                    found = logout()
                    assert found is True


class TestRunAuthStep:
    """Tests for _run_auth_step()."""

    def test_already_authenticated(self):
        with patch(
            "google.agents.cli.setup.cmd_auth.is_authenticated",
            return_value=(True, "Gemini API Key (GEMINI_API_KEY)"),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["login", "--interactive"])
            assert "Authenticated as" in result.output

    def test_skip_auth(self):
        with patch(
            "google.agents.cli.setup.cmd_auth.is_authenticated",
            return_value=(False, None),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["login", "--interactive"], input="4\n")
            assert "Skipped" in result.output


class TestCommandRegistration:
    """Tests that login/logout/status commands are registered."""

    def test_login_command_exists(self):
        runner = CliRunner()
        result = runner.invoke(main, ["login", "--help"])
        assert result.exit_code == 0
        assert "Authenticate" in result.output

    def test_logout_command_exists(self):
        runner = CliRunner()
        result = runner.invoke(main, ["logout", "--help"])
        assert result.exit_code == 0
        assert "Remove" in result.output or "credentials" in result.output

    def test_status_command_exists(self):
        runner = CliRunner()
        result = runner.invoke(main, ["status", "--help"])
        assert result.exit_code == 0
        assert "status" in result.output.lower()

    def test_setup_has_skip_auth_option(self):
        runner = CliRunner()
        result = runner.invoke(main, ["setup", "--help"])
        assert "--skip-auth" in result.output


# ── Helper commands for testing internal functions ──────────────────


@_click.command()
def _make_prompt_command_inner():
    key = _prompt_for_key()
    _click.echo(f"KEY={key}")


def _make_prompt_command():
    return _make_prompt_command_inner


@_click.command()
@_click.pass_context
def _make_persist_command_inner(ctx):
    var_name = ctx.obj["var_name"]
    value = ctx.obj["value"]
    _persist_env_var(var_name, value)


def _make_persist_command(var_name, value):
    @_click.command()
    def cmd():
        _persist_env_var(var_name, value)

    return cmd
