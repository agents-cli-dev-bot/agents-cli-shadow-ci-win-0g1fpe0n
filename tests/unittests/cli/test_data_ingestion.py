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

from click.testing import CliRunner

from google.agents.cli._project import ProjectConfig
from google.agents.cli.main import main


def _rag_config(datastore_type="vertex_ai_vector_search"):
    """Create a ProjectConfig for a RAG project."""
    return ProjectConfig(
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

    def test_vector_search_syncs_and_runs_in_pipeline_dir(self):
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
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["data-ingestion"])
            assert result.exit_code == 0, result.output

            # First call: uv sync in pipeline dir
            sync_call = mock_run.call_args_list[0]
            assert sync_call[0][0] == ["uv", "sync"]
            assert sync_call[1]["cwd"] == "data_ingestion/data_ingestion_pipeline"

            # Second call: uv run python submit_pipeline.py in pipeline dir
            run_call = mock_run.call_args_list[1]
            assert run_call[0][0][:4] == ["uv", "run", "python", "submit_pipeline.py"]
            assert run_call[1]["cwd"] == "data_ingestion/data_ingestion_pipeline"

    def test_vector_search_passes_project_and_region(self):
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
        ):
            runner = CliRunner()
            result = runner.invoke(
                main, ["data-ingestion", "--project", "my-proj", "--region", "us-east1"]
            )
            assert result.exit_code == 0, result.output

            run_call = mock_run.call_args_list[1][0][0]
            assert "--project" in run_call
            assert "my-proj" in run_call
            assert "--region" in run_call
            assert "us-east1" in run_call

    def test_vertex_ai_search_syncs_and_runs_in_ingestion_dir(self):
        mock_result = MagicMock(returncode=0)
        mock_path = MagicMock()
        mock_path.return_value.is_dir.return_value = True
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.data.cmd_data_ingestion.read_project_config",
                return_value=_rag_config("vertex_ai_search"),
            ),
            patch("google.agents.cli.data.cmd_data_ingestion.Path", mock_path),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["data-ingestion"])
            assert result.exit_code == 0, result.output

            # First call: uv sync in data_ingestion dir
            sync_call = mock_run.call_args_list[0]
            assert sync_call[0][0] == ["uv", "sync"]
            assert sync_call[1]["cwd"] == "data_ingestion"

            # Second call: upload sample data in data_ingestion dir
            upload_call = mock_run.call_args_list[1]
            assert "upload_sample_data" in upload_call[0][0][-1]
            assert upload_call[1]["cwd"] == "data_ingestion"

            # Third call: connector sync runs from project root (no cwd)
            sync_connector_call = mock_run.call_args_list[2]
            assert any(
                "start_connector_run.py" in arg for arg in sync_connector_call[0][0]
            )
            assert sync_connector_call[1].get("cwd") is None

    def test_missing_data_ingestion_dir_raises_error(self):
        with (
            patch(
                "google.agents.cli.data.cmd_data_ingestion.read_project_config",
                return_value=_rag_config("vertex_ai_vector_search"),
            ),
            patch("google.agents.cli.data.cmd_data_ingestion.Path") as mock_path,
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
