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

"""Tests for setup-cicd command."""

import json
import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, mock_open, patch

import click
import pytest
from click.testing import CliRunner

from google.agents.cli.infra._cicd_utils import ProjectConfig
from google.agents.cli.infra.cmd_cicd import (
    check_gh_cli_installed,
    display_intro_message,
    prompt_for_repository_details,
    setup_cicd,
    setup_git_repository,
    update_build_triggers,
)


@pytest.fixture
def mock_cwd() -> MagicMock:
    """Mock for current working directory"""
    with patch("pathlib.Path.cwd") as mock:
        mock.return_value = Path("/mock/cwd")
        yield mock


@pytest.fixture
def mock_verify_credentials_and_vertex() -> MagicMock:
    """Mock credentials verification"""
    with patch("google.agents.cli.infra.cmd_cicd.verify_credentials_and_vertex") as mock:
        mock.return_value = {"account": "test@example.com", "project": "test-project"}
        yield mock


@pytest.fixture
def mock_terraform_files() -> None:
    """Mock terraform file operations"""
    with (
        patch("pathlib.Path.exists") as mock_exists,
        patch("pathlib.Path.glob") as mock_glob,
        patch("builtins.open", mock_open()),
        patch("shutil.copy2"),
    ):
        mock_exists.return_value = True
        mock_glob.return_value = [Path("mock_file.tf")]
        yield


@pytest.fixture
def mock_path() -> MagicMock:
    """Mock Path operations"""
    with patch("pathlib.Path") as mock:
        mock_path = MagicMock()
        mock_path.exists.return_value = True
        mock_path.is_dir.return_value = True
        mock_path.open = MagicMock()
        mock.return_value = mock_path
        yield mock


@pytest.fixture
def mock_template_files() -> None:
    """Mock template files existence and copying"""
    with (
        patch("pathlib.Path.exists") as mock_exists,
        patch("pathlib.Path.is_file") as mock_is_file,
        patch("pathlib.Path.open", mock_open()),
        patch("shutil.copy2"),
        patch("pathlib.Path.parent", return_value=Path("/mock/parent")),
        patch("pathlib.Path.glob", return_value=[Path("mock_file.tf")]),
    ):
        mock_exists.return_value = True
        mock_is_file.return_value = True
        yield


@pytest.fixture
def tmp_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Provide a temporary directory path"""
    return tmp_path_factory.mktemp("test")


@pytest.fixture
def mock_tempfile(tmp_path: Path) -> MagicMock:
    """Mock tempfile for testing"""
    with patch("tempfile.NamedTemporaryFile") as mock:
        temp_file = tmp_path / "temp_file"
        mock.return_value.__enter__.return_value.name = str(temp_file)
        yield mock


@pytest.fixture
def mock_console() -> MagicMock:
    """Mock console output"""
    with patch("google.agents.cli.infra.cmd_cicd.console") as mock:
        yield mock


@pytest.fixture
def mock_run_command() -> MagicMock:
    """Mock command execution"""
    with patch("google.agents.cli.infra.cmd_cicd.run_command") as mock:
        # Mock GitHub username query
        mock.return_value = MagicMock(stdout="test-user", returncode=0)
        yield mock


@pytest.fixture
def mock_setup_terraform_backend() -> MagicMock:
    """Mock Terraform backend setup"""
    with patch("google.agents.cli.infra.cmd_cicd.setup_terraform_backend") as mock:
        yield mock


@pytest.fixture
def mock_create_github_connection() -> MagicMock:
    """Mock GitHub connection creation"""
    with patch("google.agents.cli.infra.cmd_cicd.create_github_connection") as mock:
        yield mock


@pytest.fixture(autouse=True)
def mock_tool_paths():
    """Mock tool paths to avoid system checks failing tests."""
    with (
        patch("google.agents.cli.infra.cmd_cicd.get_gh_path", return_value="gh"),
        patch(
            "google.agents.cli.infra.cmd_cicd.get_terraform_path",
            return_value="terraform",
        ),
        patch("google.agents.cli.infra.cmd_cicd.get_git_path", return_value="git"),
        patch("google.agents.cli.infra.cmd_cicd.get_gcloud_path", return_value="gcloud"),
        patch("google.agents.cli.infra._cicd_utils.get_gh_path", return_value="gh"),
        patch(
            "google.agents.cli.infra._cicd_utils.get_terraform_path",
            return_value="terraform",
        ),
        patch(
            "google.agents.cli.infra._cicd_utils.get_gcloud_path", return_value="gcloud"
        ),
    ):
        yield


class TestSetupCICD:
    """Test class for setup-cicd command"""

    def test_display_intro_message(self, mock_console: MagicMock) -> None:
        """Test intro message display"""
        display_intro_message()
        mock_console.print.assert_any_call("\n📋 About this command:", style="bold blue")

    def test_setup_git_repository(
        self, mock_run_command: MagicMock, mock_console: MagicMock
    ) -> None:
        """Test Git repository setup"""
        config = ProjectConfig(
            staging_project_id="test-staging",
            prod_project_id="test-prod",
            cicd_project_id="test-cicd",
            agent="test-agent",
            deployment_target="cloud-run",
            repository_name="test-repo",
            repository_owner="test-owner",
            dev_project_id="test-dev",
        )

        # Test when .git doesn't exist
        with patch("pathlib.Path.exists") as mock_exists:
            mock_exists.return_value = False

            # Configure mock_run_command behavior
            mock_run_command.side_effect = [
                MagicMock(returncode=0),  # git init
                subprocess.CalledProcessError(
                    1, ["git", "remote", "get-url"]
                ),  # git remote get-url fails
                MagicMock(returncode=0),  # git remote add
            ]

            github_username = setup_git_repository(config)

            assert github_username == "test-owner"

            # Verify git init was called
            mock_run_command.assert_any_call(["git", "init", "-b", "main"])

            # Verify remote was added
            mock_run_command.assert_any_call(
                [
                    "git",
                    "remote",
                    "add",
                    "origin",
                    "https://github.com/test-owner/test-repo.git",
                ],
                capture_output=True,
                check=True,
            )

        # Test when .git exists and remote is configured
        with patch("pathlib.Path.exists") as mock_exists:
            mock_exists.return_value = True

            mock_run_command.reset_mock()
            mock_run_command.side_effect = [
                MagicMock(returncode=0),  # git remote get-url succeeds
            ]

            github_username = setup_git_repository(config)

            assert github_username == "test-owner"

            # Verify git init was not called
            assert not any(
                "git init" in str(call) for call in mock_run_command.call_args_list
            )

            # Verify remote was not added
            assert not any(
                "git remote add" in str(call) for call in mock_run_command.call_args_list
            )

    def test_update_build_triggers(self, tmp_path: Path) -> None:
        """Test build triggers configuration update"""
        # Create a temporary directory structure
        tf_dir = tmp_path / "deployment" / "terraform"
        tf_dir.mkdir(parents=True)

        # Create test build_triggers.tf with initial content
        build_triggers_path = tf_dir / "build_triggers.tf"
        initial_content = """
        depends_on = [resource.google_project_service.cicd_services, resource.google_project_service.deploy_project_services]
        repository = "projects/${var.cicd_runner_project_id}/locations/${var.region}/connections/${var.host_connection_name}/repositories/${var.repository_name}"
        """
        build_triggers_path.write_text(initial_content)

        # Run the function
        update_build_triggers(tf_dir)

        # Read the modified content
        modified_content = build_triggers_path.read_text()

        # Verify the changes
        assert "google_cloudbuildv2_repository.repo" in modified_content
        assert (
            "depends_on = [resource.google_project_service.cicd_services, resource.google_project_service.deploy_project_services, google_cloudbuildv2_repository.repo]"
            in modified_content
        )

    def test_setup_cicd_basic(
        self,
        mock_cwd: MagicMock,
        mock_console: MagicMock,
        mock_run_command: MagicMock,
        mock_setup_terraform_backend: MagicMock,
        mock_create_github_connection: MagicMock,
        mock_template_files: None,
    ) -> None:
        """Test basic setup with minimal required arguments"""
        runner = CliRunner()

        # Set up mock responses for different command calls
        def run_command_side_effect(*args: Any, **kwargs: Any) -> MagicMock:
            command = args[0]
            mock_response = MagicMock()

            print(f"\nMocked command: {command}")

            # Mock gcloud services list
            if "gcloud" in command and "services" in command and "list" in command:
                mock_response.stdout = "[]"
                mock_response.returncode = 0
                print("Mocking gcloud services list")
            # Mock GitHub auth status with scopes
            elif "gh" in command and "auth" in command and "status" in command:
                mock_response.stdout = "- Token scopes: 'repo', 'workflow'\n"
                mock_response.returncode = 0
                print("Mocking GitHub auth status")
            # Mock GitHub username API call
            elif "gh" in command and "api" in command and "user" in command:
                mock_response.stdout = "test-user"
                mock_response.returncode = 0
                print("Mocking GitHub username API call")
            # Mock git remote get-url
            elif "git" in command and "remote" in command and "get-url" in command:
                mock_response.stdout = "git@github.com:test-user/test-repo.git"
                mock_response.returncode = 0
                print("Mocking git remote get-url")
            # Mock terraform commands
            elif "terraform" in command:
                mock_response.stdout = ""
                mock_response.returncode = 0
                print("Mocking terraform command")
            # Mock repository view command
            elif "gh" in command and "repo" in command and "view" in command:
                mock_response.stdout = '{"isEmpty": true}'
                mock_response.returncode = 0
                print("Mocking repository view command")
            # Mock gcloud storage commands
            elif "gcloud" in command and "storage" in command:
                mock_response.stdout = ""
                mock_response.returncode = 0
                print("Mocking gcloud storage command")
            # Mock git init
            elif "git" in command and "init" in command:
                mock_response.stdout = ""
                mock_response.returncode = 0
                print("Mocking git init")
            # Mock gcloud builds commands
            elif "gcloud" in command and "builds" in command:
                mock_response.stdout = json.dumps(
                    {
                        "installationState": {"stage": "COMPLETE"},
                        "githubConfig": {
                            "authorizerCredential": {
                                "oauthTokenSecretVersion": "projects/test-project/secrets/oauth-token/versions/1"
                            },
                            "appInstallationId": "test-installation-id",
                        },
                    }
                )
                mock_response.returncode = 0
                print("Mocking gcloud builds command")
            # Mock gcloud projects commands
            elif "gcloud" in command and "projects" in command:
                mock_response.stdout = "123456789"  # Mock project number
                mock_response.returncode = 0
                print("Mocking gcloud projects command")
            # Default response for any other command
            else:
                mock_response.stdout = ""
                mock_response.returncode = 0
                print(f"Default mock for command: {command}")

            return mock_response

        mock_run_command.side_effect = run_command_side_effect
        mock_create_github_connection.return_value = (
            "oauth-token",
            "test-installation-id",
        )

        # Mock required dependencies
        with (
            patch("google.agents.cli.infra.cmd_cicd.chdir_project_root"),
            patch("pathlib.Path.exists", return_value=True),
            patch("shutil.copy2"),
            patch("builtins.open", mock_open()),
            patch("google.agents.cli.infra._cicd_utils.require_apis_enabled"),
            patch(
                "google.agents.cli.infra._cicd_utils.run_command",
                side_effect=run_command_side_effect,
            ),
            patch(
                "click.prompt",
                side_effect=[
                    "test-repo",  # Repository name
                    "test-user",  # Repository owner
                ],
            ),
            patch("click.confirm", return_value=True),
            patch("pathlib.Path.glob") as mock_glob,
            patch(
                "google.agents.cli.scaffold.utils.gcp.verify_credentials_and_vertex",
                return_value={"account": "test@example.com", "project": "test-project"},
            ),
        ):
            mock_glob.return_value = [Path("mock.tf")]

            print("\nInvoking setup_cicd command...")
            result = runner.invoke(
                setup_cicd,
                [
                    "--staging-project",
                    "test-staging",
                    "--prod-project",
                    "test-prod",
                    "--cicd-project",
                    "test-cicd",
                    "--interactive",
                ],
            )

            if result.exception:
                print(f"Exception: {result.exception}")
                print(f"Output: {result.output}")
                print(f"\nCommand exit code: {result.exit_code}")

            assert result.exit_code == 0
            mock_setup_terraform_backend.assert_called()

    def test_setup_cicd_invalid_working_directory(self, mock_cwd: MagicMock) -> None:
        """Test setup fails when not in project root"""
        runner = CliRunner()

        with patch(
            "google.agents.cli.infra.cmd_cicd.chdir_project_root",
            side_effect=click.ClickException("No pyproject.toml found"),
        ):
            result = runner.invoke(
                setup_cicd,
                [
                    "--staging-project",
                    "test-staging",
                    "--prod-project",
                    "test-prod",
                    "--cicd-project",
                    "test-cicd",
                    "--create",
                    "--repository-name",
                    "test-repo",
                ],
            )

        assert result.exit_code != 0
        assert "No pyproject.toml found" in result.output

    def test_setup_cicd_interactive_prompt_for_missing_args(
        self, mock_cwd: MagicMock
    ) -> None:
        """Test setup prompts for missing required arguments interactively"""
        runner = CliRunner()

        with (
            patch("google.agents.cli.infra.cmd_cicd.chdir_project_root"),
            patch("pathlib.Path.exists", return_value=True),
            patch(
                "google.agents.cli.infra._cicd_utils.run_command",
                side_effect=subprocess.CalledProcessError(1, "gcloud"),
            ),
        ):
            # Simulate user entering "test-prod" when prompted
            result = runner.invoke(
                setup_cicd,
                [
                    "--staging-project",
                    "test-staging",  # Missing prod project, should prompt for it
                    "--interactive",
                ],
                input="test-prod\n",  # Simulate user input for prod project
            )

        assert "Enter your production project ID" in result.output

    def test_setup_cicd_with_github_pat(
        self,
        mock_console: MagicMock,
        mock_run_command: MagicMock,
        fs,
    ) -> None:
        """Test setup with GitHub PAT authentication"""
        # Create base project structure in fake fs
        fs.create_file("pyproject.toml", contents="[project]\nname = 'test'\n")
        fs.create_file("deployment/terraform/cicd/variables.tf")
        fs.create_dir("deployment/terraform/cicd/vars")
        fs.create_dir(".github/workflows")

        # Create source templates that get copied
        from google.agents.cli.infra import _cicd_utils

        pkg_dir = Path(_cicd_utils.__file__).parent
        fs.create_file(pkg_dir / "templates" / "build_triggers.tf")
        fs.create_file(pkg_dir / "templates" / "github_repo.tf")
        fs.create_file(pkg_dir / "templates" / "variables.tf")

        runner = CliRunner()

        # Set up mock responses for different command calls
        def run_command_side_effect(*args: Any, **kwargs: Any) -> MagicMock:
            command = args[0]
            mock_response = MagicMock()

            # Mock gcloud services list
            if "gcloud" in command and "services" in command and "list" in command:
                mock_response.stdout = "[]"
                mock_response.returncode = 0
            # Mock GitHub auth status with scopes
            elif "gh" in command and "auth" in command and "status" in command:
                mock_response.stdout = "- Token scopes: 'repo', 'workflow'\n"
                mock_response.returncode = 0
            # Mock GitHub username API call
            elif "gh" in command and "api" in command and "user" in command:
                mock_response.stdout = "test-user"
                mock_response.returncode = 0
            # Mock terraform commands
            elif "terraform" in command:
                mock_response.stdout = ""
                mock_response.returncode = 0
            # Mock gcloud secrets commands
            elif "gcloud" in command and "secrets" in command:
                mock_response.stdout = ""
                mock_response.returncode = 0

            return mock_response

        mock_run_command.side_effect = run_command_side_effect

        # Mock required dependencies
        with (
            patch("google.agents.cli.infra.cmd_cicd.chdir_project_root"),
            patch("google.agents.cli.infra._cicd_utils.require_apis_enabled"),
            patch(
                "google.agents.cli.infra._cicd_utils.run_command",
                side_effect=run_command_side_effect,
            ),
        ):
            result = runner.invoke(
                setup_cicd,
                [
                    "--staging-project",
                    "test-staging",
                    "--prod-project",
                    "test-prod",
                    "--cicd-project",
                    "test-cicd",
                    "--github-pat",
                    "test-pat",
                    "--github-app-installation-id",
                    "test-id",
                    "--repository-name",
                    "test-repo",
                    "--create",
                ],
            )

        assert result.exit_code == 0


@pytest.fixture
def mock_path_exists() -> MagicMock:
    """Mock Path.exists() to simulate pyproject.toml presence"""
    with patch("pathlib.Path.exists", return_value=True):
        yield


class TestPromptForRepositoryDetails:
    """Test cases for prompt_for_repository_details function"""

    @patch("google.agents.cli.infra.cmd_cicd.click.prompt")
    @patch("google.agents.cli.infra.cmd_cicd.run_command")
    def test_prompt_with_all_params_and_create_flag(
        self, mock_run_command: MagicMock, mock_prompt: MagicMock, fs
    ) -> None:
        """Test when all params are provided with create_repository=True"""
        fs.create_file("pyproject.toml", contents='name = "test-project"\n')
        mock_run_command.return_value.stdout = "default-owner"

        name, owner, create = prompt_for_repository_details(
            repository_name="my-repo",
            repository_owner="my-owner",
            create_repository=True,
        )

        mock_prompt.assert_not_called()
        assert name == "my-repo"
        assert owner == "my-owner"
        assert create is True

    @patch("google.agents.cli.infra.cmd_cicd.click.prompt")
    @patch("google.agents.cli.infra.cmd_cicd.run_command")
    def test_prompt_with_all_params_and_use_existing(
        self, mock_run_command: MagicMock, mock_prompt: MagicMock, fs
    ) -> None:
        """Test when all params are provided with create_repository=False"""
        fs.create_file("pyproject.toml", contents='name = "test-project"\n')
        mock_run_command.return_value.stdout = "default-owner"

        name, owner, create = prompt_for_repository_details(
            repository_name="my-repo",
            repository_owner="my-owner",
            create_repository=False,
        )

        mock_prompt.assert_not_called()
        assert name == "my-repo"
        assert owner == "my-owner"
        assert create is False

    @patch("google.agents.cli.infra.cmd_cicd.click.prompt")
    @patch("google.agents.cli.infra.cmd_cicd.run_command")
    def test_prompt_missing_owner(
        self, mock_run_command: MagicMock, mock_prompt: MagicMock, fs
    ) -> None:
        """Test when repository owner is missing"""
        fs.create_file("pyproject.toml", contents='name = "test-project"\n')
        mock_run_command.return_value.stdout = "default-owner"
        mock_prompt.return_value = "provided-owner"

        name, owner, create = prompt_for_repository_details(
            repository_name="my-repo",
            repository_owner=None,
            create_repository=True,
        )

        mock_prompt.assert_called_once()
        assert name == "my-repo"
        assert owner == "provided-owner"
        assert create is True

    @patch("google.agents.cli.infra.cmd_cicd.click.prompt")
    @patch("google.agents.cli.infra.cmd_cicd.run_command")
    def test_prompt_missing_name(
        self, mock_run_command: MagicMock, mock_prompt: MagicMock, fs
    ) -> None:
        """Test when repository name is missing"""
        fs.create_file("pyproject.toml", contents='name = "test-project"\n')
        mock_run_command.return_value.stdout = "default-owner"
        mock_prompt.return_value = "provided-name"

        name, owner, create = prompt_for_repository_details(
            repository_name=None,
            repository_owner="my-owner",
            create_repository=False,
        )

        mock_prompt.assert_called_once()
        assert name == "provided-name"
        assert owner == "my-owner"
        assert create is False


class TestCheckGhCliInstalled:
    """Test cases for check_gh_cli_installed function"""

    @patch("google.agents.cli.infra.cmd_cicd.get_gh_path")
    def test_check_gh_cli_installed_true(self, mock_get_gh_path: MagicMock) -> None:
        """Test when gh CLI is installed."""
        mock_get_gh_path.return_value = "/usr/bin/gh"
        assert check_gh_cli_installed() is True

    @patch("google.agents.cli.infra.cmd_cicd.get_gh_path")
    def test_check_gh_cli_installed_false(self, mock_get_gh_path: MagicMock) -> None:
        """Test when gh CLI is not installed."""
        from google.agents.cli._tools import ToolNotFoundError

        mock_get_gh_path.side_effect = ToolNotFoundError("gh not found")
        assert check_gh_cli_installed() is False

    @patch("google.agents.cli.infra.cmd_cicd.get_gh_path")
    def test_check_gh_cli_installed_other_exception(
        self, mock_get_gh_path: MagicMock
    ) -> None:
        """Test when get_gh_path raises an unexpected exception."""
        mock_get_gh_path.side_effect = RuntimeError("Unexpected error")
        with pytest.raises(RuntimeError):
            check_gh_cli_installed()
