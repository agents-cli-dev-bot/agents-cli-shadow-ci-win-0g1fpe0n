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
import subprocess
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

import google.agents.cli.auth
from google.agents.cli._tools import ToolNotFoundError
from google.agents.cli.auth import (
    get_adc_credentials,
    is_authenticated,
)
from google.agents.cli.main import main


class TestIsAuthenticated:
    """Tests for is_authenticated()."""

    def test_gemini_api_key_set(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            authed, display = is_authenticated()
            assert authed is True
            assert "GEMINI_API_KEY" in display

    def test_google_api_key_set(self):
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}, clear=False):
            # Make sure GEMINI_API_KEY is not set
            env = os.environ.copy()
            env.pop("GEMINI_API_KEY", None)
            env["GOOGLE_API_KEY"] = "test-key"
            with patch.dict(os.environ, env, clear=True):
                authed, display = is_authenticated()
                assert authed is True
                assert "GOOGLE_API_KEY" in display

    def test_no_credentials(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch("subprocess.run") as mock_run:
                mock_run.side_effect = subprocess.CalledProcessError(
                    1, ["gcloud", "auth", "application-default", "print-access-token"]
                )
                authed, display = is_authenticated()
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
            authed, display = is_authenticated()
            assert authed is True
            assert "GEMINI_API_KEY" in display

    def test_adc_check_with_google_auth(self):
        with patch.dict(os.environ, {}, clear=True):
            mock_creds = MagicMock()

            def mock_run(args, **kwargs):
                if args[:4] == [
                    "gcloud",
                    "auth",
                    "application-default",
                    "print-access-token",
                ]:
                    return MagicMock(returncode=0)
                elif args[:3] == ["gcloud", "config", "get-value"]:
                    return MagicMock(returncode=0, stdout="user@example.com")
                return MagicMock(returncode=0)

            with patch("subprocess.run", side_effect=mock_run):
                with patch(
                    "google.auth.default",
                    return_value=(mock_creds, "my-project"),
                ):
                    authed, display = is_authenticated()
                    assert authed is True
                    assert "user@example.com" in display

    @patch("google.auth.default")
    @patch("google.agents.cli.auth.run_resolved")
    def test_adc_check_gcloud_missing_fallback_success(
        self, mock_run_resolved, mock_auth_default
    ):
        with patch.dict(os.environ, {}, clear=True):
            mock_creds = MagicMock()
            mock_run_resolved.side_effect = ToolNotFoundError("gcloud not found")
            mock_auth_default.return_value = (mock_creds, "my-project")

            authed, _ = is_authenticated()
            assert authed is True

    @patch("google.auth.default")
    @patch("google.agents.cli.auth.run_resolved")
    def test_adc_check_gcloud_missing_fallback_failure(
        self, mock_run_resolved, mock_auth_default
    ):
        with patch.dict(os.environ, {}, clear=True):
            mock_creds = MagicMock()
            mock_creds.refresh.side_effect = Exception("Refresh failed")
            mock_run_resolved.side_effect = ToolNotFoundError("gcloud not found")
            mock_auth_default.return_value = (mock_creds, "my-project")

            authed, _ = is_authenticated()
            assert authed is False


class TestRunAuthStep:
    """Tests for run_auth_step()."""

    @pytest.fixture(autouse=True)
    def _gcloud_installed(self):
        """Treat gcloud as installed so these tests don't depend on the runner's PATH.

        Tests that exercise the "gcloud missing" path re-patch require_tool with
        a ToolNotFoundError side effect, which overrides this fixture.
        """
        with patch("google.agents.cli.auth.require_tool", return_value="/usr/bin/gcloud"):
            yield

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
        mock_creds = MagicMock()

        class MockSubprocess:
            def __init__(self):
                self.print_token_calls = 0

            def __call__(self, args, **kwargs):
                if args[:4] == [
                    "gcloud",
                    "auth",
                    "application-default",
                    "print-access-token",
                ]:
                    self.print_token_calls += 1
                    if self.print_token_calls == 1:
                        raise subprocess.CalledProcessError(1, args)
                    return MagicMock(returncode=0)
                elif args[:4] == ["gcloud", "auth", "application-default", "login"]:
                    return MagicMock(returncode=0)
                elif args[:3] == ["gcloud", "config", "get-value"]:
                    return MagicMock(returncode=0, stdout="user@example.com")
                return MagicMock(returncode=0)

        mock_subprocess = MockSubprocess()

        with (
            patch("subprocess.run", side_effect=mock_subprocess),
            patch(
                "google.auth.default",
                return_value=(mock_creds, "my-project"),
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["login", "--interactive"], input="1\ny\n")
            assert result.exit_code == 0
            assert "Opening browser for authentication" in result.output
            assert "Authenticated as user@example.com" in result.output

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

    @patch.dict(os.environ, {}, clear=True)
    def test_adc_flow_timeout(self):

        class MockSubprocess:
            def __init__(self):
                self.print_token_calls = 0

            def __call__(self, args, **kwargs):
                if args[:4] == [
                    "gcloud",
                    "auth",
                    "application-default",
                    "print-access-token",
                ]:
                    self.print_token_calls += 1
                    if self.print_token_calls == 1:
                        raise subprocess.CalledProcessError(1, args)
                    return MagicMock(returncode=0)
                elif args[:4] == ["gcloud", "auth", "application-default", "login"]:
                    raise subprocess.TimeoutExpired(cmd=args, timeout=120)
                return MagicMock(returncode=0)

        mock_subprocess = MockSubprocess()
        with patch("subprocess.run", side_effect=mock_subprocess):
            runner = CliRunner()
            result = runner.invoke(main, ["login", "--interactive"], input="1\ny\n")
            assert result.exit_code == 0
            assert "Authentication timed out" in result.output

    @patch.dict(os.environ, {}, clear=True)
    def test_adc_flow_gcloud_not_found(self):
        with (
            patch(
                "subprocess.run",
                side_effect=subprocess.CalledProcessError(
                    1, ["gcloud", "auth", "application-default", "print-access-token"]
                ),
            ),
            patch(
                "google.agents.cli.auth.require_tool",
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


class TestGetAdcCredentials:
    """Tests for get_adc_credentials()."""

    def setup_method(self):
        google.agents.cli.auth._adc_credentials = None

    def teardown_method(self):
        google.agents.cli.auth._adc_credentials = None

    @patch("google.auth.default")
    def test_caches_credentials_lazy_singleton(self, mock_default):
        mock_default.return_value = ("mock-creds", "test-project")

        # First call
        creds1, project1 = get_adc_credentials()
        assert creds1 == "mock-creds"
        assert project1 == "test-project"
        mock_default.assert_called_once_with(
            scopes=["https://www.googleapis.com/auth/cloud-platform"]
        )

        # Second call - should use cached lazy singleton and not call google.auth.default again
        mock_default.reset_mock()
        creds2, project2 = get_adc_credentials()
        assert creds2 == "mock-creds"
        assert project2 == "test-project"
        mock_default.assert_not_called()
