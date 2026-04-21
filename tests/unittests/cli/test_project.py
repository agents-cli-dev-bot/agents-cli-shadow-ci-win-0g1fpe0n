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

"""Tests for project config reader and prerequisite guards."""

import os
from pathlib import Path

import click
import pytest
import yaml

from google.agents.cli._project import (
    ProjectConfig,
    chdir_project_root,
    find_project_root,
    is_project_moved,
    read_project_config,
    require_a2a_project,
    require_agent_directory,
    require_deployment_target,
    require_tool,
)


class TestProjectConfig:
    """Tests for ProjectConfig dataclass."""

    def test_default_values(self):
        cfg = ProjectConfig()
        assert cfg.project_name == ""
        assert cfg.deployment_target == "none"
        assert cfg.agent_directory == "app"
        assert cfg.is_a2a is False
        assert cfg.requires_data_ingestion is False
        assert cfg.region == "us-east1"


class TestReadProjectConfig:
    """Tests for read_project_config()."""

    def test_returns_defaults_when_no_pyproject(self, fs):
        cfg = read_project_config("/mock_root")
        assert cfg.deployment_target == "none"
        assert cfg.agent_directory == "app"

    def test_reads_project_name(self, fs):
        fs.create_file(
            "/mock_root/pyproject.toml", contents='[project]\nname = "my-agent"\n'
        )
        cfg = read_project_config("/mock_root")
        assert cfg.project_name == "my-agent"

    def test_reads_asp_config(self, fs):
        contents = (
            '[project]\nname = "test"\n'
            "[tool.agents-cli]\n"
            'agent_directory = "my_agent"\n'
            'region = "europe-west1"\n'
            "[tool.agents-cli.create_params]\n"
            'deployment_target = "cloud_run"\n'
        )
        fs.create_file("/mock_root/pyproject.toml", contents=contents)
        cfg = read_project_config("/mock_root")
        assert cfg.deployment_target == "cloud_run"
        assert cfg.agent_directory == "my_agent"
        assert cfg.region == "europe-west1"

    def test_defaults_when_section_missing(self, fs):
        fs.create_file("/mock_root/pyproject.toml", contents='[project]\nname = "test"\n')
        cfg = read_project_config("/mock_root")
        assert cfg.deployment_target == "none"
        assert cfg.agent_directory == "app"

    def test_extra_fields_collected(self, fs):
        contents = (
            '[project]\nname = "test"\n'
            "[tool.agents-cli]\n"
            'custom_field = "value"\n'
            "[tool.agents-cli.create_params]\n"
            'deployment_target = "agent_runtime"\n'
        )
        fs.create_file("/mock_root/pyproject.toml", contents=contents)
        cfg = read_project_config("/mock_root")
        assert cfg.extra.get("custom_field") == "value"

    def test_uses_cwd_when_no_arg(self, fs):
        fs.create_file(
            "/mock_root/pyproject.toml", contents='[project]\nname = "cwd-test"\n'
        )
        os.chdir("/mock_root")
        cfg = read_project_config()
        assert cfg.project_name == "cwd-test"


class TestChdirProjectRoot:
    def test_passes_and_stays_when_in_root(self, fs):
        fs.create_file(
            "/mock_root/pyproject.toml",
            contents='[project]\nname = "ok"\n[tool.agents-cli]\n',
        )
        os.chdir("/mock_root")
        chdir_project_root()
        assert Path.cwd() == Path("/mock_root")

    def test_changes_dir_when_in_subdir(self, fs):
        fs.create_file(
            "/mock_root/pyproject.toml",
            contents='[project]\nname = "ok"\n[tool.agents-cli]\n',
        )
        fs.create_dir("/mock_root/subdir/nested")
        os.chdir("/mock_root/subdir/nested")
        chdir_project_root()
        assert Path.cwd() == Path("/mock_root")

    def test_chdir_with_explicit_dir(self, fs):
        fs.create_file(
            "/mock_root/pyproject.toml",
            contents='[project]\nname = "ok"\n[tool.agents-cli]\n',
        )
        fs.create_dir("/mock_root/subdir/nested")
        os.chdir("/")
        chdir_project_root(Path("/mock_root/subdir/nested"))
        assert Path.cwd() == Path("/mock_root")

    def test_fails_when_no_pyproject_found(self, fs):
        fs.create_dir("/mock_root")
        os.chdir("/mock_root")
        with pytest.raises(click.ClickException):
            chdir_project_root()


class TestRequireAgentDirectory:
    def test_passes_when_directory_exists(self, fs):
        fs.create_dir("/mock_root/app")
        os.chdir("/mock_root")
        cfg = ProjectConfig(agent_directory="app")
        require_agent_directory(cfg)  # should not raise

    def test_fails_when_directory_missing(self, fs):
        fs.create_dir("/mock_root")
        os.chdir("/mock_root")
        cfg = ProjectConfig(agent_directory="nonexistent")
        with pytest.raises(click.ClickException):
            require_agent_directory(cfg)


class TestRequireDeploymentTarget:
    def test_passes_with_valid_target(self):
        cfg = ProjectConfig(deployment_target="cloud_run")
        require_deployment_target(cfg)  # should not raise

    def test_fails_with_none_target(self):
        cfg = ProjectConfig(deployment_target="none")
        with pytest.raises(click.ClickException):
            require_deployment_target(cfg)

    def test_fails_with_empty_target(self):
        cfg = ProjectConfig(deployment_target="")
        with pytest.raises(click.ClickException):
            require_deployment_target(cfg)


class TestRequireA2aProject:
    def test_passes_when_a2a(self):
        cfg = ProjectConfig(is_a2a=True)
        require_a2a_project(cfg)  # should not raise

    def test_fails_when_not_a2a(self):
        cfg = ProjectConfig(is_a2a=False)
        with pytest.raises(click.ClickException):
            require_a2a_project(cfg)


class TestRequireTool:
    def test_passes_for_installed_tool(self):
        require_tool("python3")  # should not raise

    def test_fails_for_missing_tool(self):
        with pytest.raises(click.ClickException):
            require_tool("definitely_not_a_real_tool_12345")

    def test_caches_resolved_path(self):
        from unittest.mock import patch

        from google.agents.cli._project import _tool_paths

        # Clear cache to ensure clean state for this test
        _tool_paths.clear()

        # Mock shutil.which to return a fake path
        with patch(
            "google.agents.cli._project.shutil.which", return_value="/path/to/mock_tool"
        ) as mock_which:
            # First call should call shutil.which
            path1 = require_tool("mock_tool")
            assert path1 == "/path/to/mock_tool"
            assert mock_which.call_count == 1

            # Second call should use cache and NOT call shutil.which
            path2 = require_tool("mock_tool")
            assert path2 == "/path/to/mock_tool"
            assert mock_which.call_count == 1


class TestGetNpxPath:
    def test_get_npx_path(self):
        from unittest.mock import patch

        from google.agents.cli._project import _tool_paths, get_npx_path

        _tool_paths.clear()
        with patch(
            "google.agents.cli._project.shutil.which", return_value="/path/to/npx"
        ):
            assert get_npx_path() == "/path/to/npx"

    def test_get_npx_path_fails_when_missing(self):
        from unittest.mock import patch

        import click

        from google.agents.cli._project import _tool_paths, get_npx_path

        _tool_paths.clear()
        with patch("google.agents.cli._project.shutil.which", return_value=None):
            with pytest.raises(click.ClickException) as exc_info:
                get_npx_path()
            assert "Install Node.js" in str(exc_info.value)


class TestGetNpmPath:
    def test_get_npm_path(self):
        from unittest.mock import patch

        from google.agents.cli._project import _tool_paths, get_npm_path

        _tool_paths.clear()
        with patch(
            "google.agents.cli._project.shutil.which", return_value="/path/to/npm"
        ):
            assert get_npm_path() == "/path/to/npm"

    def test_get_npm_path_fails_when_missing(self):
        from unittest.mock import patch

        import click

        from google.agents.cli._project import _tool_paths, get_npm_path

        _tool_paths.clear()
        with patch("google.agents.cli._project.shutil.which", return_value=None):
            with pytest.raises(click.ClickException) as exc_info:
                get_npm_path()
            assert "Install Node.js" in str(exc_info.value)


class TestFindProjectRoot:
    """Tests for find_project_root()."""

    def test_finds_root_in_current_dir(self, fs):
        fs.create_file("/mock_root/pyproject.toml", contents="[tool.agents-cli]\n")
        os.chdir("/mock_root")
        assert find_project_root() == Path("/mock_root")

    def test_finds_root_in_parent_dir(self, fs):
        fs.create_file("/mock_root/pyproject.toml", contents="[tool.agents-cli]\n")
        fs.create_dir("/mock_root/subdir/nested")
        os.chdir("/mock_root/subdir/nested")
        assert find_project_root() == Path("/mock_root")

    def test_finds_root_with_explicit_dir(self, fs):
        fs.create_file("/mock_root/pyproject.toml", contents="[tool.agents-cli]\n")
        fs.create_dir("/mock_root/subdir/nested")
        os.chdir("/")
        assert find_project_root(Path("/mock_root/subdir/nested")) == Path("/mock_root")

    def test_ignores_pyproject_without_metadata(self, fs):
        fs.create_file(
            "/mock_root/pyproject.toml", contents="[project]\nname = 'non-agent'\n"
        )
        os.chdir("/mock_root")
        assert find_project_root() is None

    def test_returns_none_when_no_pyproject(self, fs):
        fs.create_dir("/mock_root")
        os.chdir("/mock_root")
        assert find_project_root() is None


class TestIsProjectMoved:
    """Tests for is_project_moved()."""

    def test_returns_true_when_venv_path_mismatch(self, fs):
        fs.create_file("/mock_root/pyproject.toml", contents="[tool.agents-cli]\n")
        fs.create_file(
            "/mock_root/.venv/bin/activate",
            contents="VIRTUAL_ENV='/different/path/.venv'\n",
        )
        os.chdir("/mock_root")

        assert is_project_moved() is True

    def test_returns_false_when_venv_path_matches(self, fs):
        fs.create_file("/mock_root/pyproject.toml", contents="[tool.agents-cli]\n")
        fs.create_file(
            "/mock_root/.venv/bin/activate",
            contents="VIRTUAL_ENV='/mock_root/.venv'\n",
        )
        os.chdir("/mock_root")

        assert is_project_moved() is False

    def test_returns_false_when_no_venv(self, fs):
        fs.create_file("/mock_root/pyproject.toml", contents="[tool.agents-cli]\n")
        os.chdir("/mock_root")

        assert is_project_moved() is False

    def test_returns_false_when_not_in_project(self, fs):
        fs.create_dir("/mock_root")
        os.chdir("/mock_root")

        assert is_project_moved() is False


class TestVersionSync:
    """CI guardrail: all skill versions must match CLI __version__."""

    _SKILLS_DIR = Path(__file__).parent.parent.parent.parent / "skills"

    def test_all_skill_versions_match_cli(self):
        from google.agents.cli import __version__

        mismatched = []
        for skill_dir in sorted(self._SKILLS_DIR.iterdir()):
            if not skill_dir.name.startswith("google-agents-cli-"):
                continue
            skill_md = skill_dir / "SKILL.md"
            if not skill_md.exists():
                continue
            content = skill_md.read_text(encoding="utf-8")
            parts = content.split("---", 2)
            if len(parts) < 3:
                continue
            frontmatter = yaml.safe_load(parts[1])
            skill_version = str(
                (frontmatter or {}).get("metadata", {}).get("version", "")
            )
            if skill_version != __version__:
                mismatched.append(f"{skill_dir.name}: {skill_version}")

        assert not mismatched, (
            f"Skill version(s) != CLI __version__ {__version__}."
            f" Update both together: {', '.join(mismatched)}"
        )

    def test_workflow_skill_body_constraint_matches_cli(self):
        from google.agents.cli import __version__

        skill_md = self._SKILLS_DIR / "google-agents-cli-workflow" / "SKILL.md"
        content = skill_md.read_text(encoding="utf-8")
        assert f"google-agents-cli ~= {__version__}" in content, (
            f"Workflow skill body must contain 'google-agents-cli ~= {__version__}'"
        )
