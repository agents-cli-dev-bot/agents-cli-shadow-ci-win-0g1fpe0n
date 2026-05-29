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

"""Tests for the ``agents-cli eval run`` command (generate + grade alias)."""

from __future__ import annotations

from unittest.mock import patch

import click
import pytest
from click.testing import CliRunner

from google.agents.cli.main import main


@pytest.fixture
def mock_generate_grade(tmp_path):
    with (
        patch("google.agents.cli.eval.cmd_run.cmd_generate.callback") as mock_gen,
        patch("google.agents.cli.eval.cmd_run.cmd_grade.callback") as mock_grade,
        patch(
            "google.agents.cli.eval.cmd_run.find_project_root",
            return_value=tmp_path,
        ),
    ):
        yield mock_gen, mock_grade


class TestEvalRun:
    def test_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["eval", "run", "--help"])
        assert result.exit_code == 0
        assert "generate" in result.output
        assert "grade" in result.output

    def test_chains_generate_then_grade(self, mock_generate_grade):
        mock_gen, mock_grade = mock_generate_grade
        runner = CliRunner()
        result = runner.invoke(
            main,
            [
                "eval",
                "run",
                "--dataset",
                "cases.json",
                "--metrics",
                "final_response_quality",
            ],
        )
        assert result.exit_code == 0, result.output
        mock_gen.assert_called_once()
        mock_grade.assert_called_once()

    def test_passes_one_concrete_trace_file_to_both(self, mock_generate_grade):
        mock_gen, mock_grade = mock_generate_grade
        runner = CliRunner()
        runner.invoke(main, ["eval", "run", "--dataset", "cases.json"])
        gen_output = mock_gen.call_args.kwargs["output"]
        grade_traces = mock_grade.call_args.kwargs["traces_path"]
        assert gen_output is not None
        assert gen_output == grade_traces
        assert gen_output.endswith(".json")

    def test_forwards_grade_flags(self, mock_generate_grade):
        _, mock_grade = mock_generate_grade
        runner = CliRunner()
        runner.invoke(
            main,
            [
                "eval",
                "run",
                "--dataset",
                "cases.json",
                "--output",
                "my_results/",
                "--metrics",
                "m1,m2",
                "--config",
                "eval_config.yaml",
            ],
        )
        grade_kwargs = mock_grade.call_args.kwargs
        assert grade_kwargs["output_path"] == "my_results/"
        assert grade_kwargs["metrics_str"] == "m1,m2"
        assert grade_kwargs["config_path"] == "eval_config.yaml"

    def test_forwards_project_region_to_both(self, mock_generate_grade):
        mock_gen, mock_grade = mock_generate_grade
        runner = CliRunner()
        runner.invoke(
            main,
            [
                "eval",
                "run",
                "--dataset",
                "cases.json",
                "--project",
                "my-proj",
                "--region",
                "us-central1",
            ],
        )
        gen_kwargs = mock_gen.call_args.kwargs
        grade_kwargs = mock_grade.call_args.kwargs
        assert gen_kwargs["project"] == "my-proj"
        assert gen_kwargs["region"] == "us-central1"
        assert grade_kwargs["project"] == "my-proj"
        assert grade_kwargs["region"] == "us-central1"

    def test_generate_failure_short_circuits(self, mock_generate_grade):
        mock_gen, mock_grade = mock_generate_grade
        mock_gen.side_effect = click.ClickException("inference exploded")
        runner = CliRunner()
        result = runner.invoke(main, ["eval", "run", "--dataset", "cases.json"])
        assert result.exit_code != 0
        assert "inference exploded" in result.output
        mock_grade.assert_not_called()
