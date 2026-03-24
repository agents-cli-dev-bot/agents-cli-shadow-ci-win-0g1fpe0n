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

"""Tests for agents eval/compare commands."""

import json
from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from google.agents.cli._project import ProjectConfig
from google.agents.cli.eval.cmd_compare import _diff
from google.agents.cli.main import main


class TestEvalCommand:
    def test_eval_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["eval", "--help"])
        assert result.exit_code == 0
        assert "evaluation" in result.output.lower()

    def test_eval_with_evalset(self):
        cfg = ProjectConfig(agent_directory="app")
        mock_result = MagicMock(returncode=0)
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.eval.cmd_eval.read_project_config", return_value=cfg
            ),
            patch("google.agents.cli.eval.cmd_eval.require_project_root"),
            patch("google.agents.cli.eval.cmd_eval.require_agent_directory"),
        ):
            runner = CliRunner()
            runner.invoke(main, ["eval", "--evalset", "my_evalset.json"])
            call_args = mock_run.call_args[0][0]
            assert "adk" in call_args
            assert "eval" in call_args
            assert "my_evalset.json" in call_args

    def test_eval_requires_evalset_or_all(self):
        """Eval without --evalset or --all should fail."""
        cfg = ProjectConfig(agent_directory="app")
        with (
            patch(
                "google.agents.cli.eval.cmd_eval.read_project_config", return_value=cfg
            ),
            patch("google.agents.cli.eval.cmd_eval.require_project_root"),
            patch("google.agents.cli.eval.cmd_eval.require_agent_directory"),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["eval"])
            assert result.exit_code != 0

    def test_eval_all_globs_evalsets(self):
        cfg = ProjectConfig(agent_directory="app")
        mock_result = MagicMock(returncode=0)
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.eval.cmd_eval.read_project_config", return_value=cfg
            ),
            patch("google.agents.cli.eval.cmd_eval.require_project_root"),
            patch("google.agents.cli.eval.cmd_eval.require_agent_directory"),
            patch(
                "google.agents.cli.eval.cmd_eval.globmod.glob",
                return_value=["tests/eval/evalsets/a.evalset.json"],
            ),
        ):
            runner = CliRunner()
            runner.invoke(main, ["eval", "--all"])
            call_args = mock_run.call_args[0][0]
            assert "adk" in call_args
            assert "eval" in call_args


class TestCompareCommand:
    def test_compare_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["compare", "--help"])
        assert result.exit_code == 0
        assert "Compare" in result.output

    def test_compare_produces_diff(self, tmp_path):
        base_file = tmp_path / "base.json"
        cand_file = tmp_path / "cand.json"

        base_file.write_text(json.dumps({"score": 0.8, "metric": "ok"}))
        cand_file.write_text(json.dumps({"score": 0.9, "metric": "ok"}))

        runner = CliRunner()
        result = runner.invoke(main, ["compare", str(base_file), str(cand_file)])
        assert result.exit_code == 0
        data = json.loads(result.output.strip())
        assert "differences" in data
        assert "score" in data["differences"]
        assert "metric" in data.get("unchanged_keys", [])

    def test_compare_identical_files(self, tmp_path):
        base_file = tmp_path / "base.json"
        cand_file = tmp_path / "cand.json"

        content = json.dumps({"score": 0.8})
        base_file.write_text(content)
        cand_file.write_text(content)

        runner = CliRunner()
        result = runner.invoke(main, ["compare", str(base_file), str(cand_file)])
        assert result.exit_code == 0
        data = json.loads(result.output.strip())
        assert data["differences"] == {}


class TestDiffFunction:
    """Tests for the _diff() recursive diff function."""

    def test_numeric_delta(self):
        result = _diff({"score": 0.85}, {"score": 0.92})
        diff = result["differences"]["score"]
        assert diff["baseline"] == 0.85
        assert diff["candidate"] == 0.92
        assert diff["delta"].startswith("+")

    def test_negative_delta(self):
        result = _diff({"score": 0.9}, {"score": 0.8})
        diff = result["differences"]["score"]
        assert diff["delta"].startswith("-")

    def test_recursive_nested_dict(self):
        base = {"metrics": {"accuracy": 0.8, "recall": 0.7}}
        cand = {"metrics": {"accuracy": 0.9, "recall": 0.7}}
        result = _diff(base, cand)
        assert "metrics.accuracy" in result["differences"]
        assert "metrics.recall" not in result["differences"]

    def test_deeply_nested_diff(self):
        base = {"a": {"b": {"c": 1}}}
        cand = {"a": {"b": {"c": 2}}}
        result = _diff(base, cand)
        assert "a.b.c" in result["differences"]

    def test_unchanged_keys(self):
        result = _diff({"a": 1, "b": 2}, {"a": 1, "b": 3})
        assert "a" in result["unchanged_keys"]
        assert "b" in result["changed_keys"]
