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

"""Tests for agents-cli info command."""

import json
from unittest.mock import patch

from click.testing import CliRunner

from google.agents.cli.main import main


class TestInfoCommand:
    def test_info_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["info", "--help"])
        assert result.exit_code == 0
        assert "project configuration" in result.output.lower() or "JSON" in result.output

    def test_info_no_project(self, tmp_path):
        """Shows message when no pyproject.toml exists."""
        runner = CliRunner()
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(main, ["info"])
            assert result.exit_code == 0
            assert "No agent project found" in result.output

    def test_info_no_project_json(self, tmp_path):
        """JSON output when no project found."""
        runner = CliRunner()
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(main, ["info", "--json"])
            assert result.exit_code == 0
            data = json.loads(result.output)
            assert "cli_version" in data
            assert "cli_install_path" in data
            assert data["project"] is None

    def test_info_with_project(self, tmp_path):
        """Shows project config when pyproject.toml exists."""
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test-agent"\n\n'
            "[tool.agents-cli]\n"
            'agent_directory = "app"\n'
            'region = "us-central1"\n'
            "[tool.agents-cli.create_params]\n"
            'deployment_target = "cloud_run"\n'
        )
        runner = CliRunner()
        with patch(
            "google.agents.cli.info.cmd_info._find_project_root", return_value=tmp_path
        ):
            result = runner.invoke(main, ["info"])
            assert result.exit_code == 0
            assert "test-agent" in result.output
            assert "cloud_run" in result.output
            assert "CLI version" in result.output

    def test_info_with_project_json(self, tmp_path):
        """JSON output with project config."""
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test-agent"\n\n'
            "[tool.agents-cli]\n"
            'agent_directory = "my_agent"\n'
            "[tool.agents-cli.create_params]\n"
            'deployment_target = "agent_engine"\n'
            "is_a2a = true\n"
        )
        runner = CliRunner()
        with patch(
            "google.agents.cli.info.cmd_info._find_project_root", return_value=tmp_path
        ):
            result = runner.invoke(main, ["info", "--json"])
            assert result.exit_code == 0
            data = json.loads(result.output)
            assert data["project_name"] == "test-agent"
            assert data["deployment_target"] == "agent_engine"
            assert data["agent_directory"] == "my_agent"
            assert data["is_a2a"] is True
            assert "cli_version" in data
            assert "project_root" in data

    def test_info_installed_skills_displayed(self, tmp_path):
        """Installed skills appear in output grouped by scope."""
        runner = CliRunner()
        mock_skills = [
            {"name": "agents-cli-workflow", "scope": "global", "path": "/x"},
            {"name": "agents-cli-deploy", "scope": "global", "path": "/y"},
            {"name": "agents-cli-eval", "scope": "workspace", "path": "/z"},
        ]
        with (
            runner.isolated_filesystem(temp_dir=tmp_path),
            patch(
                "google.agents.cli.info.cmd_info.get_installed_skills",
                return_value=mock_skills,
            ),
        ):
            result = runner.invoke(main, ["info"])
            assert result.exit_code == 0
            assert "agents-cli-workflow" in result.output
            assert "2 (global)" in result.output
            assert "1 (workspace)" in result.output

            # JSON output also includes skills
            result = runner.invoke(main, ["info", "--json"])
            data = json.loads(result.output)
            assert data["installed_skills"] == mock_skills

    def test_info_no_skills_installed(self, tmp_path):
        """Shows 'none' when no skills are installed."""
        runner = CliRunner()
        with (
            runner.isolated_filesystem(temp_dir=tmp_path),
            patch(
                "google.agents.cli.info.cmd_info.get_installed_skills",
                return_value=[],
            ),
        ):
            result = runner.invoke(main, ["info"])
            assert result.exit_code == 0
            assert "none" in result.output

    def test_info_skills_query_failure(self, tmp_path):
        """Shows fallback message when npx fails."""
        runner = CliRunner()
        with (
            runner.isolated_filesystem(temp_dir=tmp_path),
            patch(
                "google.agents.cli.info.cmd_info.get_installed_skills",
                return_value=None,
            ),
        ):
            result = runner.invoke(main, ["info"])
            assert result.exit_code == 0
            assert "could not query" in result.output

    def test_info_nested_directory(self, tmp_path):
        """Shows note when running from a subdirectory."""
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test-agent"\n\n'
            "[tool.agents-cli]\n"
            "[tool.agents-cli.create_params]\n"
            'deployment_target = "cloud_run"\n'
        )
        nested = tmp_path / "app" / "tools"
        nested.mkdir(parents=True)

        runner = CliRunner()
        with (
            patch(
                "google.agents.cli.info.cmd_info._find_project_root",
                return_value=tmp_path,
            ),
            patch("google.agents.cli.info.cmd_info.Path") as mock_path_cls,
        ):
            # Mock Path.cwd() to return the nested directory
            mock_path_cls.cwd.return_value = nested
            # Keep Path() working for other calls
            mock_path_cls.side_effect = lambda *a, **kw: type(tmp_path)(*a, **kw)
            result = runner.invoke(main, ["info"])
            assert result.exit_code == 0
            assert "not the project root" in result.output
