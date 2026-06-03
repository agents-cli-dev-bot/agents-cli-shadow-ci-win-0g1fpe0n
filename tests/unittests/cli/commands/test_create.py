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

from collections.abc import Generator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from google.agents.cli.scaffold.commands.create import (
    AgentSelectionResult,
    create,
    display_agent_selection,
    display_more_options_submenu,
    normalize_project_name,
)
from google.agents.cli.scaffold.utils.template import BQ_ANALYTICS_DEPS

# NOTE: fs is a fake filesystem fixture provided by pyfakefs.


@pytest.fixture
def spy_console() -> Generator[MagicMock, None, None]:
    """Spy for the module-level console. Wraps the real console so output is still captured."""
    from google.agents.cli.scaffold.commands.create import console

    with patch(
        "google.agents.cli.scaffold.commands.create.console", wraps=console
    ) as mock:
        yield mock


@pytest.fixture
def mock_process_template() -> Generator[MagicMock, None, None]:
    with patch(
        "google.agents.cli.scaffold.commands.create.template.process_template"
    ) as mock:
        yield mock


@pytest.fixture
def mock_subprocess() -> Generator[MagicMock, None, None]:
    with patch("subprocess.run") as mock:
        mock.return_value = MagicMock(returncode=0)
        yield mock


@pytest.fixture
def mock_get_available_agents() -> Generator[MagicMock, None, None]:
    with patch(
        "google.agents.cli.scaffold.commands.create.template.get_available_agents"
    ) as mock:
        mock.return_value = {
            1: {
                "name": "custom_a2a",
                "description": "Custom A2A Agent",
                "language": "python",
                "framework": "custom_a2a",
                "priority": 0,
            },
            2: {
                "name": "another-agent",
                "description": "Another Test Agent",
                "language": "python",
                "framework": "adk",
                "priority": 100,
            },
            3: {
                "name": "agentic_rag",
                "description": "RAG Agent",
                "language": "python",
                "framework": "adk",
                "priority": 50,
            },
        }
        yield mock


@pytest.fixture
def mock_verify_credentials_and_vertex() -> Generator[MagicMock, None, None]:
    """Mock for fast credentials and vertex verification."""
    with patch(
        "google.agents.cli.scaffold.commands.create.verify_credentials_and_vertex"
    ) as mock:
        mock.return_value = {"account": "test@example.com", "project": "test-project"}
        yield mock


class TestCreateCommand:
    @pytest.fixture(autouse=True)
    def setup_templates(self, fs):
        """Setup template directories in pyfakefs."""
        import yaml

        from google.agents.cli.scaffold.utils import template as template_utils

        # Determine the base path relative to the template utils module
        template_utils_path = Path(template_utils.__file__)
        base_path = template_utils_path.parent.parent / "agents"

        template_config = {
            "name": "custom_a2a",
            "description": "Custom A2A Agent",
            "settings": {
                "deployment_targets": ["cloud_run", "agent_runtime", "gke"],
                "requires_data_ingestion": False,
                "commands": {"extra": {"dev": "uv run app/main.py"}},
            },
            "has_pipeline": True,
            "frontend": "None",
        }

        rag_config = {
            **template_config,
            "name": "agentic_rag",
            "description": "RAG Agent",
            "settings": {
                **template_config["settings"],
                "requires_data_ingestion": True,
            },
        }

        for agent in ["custom_a2a", "another-agent", "adk", "adk_a2a", "agentic_rag"]:
            template_dir = base_path / agent / ".template"
            fs.create_dir(template_dir)
            config = rag_config if agent == "agentic_rag" else template_config
            fs.create_file(
                template_dir / "templateconfig.yaml", contents=yaml.dump(config)
            )

    @pytest.mark.usefixtures(
        "mock_get_available_agents",
    )
    def test_create_with_all_options(
        self,
        fs,
        mock_verify_credentials_and_vertex: MagicMock,
        mock_process_template: MagicMock,
    ) -> None:
        """Test create command with all options provided"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd")

        result = runner.invoke(
            create,
            [
                "test-project",
                "--agent",
                "agentic_rag",
                "--deployment-target",
                "cloud_run",
                "--datastore",
                "agent_platform_vector_search",
                "--auto-approve",
                "--region",
                "us-east1",
            ],
            catch_exceptions=False,
        )

        assert result.exit_code == 0, result.output
        # Auto-approve uses fast verification path
        mock_verify_credentials_and_vertex.assert_called_once()
        mock_process_template.assert_called_once()

    @pytest.mark.usefixtures(
        "mock_get_available_agents",
    )
    def test_create_with_auto_approve(
        self,
        fs,
        mock_verify_credentials_and_vertex: MagicMock,
        mock_process_template: MagicMock,
    ) -> None:
        """Test create command with auto-approve flag"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd")

        result = runner.invoke(
            create, ["/mock/cwd/test-project", "--agent", "1", "--auto-approve"]
        )

        assert result.exit_code == 0, result.output
        # Auto-approve uses fast verification path
        mock_verify_credentials_and_vertex.assert_called_once()
        mock_process_template.assert_called_once()

    @pytest.mark.usefixtures(
        "mock_verify_credentials_and_vertex",
        "mock_process_template",
    )
    def test_create_interactive(
        self,
        fs,
    ) -> None:
        """Test create command in interactive mode"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd")

        with (
            patch("rich.prompt.IntPrompt.ask") as mock_int_prompt,
            patch("rich.prompt.Prompt.ask") as mock_prompt,
        ):
            # 1. Select agent, 2. Select deployment target, 3. Select CI/CD runner
            mock_int_prompt.side_effect = [1, 1, 1]
            # Respond with a valid choice ("Y") for credential confirmation
            mock_prompt.return_value = "Y"

            result = runner.invoke(create, ["/mock/cwd/test-project", "--interactive"])

        assert result.exit_code == 0, result.output

    def test_create_existing_project_dir(self, fs) -> None:
        """Test create command with existing project directory"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd/existing-project")

        # This should now exit cleanly, not raise an exception
        result = runner.invoke(
            create, ["/mock/cwd/existing-project"], catch_exceptions=False
        )

        # The function should return cleanly, resulting in exit code 0.
        assert result.exit_code == 0
        # The error message should be in the output
        assert "Error: Project directory" in result.output
        assert "already exists" in " ".join(result.output.split())

    @pytest.mark.usefixtures(
        "mock_verify_credentials_and_vertex",
        "mock_process_template",
    )
    def test_create_gcp_credential_change(
        self,
        fs,
        mock_subprocess: MagicMock,
    ) -> None:
        """Test create command with GCP credential change"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd")

        with (
            patch("rich.prompt.IntPrompt.ask") as mock_int_prompt,
            patch("rich.prompt.Prompt.ask") as mock_prompt,
            patch("builtins.input", return_value="1"),  # Mock CI/CD runner selection
            patch(
                "shutil.which", return_value="gcloud"
            ),  # Mock shutil.which for consistent test behavior
        ):
            # Deployment target selection
            mock_int_prompt.return_value = 1
            mock_prompt.side_effect = ["edit", "y"]

            result = runner.invoke(
                create,
                [
                    "/mock/cwd/test-project",
                    "--agent",
                    "1",
                    "--deployment-target",
                    "cloud_run",
                    "--region",
                    "us-east1",
                    "--interactive",
                ],
                catch_exceptions=False,
            )
        assert result.exit_code == 0, result.output
        # Verify gcloud auth login was called via run_gcloud_command
        # The command is now called through the centralized run_gcloud_command helper
        mock_subprocess.assert_any_call(
            ["gcloud", "auth", "login", "--update-adc"],
            check=True,
            capture_output=False,
            text=True,
            timeout=None,
            encoding="utf-8",
            errors="replace",
        )

    def test_create_with_missing_agent_name(self) -> None:
        """Test create command fails with missing agent name"""
        runner = CliRunner()

        result = runner.invoke(create, ["test-project"], catch_exceptions=False)

        assert result.exit_code == 2
        assert "--agent is required" in result.output
        assert "Available agents:" in result.output

    def test_create_with_invalid_agent_name(self, fs) -> None:
        """Test create command fails with invalid agent name"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd")

        # FIX: Add --auto-approve to prevent calling an unmocked interactive prompt.
        with pytest.raises(ValueError, match="Invalid agent name or number"):
            runner.invoke(
                create,
                [
                    "/mock/cwd/test-project",
                    "--agent",
                    "non_existent_agent",
                    "--auto-approve",
                ],
                catch_exceptions=False,
            )

    @pytest.mark.usefixtures(
        "mock_get_available_agents",
        "mock_verify_credentials_and_vertex",
    )
    def test_create_with_none_deployment_target(
        self,
        fs,
        mock_process_template: MagicMock,
    ) -> None:
        """Test create command with 'none' deployment target skips CI/CD and shows enhance hint"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd")

        result = runner.invoke(
            create,
            [
                "/mock/cwd/test-project",
                "--agent",
                "1",
                "--deployment-target",
                "none",
                "--auto-approve",
            ],
            catch_exceptions=False,
        )

        assert result.exit_code == 0, result.output
        mock_process_template.assert_called_once()

        # Verify process_template was called with none deployment and skip CI/CD
        call_kwargs = mock_process_template.call_args[1]
        assert call_kwargs["deployment_target"] == "none"
        assert call_kwargs["cicd_runner"] == "skip"

        # Verify enhance hint is shown
        assert "enhance" in result.output

    def test_create_with_invalid_deployment_target(self) -> None:
        """Test create command fails with invalid deployment target"""
        runner = CliRunner()

        result = runner.invoke(
            create,
            ["test-project", "--agent", "1", "--deployment-target", "invalid_target"],
        )

        assert result.exit_code == 2
        assert "Invalid value for '--deployment-target'" in result.output
        assert (
            "'invalid_target' is not one of 'agent_runtime', 'cloud_run', 'gke', 'none'"
            in result.output
        )

    def test_display_agent_selection(self, mock_get_available_agents: MagicMock) -> None:
        """Test agent selection display and prompt"""
        with patch("rich.prompt.IntPrompt.ask") as mock_prompt:
            mock_prompt.return_value = 1
            result = display_agent_selection()

        assert isinstance(result, AgentSelectionResult)
        assert result.agent == "custom_a2a"
        assert result.bq_analytics is False
        mock_get_available_agents.assert_called_once()

    @pytest.mark.usefixtures("mock_get_available_agents")
    def test_display_agent_selection_more_options(self) -> None:
        """Test selecting 'More Options' dispatches to submenu"""
        with (
            patch("rich.prompt.IntPrompt.ask") as mock_prompt,
            patch(
                "google.agents.cli.scaffold.commands.create.display_more_options_submenu"
            ) as mock_submenu,
        ):
            # Option 4 = More Options (3 agents + 1)
            mock_prompt.return_value = 4
            mock_submenu.return_value = AgentSelectionResult(agent="adk")
            result = display_agent_selection()

        assert result.agent == "adk"
        mock_submenu.assert_called_once_with(None)

    def test_more_options_bq_analytics(self) -> None:
        """Test More Options bq-analytics flow sets bq_analytics=True"""
        with (
            patch("rich.prompt.IntPrompt.ask") as mock_prompt,
            patch(
                "google.agents.cli.scaffold.commands.create.display_agent_selection"
            ) as mock_agent_sel,
        ):
            mock_prompt.return_value = 1
            mock_agent_sel.return_value = AgentSelectionResult(agent="adk")
            result = display_more_options_submenu()

        assert result.agent == "adk"
        assert result.bq_analytics is True

    def test_more_options_adk_samples(self) -> None:
        """Test More Options submenu dispatches to adk-samples"""
        with (
            patch("rich.prompt.IntPrompt.ask") as mock_prompt,
            patch(
                "google.agents.cli.scaffold.commands.create.display_adk_samples_selection"
            ) as mock_adk,
        ):
            mock_prompt.return_value = 2
            mock_adk.return_value = AgentSelectionResult(agent="adk@some/agent")
            result = display_more_options_submenu()

        assert result.agent == "adk@some/agent"
        mock_adk.assert_called_once()

    def test_more_options_custom_url(self) -> None:
        """Test More Options custom URL flow"""
        with (
            patch("rich.prompt.IntPrompt.ask") as mock_int_prompt,
            patch("rich.prompt.Prompt.ask") as mock_prompt,
            patch(
                "google.agents.cli.scaffold.commands.create.remote_template.parse_agent_spec"
            ) as mock_parse,
        ):
            mock_int_prompt.return_value = 3
            mock_prompt.return_value = "https://github.com/user/repo"
            mock_parse.return_value = MagicMock()  # Valid spec
            result = display_more_options_submenu()

        assert result.agent == "https://github.com/user/repo"
        assert result.bq_analytics is False

    def test_more_options_custom_url_invalid(self) -> None:
        """Test More Options custom URL with invalid URL retries"""
        with (
            patch("rich.prompt.IntPrompt.ask") as mock_int_prompt,
            patch("rich.prompt.Prompt.ask") as mock_prompt,
            patch(
                "google.agents.cli.scaffold.commands.create.remote_template.parse_agent_spec"
            ) as mock_parse,
        ):
            # First call: select custom URL (3), second call: select back (4)
            mock_int_prompt.side_effect = [3, 4]
            mock_prompt.return_value = "not-a-url"
            mock_parse.side_effect = [None, None]
            with patch(
                "google.agents.cli.scaffold.commands.create.display_agent_selection"
            ) as mock_agent_sel:
                mock_agent_sel.return_value = AgentSelectionResult(agent="adk")
                result = display_more_options_submenu()

        assert result.agent == "adk"

    def test_more_options_back(self) -> None:
        """Test More Options back navigation"""
        with (
            patch("rich.prompt.IntPrompt.ask") as mock_prompt,
            patch(
                "google.agents.cli.scaffold.commands.create.display_agent_selection"
            ) as mock_agent_sel,
        ):
            mock_prompt.return_value = 4
            mock_agent_sel.return_value = AgentSelectionResult(agent="custom_a2a")
            result = display_more_options_submenu()

        assert result.agent == "custom_a2a"
        mock_agent_sel.assert_called_once()

    def test_normalize_project_name(self, spy_console: MagicMock) -> None:
        """Test the normalize_project_name function directly"""
        # Test with uppercase characters
        result = normalize_project_name("TestProject")
        assert result == "testproject"
        spy_console.print.assert_any_call(
            "Note: Project names are normalized (lowercase, hyphens only) for better compatibility with cloud resources and tools.",
            style="dim",
        )
        spy_console.print.assert_any_call(
            "Info: Converting to lowercase for compatibility: 'TestProject' -> 'testproject'",
            style="bold yellow",
        )

        # Reset mock for next test
        spy_console.reset_mock()

        # Test with underscores
        result = normalize_project_name("test_project")
        assert result == "test-project"
        spy_console.print.assert_any_call(
            "Info: Replacing underscores with hyphens for compatibility: 'test_project' -> 'test-project'",
            style="yellow",
        )

        # Reset mock for next test
        spy_console.reset_mock()

        # Test with both uppercase and underscores
        result = normalize_project_name("Test_Project")
        assert result == "test-project"
        spy_console.print.assert_any_call(
            "Note: Project names are normalized (lowercase, hyphens only) for better compatibility with cloud resources and tools.",
            style="dim",
        )
        spy_console.print.assert_any_call(
            "Info: Converting to lowercase for compatibility: 'Test_Project' -> 'test_project'",
            style="bold yellow",
        )
        spy_console.print.assert_any_call(
            "Info: Replacing underscores with hyphens for compatibility: 'test_project' -> 'test-project'",
            style="yellow",
        )

        # Test with already normalized name
        spy_console.reset_mock()
        result = normalize_project_name("test-project")
        assert result == "test-project"
        spy_console.print.assert_not_called()

    @pytest.mark.usefixtures(
        "mock_get_available_agents",
        "mock_verify_credentials_and_vertex",
    )
    def test_create_auto_approve_defaults_project_name(
        self,
        fs,
        mock_process_template: MagicMock,
    ) -> None:
        """Test create command defaults project name to 'my-agent' in auto-approve mode"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd")

        result = runner.invoke(create, ["--agent", "1", "-y"])

        assert result.exit_code == 0, result.output
        assert "Defaulting to 'my-agent'" in result.output
        mock_process_template.assert_called_once()

    @pytest.mark.usefixtures(
        "mock_get_available_agents",
        "mock_verify_credentials_and_vertex",
    )
    def test_create_auto_approve_defaults_agent(
        self,
        fs,
        mock_process_template: MagicMock,
    ) -> None:
        """Test create command defaults agent to first available in auto-approve mode"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd")

        result = runner.invoke(create, ["/mock/cwd/test-project", "-y"])

        assert result.exit_code == 0, result.output
        assert "--agent not specified. Defaulting to 'custom_a2a'" in result.output
        mock_process_template.assert_called_once()

    @pytest.mark.usefixtures(
        "mock_verify_credentials_and_vertex",
    )
    def test_create_interactive_prompts_for_project_name(
        self,
        fs,
        mock_process_template: MagicMock,
    ) -> None:
        """Test create command prompts for project name when not provided"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd")

        with (
            patch("rich.prompt.IntPrompt.ask") as mock_int_prompt,
            patch("rich.prompt.Prompt.ask") as mock_prompt,
        ):
            # 1. Select agent, 2. Select deployment target, 3. Select CI/CD runner
            mock_int_prompt.side_effect = [1, 1, 1]
            # First call for project name, second for credential confirmation
            mock_prompt.side_effect = ["my-custom-project", "Y"]

            result = runner.invoke(create, ["--interactive"])

        assert result.exit_code == 0, result.output
        mock_process_template.assert_called_once()

    @pytest.mark.usefixtures(
        "mock_verify_credentials_and_vertex",
    )
    def test_create_with_adk_flag(
        self,
        fs,
        mock_process_template: MagicMock,
    ) -> None:
        """Test --adk flag sets adk, agent_runtime, prototype mode, and skips prompts"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd")

        with patch(
            "google.agents.cli.scaffold.commands.create.template.get_available_agents"
        ) as mock_agents:
            # Include adk in available agents
            mock_agents.return_value = {
                1: {"name": "adk", "description": "ADK Base Agent"},
                2: {"name": "custom_a2a", "description": "Custom A2A Agent"},
            }
            # Only --adk flag needed - no -s or -y required
            result = runner.invoke(create, ["/mock/cwd/test-project", "--adk"])

        assert result.exit_code == 0, result.output
        mock_process_template.assert_called_once()

        # Verify process_template was called with correct arguments
        call_kwargs = mock_process_template.call_args[1]
        assert call_kwargs["agent_name"] == "adk"
        assert call_kwargs["deployment_target"] == "agent_runtime"
        assert call_kwargs["cicd_runner"] == "skip"  # prototype mode

    @pytest.mark.usefixtures(
        "mock_get_available_agents",
        "mock_verify_credentials_and_vertex",
    )
    def test_create_with_bq_analytics_flag(
        self,
        fs,
        mock_process_template: MagicMock,
        mock_get_available_agents: MagicMock,
        mock_subprocess: MagicMock,
    ) -> None:
        """Test create command with --bq-analytics flag"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd")

        # Configure available agents to include 'adk'
        mock_get_available_agents.return_value = {
            1: {
                "name": "adk",
                "description": "ADK Base Agent",
                "language": "python",
                "framework": "adk",
            },
        }

        result = runner.invoke(
            create,
            [
                "/mock/cwd/test-project",
                "--agent",
                "adk",
                "--bq-analytics",
                "--auto-approve",
            ],
        )

        assert result.exit_code == 0, result.output
        mock_process_template.assert_called_once()
        call_kwargs = mock_process_template.call_args[1]
        assert call_kwargs["bq_analytics"] is True

        # Verify BigQuery Analytics dependencies were added
        # Use a more flexible check to avoid drive letter issues on Windows
        found_call = False
        for call in mock_subprocess.call_args_list:
            args, kwargs = call
            if args[0] == ["uv", "add", *BQ_ANALYTICS_DEPS]:
                actual_cwd = Path(kwargs.get("cwd"))
                if actual_cwd.as_posix().endswith("/mock/cwd/test-project"):
                    found_call = True
                    break
        assert found_call, (
            f"Expected call with cwd ending in /mock/cwd/test-project not found in {mock_subprocess.call_args_list}"
        )

    @pytest.mark.usefixtures(
        "mock_get_available_agents",
        "mock_verify_credentials_and_vertex",
    )
    def test_create_without_bq_analytics_flag(
        self,
        fs,
        mock_process_template: MagicMock,
        mock_get_available_agents: MagicMock,
    ) -> None:
        """Test create command defaults bq_analytics to False"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd")

        # Configure available agents to include 'adk'
        mock_get_available_agents.return_value = {
            1: {
                "name": "adk",
                "description": "ADK Base Agent",
                "language": "python",
                "framework": "adk",
            },
        }

        result = runner.invoke(
            create,
            ["/mock/cwd/test-project", "--agent", "adk", "--auto-approve"],
        )

        assert result.exit_code == 0, result.output
        mock_process_template.assert_called_once()
        call_kwargs = mock_process_template.call_args[1]
        assert call_kwargs["bq_analytics"] is False

    @pytest.mark.usefixtures(
        "mock_get_available_agents",
        "mock_verify_credentials_and_vertex",
    )
    def test_create_bq_analytics_with_non_adk_agent(
        self,
        fs,
        mock_process_template: MagicMock,
        mock_get_available_agents: MagicMock,
        mock_subprocess: MagicMock,
    ) -> None:
        """Test --bq-analytics flag with non-ADK agent logic"""
        runner = CliRunner()
        fs.create_dir("/mock/cwd")

        # Configure available agents to include 'custom_a2a'
        mock_get_available_agents.return_value = {
            1: {
                "name": "custom_a2a",
                "description": "Custom A2A Agent",
                "language": "python",
                "framework": "custom_a2a",
            },
        }

        result = runner.invoke(
            create,
            [
                "/mock/cwd/test-project",
                "--agent",
                "custom_a2a",
                "--bq-analytics",
                "--auto-approve",
            ],
        )

        assert result.exit_code == 0, result.output
        mock_process_template.assert_called_once()
        call_kwargs = mock_process_template.call_args[1]
        assert call_kwargs["bq_analytics"] is True

        # Verify BigQuery Analytics dependencies were added
        found_call = False
        for call in mock_subprocess.call_args_list:
            args, kwargs = call
            if args[0] == ["uv", "add", *BQ_ANALYTICS_DEPS]:
                actual_cwd = Path(kwargs.get("cwd"))
                if actual_cwd.as_posix().endswith("/mock/cwd/test-project"):
                    found_call = True
                    break
        assert found_call, "Expected uv add call for BQ analytics not found"


class TestCreateManifestGeneration:
    """Tests for manifest generation during project creation."""

    def test_create_adk_a2a_sets_is_a2a(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Test that scaffolding adk_a2a sets is_a2a=true in the manifest."""
        monkeypatch.chdir(tmp_path)
        runner = CliRunner()

        result = runner.invoke(
            create,
            [
                "my-a2a-project",
                "--agent",
                "adk_a2a",
                "--deployment-target",
                "cloud_run",
                "--auto-approve",
                "--skip-checks",
            ],
        )
        assert result.exit_code == 0, f"Create failed:\n{result.output}"

        # Verify manifest
        from google.agents.cli._project import read_project_config

        cfg = read_project_config("my-a2a-project")
        assert cfg.is_a2a is True
