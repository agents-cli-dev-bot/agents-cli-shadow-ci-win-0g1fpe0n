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

"""Tests for agents eval optimize command."""

import json
import os
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from google.agents.cli._project import ProjectConfig
from google.agents.cli.main import main


@pytest.fixture(autouse=True)
def setup_project_root(fs):
    fs.create_file(
        "pyproject.toml",
        contents='[tool.agents-cli]\nproject_name = "test-project"\nagent_directory = "app"',
    )
    fs.create_dir("app")
    fs.create_file("app/__init__.py", contents="")
    fs.create_dir("tests/eval")
    fs.create_file(
        "tests/eval/eval_config.json",
        contents=json.dumps(
            {
                "user_simulator_config": {},
                "criteria": {"rubric_based_final_response_quality_v1": 1.0},
            }
        ),
    )


class TestOptimizeCommand:
    def test_optimize_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["eval", "optimize", "--help"])
        assert result.exit_code == 0
        assert "optimize" in result.output.lower()

    def test_optimize_missing_dataset(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        with (
            patch(
                "google.agents.cli._runner.subprocess.run",
                return_value=MagicMock(returncode=0),
            ),
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["eval", "optimize"])
            assert result.exit_code != 0
            assert "No dataset provided" in result.output

    def test_optimize_success(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        mock_result = MagicMock(returncode=0)
        dataset_path = "my_dataset.json"
        fs.create_file(dataset_path, contents=json.dumps({"eval_cases": []}))

        config_path = "combined_config.json"
        combined_config = {
            "eval_config": {
                "user_simulator_config": {},
                "criteria": {"my_test_metric": 1.0},
            },
            "train_dataset": dataset_path,
            "optimizer_config": {"max_metric_calls": 5},
        }
        fs.create_file(config_path, contents=json.dumps(combined_config))

        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
            patch("google.agents.cli.eval.cmd_optimize.os.remove"),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main,
                ["eval", "optimize", "--dataset", dataset_path, "--config", config_path],
            )

            assert result.exit_code == 0

            # Check if adk optimize was called
            assert mock_run.call_count == 2

            adk_call = mock_run.call_args_list[1][0][0]
            assert "adk" in adk_call
            assert "optimize" in adk_call
            adk_call[adk_call.index("--sampler_config_file_path") + 1]
            assert "--sampler_config_file_path" in adk_call
            assert "--optimizer_config_file_path" in adk_call

    def test_optimize_target_metric_no_config(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        mock_result = MagicMock(returncode=0)
        dataset_path = "my_dataset.json"
        fs.create_file(dataset_path, contents=json.dumps({"eval_cases": []}))

        # Remove default config if it exists in fake fs
        if fs.exists("tests/eval/eval_config.json"):
            os.remove("tests/eval/eval_config.json")

        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
            patch("google.agents.cli.eval.cmd_optimize.os.remove"),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main,
                [
                    "eval",
                    "optimize",
                    "--dataset",
                    dataset_path,
                    "--target-metric",
                    "my_metric",
                ],
            )

            assert result.exit_code == 0

            # Verify that the temporary sampler config contains temp evalset IDs
            adk_call = mock_run.call_args_list[1][0][0]
            sampler_config_path = adk_call[
                adk_call.index("--sampler_config_file_path") + 1
            ]

            with open(sampler_config_path, encoding="utf-8") as f:
                config = json.load(f)
                # The ID should be relative to the app directory and point to the hidden subdir
                assert config["train_eval_set"].startswith(".tmp/tmp_train_")

    def test_optimize_target_metric_preserves_config(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        mock_result = MagicMock(returncode=0)
        dataset_path = "my_dataset.json"
        fs.create_file(dataset_path, contents=json.dumps({"eval_cases": []}))

        # Setup eval_config.json with specific metric config
        eval_config = {
            "criteria": {
                "rubric_based_final_response_quality_v1": {
                    "threshold": 0.8,
                    "rubrics": [{"rubricId": "test"}],
                }
            }
        }
        if fs.exists("tests/eval/eval_config.json"):
            os.remove("tests/eval/eval_config.json")
        fs.create_file("tests/eval/eval_config.json", contents=json.dumps(eval_config))

        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
            patch("google.agents.cli.eval.cmd_optimize.os.remove"),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main,
                [
                    "eval",
                    "optimize",
                    "--dataset",
                    dataset_path,
                    "--target-metric",
                    "rubric_based_final_response_quality_v1",
                ],
            )

            assert result.exit_code == 0

            adk_call = mock_run.call_args_list[1][0][0]
            sampler_config_path = adk_call[
                adk_call.index("--sampler_config_file_path") + 1
            ]

            with open(sampler_config_path, encoding="utf-8") as f:
                config = json.load(f)
                # Verify that the config for the metric was preserved
                assert (
                    config["eval_config"]["criteria"][
                        "rubric_based_final_response_quality_v1"
                    ]["threshold"]
                    == 0.8
                )
                assert config["eval_config"]["criteria"][
                    "rubric_based_final_response_quality_v1"
                ]["rubrics"] == [{"rubricId": "test"}]

    def test_optimize_implicit_config_file(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        mock_result = MagicMock(returncode=0)

        # Setup tests/eval/optimization_config.json
        dataset_path = "my_dataset.json"
        fs.create_file(
            dataset_path, contents=json.dumps({"eval_cases": [{"eval_case_id": "case1"}]})
        )
        config_data = {
            "eval_config": {"criteria": {"test_metric": 0.5}},
            "train_dataset": dataset_path,
            "optimizer_config": {"max_metric_calls": 3},
        }
        fs.create_file(
            "tests/eval/optimization_config.json", contents=json.dumps(config_data)
        )

        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
            patch("google.agents.cli.eval.cmd_optimize.os.remove"),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["eval", "optimize"])

            assert result.exit_code == 0

            adk_call = mock_run.call_args_list[1][0][0]
            sampler_config_path = adk_call[
                adk_call.index("--sampler_config_file_path") + 1
            ]
            optimizer_config_path = adk_call[
                adk_call.index("--optimizer_config_file_path") + 1
            ]

            with open(sampler_config_path, encoding="utf-8") as f:
                s_cfg = json.load(f)
                assert s_cfg["eval_config"]["criteria"]["test_metric"] == 0.5

            with open(optimizer_config_path, encoding="utf-8") as f:
                o_cfg = json.load(f)
                assert o_cfg["max_metric_calls"] == 3

    def test_optimize_fallback_to_eval_config(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        mock_result = MagicMock(returncode=0)

        # Create an optimization_config.json WITHOUT an eval_config defined
        dataset_path = "my_dataset.json"
        fs.create_file(
            dataset_path, contents=json.dumps({"eval_cases": [{"eval_case_id": "case1"}]})
        )
        config_data = {
            "train_dataset": dataset_path,
            "optimizer_config": {"max_metric_calls": 3},
        }
        fs.create_file(
            "tests/eval/optimization_config.json", contents=json.dumps(config_data)
        )

        eval_config_data = {"criteria": {"metric_from_eval_config": 1.0}}
        if fs.exists("tests/eval/eval_config.json"):
            os.remove("tests/eval/eval_config.json")
        fs.create_file(
            "tests/eval/eval_config.json", contents=json.dumps(eval_config_data)
        )

        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
            patch("google.agents.cli.eval.cmd_optimize.os.remove"),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["eval", "optimize"])

            assert result.exit_code == 0

            adk_call = mock_run.call_args_list[1][0][0]
            sampler_config_path = adk_call[
                adk_call.index("--sampler_config_file_path") + 1
            ]

            with open(sampler_config_path, encoding="utf-8") as f:
                s_cfg = json.load(f)
                assert s_cfg["eval_config"]["criteria"]["metric_from_eval_config"] == 1.0

    def test_optimize_target_metric_failure_when_none(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        mock_result = MagicMock(returncode=0)

        # Create optimization config WITH dataset but WITHOUT eval_config
        dataset_path = "my_dataset.json"
        fs.create_file(
            dataset_path, contents=json.dumps({"eval_cases": [{"eval_case_id": "case1"}]})
        )
        config_data = {"train_dataset": dataset_path}
        fs.create_file(
            "tests/eval/optimization_config.json", contents=json.dumps(config_data)
        )

        # Delete the implicitly read tests/eval/eval_config.json
        if fs.exists("tests/eval/eval_config.json"):
            os.remove("tests/eval/eval_config.json")

        with (
            patch("google.agents.cli._runner.subprocess.run", return_value=mock_result),
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
            patch("google.agents.cli.eval.cmd_optimize.os.remove"),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["eval", "optimize"])

            assert result.exit_code != 0
            assert "No target metric provided" in result.output

    def test_optimize_dataset_override_cli(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        mock_result = MagicMock(returncode=0)

        # Config provides one train_dataset
        dataset_config_path = "config_dataset.json"
        fs.create_file(
            dataset_config_path,
            contents=json.dumps({"eval_cases": [{"eval_case_id": "case_from_config"}]}),
        )
        config_data = {"train_dataset": dataset_config_path}
        config_path = "my_config.json"
        fs.create_file(config_path, contents=json.dumps(config_data))

        # CLI flag provides another train_dataset overriding
        dataset_cli_path = "override_dataset.json"
        dataset_cli_data = {"eval_cases": [{"eval_case_id": "case_from_cli"}]}
        fs.create_file(dataset_cli_path, contents=json.dumps(dataset_cli_data))

        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
            patch("google.agents.cli.eval.cmd_optimize.os.remove"),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main,
                [
                    "eval",
                    "optimize",
                    "--config",
                    config_path,
                    "--dataset",
                    dataset_cli_path,
                ],
            )

            assert result.exit_code == 0

            adk_call = mock_run.call_args_list[1][0][0]
            sampler_config_path = adk_call[
                adk_call.index("--sampler_config_file_path") + 1
            ]

            with open(sampler_config_path, encoding="utf-8") as f:
                s_cfg = json.load(f)
                # Should parse override_dataset.json and save to temporary ID file
                train_evalset_path = os.path.join(
                    cfg.agent_directory, s_cfg["train_eval_set"] + ".evalset.json"
                )

                with open(train_evalset_path, encoding="utf-8") as tf:
                    saved_evalset = json.load(tf)
                    assert saved_evalset["eval_cases"][0]["eval_id"] == "case_from_cli"

    def test_optimize_explicit_validation_dataset(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        mock_result = MagicMock(returncode=0)

        train_dataset_path = "train_dataset.json"
        val_dataset_path = "val_dataset.json"
        fs.create_file(
            train_dataset_path,
            contents=json.dumps({"eval_cases": [{"eval_case_id": "train_case"}]}),
        )
        fs.create_file(
            val_dataset_path,
            contents=json.dumps({"eval_cases": [{"eval_case_id": "validation_case"}]}),
        )
        config_data = {
            "train_dataset": train_dataset_path,
            "validation_dataset": val_dataset_path,
        }
        config_path = "my_config.json"
        fs.create_file(config_path, contents=json.dumps(config_data))

        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
            patch("google.agents.cli.eval.cmd_optimize.os.remove"),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["eval", "optimize", "--config", config_path])

            assert result.exit_code == 0

            adk_call = mock_run.call_args_list[1][0][0]
            sampler_config_path = adk_call[
                adk_call.index("--sampler_config_file_path") + 1
            ]

            with open(sampler_config_path, encoding="utf-8") as f:
                s_cfg = json.load(f)
                train_evalset_path = os.path.join(
                    cfg.agent_directory, s_cfg["train_eval_set"] + ".evalset.json"
                )
                validation_evalset_path = os.path.join(
                    cfg.agent_directory, s_cfg["validation_eval_set"] + ".evalset.json"
                )

                with open(train_evalset_path, encoding="utf-8") as tf:
                    assert json.load(tf)["eval_cases"][0]["eval_id"] == "train_case"
                with open(validation_evalset_path, encoding="utf-8") as vf:
                    assert json.load(vf)["eval_cases"][0]["eval_id"] == "validation_case"

    def test_optimize_log_level_and_detailed_results_from_config(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        mock_result = MagicMock(returncode=0)
        dataset_path = "my_dataset.json"
        fs.create_file(dataset_path, contents=json.dumps({"eval_cases": []}))

        config_path = "my_config.json"
        config_data = {
            "train_dataset": dataset_path,
            "log_level": "ERROR",
            "print_detailed_results": True,
        }
        fs.create_file(config_path, contents=json.dumps(config_data))

        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
            patch("google.agents.cli.eval.cmd_optimize.os.remove"),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main,
                [
                    "eval",
                    "optimize",
                    "--dataset",
                    dataset_path,
                    "--config",
                    config_path,
                ],
            )

            assert result.exit_code == 0

            adk_call = mock_run.call_args_list[1][0][0]
            assert "--log_level" in adk_call
            assert adk_call[adk_call.index("--log_level") + 1] == "ERROR"
            assert "--print_detailed_results" in adk_call

    def test_optimize_log_level_and_detailed_results_defaults(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        mock_result = MagicMock(returncode=0)
        dataset_path = "my_dataset.json"
        fs.create_file(dataset_path, contents=json.dumps({"eval_cases": []}))

        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
            patch("google.agents.cli.eval.cmd_optimize.os.remove"),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main,
                [
                    "eval",
                    "optimize",
                    "--dataset",
                    dataset_path,
                ],
            )

            assert result.exit_code == 0

            adk_call = mock_run.call_args_list[1][0][0]
            assert "--log_level" in adk_call
            assert adk_call[adk_call.index("--log_level") + 1] == "WARNING"
            assert "--print_detailed_results" not in adk_call

    def test_optimize_dataset_paths_from_config(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        mock_result = MagicMock(returncode=0)

        # Create physical JSON dataset files referenced by path
        train_json_path = "datasets/train.json"
        validation_json_path = "datasets/validation.json"
        fs.create_file(
            train_json_path,
            contents=json.dumps({"eval_cases": [{"eval_case_id": "train_case_path"}]}),
        )
        fs.create_file(
            validation_json_path,
            contents=json.dumps({"eval_cases": [{"eval_case_id": "val_case_path"}]}),
        )

        config_path = "config_with_paths.json"
        config_data = {
            "train_dataset": train_json_path,
            "validation_dataset": validation_json_path,
        }
        fs.create_file(config_path, contents=json.dumps(config_data))

        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
            patch("google.agents.cli.eval.cmd_optimize.os.remove"),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["eval", "optimize", "--config", config_path])

            assert result.exit_code == 0

            adk_call = mock_run.call_args_list[1][0][0]
            sampler_config_path = adk_call[
                adk_call.index("--sampler_config_file_path") + 1
            ]

            with open(sampler_config_path, encoding="utf-8") as f:
                s_cfg = json.load(f)
                train_evalset_path = os.path.join(
                    cfg.agent_directory, s_cfg["train_eval_set"] + ".evalset.json"
                )
                validation_evalset_path = os.path.join(
                    cfg.agent_directory, s_cfg["validation_eval_set"] + ".evalset.json"
                )

                with open(train_evalset_path, encoding="utf-8") as tf:
                    assert json.load(tf)["eval_cases"][0]["eval_id"] == "train_case_path"
                with open(validation_evalset_path, encoding="utf-8") as vf:
                    assert json.load(vf)["eval_cases"][0]["eval_id"] == "val_case_path"

    def test_optimize_inline_dataset_failure(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        mock_result = MagicMock(returncode=0)

        config_path = "my_config.json"
        config_data = {
            "train_dataset": {"eval_cases": []},
        }
        fs.create_file(config_path, contents=json.dumps(config_data))

        with (
            patch("google.agents.cli._runner.subprocess.run", return_value=mock_result),
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
            patch("google.agents.cli.eval.cmd_optimize.os.remove"),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["eval", "optimize", "--config", config_path])

            assert result.exit_code != 0
            assert "TypeError" in result.output

    def test_optimize_already_adk_format(self, fs):
        cfg = ProjectConfig(project_name="test-project", agent_directory="app")
        mock_result = MagicMock(returncode=0)

        # Create a dataset already in ADK format
        dataset_path = "adk_dataset.json"
        adk_data = {
            "eval_set_id": "original_id",
            "name": "Original Name",
            "eval_cases": [
                {
                    "eval_id": "case1",
                    "conversation": [{"user_content": {"parts": [{"text": "Hello"}]}}],
                    "session_input": {
                        "app_name": "app",
                        "user_id": "eval_user",
                        "state": {},
                    },
                }
            ],
        }
        fs.create_file(dataset_path, contents=json.dumps(adk_data))

        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.eval.cmd_optimize.read_project_config",
                return_value=cfg,
            ),
            patch("google.agents.cli.eval.cmd_optimize.require_agent_directory"),
            patch("google.agents.cli.eval.cmd_optimize.os.remove"),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["eval", "optimize", "--dataset", dataset_path])

            assert result.exit_code == 0

            adk_call = mock_run.call_args_list[1][0][0]
            sampler_config_path = adk_call[
                adk_call.index("--sampler_config_file_path") + 1
            ]

            with open(sampler_config_path, encoding="utf-8") as f:
                s_cfg = json.load(f)
                train_evalset_path = os.path.join(
                    cfg.agent_directory, s_cfg["train_eval_set"] + ".evalset.json"
                )

                with open(train_evalset_path, encoding="utf-8") as tf:
                    saved_evalset = json.load(tf)
                    # Should be identical to adk_data except eval_set_id
                    assert saved_evalset["name"] == "Original Name"
                    assert saved_evalset["eval_cases"][0]["eval_id"] == "case1"
                    assert saved_evalset["eval_cases"][0]["conversation"] == [
                        {"user_content": {"parts": [{"text": "Hello"}]}}
                    ]
                    assert (
                        s_cfg["train_eval_set"] == f".tmp/{saved_evalset['eval_set_id']}"
                    )
