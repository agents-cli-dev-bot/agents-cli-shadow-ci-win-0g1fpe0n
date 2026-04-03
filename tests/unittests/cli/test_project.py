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

from pathlib import Path

import click
import pytest

from google.agents.cli._project import (
    ProjectConfig,
    find_project_root,
    is_project_moved,
    read_project_config,
    require_a2a_project,
    require_agent_directory,
    require_deployment_target,
    require_project_root,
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
        assert cfg.region == "us-central1"


class TestReadProjectConfig:
    """Tests for read_project_config()."""

    def test_returns_defaults_when_no_pyproject(self, tmp_path):
        cfg = read_project_config(str(tmp_path))
        assert cfg.deployment_target == "none"
        assert cfg.agent_directory == "app"

    def test_reads_project_name(self, tmp_path):
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text('[project]\nname = "my-agent"\n')
        cfg = read_project_config(str(tmp_path))
        assert cfg.project_name == "my-agent"

    def test_reads_asp_config(self, tmp_path):
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test"\n'
            "[tool.agents-cli]\n"
            'agent_directory = "my_agent"\n'
            'region = "europe-west1"\n'
            "[tool.agents-cli.create_params]\n"
            'deployment_target = "cloud_run"\n'
        )
        cfg = read_project_config(str(tmp_path))
        assert cfg.deployment_target == "cloud_run"
        assert cfg.agent_directory == "my_agent"
        assert cfg.region == "europe-west1"

    def test_defaults_when_section_missing(self, tmp_path):
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text('[project]\nname = "test"\n')
        cfg = read_project_config(str(tmp_path))
        assert cfg.deployment_target == "none"
        assert cfg.agent_directory == "app"

    def test_extra_fields_collected(self, tmp_path):
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[project]\nname = "test"\n'
            "[tool.agents-cli]\n"
            'custom_field = "value"\n'
            "[tool.agents-cli.create_params]\n"
            'deployment_target = "agent_engine"\n'
        )
        cfg = read_project_config(str(tmp_path))
        assert cfg.extra.get("custom_field") == "value"

    def test_uses_cwd_when_no_arg(self, tmp_path, monkeypatch):
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text('[project]\nname = "cwd-test"\n')
        monkeypatch.chdir(tmp_path)
        cfg = read_project_config()
        assert cfg.project_name == "cwd-test"


class TestRequireProjectRoot:
    def test_passes_when_pyproject_exists(self, tmp_path, monkeypatch):
        (tmp_path / "pyproject.toml").write_text('[project]\nname = "ok"\n')
        monkeypatch.chdir(tmp_path)
        require_project_root()  # should not raise

    def test_fails_when_no_pyproject(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        with pytest.raises(click.ClickException):
            require_project_root()


class TestRequireAgentDirectory:
    def test_passes_when_directory_exists(self, tmp_path, monkeypatch):
        (tmp_path / "app").mkdir()
        monkeypatch.chdir(tmp_path)
        cfg = ProjectConfig(agent_directory="app")
        require_agent_directory(cfg)  # should not raise

    def test_fails_when_directory_missing(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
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


class TestFindProjectRoot:
    """Tests for find_project_root()."""

    def test_finds_root_in_current_dir(self, tmp_path, monkeypatch):
        (tmp_path / "pyproject.toml").touch()
        monkeypatch.chdir(tmp_path)
        assert find_project_root() == tmp_path

    def test_finds_root_in_parent_dir(self, tmp_path, monkeypatch):
        (tmp_path / "pyproject.toml").touch()
        sub_dir = tmp_path / "subdir" / "nested"
        sub_dir.mkdir(parents=True)
        monkeypatch.chdir(sub_dir)
        assert find_project_root() == tmp_path

    def test_returns_none_when_no_pyproject(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        assert find_project_root() is None


class TestIsProjectMoved:
    """Tests for is_project_moved()."""

    def test_returns_true_when_venv_path_mismatch(self, tmp_path, monkeypatch):
        (tmp_path / "pyproject.toml").touch()
        venv_dir = tmp_path / ".venv"
        activate_script = venv_dir / "bin" / "activate"
        activate_script.parent.mkdir(parents=True)
        # Use a path that is definitely different from tmp_path
        activate_script.write_text("VIRTUAL_ENV='/different/path/.venv'\n")
        monkeypatch.chdir(tmp_path)

        assert is_project_moved() is True

    def test_returns_false_when_venv_path_matches(self, tmp_path, monkeypatch):
        (tmp_path / "pyproject.toml").touch()
        venv_dir = tmp_path / ".venv"
        activate_script = venv_dir / "bin" / "activate"
        activate_script.parent.mkdir(parents=True)
        activate_script.write_text(f"VIRTUAL_ENV='{venv_dir}'\n")
        monkeypatch.chdir(tmp_path)

        assert is_project_moved() is False

    def test_returns_false_when_no_venv(self, tmp_path, monkeypatch):
        (tmp_path / "pyproject.toml").touch()
        monkeypatch.chdir(tmp_path)

        assert is_project_moved() is False

    def test_returns_false_when_not_in_project(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)

        assert is_project_moved() is False


class TestVersionSync:
    """CI guardrail: skill version constraint must match CLI __version__."""

    _SKILLS_DIR = Path(__file__).parent.parent.parent.parent / "skills"

    def test_workflow_skill_body_constraint_matches_cli(self):
        from google.agents.cli import __version__

        skill_md = self._SKILLS_DIR / "agents-cli-workflow" / "SKILL.md"
        content = skill_md.read_text(encoding="utf-8")
        assert f"agents-cli ~= {__version__}" in content, (
            f"Workflow skill body must contain 'agents-cli ~= {__version__}'"
        )
