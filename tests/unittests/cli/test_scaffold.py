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

"""Tests for agents init/enhance scaffold commands.

The init and enhance commands now directly invoke vendored ASP code
rather than shelling out to uvx google-agents.
"""

from click.testing import CliRunner

from google.agents.cli.main import main


class TestInitCommand:
    """Tests for agents init."""

    def test_init_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["init", "--help"])
        assert result.exit_code == 0
        # Vendored ASP create command help text
        assert "create" in result.output.lower() or "project" in result.output.lower()

    def test_init_command_registered(self):
        """Init command is registered in main CLI."""
        runner = CliRunner()
        result = runner.invoke(main, ["--help"])
        assert "init" in result.output


class TestEnhanceCommand:
    """Tests for agents enhance."""

    def test_enhance_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["enhance", "--help"])
        assert result.exit_code == 0

    def test_enhance_command_registered(self):
        """Enhance command is registered in main CLI."""
        runner = CliRunner()
        result = runner.invoke(main, ["--help"])
        assert "enhance" in result.output


class TestAdditionalAspCommands:
    """Tests for the additional vendored ASP commands."""

    def test_extract_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["extract", "--help"])
        assert result.exit_code == 0

    def test_upgrade_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["upgrade", "--help"])
        assert result.exit_code == 0

    def test_register_gemini_enterprise_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["register-gemini-enterprise", "--help"])
        assert result.exit_code == 0
