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

"""Tests for the root CLI group (main.py)."""

from unittest.mock import patch

from click.testing import CliRunner

from google.agents.cli.main import main


class TestErrorHandling:
    def test_unexpected_exception_shows_traceback(self):
        """Unhandled exceptions should print a full traceback."""
        runner = CliRunner()
        with patch(
            "google.agents.cli.info.cmd_info.cmd_info.callback",
            side_effect=RuntimeError("something broke unexpectedly"),
        ):
            result = runner.invoke(main, ["info"])

        assert result.exit_code != 0
        assert "Traceback (most recent call last)" in result.output
        assert "RuntimeError: something broke unexpectedly" in result.output

    def test_unexpected_exception_shows_cli_version(self):
        """Unhandled exceptions should include CLI version in output."""
        from google.agents.cli import __version__

        runner = CliRunner()
        with patch(
            "google.agents.cli.info.cmd_info.cmd_info.callback",
            side_effect=RuntimeError("boom"),
        ):
            result = runner.invoke(main, ["info"])

        assert result.exit_code != 0
        assert f"agents-cli v{__version__}" in result.output


class TestPreflightChecks:
    @patch("google.agents.cli.main.require_tool")
    def test_main_requires_uv(self, mock_require_tool):
        """main() should call require_tool('uv')."""
        runner = CliRunner()
        with (
            patch("google.agents.cli.scaffold.utils.version.display_update_message"),
            patch("google.agents.cli._skills_check.check_skills_version"),
        ):
            runner.invoke(main, ["info"])

        mock_require_tool.assert_called_once_with("uv")

    @patch("google.agents.cli.main.require_tool")
    def test_main_fails_when_uv_missing(self, mock_require_tool):
        """main() should fail if uv is missing."""
        import click

        mock_require_tool.side_effect = click.ClickException("'uv' is not installed")
        runner = CliRunner()
        with (
            patch("google.agents.cli.scaffold.utils.version.display_update_message"),
            patch("google.agents.cli._skills_check.check_skills_version"),
        ):
            result = runner.invoke(main, ["info"])

        assert result.exit_code != 0
        assert "'uv' is not installed" in result.output
