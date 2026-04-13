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

"""Tests that --help output includes source file location."""

from click.testing import CliRunner

from google.agents.cli.main import main


class TestHelpSourcePath:
    def test_root_help_shows_source(self):
        runner = CliRunner()
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "Source:" in result.output
        assert "main.py" in result.output

    def test_command_help_shows_source(self):
        runner = CliRunner()
        result = runner.invoke(main, ["playground", "--help"])
        assert result.exit_code == 0
        assert "Source:" in result.output
        assert "cmd_playground.py" in result.output

    def test_group_help_shows_source(self):
        runner = CliRunner()
        result = runner.invoke(main, ["infra", "--help"])
        assert result.exit_code == 0
        assert "Source:" in result.output
        assert "cmd_infra.py" in result.output

    def test_subcommand_help_shows_source(self):
        runner = CliRunner()
        result = runner.invoke(main, ["infra", "cicd", "--help"])
        assert result.exit_code == 0
        assert "Source:" in result.output
        assert "cmd_cicd.py" in result.output
