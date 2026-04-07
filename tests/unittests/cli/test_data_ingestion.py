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

"""Tests for google-agents data-ingestion command."""

from unittest.mock import MagicMock, patch

import click
from click.testing import CliRunner

from google.agents.cli._project import ProjectConfig
from google.agents.cli.main import main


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


class TestDataIngestionCommand:
    def test_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["data-ingestion", "--help"])
        assert result.exit_code == 0
        assert "vertex_ai_vector_search" in result.output

    def test_vector_search_runs_locally_by_default(self):
        mock_result = MagicMock(returncode=0)
        mock_path = MagicMock()
        mock_path.return_value.is_dir.return_value = True
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.data.cmd_data_ingestion.read_project_config",
                return_value=_rag_config("vertex_ai_vector_search"),
            ),
            patch("google.agents.cli.data.cmd_data_ingestion.Path", mock_path),
            patch(
                "google.agents.cli.data.cmd_data_ingestion.require_project_id",
                return_value="auto-proj",
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["data-ingestion"])
            assert result.exit_code == 0, result.output

            # First call: uv sync in pipeline dir
            sync_call = mock_run.call_args_list[0]
            assert sync_call[0][0] == ["uv", "sync"]
            assert sync_call[1]["cwd"] == "data_ingestion/data_ingestion_pipeline"

            # Second call: submit_pipeline.py with --local flag
            run_call = mock_run.call_args_list[1]
            args = run_call[0][0]
            assert args[:4] == ["uv", "run", "python", "submit_pipeline.py"]
            assert run_call[1]["cwd"] == "data_ingestion/data_ingestion_pipeline"
            assert "--local" in args
            assert "--project" in args
            assert "auto-proj" in args
            assert "--collection-id" in args
            assert "testproject-collection" in args
            # Remote-only params should NOT be present in local mode
            assert "--service-account" not in args
            assert "--pipeline-root" not in args
            assert "--pipeline-name" not in args

    def test_vector_search_remote_passes_all_params(self):
        mock_result = MagicMock(returncode=0)
        mock_path = MagicMock()
        mock_path.return_value.is_dir.return_value = True
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.data.cmd_data_ingestion.read_project_config",
                return_value=_rag_config("vertex_ai_vector_search"),
            ),
            patch("google.agents.cli.data.cmd_data_ingestion.Path", mock_path),
            patch(
                "google.agents.cli.data.cmd_data_ingestion.require_project_id",
                return_value="my-proj",
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main,
                [
                    "data-ingestion",
                    "--remote",
                    "--project",
                    "my-proj",
                    "--region",
                    "us-east1",
                ],
            )
            assert result.exit_code == 0, result.output

            run_call = mock_run.call_args_list[1][0][0]
            assert "--project" in run_call
            assert "my-proj" in run_call
            assert "--region" in run_call
            assert "us-east1" in run_call
            assert "--service-account" in run_call
            assert "testproject-rag@my-proj.iam.gserviceaccount.com" in run_call
            assert "--pipeline-root" in run_call
            assert "gs://my-proj-testproject-rag" in run_call
            assert "--pipeline-name" in run_call
            assert "--local" not in run_call

    def test_vertex_ai_search_runs_connector_sync(self):
        mock_result = MagicMock(returncode=0)
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.data.cmd_data_ingestion.read_project_config",
                return_value=_rag_config("vertex_ai_search"),
            ),
            patch(
                "google.agents.cli.data.cmd_data_ingestion.require_project_id",
                return_value="auto-proj",
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["data-ingestion"])
            assert result.exit_code == 0, result.output

            # Only one call: connector sync (no uv sync, no upload)
            assert len(mock_run.call_args_list) == 1
            sync_call = mock_run.call_args_list[0]
            args = sync_call[0][0]
            assert any("start_connector_run.py" in arg for arg in args)
            assert "--project" in args
            assert "auto-proj" in args
            assert "--region" in args
            assert "--collection-id" in args
            assert sync_call[1].get("cwd") is None

    def test_missing_data_ingestion_dir_raises_error(self):
        with (
            patch(
                "google.agents.cli.data.cmd_data_ingestion.read_project_config",
                return_value=_rag_config("vertex_ai_vector_search"),
            ),
            patch("google.agents.cli.data.cmd_data_ingestion.Path") as mock_path,
            patch(
                "google.agents.cli.data.cmd_data_ingestion.require_project_id",
                return_value="test-proj",
            ),
        ):
            mock_path.return_value.is_dir.return_value = False
            runner = CliRunner()
            result = runner.invoke(main, ["data-ingestion"])
            assert result.exit_code != 0
            assert "data_ingestion/" in result.output
            assert "enhance" in result.output

    def test_no_datastore_type_raises_error(self):
        cfg = ProjectConfig(
            requires_data_ingestion=True,
            extra={
                "base_template": "agentic_rag",
                "create_params": {},
            },
        )
        with patch(
            "google.agents.cli.data.cmd_data_ingestion.read_project_config",
            return_value=cfg,
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["data-ingestion"])
            assert result.exit_code != 0
            assert "No datastore type configured" in result.output

    def test_non_rag_project_raises_error(self):
        cfg = ProjectConfig(extra={"base_template": "adk"})
        with patch(
            "google.agents.cli.data.cmd_data_ingestion.read_project_config",
            return_value=cfg,
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["data-ingestion"])
            assert result.exit_code != 0
            assert "RAG" in result.output

    def test_fails_when_project_unresolvable(self):
        with (
            patch(
                "google.agents.cli.data.cmd_data_ingestion.read_project_config",
                return_value=_rag_config("vertex_ai_vector_search"),
            ),
            patch(
                "google.agents.cli.data.cmd_data_ingestion.require_project_id",
                side_effect=click.ClickException("Could not determine GCP project ID."),
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["data-ingestion"])
            assert result.exit_code != 0
            assert "project" in result.output.lower()
