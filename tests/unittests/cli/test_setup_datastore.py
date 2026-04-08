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

"""Tests for agents-cli setup-datastore command."""

from unittest.mock import MagicMock, patch

import click
import pytest
from click.testing import CliRunner

from google.agents.cli._project import ProjectConfig
from google.agents.cli.main import main


@pytest.fixture(autouse=True)
def setup_project_root(fs):
    fs.create_file("pyproject.toml", contents="[tool.agents-cli]")
    fs.create_dir("app")


def _rag_config(datastore_type="vertex_ai_vector_search"):
    """Create a ProjectConfig for a RAG project."""
    return ProjectConfig(
        project_name="testproject",
        requires_data_ingestion=True,
        extra={
            "base_template": "agentic_rag",
            "create_params": {"datastore": datastore_type},
        },
    )


class TestSetupDatastoreCommand:
    def test_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["setup-datastore", "--help"])
        assert result.exit_code == 0
        assert "Provision datastore" in result.output

    def test_auto_resolves_project_for_terraform(self):
        mock_result = MagicMock(returncode=0)
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.data.cmd_setup_datastore.read_project_config",
                return_value=_rag_config("vertex_ai_vector_search"),
            ),
            patch(
                "google.agents.cli.data.cmd_setup_datastore.require_project_id",
                return_value="auto-proj",
            ),
            patch(
                "google.agents.cli.data.cmd_setup_datastore.require_tool",
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["setup-datastore"])
            assert result.exit_code == 0, result.output

            calls = [c[0][0] for c in mock_run.call_args_list]
            terraform_apply_args = next(
                call_args
                for call_args in calls
                if "terraform" in call_args and "apply" in call_args
            )
            assert terraform_apply_args is not None
            # terraform apply call should include -var dev_project_id=auto-proj
            assert "-var" in terraform_apply_args
            assert "dev_project_id=auto-proj" in terraform_apply_args

    def test_explicit_project_overrides(self):
        mock_result = MagicMock(returncode=0)
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.data.cmd_setup_datastore.read_project_config",
                return_value=_rag_config("vertex_ai_vector_search"),
            ),
            patch(
                "google.agents.cli.data.cmd_setup_datastore.require_project_id",
                return_value="explicit-proj",
            ),
            patch(
                "google.agents.cli.data.cmd_setup_datastore.require_tool",
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main, ["setup-datastore", "--project", "explicit-proj"]
            )
            assert result.exit_code == 0, result.output

            calls = [c[0][0] for c in mock_run.call_args_list]
            terraform_apply_args = next(
                call_args
                for call_args in calls
                if "terraform" in call_args and "apply" in call_args
            )
            assert terraform_apply_args is not None
            assert "dev_project_id=explicit-proj" in terraform_apply_args

    def test_fails_when_project_unresolvable(self):
        with (
            patch(
                "google.agents.cli.data.cmd_setup_datastore.read_project_config",
                return_value=_rag_config("vertex_ai_vector_search"),
            ),
            patch(
                "google.agents.cli.data.cmd_setup_datastore.require_project_id",
                side_effect=click.ClickException("Could not determine GCP project ID."),
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["setup-datastore"])
            assert result.exit_code != 0
            assert "project" in result.output.lower()

    def test_non_rag_project_raises_error(self):
        cfg = ProjectConfig(extra={"base_template": "adk"})
        with patch(
            "google.agents.cli.data.cmd_setup_datastore.read_project_config",
            return_value=cfg,
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["setup-datastore"])
            assert result.exit_code != 0
            assert "RAG" in result.output
