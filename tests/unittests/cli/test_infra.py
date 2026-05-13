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

"""Tests for agents infra single-project/cicd commands."""

from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from google.agents.cli.main import main


@pytest.fixture(autouse=True)
def setup_project(fs):
    fs.create_file(
        "pyproject.toml", contents="[project]\nname = 'test'\n[tool.agents-cli]\n"
    )
    fs.create_dir("deployment/terraform/single-project")


_SUBPROCESS_RUN = "google.agents.cli.infra._cicd_utils.subprocess.run"
_GET_TERRAFORM_PATH = "google.agents.cli.infra._cicd_utils.get_terraform_path"


def _invoke_single_project(*extra_args):
    """Helper to invoke ``infra single-project`` with mocked terraform."""
    mock_result = MagicMock(returncode=0, stdout="", stderr="")
    with (
        patch(_SUBPROCESS_RUN, return_value=mock_result) as mock_run,
        patch(_GET_TERRAFORM_PATH, return_value="terraform"),
        # Also imported directly in cmd_infra_single_project for the early
        # availability check.
        patch(
            "google.agents.cli.infra.cmd_infra_single_project.get_terraform_path",
            return_value="terraform",
        ),
    ):
        runner = CliRunner()
        result = runner.invoke(main, ["infra", "single-project", *extra_args])
        calls = [c[0][0] for c in mock_run.call_args_list]
    return result, calls


class TestInfraProjectCommand:
    def test_infra_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["infra", "--help"])
        assert result.exit_code == 0
        assert "single-project" in result.output
        assert "cicd" in result.output

    def test_infra_single_project_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["infra", "single-project", "--help"])
        assert result.exit_code == 0
        assert "single-project" in result.output.lower()

    def test_infra_project_calls_terraform(self):
        """Runs terraform init + apply in deployment/terraform/single-project/."""
        _result, calls = _invoke_single_project("--apply")
        # Should have terraform init and terraform apply calls
        assert any("terraform" in cmd and "init" in cmd for cmd in calls)
        assert any("terraform" in cmd and "apply" in cmd for cmd in calls)
        init_idx = next(
            i for i, c in enumerate(calls) if "terraform" in c and "init" in c
        )
        apply_idx = next(
            i for i, c in enumerate(calls) if "terraform" in c and "apply" in c
        )
        assert init_idx < apply_idx

    def test_infra_project_always_auto_approve(self):
        """terraform apply always runs with -auto-approve (never interactive)."""
        _result, calls = _invoke_single_project("--apply")
        assert any(
            "terraform" in cmd and "apply" in cmd and "-auto-approve" in cmd
            for cmd in calls
        )

    def test_infra_project_project_flag(self):
        """--project passes -var project_id=X to terraform apply."""
        _result, calls = _invoke_single_project("--apply", "--project", "my-proj")
        assert any(
            "terraform" in cmd
            and "apply" in cmd
            and "-var" in cmd
            and "project_id=my-proj" in cmd
            for cmd in calls
        )

    def test_infra_project_no_project_flag(self):
        """Without --project, no -var is passed to terraform apply."""
        _result, calls = _invoke_single_project("--apply")
        apply_calls = [cmd for cmd in calls if "terraform" in cmd and "apply" in cmd]
        assert len(apply_calls) > 0
        assert all("-var" not in cmd for cmd in apply_calls)

    def test_infra_project_default_runs_plan(self):
        """Default (no --apply) runs terraform plan, not apply."""
        result, calls = _invoke_single_project()
        assert any("terraform" in cmd and "plan" in cmd for cmd in calls)
        assert not any("terraform" in cmd and "apply" in cmd for cmd in calls)
        assert "To apply these changes, run:" in result.output
        assert "--apply" in result.output

    def test_infra_project_default_plan_includes_project_in_followup(self):
        """Plan follow-up command includes --project when it was passed."""
        result, _calls = _invoke_single_project("--project", "my-proj")
        assert "--apply" in result.output
        assert "--project my-proj" in result.output


class TestInfraCicdCommand:
    def test_infra_cicd_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["infra", "cicd", "--help"])
        assert result.exit_code == 0
        assert "CI/CD" in result.output
