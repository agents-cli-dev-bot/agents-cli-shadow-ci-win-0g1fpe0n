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

"""Tests for upgrade command."""

import pathlib
import re
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from google.agents.cli.scaffold.commands.upgrade import upgrade


def strip_ansi(text: str) -> str:
    """Remove ANSI escape codes from text."""
    ansi_pattern = re.compile(r"\x1b\[[0-9;]*m")
    return ansi_pattern.sub("", text)


class TestUpgradeErrorCases:
    """Test error handling in upgrade command."""

    def test_missing_acli_metadata(self, tmp_path: pathlib.Path) -> None:
        """Test error when pyproject.toml has no ACLI metadata."""
        # Create pyproject.toml without [tool.agents-cli] section
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            """
[project]
name = "test-project"
version = "0.1.0"
"""
        )

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path)])
        output = strip_ansi(result.output)

        assert result.exit_code == 1
        assert "No agents-cli metadata found" in output
        assert "[tool.agents-cli]" in output

    def test_missing_acli_version(self, tmp_path: pathlib.Path) -> None:
        """Test error when metadata exists but acli_version is missing."""
        # Create pyproject.toml with ACLI metadata but no acli_version
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            """
[project]
name = "test-project"
version = "0.1.0"

[tool.agents-cli]
name = "test-project"
base_template = "adk"
"""
        )

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path)])
        output = strip_ansi(result.output)

        assert result.exit_code == 1
        assert "No acli_version found" in output

    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_already_at_latest_version(
        self, mock_version, tmp_path: pathlib.Path
    ) -> None:
        """Test message when project is already at latest version."""
        mock_version.return_value = "0.31.0"

        # Create pyproject.toml with matching version
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            """
[project]
name = "test-project"
version = "0.1.0"

[tool.agents-cli]
name = "test-project"
base_template = "adk"
acli_version = "0.31.0"
"""
        )

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path)])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "already at version 0.31.0" in output

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_uvx_not_available(
        self, mock_version, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test error when uvx is not installed."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = False

        # Create pyproject.toml with older version
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            """
[project]
name = "test-project"
version = "0.1.0"

[tool.agents-cli]
name = "test-project"
base_template = "adk"
acli_version = "0.30.0"
"""
        )

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path)])
        output = strip_ansi(result.output)

        assert result.exit_code == 1
        assert "uvx" in output
        assert "required" in output.lower()


class TestUpgradeDryRun:
    """Test dry-run mode."""

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_dry_run_no_changes_applied(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that dry-run doesn't modify files."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        # Mock template creation to create minimal template structure
        def create_template(_args, output_dir, project_name, _version=None):
            del _args, _version  # Unused
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                """
[project]
name = "test-project"
dependencies = []
"""
            )
            (template_dir / "README.md").write_text("# Test")
            return True

        mock_create.side_effect = create_template

        # Create project with older version
        pyproject = tmp_path / "pyproject.toml"
        original_content = """
[project]
name = "test-project"
version = "0.1.0"
dependencies = []

[tool.agents-cli]
name = "test-project"
base_template = "adk"
acli_version = "0.30.0"
"""
        pyproject.write_text(original_content)

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--dry-run"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Dry run complete" in output
        # Verify file wasn't modified
        assert pyproject.read_text() == original_content


class TestUpgradeE2E:
    """End-to-end tests for upgrade command."""

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_upgrade_in_subdirectory_finds_project_root(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that running upgrade from a subdirectory successfully resolves to the project root."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True
        mock_create.return_value = True

        # Create pyproject.toml at the outer root
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test"\ndependencies = []\n\n'
            '[tool.agents-cli]\nname = "test"\n'
            'base_template = "adk"\nacli_version = "0.30.0"'
        )

        # Create a nested directory
        nested = tmp_path / "app" / "nested" / "deep"
        nested.mkdir(parents=True)

        runner = CliRunner()
        # Pass the nested directory as the target path
        result = runner.invoke(upgrade, [str(nested), "--auto-approve"])

        assert result.exit_code == 0
        # Verify it successfully read the outer project metadata and completed comparison
        output = strip_ansi(result.output)
        assert "Upgrade complete" in output or "No changes needed" in output

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_auto_update_unchanged_files(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that unchanged files are auto-updated."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, version=None):
            del _args  # Unused
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            if version == "0.30.0":
                # Old template
                (template_dir / "README.md").write_text("# Old README")
            else:
                # New template
                (template_dir / "README.md").write_text("# New README with updates")
            return True

        mock_create.side_effect = create_template

        # Create project with file matching old template (user didn't modify)
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test"\ndependencies = []\n\n'
            '[tool.agents-cli]\nname = "test"\n'
            'base_template = "adk"\nacli_version = "0.30.0"'
        )
        readme = tmp_path / "README.md"
        readme.write_text("# Old README")  # Same as old template

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Upgrade complete" in output
        # Verify file was updated
        assert "New README with updates" in readme.read_text()

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_preserve_user_modified_files_when_acli_unchanged(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that user-modified files are preserved when ACLI didn't change them."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, _version=None):
            del _args, _version  # Unused
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            # Same content in old and new template
            (template_dir / "README.md").write_text("# Template README")
            return True

        mock_create.side_effect = create_template

        # Create project with user-modified file
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test"\ndependencies = []\n\n'
            '[tool.agents-cli]\nname = "test"\n'
            'base_template = "adk"\nacli_version = "0.30.0"'
        )
        readme = tmp_path / "README.md"
        readme.write_text("# My custom README")  # User modified

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        # Verify user's file was preserved
        assert "My custom README" in readme.read_text()
        assert "Preserving" in output or "preserve" in output.lower()

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_detects_conflict_when_both_changed(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that conflicts are detected when both user and ACLI changed a file."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, version=None):
            del _args  # Unused
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            if version == "0.30.0":
                (template_dir / "README.md").write_text("# Old template")
            else:
                (template_dir / "README.md").write_text("# New template")
            return True

        mock_create.side_effect = create_template

        # Create project with user-modified file (different from both templates)
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test"\ndependencies = []\n\n'
            '[tool.agents-cli]\nname = "test"\n'
            'base_template = "adk"\nacli_version = "0.30.0"'
        )
        readme = tmp_path / "README.md"
        readme.write_text("# User modified")  # Different from both templates

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Conflict" in output
        # With auto-approve, user's version is kept
        assert "User modified" in readme.read_text()

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_skips_agent_code(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that agent code files are never modified."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, _version=None):
            del _args, _version  # Unused
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            (template_dir / "app").mkdir()
            (template_dir / "app/agent.py").write_text("# Template agent")
            return True

        mock_create.side_effect = create_template

        # Create project with agent code
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test"\ndependencies = []\n\n'
            '[tool.agents-cli]\nname = "test"\n'
            'base_template = "adk"\nacli_version = "0.30.0"'
        )
        app_dir = tmp_path / "app"
        app_dir.mkdir()
        agent_file = app_dir / "agent.py"
        agent_file.write_text("# My custom agent code")

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Skipping" in output
        # Verify agent code was NOT modified
        assert "My custom agent code" in agent_file.read_text()


class TestGoProjectUpgrade:
    """Test upgrade command for Go projects."""

    def test_go_project_missing_version(self, tmp_path: pathlib.Path) -> None:
        """Test error when Go project has no version in .acli.toml."""
        # Create .acli.toml without version
        acli_toml = tmp_path / ".acli.toml"
        acli_toml.write_text(
            """
[project]
name = "test-go-project"
language = "go"
base_template = "adk_go"
"""
        )
        (tmp_path / "go.mod").write_text("module test\n\ngo 1.21")

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path)])
        output = strip_ansi(result.output)

        assert result.exit_code == 1
        assert "No acli_version found" in output
        # Should mention Go-specific config
        assert ".acli.toml" in output or "version" in output

    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_go_project_already_at_latest(
        self, mock_version, tmp_path: pathlib.Path
    ) -> None:
        """Test message when Go project is already at latest version."""
        mock_version.return_value = "0.31.0"

        # Create Go project with matching version
        acli_toml = tmp_path / ".acli.toml"
        acli_toml.write_text(
            """
[project]
name = "test-go-project"
language = "go"
base_template = "adk_go"
version = "0.31.0"
"""
        )
        (tmp_path / "go.mod").write_text("module test\n\ngo 1.21")

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path)])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "already at version 0.31.0" in output

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_go_project_dry_run(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that dry-run doesn't modify Go project files."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, version=None):
            del _args
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            v = version or "0.31.0"
            (template_dir / ".acli.toml").write_text(
                f'[project]\nname = "test"\nversion = "{v}"'
            )
            (template_dir / "go.mod").write_text("module test\n\ngo 1.21")
            # Create different README content to trigger changes
            if version == "0.30.0":
                (template_dir / "README.md").write_text("# Old README")
            else:
                (template_dir / "README.md").write_text("# New README")
            return True

        mock_create.side_effect = create_template

        # Create Go project with older version
        acli_toml = tmp_path / ".acli.toml"
        original_content = """
[project]
name = "test-go-project"
language = "go"
version = "0.30.0"
"""
        acli_toml.write_text(original_content)
        (tmp_path / "go.mod").write_text("module test\n\ngo 1.21")
        readme = tmp_path / "README.md"
        original_readme = "# Old README"
        readme.write_text(original_readme)

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--dry-run"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Dry run complete" in output
        # Verify files weren't modified
        assert acli_toml.read_text() == original_content
        assert readme.read_text() == original_readme

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_go_project_auto_update_unchanged_files(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that unchanged Go files are auto-updated."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, version=None):
            del _args
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            v = version or "0.31.0"
            (template_dir / ".acli.toml").write_text(
                f'[project]\nname = "test"\nversion = "{v}"'
            )
            (template_dir / "go.mod").write_text("module test\n\ngo 1.21")
            if version == "0.30.0":
                (template_dir / "README.md").write_text("# Old README")
            else:
                (template_dir / "README.md").write_text("# New README with updates")
            return True

        mock_create.side_effect = create_template

        # Create Go project with file matching old template
        acli_toml = tmp_path / ".acli.toml"
        acli_toml.write_text(
            '[project]\nname = "test"\nlanguage = "go"\nversion = "0.30.0"'
        )
        (tmp_path / "go.mod").write_text("module test\n\ngo 1.21")
        readme = tmp_path / "README.md"
        readme.write_text("# Old README")  # Same as old template

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Upgrade complete" in output
        # Verify file was updated
        assert "New README with updates" in readme.read_text()

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_go_project_preserve_user_modified_files(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that user-modified Go files are preserved when ACLI didn't change."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, _version=None):
            del _args, _version
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / ".acli.toml").write_text(
                '[project]\nname = "test"\nversion = "0.31.0"'
            )
            (template_dir / "go.mod").write_text("module test\n\ngo 1.21")
            # Same content in old and new template
            (template_dir / "README.md").write_text("# Template README")
            return True

        mock_create.side_effect = create_template

        # Create Go project with user-modified file
        acli_toml = tmp_path / ".acli.toml"
        acli_toml.write_text(
            '[project]\nname = "test"\nlanguage = "go"\nversion = "0.30.0"'
        )
        (tmp_path / "go.mod").write_text("module test\n\ngo 1.21")
        readme = tmp_path / "README.md"
        readme.write_text("# My custom Go README")  # User modified

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        # Verify user's file was preserved
        assert "My custom Go README" in readme.read_text()
        assert "Preserving" in output or "preserve" in output.lower()

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_go_project_detects_conflict(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that conflicts are detected in Go projects."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, version=None):
            del _args
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            v = version or "0.31.0"
            (template_dir / ".acli.toml").write_text(
                f'[project]\nname = "test"\nversion = "{v}"'
            )
            (template_dir / "go.mod").write_text("module test\n\ngo 1.21")
            if version == "0.30.0":
                (template_dir / "README.md").write_text("# Old template")
            else:
                (template_dir / "README.md").write_text("# New template")
            return True

        mock_create.side_effect = create_template

        # Create Go project with user-modified file (different from both templates)
        acli_toml = tmp_path / ".acli.toml"
        acli_toml.write_text(
            '[project]\nname = "test"\nlanguage = "go"\nversion = "0.30.0"'
        )
        (tmp_path / "go.mod").write_text("module test\n\ngo 1.21")
        readme = tmp_path / "README.md"
        readme.write_text("# User modified Go README")

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Conflict" in output
        # With auto-approve, user's version is kept
        assert "User modified Go README" in readme.read_text()

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_go_project_skips_agent_code(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that Go agent code files are never modified."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, _version=None):
            del _args, _version
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / ".acli.toml").write_text(
                '[project]\nname = "test"\nversion = "0.31.0"'
            )
            (template_dir / "go.mod").write_text("module test\n\ngo 1.21")
            (template_dir / "agent").mkdir()
            (template_dir / "agent/agent.go").write_text("// Template agent")
            return True

        mock_create.side_effect = create_template

        # Create Go project with agent code
        acli_toml = tmp_path / ".acli.toml"
        acli_toml.write_text(
            """
[project]
name = "test-go-project"
language = "go"
base_template = "adk_go"
version = "0.30.0"
agent_directory = "agent"
"""
        )
        (tmp_path / "go.mod").write_text("module test\n\ngo 1.21")
        agent_dir = tmp_path / "agent"
        agent_dir.mkdir()
        agent_file = agent_dir / "agent.go"
        agent_file.write_text("// My custom Go agent code")

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Skipping" in output
        # Verify Go agent code was NOT modified
        assert "My custom Go agent code" in agent_file.read_text()

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_go_project_updates_version_in_acli_config(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that Go project version is updated in .acli.toml config."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, version=None):
            del _args
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            v = version or "0.31.0"
            (template_dir / ".acli.toml").write_text(
                f'[project]\nname = "test"\nversion = "{v}"'
            )
            (template_dir / "go.mod").write_text("module test\n\ngo 1.21")
            (template_dir / "README.md").write_text(
                "# Template README" if version == "0.30.0" else "# Updated README"
            )
            return True

        mock_create.side_effect = create_template

        # Create Go project
        acli_toml = tmp_path / ".acli.toml"
        acli_toml.write_text(
            """
[project]
name = "test-go-project"
language = "go"
version = "0.30.0"
"""
        )
        (tmp_path / "go.mod").write_text("module test\n\ngo 1.21")
        (tmp_path / "README.md").write_text("# Template README")

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Upgrade complete" in output

        # Verify .acli.toml was updated with new version
        updated_content = acli_toml.read_text()
        assert 'version = "0.31.0"' in updated_content
        assert "0.30.0" not in updated_content


class TestJavaProjectUpgrade:
    """Test upgrade command for Java projects."""

    def test_java_project_missing_version(self, tmp_path: pathlib.Path) -> None:
        """Test error when Java project has no acli.version in pom.xml."""
        # Create pom.xml without acli.version property
        (tmp_path / "pom.xml").write_text(
            """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test-java-project</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test-java-project</acli.name>
    <acli.language>java</acli.language>
    <acli.base_template>adk_java</acli.base_template>
  </properties>
</project>
"""
        )

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path)])
        output = strip_ansi(result.output)

        assert result.exit_code == 1
        assert "No acli_version found" in output
        # Should mention Java-specific config
        assert "pom.xml" in output or "version" in output

    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_java_project_already_at_latest(
        self, mock_version, tmp_path: pathlib.Path
    ) -> None:
        """Test message when Java project is already at latest version."""
        mock_version.return_value = "0.31.0"

        # Create Java project with matching version in pom.xml
        (tmp_path / "pom.xml").write_text(
            """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test-java-project</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test-java-project</acli.name>
    <acli.language>java</acli.language>
    <acli.base_template>adk_java</acli.base_template>
    <acli.version>0.31.0</acli.version>
  </properties>
</project>
"""
        )

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path)])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "already at version 0.31.0" in output

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_java_project_dry_run(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that dry-run doesn't modify Java project files."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, version=None):
            del _args
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            v = version or "0.31.0"
            (template_dir / "pom.xml").write_text(
                f"""<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test</acli.name>
    <acli.language>java</acli.language>
    <acli.version>{v}</acli.version>
  </properties>
</project>
"""
            )
            # Create different README content to trigger changes
            if version == "0.30.0":
                (template_dir / "README.md").write_text("# Old README")
            else:
                (template_dir / "README.md").write_text("# New README")
            return True

        mock_create.side_effect = create_template

        # Create Java project with older version in pom.xml
        original_pom = """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test-java-project</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test-java-project</acli.name>
    <acli.language>java</acli.language>
    <acli.version>0.30.0</acli.version>
  </properties>
</project>
"""
        pom_file = tmp_path / "pom.xml"
        pom_file.write_text(original_pom)
        readme = tmp_path / "README.md"
        original_readme = "# Old README"
        readme.write_text(original_readme)

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--dry-run"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Dry run complete" in output
        # Verify files weren't modified
        assert pom_file.read_text() == original_pom
        assert readme.read_text() == original_readme

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_java_project_auto_update_unchanged_files(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that unchanged Java files are auto-updated."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, version=None):
            del _args
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            v = version or "0.31.0"
            (template_dir / "pom.xml").write_text(
                f"""<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test</acli.name>
    <acli.language>java</acli.language>
    <acli.version>{v}</acli.version>
  </properties>
</project>
"""
            )
            if version == "0.30.0":
                (template_dir / "README.md").write_text("# Old README")
            else:
                (template_dir / "README.md").write_text("# New README with updates")
            return True

        mock_create.side_effect = create_template

        # Create Java project with file matching old template
        (tmp_path / "pom.xml").write_text(
            """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test</acli.name>
    <acli.language>java</acli.language>
    <acli.version>0.30.0</acli.version>
  </properties>
</project>
"""
        )
        readme = tmp_path / "README.md"
        readme.write_text("# Old README")  # Same as old template

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Upgrade complete" in output
        # Verify file was updated
        assert "New README with updates" in readme.read_text()

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_java_project_preserve_user_modified_files(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that user-modified Java files are preserved when ACLI didn't change."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, _version=None):
            del _args, _version
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pom.xml").write_text(
                """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test</acli.name>
    <acli.language>java</acli.language>
    <acli.version>0.31.0</acli.version>
  </properties>
</project>
"""
            )
            # Same content in old and new template
            (template_dir / "README.md").write_text("# Template README")
            return True

        mock_create.side_effect = create_template

        # Create Java project with user-modified file
        (tmp_path / "pom.xml").write_text(
            """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test</acli.name>
    <acli.language>java</acli.language>
    <acli.version>0.30.0</acli.version>
  </properties>
</project>
"""
        )
        readme = tmp_path / "README.md"
        readme.write_text("# My custom Java README")  # User modified

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        # Verify user's file was preserved
        assert "My custom Java README" in readme.read_text()
        assert "Preserving" in output or "preserve" in output.lower()

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_java_project_detects_conflict(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that conflicts are detected in Java projects."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, version=None):
            del _args
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            v = version or "0.31.0"
            (template_dir / "pom.xml").write_text(
                f"""<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test</acli.name>
    <acli.language>java</acli.language>
    <acli.version>{v}</acli.version>
  </properties>
</project>
"""
            )
            if version == "0.30.0":
                (template_dir / "README.md").write_text("# Old template")
            else:
                (template_dir / "README.md").write_text("# New template")
            return True

        mock_create.side_effect = create_template

        # Create Java project with user-modified file (different from both templates)
        (tmp_path / "pom.xml").write_text(
            """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test</acli.name>
    <acli.language>java</acli.language>
    <acli.version>0.30.0</acli.version>
  </properties>
</project>
"""
        )
        readme = tmp_path / "README.md"
        readme.write_text("# User modified Java README")

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Conflict" in output
        # With auto-approve, user's version is kept
        assert "User modified Java README" in readme.read_text()

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_java_project_skips_agent_code(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that Java agent code files are never modified."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, _version=None):
            del _args, _version
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pom.xml").write_text(
                """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test</acli.name>
    <acli.language>java</acli.language>
    <acli.version>0.31.0</acli.version>
    <acli.agent_directory>src/main/java</acli.agent_directory>
  </properties>
</project>
"""
            )
            (template_dir / "src/main/java/myagent").mkdir(parents=True)
            (template_dir / "src/main/java/myagent/RootAgent.java").write_text(
                "// Template agent"
            )
            return True

        mock_create.side_effect = create_template

        # Create Java project with agent code
        (tmp_path / "pom.xml").write_text(
            """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test-java-project</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test-java-project</acli.name>
    <acli.language>java</acli.language>
    <acli.base_template>adk_java</acli.base_template>
    <acli.version>0.30.0</acli.version>
    <acli.agent_directory>src/main/java</acli.agent_directory>
  </properties>
</project>
"""
        )
        agent_dir = tmp_path / "src/main/java/myagent"
        agent_dir.mkdir(parents=True)
        agent_file = agent_dir / "RootAgent.java"
        agent_file.write_text("// My custom Java agent code")

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Skipping" in output
        # Verify Java agent code was NOT modified
        assert "My custom Java agent code" in agent_file.read_text()

    @patch("google.agents.cli.scaffold.commands.upgrade._ensure_uvx_available")
    @patch("google.agents.cli.scaffold.commands.upgrade.run_create_command")
    @patch("google.agents.cli.scaffold.commands.upgrade.get_current_version")
    def test_java_project_updates_version_in_pom_xml(
        self, mock_version, mock_create, mock_uvx, tmp_path: pathlib.Path
    ) -> None:
        """Test that Java project version is updated in pom.xml."""
        mock_version.return_value = "0.31.0"
        mock_uvx.return_value = True

        def create_template(_args, output_dir, project_name, version=None):
            del _args
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            v = version or "0.31.0"
            (template_dir / "pom.xml").write_text(
                f"""<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test</acli.name>
    <acli.language>java</acli.language>
    <acli.version>{v}</acli.version>
  </properties>
</project>
"""
            )
            (template_dir / "README.md").write_text(
                "# Template README" if version == "0.30.0" else "# Updated README"
            )
            return True

        mock_create.side_effect = create_template

        # Create Java project
        pom_file = tmp_path / "pom.xml"
        pom_file.write_text(
            """<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>test</groupId>
  <artifactId>test-java-project</artifactId>
  <version>1.0.0</version>
  <properties>
    <acli.name>test-java-project</acli.name>
    <acli.language>java</acli.language>
    <acli.version>0.30.0</acli.version>
  </properties>
</project>
"""
        )
        (tmp_path / "README.md").write_text("# Template README")

        runner = CliRunner()
        result = runner.invoke(upgrade, [str(tmp_path), "--auto-approve"])
        output = strip_ansi(result.output)

        assert result.exit_code == 0
        assert "Upgrade complete" in output

        # Verify pom.xml was updated with new version
        updated_content = pom_file.read_text()
        assert "<acli.version>0.31.0</acli.version>" in updated_content
        assert "0.30.0" not in updated_content


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
