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

"""Tests for auth module and login/status commands."""

import os
from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from google.agents.cli._tools import ToolNotFoundError
from google.agents.cli.auth import (
    is_authenticated,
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


class TestRunAuthStep:
    """Tests for run_auth_step()."""

    def test_already_authenticated(self):
        with patch(
            "google.agents.cli.auth.is_authenticated",
            return_value=(True, "Gemini API Key (GEMINI_API_KEY)"),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["login", "--interactive"])
            assert "Authenticated as" in result.output

    @patch.dict(os.environ, {}, clear=True)
    def test_adc_flow(self):
        import google.auth.exceptions

        mock_creds = MagicMock()
        with (
            patch(
                "google.auth.default",
                side_effect=[
                    google.auth.exceptions.DefaultCredentialsError,
                    (mock_creds, "my-project"),
                    (mock_creds, "my-project"),
                ],
            ),
            patch(
                "google.agents.cli.auth.get_gcloud_path", return_value="/usr/bin/gcloud"
            ),
            patch("subprocess.run") as mock_run,
            patch(
                "google.agents.cli.auth._get_gcloud_account",
                return_value="user@example.com",
            ),
        ):
            mock_run.return_value.returncode = 0
            runner = CliRunner()
            result = runner.invoke(main, ["login", "--interactive"], input="1\ny\n")
            assert result.exit_code == 0
            assert "Opening browser for authentication" in result.output
            assert "Authenticated as user@example.com" in result.output
            mock_run.assert_called_once()

    @patch.dict(os.environ, {}, clear=True)
    def test_gemini_api_key_flow(self):
        with (
            patch(
                "google.agents.cli.auth.is_authenticated",
                side_effect=[(False, None), (False, None)],
            ),
            patch("webbrowser.open") as mock_open,
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["login", "--interactive"], input="2\n")
            assert result.exit_code == 0
            assert "To use this API key in your current session, run:" in result.output
            assert "GEMINI_API_KEY" in result.output
            assert "Continuing without authentication" in result.output
            mock_open.assert_called_once()

    def test_skip_auth(self):
        with patch(
            "google.agents.cli.auth.is_authenticated",
            return_value=(False, None),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["login", "--interactive"], input="3\n")
            assert "Skipped" in result.output

    def test_adc_flow_timeout(self):
        import subprocess

        import google.auth.exceptions

        with (
            patch(
                "google.auth.default",
                side_effect=google.auth.exceptions.DefaultCredentialsError,
            ),
            patch(
                "google.agents.cli.auth.get_gcloud_path", return_value="/usr/bin/gcloud"
            ),
            patch(
                "subprocess.run",
                side_effect=subprocess.TimeoutExpired(cmd=["gcloud"], timeout=120),
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["login", "--interactive"], input="1\ny\n")
            assert result.exit_code == 0
            assert "Authentication timed out" in result.output

    def test_adc_flow_click_exception(self):
        import google.auth.exceptions

        with (
            patch(
                "google.auth.default",
                side_effect=google.auth.exceptions.DefaultCredentialsError,
            ),
            patch(
                "google.agents.cli.auth.get_gcloud_path",
                side_effect=ToolNotFoundError("gcloud not found"),
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["login", "--interactive"], input="1\n")
            assert result.exit_code == 0
            assert "The Google Cloud CLI (gcloud) is not installed." in result.output


class TestCommandRegistration:
    """Tests that login command and its options are registered."""

    def test_login_command_exists(self):
        runner = CliRunner()
        result = runner.invoke(main, ["login", "--help"])
        assert result.exit_code == 0
        assert "Authenticate" in result.output
        assert "--status" in result.output.lower()

    def test_setup_has_skip_auth_option(self):
        runner = CliRunner()
        result = runner.invoke(main, ["setup", "--help"])
        assert "--skip-auth" in result.output
