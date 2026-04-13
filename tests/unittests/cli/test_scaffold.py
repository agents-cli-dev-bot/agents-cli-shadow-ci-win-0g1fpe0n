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

"""Tests for scaffold command group (create/enhance/upgrade)."""

from click.testing import CliRunner

from google.agents.cli.main import main


class TestCreateCommand:
    """Tests for agents-cli create (top-level alias)."""

    def test_create_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["create", "--help"])
        assert result.exit_code == 0
        assert "create" in result.output.lower() or "project" in result.output.lower()

    def test_create_command_registered(self):
        """Create command is registered as top-level alias."""
        runner = CliRunner()
        result = runner.invoke(main, ["--help"])
        assert "create" in result.output

    def test_scaffold_create_help(self):
        """scaffold create subcommand works."""
        runner = CliRunner()
        result = runner.invoke(main, ["scaffold", "create", "--help"])
        assert result.exit_code == 0


class TestScaffoldGroup:
    """Tests for agents-cli scaffold command group."""

    def test_scaffold_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["scaffold", "--help"])
        assert result.exit_code == 0
        assert "create" in result.output
        assert "enhance" in result.output
        assert "upgrade" in result.output

    def test_scaffold_enhance_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["scaffold", "enhance", "--help"])
        assert result.exit_code == 0

    def test_scaffold_upgrade_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["scaffold", "upgrade", "--help"])
        assert result.exit_code == 0


class TestAdditionalAcliCommands:
    """Tests for publish command."""

    def test_publish_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["publish", "--help"])
        assert result.exit_code == 0
