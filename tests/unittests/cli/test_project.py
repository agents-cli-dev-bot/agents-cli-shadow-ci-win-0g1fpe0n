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

import click
import pytest

from google.agents.cli._project import (
    ProjectConfig,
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
            "[tool.google-agents]\n"
            'agent_directory = "my_agent"\n'
            'region = "europe-west1"\n'
            "[tool.google-agents.create_params]\n"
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
            "[tool.google-agents]\n"
            'custom_field = "value"\n'
            "[tool.google-agents.create_params]\n"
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
