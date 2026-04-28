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

"""Tests for CI/CD utility functions."""

from unittest.mock import MagicMock, patch

import click
import pytest

from google.agents.cli.infra._cicd_utils import (
    ProjectConfig,
    create_github_repository,
    is_github_authenticated,
    print_cicd_summary,
    require_apis_enabled,
    run_command,
    setup_git_provider,
    setup_repository_name,
)


@pytest.fixture
def mock_echo() -> MagicMock:
    """Mock click.echo for testing output"""
    with patch("google.agents.cli.infra._cicd_utils.click.echo") as mock:
        yield mock


@pytest.fixture
def mock_secho() -> MagicMock:
    """Mock click.secho for testing output"""
    with patch("google.agents.cli.infra._cicd_utils.click.secho") as mock:
        yield mock


@pytest.fixture
def mock_run_command() -> MagicMock:
    """Mock run_command function"""
    with patch("google.agents.cli.infra._cicd_utils.run_command") as mock:
        yield mock


@pytest.fixture(autouse=True)
def mock_tool_paths():
    """Mock tool paths to avoid system checks failing tests."""
    with (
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


def test_project_config() -> None:
    """Test ProjectConfig initialization with minimal required fields"""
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

    assert config.dev_project_id == "test-dev"
    assert config.region == "us-east1"  # default value
    assert config.git_provider == "github"  # default value


def test_print_cicd_summary(mock_echo: MagicMock, mock_secho: MagicMock) -> None:
    """Test CICD summary printing"""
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

    print_cicd_summary(
        config=config,
        github_username="test-user",
        repo_url="https://github.com/test-user/test-repo",
        cloud_build_url="https://console.cloud.google.com/cloud-build/builds?project=test-cicd",
    )

    # Verify specific expected messages were printed
    printed_strings = [
        str(call.args[0]) for call in mock_echo.call_args_list if call.args
    ] + [str(call.args[0]) for call in mock_secho.call_args_list if call.args]

    assert any("Resource Summary" in s for s in printed_strings)

    # Assert not None to satisfy type checker (ty)
    assert config.dev_project_id is not None
    assert config.staging_project_id is not None
    assert config.prod_project_id is not None
    assert config.cicd_project_id is not None
    assert config.repository_name is not None
    assert config.region is not None

    assert any(config.dev_project_id in s for s in printed_strings)
    assert any(config.staging_project_id in s for s in printed_strings)
    assert any(config.prod_project_id in s for s in printed_strings)
    assert any(config.cicd_project_id in s for s in printed_strings)
    assert any(config.repository_name in s for s in printed_strings)
    assert any(config.region in s for s in printed_strings)


def test_run_command(capsys: pytest.CaptureFixture) -> None:
    """Test run_command output formatting"""
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="test output", stderr="")

        result = run_command(["test", "command"], capture_output=True)

        captured = capsys.readouterr()
        assert "🔄 Running command: test command" in captured.out
        assert result.stdout == "test output"


def test_setup_git_provider_non_interactive():
    """Test setup_git_provider in non-interactive mode defaults to github"""
    assert setup_git_provider(non_interactive=True) == "github"


def test_setup_git_provider_interactive():
    """Test setup_git_provider in interactive mode prompts user"""
    with patch("rich.prompt.IntPrompt.ask", return_value=1):
        assert setup_git_provider(non_interactive=False) == "github"


def test_setup_repository_name_non_interactive():
    """Test setup_repository_name in non-interactive mode generates random name"""
    repo_name, repo_owner = setup_repository_name(non_interactive=True)
    assert "genai-app-" in repo_name
    assert repo_owner == ""


@patch("rich.prompt.Prompt.ask")
def test_setup_repository_name_interactive(mock_prompt, mock_run_command):
    """Test setup_repository_name in interactive mode prompts user for name and owner"""

    def mock_run(args, **kwargs):
        if args == ["gh", "api", "user", "--jq", ".login"]:
            return MagicMock(stdout="test-user\n")
        return MagicMock(stdout="")

    mock_run_command.side_effect = mock_run
    mock_prompt.side_effect = ["my-repo", "my-owner"]

    repo_name, repo_owner = setup_repository_name(non_interactive=False)
    assert repo_name == "my-repo"
    assert repo_owner == "my-owner"


def test_require_apis_enabled_success(mock_run_command):
    """Test require_apis_enabled succeeds when APIs are already enabled"""
    mock_run_command.return_value = MagicMock(stdout='[{"config": {"name": "api1"}}]')
    require_apis_enabled("fake-project", ["api1"])


def test_require_apis_enabled_missing(mock_run_command):
    """Test require_apis_enabled raises ClickException when APIs are missing"""
    mock_run_command.return_value = MagicMock(stdout="[]")
    with pytest.raises(click.ClickException):
        require_apis_enabled("fake-project", ["api1"])

    mock_run_command.assert_called_once_with(
        [
            "gcloud",
            "services",
            "list",
            "--project=fake-project",
            "--filter=config.name:api1",
            "--format=json",
        ],
        capture_output=True,
    )


def test_is_github_authenticated_true(mock_run_command):
    """Test is_github_authenticated returns True when gh auth status succeeds"""
    mock_run_command.return_value = MagicMock(returncode=0)
    assert is_github_authenticated() is True
    mock_run_command.assert_called_once_with(
        ["gh", "auth", "status"], check=False, capture_output=True
    )


def test_is_github_authenticated_false(mock_run_command):
    """Test is_github_authenticated returns False when gh auth status fails"""
    mock_run_command.return_value = MagicMock(returncode=1)
    assert is_github_authenticated() is False
    mock_run_command.assert_called_once_with(
        ["gh", "auth", "status"], check=False, capture_output=True
    )


def test_create_github_repository_new(mock_run_command):
    """Test create_github_repository creates repo when it doesn't exist"""
    mock_run_command.side_effect = [
        MagicMock(returncode=1),
        MagicMock(returncode=0),
    ]

    create_github_repository("my-owner", "my-repo")

    from unittest.mock import call

    assert mock_run_command.call_args_list == [
        call(
            ["gh", "repo", "view", "my-owner/my-repo", "--json", "name"],
            capture_output=True,
            check=False,
        ),
        call(
            [
                "gh",
                "repo",
                "create",
                "my-owner/my-repo",
                "--private",
                "--description",
                "Repository created with Agents CLI",
            ]
        ),
    ]


def test_create_github_repository_exists(mock_run_command):
    """Test create_github_repository does nothing when repo already exists"""
    mock_run_command.return_value = MagicMock(returncode=0)

    create_github_repository("my-owner", "my-repo")

    mock_run_command.assert_called_once_with(
        ["gh", "repo", "view", "my-owner/my-repo", "--json", "name"],
        capture_output=True,
        check=False,
    )
