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

"""Tests for agents infra dev/prod commands."""

from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from google.agents.cli.main import main


class TestInfraDevCommand:
    def test_infra_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["infra", "--help"])
        assert result.exit_code == 0
        assert "dev" in result.output
        assert "prod" in result.output

    def test_infra_dev_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["infra", "dev", "--help"])
        assert result.exit_code == 0
        assert "optional" in result.output.lower()

    def test_infra_dev_calls_terraform(self, tmp_path):
        """Runs terraform init + apply in deployment/terraform/dev/."""
        import os

        # Create required project structure
        (tmp_path / "pyproject.toml").write_text("[project]\nname = 'test'\n")
        (tmp_path / "deployment" / "terraform" / "dev").mkdir(parents=True)
        mock_result = MagicMock(returncode=0)
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch("google.agents.cli.infra.cmd_infra.require_tool"),
        ):
            old_cwd = os.getcwd()
            os.chdir(tmp_path)
            try:
                runner = CliRunner()
                runner.invoke(main, ["infra", "dev"])
                # Should have two calls: terraform init, terraform apply
                assert mock_run.call_count == 2
                calls = [c[0][0] for c in mock_run.call_args_list]
                assert any(
                    "terraform" in cmd
                    and "-chdir=deployment/terraform/dev" in cmd
                    and "init" in cmd
                    for cmd in calls
                )
                assert any("terraform" in cmd and "apply" in cmd for cmd in calls)
                init_idx = next(
                    i for i, c in enumerate(calls) if "terraform" in c and "init" in c
                )
                apply_idx = next(
                    i for i, c in enumerate(calls) if "terraform" in c and "apply" in c
                )
                assert init_idx < apply_idx
            finally:
                os.chdir(old_cwd)

    def test_infra_dev_auto_approve(self, tmp_path):
        """--auto-approve passes -auto-approve to terraform apply."""
        import os

        (tmp_path / "pyproject.toml").write_text("[project]\nname = 'test'\n")
        (tmp_path / "deployment" / "terraform" / "dev").mkdir(parents=True)
        mock_result = MagicMock(returncode=0)
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch("google.agents.cli.infra.cmd_infra.require_tool"),
        ):
            old_cwd = os.getcwd()
            os.chdir(tmp_path)
            try:
                runner = CliRunner()
                runner.invoke(main, ["infra", "dev", "--auto-approve"])
                calls = [c[0][0] for c in mock_run.call_args_list]
                assert any(
                    "terraform" in cmd and "apply" in cmd and "-auto-approve" in cmd
                    for cmd in calls
                )
            finally:
                os.chdir(old_cwd)

    def test_infra_dev_project_flag(self, tmp_path):
        """--project passes -var dev_project_id=X to terraform apply."""
        import os

        (tmp_path / "pyproject.toml").write_text("[project]\nname = 'test'\n")
        (tmp_path / "deployment" / "terraform" / "dev").mkdir(parents=True)
        mock_result = MagicMock(returncode=0)
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch("google.agents.cli.infra.cmd_infra.require_tool"),
        ):
            old_cwd = os.getcwd()
            os.chdir(tmp_path)
            try:
                runner = CliRunner()
                runner.invoke(main, ["infra", "dev", "--project", "my-proj"])
                calls = [c[0][0] for c in mock_run.call_args_list]
                assert any(
                    "terraform" in cmd
                    and "apply" in cmd
                    and "-var" in cmd
                    and "dev_project_id=my-proj" in cmd
                    for cmd in calls
                )
            finally:
                os.chdir(old_cwd)

    def test_infra_dev_no_project_flag(self, tmp_path):
        """Without --project, no -var is passed to terraform apply."""
        import os

        (tmp_path / "pyproject.toml").write_text("[project]\nname = 'test'\n")
        (tmp_path / "deployment" / "terraform" / "dev").mkdir(parents=True)
        mock_result = MagicMock(returncode=0)
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch("google.agents.cli.infra.cmd_infra.require_tool"),
        ):
            old_cwd = os.getcwd()
            os.chdir(tmp_path)
            try:
                runner = CliRunner()
                runner.invoke(main, ["infra", "dev"])
                calls = [c[0][0] for c in mock_run.call_args_list]
                apply_calls = [
                    cmd for cmd in calls if "terraform" in cmd and "apply" in cmd
                ]
                assert len(apply_calls) > 0
                assert all("-var" not in cmd for cmd in apply_calls)
            finally:
                os.chdir(old_cwd)


class TestInfraProdCommand:
    def test_infra_prod_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["infra", "prod", "--help"])
        assert result.exit_code == 0
        assert "CI/CD" in result.output


class TestLegacyCicdCommand:
    def test_cicd_shows_migration_message(self):
        runner = CliRunner()
        result = runner.invoke(main, ["cicd"])
        assert result.exit_code == 1
        assert "agents-cli infra prod" in result.output

    def test_cicd_setup_still_works(self):
        """Legacy cicd setup still works for backwards compatibility."""
        runner = CliRunner()
        result = runner.invoke(main, ["cicd", "setup", "--help"])
        assert result.exit_code == 0
