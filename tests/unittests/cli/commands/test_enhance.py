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

import pathlib
import re
from unittest.mock import MagicMock, patch

import click
import pytest
import yaml
from click.testing import CliRunner

from google.agents.cli._project import ProjectConfig
from google.agents.cli.scaffold.commands.enhance import (
    _backfill_create_params_from_config,
    _build_enhance_create_args,
    _prompt_customize_overrides,
    display_base_template_selection,
    enhance,
    get_project_acli_config,
)


def strip_ansi(text: str) -> str:
    """Remove ANSI escape codes from text."""
    ansi_pattern = re.compile(r"\x1b\[[0-9;]*m")
    return ansi_pattern.sub("", text)


class TestDisplayBaseTemplateSelection:
    """Test the base template selection function."""

    @patch("google.agents.cli.scaffold.commands.enhance.get_available_agents")
    @patch("google.agents.cli.scaffold.commands.enhance.IntPrompt.ask")
    def test_base_template_selection_with_current_default(
        self, mock_prompt: MagicMock, mock_get_agents: MagicMock
    ) -> None:
        """Test that current base template is the default selection."""
        # Mock available agents
        mock_get_agents.return_value = {
            1: {"name": "adk", "description": "Basic agent template"},
            2: {"name": "adk_a2a", "description": "Agent-to-Agent template"},
            3: {"name": "agentic_rag", "description": "RAG-enabled agent"},
        }

        # Mock user selecting default (current template)
        mock_prompt.return_value = 1

        result = display_base_template_selection("adk")

        assert result == "adk"
        # Check that prompt was called with the correct default (1 for adk)
        mock_prompt.assert_called_once()
        call_args = mock_prompt.call_args
        assert call_args[1]["default"] == 1

    @patch("google.agents.cli.scaffold.commands.enhance.get_available_agents")
    @patch("google.agents.cli.scaffold.commands.enhance.IntPrompt.ask")
    def test_base_template_selection_different_choice(
        self, mock_prompt: MagicMock, mock_get_agents: MagicMock
    ) -> None:
        """Test selecting a different base template."""
        # Mock available agents
        mock_get_agents.return_value = {
            1: {"name": "adk", "description": "Basic agent template"},
            2: {"name": "adk_a2a", "description": "Agent-to-Agent template"},
            3: {"name": "agentic_rag", "description": "RAG-enabled agent"},
        }

        # Mock user selecting option 2
        mock_prompt.return_value = 2

        result = display_base_template_selection("adk")

        assert result == "adk_a2a"

    @patch("google.agents.cli.scaffold.commands.enhance.get_available_agents")
    def test_base_template_selection_no_agents(self, mock_get_agents: MagicMock) -> None:
        """Test error handling when no agents are available."""
        mock_get_agents.return_value = {}

        with pytest.raises(click.ClickException):
            display_base_template_selection("adk")


class TestEnhanceCommand:
    """Test the enhance command functionality."""

    @patch("google.agents.cli.scaffold.utils.remote_template.get_base_template_name")
    @patch("google.agents.cli.scaffold.utils.remote_template.load_remote_template_config")
    @patch("google.agents.cli.scaffold.commands.enhance.display_base_template_selection")
    def test_enhance_with_interactive_base_template_selection(
        self,
        mock_display_selection: MagicMock,
        mock_load_config: MagicMock,
        mock_get_base_name: MagicMock,
    ) -> None:
        """Test that enhance prompts for base template when not provided via CLI."""
        # Mock the template config loading
        mock_get_base_name.return_value = "adk"
        mock_load_config.return_value = {"base_template": "adk"}
        mock_display_selection.return_value = "adk_a2a"

        runner = CliRunner()

        # Create a temporary directory to run enhance in
        with runner.isolated_filesystem():
            # Create an app directory to avoid structure warnings
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").touch()

            # Mock the create command to avoid actually running it
            with patch("google.agents.cli.scaffold.commands.enhance.create"):
                # Run enhance without --auto-approve and without --base-template
                runner.invoke(
                    enhance,
                    [
                        ".",
                        "--auto-approve",
                        "--cicd-runner",
                        "skip",
                    ],  # Use auto-approve to skip confirmation prompts
                    input="y\n",  # Confirm enhancement
                )

                # The interactive selection should not be called with --auto-approve
                mock_display_selection.assert_not_called()

    @patch(
        "google.agents.cli.scaffold.commands.enhance.check_and_execute_with_saved_config",
        return_value=False,
    )
    def test_enhance_in_subdirectory_finds_project_root(
        self, _mock_check: MagicMock
    ) -> None:
        """Test that running enhance from a subdirectory successfully resolves the project root."""
        runner = CliRunner()

        with runner.isolated_filesystem():
            # Create app directory structure and pyproject.toml at the root
            pathlib.Path("agents-cli-manifest.yaml").touch()
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").touch()

            # Create a nested subdirectory to run the command from
            nested_dir = pathlib.Path("app/nested/deep")
            nested_dir.mkdir(parents=True)

            with patch(
                "google.agents.cli.scaffold.commands.enhance.create"
            ) as mock_create:
                # Run enhance pointing at the current nested directory
                runner.invoke(
                    enhance,
                    [
                        str(nested_dir),
                        "--base-template",
                        "adk",
                        "--auto-approve",
                        "--cicd-runner",
                        "skip",
                        "--force",
                    ],
                )

                # Verify it resolved back to the outer project root and passed to create() successfully
                mock_create.assert_called_once()

                assert mock_create.called

    def test_enhance_with_base_template_cli_param(self) -> None:
        """Test that enhance respects --base-template CLI parameter."""
        runner = CliRunner()

        with runner.isolated_filesystem():
            # Create app directory structure
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").touch()

            with patch(
                "google.agents.cli.scaffold.commands.enhance.create"
            ) as mock_create:
                runner.invoke(
                    enhance,
                    [
                        ".",
                        "--base-template",
                        "adk_a2a",
                        "--auto-approve",
                        "--cicd-runner",
                        "skip",
                    ],
                )

                # Should call create with the specified base template
                mock_create.assert_called_once()
                call_args = mock_create.call_args
                assert call_args[1]["base_template"] == "adk_a2a"

    def test_enhance_with_agent_directory_cli_param(self) -> None:
        """Test that enhance respects --agent-directory CLI parameter."""
        runner = CliRunner()

        with runner.isolated_filesystem():
            # Create chatbot directory structure (custom agent directory)
            pathlib.Path("chatbot").mkdir()
            pathlib.Path("chatbot/agent.py").touch()

            with patch(
                "google.agents.cli.scaffold.commands.enhance.create"
            ) as mock_create:
                runner.invoke(
                    enhance,
                    [
                        ".",
                        "--agent-directory",
                        "chatbot",
                        "--auto-approve",
                        "--cicd-runner",
                        "skip",
                    ],
                )

                # Should call create with the specified agent directory in cli_overrides
                mock_create.assert_called_once()
                call_args = mock_create.call_args
                cli_overrides = call_args[1]["cli_overrides"]
                assert cli_overrides is not None
                assert cli_overrides["settings"]["agent_directory"] == "chatbot"

    @patch("google.agents.cli.scaffold.commands.enhance.tomllib.load")
    def test_enhance_auto_detects_agent_directory_from_pyproject(
        self, mock_tomllib_load: MagicMock
    ) -> None:
        """Test that enhance auto-detects agent directory from pyproject.toml."""
        runner = CliRunner()

        # Mock pyproject.toml content with custom packages
        mock_tomllib_load.return_value = {
            "tool": {
                "hatch": {
                    "build": {
                        "targets": {"wheel": {"packages": ["my_agent", "frontend"]}}
                    }
                }
            }
        }

        with runner.isolated_filesystem():
            # Create custom agent directory structure
            pathlib.Path("my_agent").mkdir()
            pathlib.Path("my_agent/agent.py").touch()
            pathlib.Path("pyproject.toml").touch()

            with patch(
                "google.agents.cli.scaffold.commands.enhance.create"
            ) as mock_create:
                runner.invoke(
                    enhance,
                    [".", "--auto-approve", "--cicd-runner", "skip"],
                )

                # Should call create and detect 'my_agent' from pyproject.toml
                mock_create.assert_called_once()
                # The detected agent directory should be used internally
                # (this tests the detection logic runs successfully)

    def test_enhance_cli_agent_directory_overrides_detection(self) -> None:
        """Test that CLI --agent-directory parameter overrides auto-detection."""
        runner = CliRunner()

        with runner.isolated_filesystem():
            # Create both directories
            pathlib.Path("detected_agent").mkdir()
            pathlib.Path("detected_agent/agent.py").touch()
            pathlib.Path("cli_agent").mkdir()
            pathlib.Path("cli_agent/agent.py").touch()

            # Create pyproject.toml that would detect 'detected_agent'
            pyproject_content = """
[tool.hatch.build.targets.wheel]
packages = ["detected_agent", "frontend"]
"""
            pathlib.Path("pyproject.toml").write_text(pyproject_content, encoding="utf-8")

            with patch(
                "google.agents.cli.scaffold.commands.enhance.create"
            ) as mock_create:
                runner.invoke(
                    enhance,
                    [
                        ".",
                        "--agent-directory",
                        "cli_agent",
                        "--auto-approve",
                        "--cicd-runner",
                        "skip",
                    ],
                )

                # CLI parameter should override auto-detection
                mock_create.assert_called_once()
                call_args = mock_create.call_args
                cli_overrides = call_args[1]["cli_overrides"]
                assert cli_overrides is not None
                assert cli_overrides["settings"]["agent_directory"] == "cli_agent"

    def test_enhance_warns_about_missing_agent_directory(self) -> None:
        """Test that enhance shows warning when agent directory doesn't exist."""
        runner = CliRunner()

        with runner.isolated_filesystem():
            # Don't create any agent directory

            with patch(
                "google.agents.cli.scaffold.commands.enhance.create"
            ) as mock_create:
                result = runner.invoke(
                    enhance,
                    [
                        ".",
                        "--agent-directory",
                        "missing_agent",
                        "--auto-approve",
                        "--cicd-runner",
                        "skip",
                    ],
                )

                # Should show warning about missing directory but still proceed
                assert "PROJECT STRUCTURE WARNING" in result.output
                assert "missing_agent" in result.output
                mock_create.assert_called_once()

    def test_enhance_with_combined_params(self) -> None:
        """Test enhance with both --base-template and --agent-directory."""
        runner = CliRunner()

        with runner.isolated_filesystem():
            # Create custom agent directory
            pathlib.Path("my_chatbot").mkdir()
            pathlib.Path("my_chatbot/agent.py").touch()

            with patch(
                "google.agents.cli.scaffold.commands.enhance.create"
            ) as mock_create:
                runner.invoke(
                    enhance,
                    [
                        ".",
                        "--base-template",
                        "adk_a2a",
                        "--agent-directory",
                        "my_chatbot",
                        "--auto-approve",
                        "--cicd-runner",
                        "skip",
                    ],
                )

                # Should call create with both parameters
                mock_create.assert_called_once()
                call_args = mock_create.call_args
                assert call_args[1]["base_template"] == "adk_a2a"

                cli_overrides = call_args[1]["cli_overrides"]
                assert cli_overrides is not None
                assert cli_overrides["base_template"] == "adk_a2a"
                assert cli_overrides["settings"]["agent_directory"] == "my_chatbot"

    def test_enhance_with_adk_flag_sets_base_template(self) -> None:
        """Test that --adk flag sets base_template to adk."""
        runner = CliRunner()

        with runner.isolated_filesystem():
            # Create app directory structure
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").touch()

            with patch(
                "google.agents.cli.scaffold.commands.enhance.create"
            ) as mock_create:
                runner.invoke(
                    enhance,
                    [".", "--adk", "--auto-approve", "--cicd-runner", "skip"],
                )

                # Should call create with base_template set to adk
                mock_create.assert_called_once()
                call_args = mock_create.call_args
                assert call_args[1]["base_template"] == "adk"

    def test_enhance_adk_flag_conflicts_with_base_template(self) -> None:
        """Test that --adk and --base-template cannot be used together."""
        runner = CliRunner()

        with runner.isolated_filesystem():
            # Create app directory structure
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").touch()

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--adk",
                    "--base-template",
                    "adk_a2a",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                ],
            )

            # Should fail with an error about conflicting options
            assert result.exit_code != 0
            assert "Cannot use --adk with --base-template" in result.output

    def test_enhance_preserves_non_default_params(
        self,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Start with create using non-default values, run enhance, verify manifest."""
        monkeypatch.chdir(tmp_path)
        runner = CliRunner()

        # 1. Start with a create using non-default values
        from google.agents.cli.scaffold.commands.create import create

        result = runner.invoke(
            create,
            [
                "my-project",
                "--agent",
                "agentic_rag",
                "--deployment-target",
                "cloud_run",
                "--session-type",
                "cloud_sql",
                "--cicd-runner",
                "github_actions",
                "--datastore",
                "agent_platform_vector_search",
                "--agent-guidance-filename",
                "CUSTOM_GUIDANCE.md",
                "--auto-approve",
                "--skip-checks",
            ],
        )
        assert result.exit_code == 0, f"Create failed:\n{result.output}"

        # Chdir into the created project directory
        project_dir = pathlib.Path("my-project").resolve()
        import os

        os.chdir(project_dir)

        # 2. Run enhance on the new project
        result = runner.invoke(
            enhance,
            [
                ".",
                "--skip-checks",
                "--force",
            ],
        )
        assert result.exit_code == 0, f"Enhance failed:\n{result.output}"

        # 3. Verify our manifest yaml still has the non-default values
        from google.agents.cli._project import read_project_config

        cfg = read_project_config(".")
        assert cfg.deployment_target == "cloud_run"
        assert cfg.requires_data_ingestion is True
        assert cfg.is_a2a is False
        assert cfg.extra.get("create_params") == {
            "deployment_target": "cloud_run",
            "session_type": "cloud_sql",
            "cicd_runner": "github_actions",
            "include_data_ingestion": True,
            "datastore": "agent_platform_vector_search",
            "agent_guidance_filename": "CUSTOM_GUIDANCE.md",
        }


class TestEnhanceAgentEngineAppGeneration:
    """Test that enhance properly generates agent_runtime_app.py with correct imports."""

    @pytest.mark.parametrize(
        "base_template,expected_import",
        [
            ("adk", "app as adk_app"),
            ("adk_a2a", "agent"),
            ("agentic_rag", "app as adk_app"),  # agentic_rag is ADK-based
        ],
    )
    def test_agent_runtime_app_has_correct_import(
        self, base_template: str, expected_import: str, tmp_path: pathlib.Path
    ) -> None:
        """Test that agent_runtime_app.py imports the correct variable based on base template."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create agent directory with agent.py
            agent_dir = pathlib.Path("app")
            agent_dir.mkdir()
            agent_file = agent_dir / "agent.py"

            # Create appropriate agent.py content based on template type
            if "adk" in base_template or base_template == "agentic_rag":
                agent_content = """from google.adk.agents import Agent
from google.adk.apps import App

root_agent = Agent(
    name="test_agent",
    model="gemini-2.0-flash-001",
)

app = App(root_agent=root_agent, name="app")
"""
            else:
                agent_content = """from langchain_core.runnables import RunnablePassthrough

agent = RunnablePassthrough()
"""
            agent_file.write_text(agent_content)

            # Run enhance with the specified base template
            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--base-template",
                    base_template,
                    "--deployment-target",
                    "agent_runtime",
                    "--auto-approve",
                    "--skip-checks",
                    "--cicd-runner",
                    "skip",
                ],
            )

            # Check that enhance succeeded
            assert result.exit_code == 0, f"Enhance failed with output:\n{result.output}"

            # Verify agent.py content was NOT modified (customer file preservation)
            preserved_agent_content = agent_file.read_text()
            assert preserved_agent_content == agent_content, (
                f"agent.py was modified! Expected:\n{agent_content}\n\nGot:\n{preserved_agent_content}"
            )

            # Verify agent_runtime_app.py was created (deployment target specific)
            agent_runtime_app = agent_dir / "agent_runtime_app.py"
            assert agent_runtime_app.exists(), (
                f"agent_runtime_app.py not created in {agent_dir}"
            )

            # Read the content and verify the correct import
            content = agent_runtime_app.read_text()

            # For A2A agents (like adk_a2a), they use ADK's A2A executor
            if base_template == "adk_a2a":
                # Verify ADK A2A-specific imports
                assert (
                    "from google.adk.a2a.executor.a2a_agent_executor import A2aAgentExecutor"
                    in content
                ), f"Expected ADK A2A imports in agent_runtime_app.py but got:\n{content}"
            else:
                # For ADK-based agents, verify the standard import
                expected_import_line = f"from app.agent import {expected_import}"
                assert expected_import_line in content, (
                    f"Expected '{expected_import_line}' in agent_runtime_app.py but got:\n{content}"
                )

    def test_agent_runtime_app_created_in_custom_agent_directory(
        self, tmp_path: pathlib.Path
    ) -> None:
        """Test that agent_runtime_app.py is created in custom agent directory."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create custom agent directory
            agent_dir = pathlib.Path("my_custom_agent")
            agent_dir.mkdir()
            agent_file = agent_dir / "agent.py"
            agent_content = """from google.adk.agents import Agent
from google.adk.apps import App

root_agent = Agent(
    name="test_agent",
    model="gemini-2.0-flash-001",
)

app = App(root_agent=root_agent, name="app")
"""
            agent_file.write_text(agent_content)

            # Run enhance with custom agent directory
            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--base-template",
                    "adk",
                    "--agent-directory",
                    "my_custom_agent",
                    "--deployment-target",
                    "agent_runtime",
                    "--auto-approve",
                    "--skip-checks",
                    "--cicd-runner",
                    "skip",
                ],
            )

            # Check that enhance succeeded
            assert result.exit_code == 0, f"Enhance failed with output:\n{result.output}"

            # Verify agent.py content was NOT modified (customer file preservation)
            preserved_agent_content = agent_file.read_text()
            assert preserved_agent_content == agent_content, (
                f"agent.py in custom directory was modified! Expected:\n{agent_content}\n\nGot:\n{preserved_agent_content}"
            )

            # Verify agent_runtime_app.py was created in custom directory
            agent_runtime_app = agent_dir / "agent_runtime_app.py"
            assert agent_runtime_app.exists(), (
                f"agent_runtime_app.py not created in {agent_dir}"
            )

            # Verify the import uses the custom directory name
            content = agent_runtime_app.read_text()
            expected_import_line = "from my_custom_agent.agent import app as adk_app"
            assert expected_import_line in content, (
                f"Expected '{expected_import_line}' in agent_runtime_app.py"
            )


class TestEnhanceAgentDirectoryPrompt:
    """Test that enhance shows the correct required variable in prompts."""

    @patch(
        "google.agents.cli.scaffold.commands.enhance.display_agent_directory_selection"
    )
    @patch("google.agents.cli.scaffold.utils.remote_template.get_base_template_name")
    @patch("google.agents.cli.scaffold.utils.remote_template.load_remote_template_config")
    def test_prompt_shows_root_agent_for_adk_templates(
        self,
        mock_load_config: MagicMock,
        mock_get_base_name: MagicMock,
        mock_display_selection: MagicMock,
    ) -> None:
        """Test that agent directory prompt shows 'root_agent' for ADK templates."""
        runner = CliRunner()

        # Mock the template config to return an ADK base template
        mock_get_base_name.return_value = "adk"
        mock_load_config.return_value = {"base_template": "adk"}
        mock_display_selection.return_value = "app"

        with runner.isolated_filesystem():
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            with patch("google.agents.cli.scaffold.commands.enhance.create"):
                runner.invoke(
                    enhance,
                    [".", "--base-template", "adk"],
                    input="n\n",  # Cancel enhancement
                )

                # Verify display_agent_directory_selection was called with base_template
                if mock_display_selection.called:
                    call_args = mock_display_selection.call_args
                    # The base_template should be passed to the function
                    assert call_args[0][2] == "adk"  # Third positional arg

    @patch(
        "google.agents.cli.scaffold.commands.enhance.display_agent_directory_selection"
    )
    @patch("google.agents.cli.scaffold.utils.remote_template.get_base_template_name")
    @patch("google.agents.cli.scaffold.utils.remote_template.load_remote_template_config")
    def test_prompt_shows_agent_for_non_adk_templates(
        self,
        mock_load_config: MagicMock,
        mock_get_base_name: MagicMock,
        mock_display_selection: MagicMock,
    ) -> None:
        """Test that agent directory prompt shows 'agent' for non-ADK templates."""
        runner = CliRunner()

        # Mock the template config to return an A2A base template
        mock_get_base_name.return_value = "adk_a2a"
        mock_load_config.return_value = {"base_template": "adk_a2a"}
        mock_display_selection.return_value = "app"

        with runner.isolated_filesystem():
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("agent = None", encoding="utf-8")

            with patch("google.agents.cli.scaffold.commands.enhance.create"):
                runner.invoke(
                    enhance,
                    [".", "--base-template", "adk_a2a"],
                    input="n\n",  # Cancel enhancement
                )

                # Verify display_agent_directory_selection was called with base_template
                if mock_display_selection.called:
                    call_args = mock_display_selection.call_args
                    # The base_template should be passed to the function
                    assert call_args[0][2] == "adk_a2a"


class TestEnhanceFilePopulation:
    """Test that enhance properly populates files based on configuration."""

    def test_cloud_run_deployment_populates_files(self, tmp_path: pathlib.Path) -> None:
        """Test that Cloud Run deployment target populates deployment-specific files."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create agent directory
            agent_dir = pathlib.Path("app")
            agent_dir.mkdir()
            agent_file = agent_dir / "agent.py"

            agent_content = """from google.adk.agents import Agent
from google.adk.apps import App

root_agent = Agent(
    name="test_agent",
    model="gemini-2.0-flash-001",
)

app = App(root_agent=root_agent, name="app")
"""
            agent_file.write_text(agent_content)

            # Run enhance with cloud_run deployment target and explicit cicd-runner
            # (auto-approve defaults to 'skip' which doesn't generate Terraform)
            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--base-template",
                    "adk",
                    "--deployment-target",
                    "cloud_run",
                    "--cicd-runner",
                    "google_cloud_build",
                    "--auto-approve",
                    "--skip-checks",
                ],
            )

            # Check that enhance succeeded
            assert result.exit_code == 0, f"Enhance failed with output:\n{result.output}"

            # Verify Cloud Run specific files were populated
            cloud_run_files = [
                agent_dir / "fast_api_app.py",  # Cloud Run FastAPI app
                pathlib.Path("Dockerfile"),  # Cloud Run Dockerfile
                pathlib.Path("deployment") / "terraform" / "cicd" / "service.tf",
            ]

            for cloud_run_file in cloud_run_files:
                assert cloud_run_file.exists(), (
                    f"Expected Cloud Run file {cloud_run_file} was not created"
                )

            # Verify agent.py was NOT modified for cloud_run (no injection for cloud_run)
            preserved_agent_content = agent_file.read_text()
            # For cloud_run, agent.py should remain unchanged
            assert preserved_agent_content == agent_content, (
                f"agent.py should not be modified for cloud_run! Expected:\n{agent_content}\n\nGot:\n{preserved_agent_content}"
            )

    def test_data_ingestion_populates_files(self, tmp_path: pathlib.Path) -> None:
        """Test that --datastore actually populates data pipeline files."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create agent directory
            agent_dir = pathlib.Path("app")
            agent_dir.mkdir()
            agent_file = agent_dir / "agent.py"

            agent_content = """from google.adk.agents import Agent

root_agent = Agent(
    name="test_agent",
    model="gemini-2.0-flash-001",
)
"""
            agent_file.write_text(agent_content)

            # Run enhance with data ingestion enabled via --datastore
            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--base-template",
                    "agentic_rag",
                    "--deployment-target",
                    "agent_runtime",
                    "--datastore",
                    "agent_platform_vector_search",
                    "--auto-approve",
                    "--skip-checks",
                    "--cicd-runner",
                    "skip",
                ],
            )

            # Check that enhance succeeded
            assert result.exit_code == 0, f"Enhance failed with output:\n{result.output}"

            # Verify data ingestion files were populated
            data_ingestion_files = [
                pathlib.Path("data_ingestion")
                / "data_ingestion_pipeline"
                / "pipeline.py",
                pathlib.Path("data_ingestion")
                / "data_ingestion_pipeline"
                / "submit_pipeline.py",
                pathlib.Path("data_ingestion")
                / "data_ingestion_pipeline"
                / "components"
                / "ingest_data.py",
                pathlib.Path("data_ingestion")
                / "data_ingestion_pipeline"
                / "components"
                / "process_data.py",
            ]

            for data_file in data_ingestion_files:
                assert data_file.exists(), (
                    f"Expected data ingestion file {data_file} was not created"
                )


class TestEnhanceYamlAgentShim:
    """Test that enhance properly generates agent.py shim for YAML config agents."""

    def test_yaml_agent_shim_generated_for_agent_runtime(
        self, tmp_path: pathlib.Path
    ) -> None:
        """Test that agent.py shim is generated when root_agent.yaml exists."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create agent directory with root_agent.yaml (no agent.py)
            agent_dir = pathlib.Path("app")
            agent_dir.mkdir()
            yaml_file = agent_dir / "root_agent.yaml"

            yaml_content = """name: test_agent
model: gemini-2.0-flash-001
instruction: You are a helpful assistant.
"""
            yaml_file.write_text(yaml_content)

            # Run enhance with agent_runtime deployment target
            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--base-template",
                    "adk",
                    "--deployment-target",
                    "agent_runtime",
                    "--auto-approve",
                    "--skip-checks",
                    "--cicd-runner",
                    "skip",
                ],
            )

            # Check that enhance succeeded
            assert result.exit_code == 0, f"Enhance failed with output:\n{result.output}"

            # Verify agent.py shim was generated
            agent_file = agent_dir / "agent.py"
            assert agent_file.exists(), "agent.py shim was not created"

            content = agent_file.read_text()

            # Verify the shim loads from YAML config
            assert "config_agent_utils" in content, (
                f"Expected config_agent_utils import in agent.py but got:\n{content}"
            )
            assert 'from_config(str(_AGENT_DIR / "root_agent.yaml"))' in content, (
                f"Expected from_config call in agent.py but got:\n{content}"
            )
            assert "root_agent = " in content, (
                f"Expected root_agent assignment in agent.py but got:\n{content}"
            )
            assert "app = App(" in content, (
                f"Expected app assignment in agent.py but got:\n{content}"
            )
            assert 'name="app"' in content, (
                f"Expected App name='app' (matching agent directory) but got:\n{content}"
            )

            # Verify root_agent.yaml was preserved
            preserved_yaml = yaml_file.read_text()
            assert preserved_yaml == yaml_content, (
                f"root_agent.yaml was modified! Expected:\n{yaml_content}\n\nGot:\n{preserved_yaml}"
            )

            # Verify the generated shim is valid Python syntax
            compile(content, agent_file, "exec")

    def test_yaml_agent_shim_generated_for_cloud_run(
        self, tmp_path: pathlib.Path
    ) -> None:
        """Test that agent.py shim is generated for Cloud Run deployment."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create agent directory with root_agent.yaml
            agent_dir = pathlib.Path("app")
            agent_dir.mkdir()
            yaml_file = agent_dir / "root_agent.yaml"

            yaml_content = """name: test_agent
model: gemini-2.0-flash-001
instruction: You are a helpful assistant.
"""
            yaml_file.write_text(yaml_content)

            # Run enhance with cloud_run deployment target
            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--base-template",
                    "adk",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--skip-checks",
                    "--cicd-runner",
                    "skip",
                ],
            )

            # Check that enhance succeeded
            assert result.exit_code == 0, f"Enhance failed with output:\n{result.output}"

            # Verify agent.py shim was generated
            agent_file = agent_dir / "agent.py"
            assert agent_file.exists(), "agent.py shim was not created for cloud_run"

            content = agent_file.read_text()

            # Verify the shim loads from YAML config
            assert "config_agent_utils" in content, (
                f"Expected config_agent_utils import in agent.py but got:\n{content}"
            )
            assert 'from_config(str(_AGENT_DIR / "root_agent.yaml"))' in content, (
                f"Expected from_config call in agent.py but got:\n{content}"
            )

    def test_yaml_agent_shim_in_custom_directory(self, tmp_path: pathlib.Path) -> None:
        """Test that agent.py shim is generated in custom agent directory."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create custom agent directory with root_agent.yaml
            agent_dir = pathlib.Path("my_agent")
            agent_dir.mkdir()
            yaml_file = agent_dir / "root_agent.yaml"

            yaml_content = """name: custom_agent
model: gemini-2.0-flash-001
"""
            yaml_file.write_text(yaml_content)

            # Run enhance with custom agent directory
            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--base-template",
                    "adk",
                    "--agent-directory",
                    "my_agent",
                    "--deployment-target",
                    "agent_runtime",
                    "--auto-approve",
                    "--skip-checks",
                    "--cicd-runner",
                    "skip",
                ],
            )

            # Check that enhance succeeded
            assert result.exit_code == 0, f"Enhance failed with output:\n{result.output}"

            # Verify agent.py shim was generated in custom directory
            agent_file = agent_dir / "agent.py"
            assert agent_file.exists(), f"agent.py shim was not created in {agent_dir}"

            content = agent_file.read_text()
            assert "config_agent_utils" in content
            # Verify app name matches the custom agent directory
            assert 'name="my_agent"' in content, (
                f"Expected app name to match agent directory 'my_agent' but got:\n{content}"
            )

    def test_yaml_agent_detection_message_shown(self, tmp_path: pathlib.Path) -> None:
        """Test that enhance shows YAML config agent detection message."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create agent directory with root_agent.yaml
            agent_dir = pathlib.Path("app")
            agent_dir.mkdir()
            yaml_file = agent_dir / "root_agent.yaml"
            yaml_file.write_text("name: test_agent\n")

            # Run enhance
            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--base-template",
                    "adk",
                    "--deployment-target",
                    "agent_runtime",
                    "--auto-approve",
                    "--skip-checks",
                    "--cicd-runner",
                    "skip",
                ],
            )

            # Verify the YAML detection message was shown
            assert "root_agent.yaml" in result.output, (
                f"Expected YAML detection message in output:\n{result.output}"
            )
            assert "YAML config agent" in result.output, (
                f"Expected 'YAML config agent' in output:\n{result.output}"
            )

    def test_yaml_agent_shim_overwrites_template_agent_py(
        self, tmp_path: pathlib.Path
    ) -> None:
        """Test that YAML shim overwrites the base template's agent.py."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create agent directory with root_agent.yaml
            agent_dir = pathlib.Path("app")
            agent_dir.mkdir()
            yaml_file = agent_dir / "root_agent.yaml"
            yaml_file.write_text("name: yaml_agent\nmodel: gemini-2.0-flash-001\n")

            # Run enhance - base template will copy its agent.py first,
            # but YAML shim should overwrite it
            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--base-template",
                    "adk",
                    "--deployment-target",
                    "agent_runtime",
                    "--auto-approve",
                    "--skip-checks",
                    "--cicd-runner",
                    "skip",
                ],
            )

            assert result.exit_code == 0, f"Enhance failed with output:\n{result.output}"

            # Verify agent.py contains the shim, not the base template content
            agent_file = agent_dir / "agent.py"
            content = agent_file.read_text()

            # Should have the YAML loader, not the base template's Agent definition
            assert "config_agent_utils" in content, (
                "agent.py should contain YAML shim, not base template content"
            )
            assert 'from_config(str(_AGENT_DIR / "root_agent.yaml"))' in content, (
                "agent.py should load from root_agent.yaml"
            )

            # Should NOT have the base template's get_weather function
            assert "get_weather" not in content, (
                "agent.py should not contain base template's get_weather function"
            )


class TestEnhanceAdkAppInjection:
    """Test that enhance properly injects app object for all ADK templates."""

    @pytest.mark.parametrize(
        "base_template",
        [
            "adk",
            "adk_a2a",
        ],
    )
    def test_app_injected_for_adk_templates_without_app(
        self, base_template: str, tmp_path: pathlib.Path
    ) -> None:
        """Test that app object is injected for ADK templates that only have root_agent."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create agent directory with ONLY root_agent (no app)
            agent_dir = pathlib.Path("app")
            agent_dir.mkdir()
            agent_file = agent_dir / "agent.py"

            # This simulates a remote template that only defines root_agent
            agent_content = """from google.adk.agents import Agent

root_agent = Agent(
    name="test_agent",
    model="gemini-2.0-flash-001",
    instruction="You are a helpful assistant.",
)
"""
            agent_file.write_text(agent_content)

            # Run enhance with the ADK base template
            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--base-template",
                    base_template,
                    "--deployment-target",
                    "agent_runtime",
                    "--auto-approve",
                    "--skip-checks",
                    "--cicd-runner",
                    "skip",
                ],
            )

            # Check that enhance succeeded
            assert result.exit_code == 0, f"Enhance failed with output:\n{result.output}"

            # Verify app object was injected
            modified_content = agent_file.read_text()
            assert "from google.adk.apps import App" in modified_content, (
                f"Expected App import to be injected for {base_template}"
            )
            assert 'app = App(root_agent=root_agent, name="app")' in modified_content, (
                f"Expected app object to be injected for {base_template}"
            )

    def test_app_not_injected_for_non_adk_templates(self, tmp_path: pathlib.Path) -> None:
        """Test that app object is NOT injected for non-ADK templates."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create agent directory with agent (not root_agent)
            agent_dir = pathlib.Path("app")
            agent_dir.mkdir()
            agent_file = agent_dir / "agent.py"

            agent_content = """from langchain_core.runnables import RunnablePassthrough

agent = RunnablePassthrough()
"""
            agent_file.write_text(agent_content)

            # Run enhance with adk_a2a (A2A template)
            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--base-template",
                    "adk_a2a",
                    "--deployment-target",
                    "agent_runtime",
                    "--auto-approve",
                    "--skip-checks",
                    "--cicd-runner",
                    "skip",
                ],
            )

            # Check that enhance succeeded
            assert result.exit_code == 0, f"Enhance failed with output:\n{result.output}"

            # Verify app object was NOT injected (A2A templates don't need it)
            modified_content = agent_file.read_text()
            assert "from google.adk.apps import App" not in modified_content, (
                "App import should NOT be injected for adk_a2a"
            )

    def test_app_not_injected_when_already_present(self, tmp_path: pathlib.Path) -> None:
        """Test that app object is not duplicated when already present."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create agent directory with both root_agent AND app
            agent_dir = pathlib.Path("app")
            agent_dir.mkdir()
            agent_file = agent_dir / "agent.py"

            agent_content = """from google.adk.agents import Agent
from google.adk.apps import App

root_agent = Agent(
    name="test_agent",
    model="gemini-2.0-flash-001",
)

app = App(root_agent=root_agent, name="my_agent")
"""
            agent_file.write_text(agent_content)

            # Run enhance
            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--base-template",
                    "adk",
                    "--deployment-target",
                    "agent_runtime",
                    "--auto-approve",
                    "--skip-checks",
                    "--cicd-runner",
                    "skip",
                ],
            )

            assert result.exit_code == 0

            # Verify content was NOT modified (app already exists)
            modified_content = agent_file.read_text()
            assert modified_content == agent_content, (
                "agent.py should not be modified when app already exists"
            )


class TestBuildEnhanceCreateArgs:
    """Test the _build_enhance_create_args helper function."""

    def test_basic_metadata_conversion(self) -> None:
        """Test converting project metadata to CLI args."""
        config = ProjectConfig(
            deployment_target="agent_runtime",
            agent_directory="app",
            extra={
                "base_template": "adk",
                "create_params": {
                    "session_type": "in_memory",
                },
            },
        )
        args = _build_enhance_create_args(config)
        assert "--agent" in args
        assert "adk" in args
        assert "--deployment-target" in args
        assert "agent_runtime" in args
        assert "--session-type" in args
        assert "in_memory" in args

    def test_cli_overrides_take_precedence(self) -> None:
        """Test that CLI overrides replace saved config values."""
        config = ProjectConfig(
            deployment_target="agent_runtime",
            extra={"base_template": "adk"},
        )
        overrides = {"deployment_target": "cloud_run"}
        args = _build_enhance_create_args(config, overrides)
        assert "cloud_run" in args
        assert "agent_runtime" not in args

    def test_base_template_override_maps_to_agent_flag(self) -> None:
        """Test that base_template override maps to --agent, not --base-template."""
        config = ProjectConfig(
            deployment_target="agent_runtime",
            extra={"base_template": "adk"},
        )
        overrides = {"base_template": "agentic_rag"}
        args = _build_enhance_create_args(config, overrides)
        # Should replace --agent value, not add --base-template
        assert "--agent" in args
        assert "agentic_rag" in args
        assert "adk" not in args
        assert "--base-template" not in args

    def test_no_overrides_returns_metadata_args(self) -> None:
        """Test with no overrides returns metadata-based args only."""
        config = ProjectConfig(
            deployment_target="cloud_run",
            extra={"base_template": "adk"},
        )
        args = _build_enhance_create_args(config, None)
        assert "--agent" in args
        assert "adk" in args
        assert "--deployment-target" in args
        assert "cloud_run" in args

    def test_skip_values_are_filtered(self) -> None:
        """Test that skip/none values are filtered from overrides."""
        config = ProjectConfig(
            extra={"base_template": "adk"},
        )
        overrides = {"cicd_runner": "skip", "deployment_target": "cloud_run"}
        args = _build_enhance_create_args(config, overrides)
        assert "--cicd-runner" not in args
        assert "--deployment-target" in args


class TestSmartMerge:
    """Test the smart-merge functionality in enhance command."""

    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_smart_merge_auto_updates_unchanged_files(
        self, mock_create, tmp_path: pathlib.Path
    ) -> None:
        """Test that unchanged files are auto-updated via smart-merge."""

        def create_template(args, output_dir, project_name, version=None):
            del version
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            if "--deployment-target" in args and "cloud_run" in args:
                # New template (enhanced)
                (template_dir / "Dockerfile").write_text("FROM python:3.11")
            return True

        mock_create.side_effect = create_template

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create project with ACLI metadata
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )

            # Create agent directory
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            assert result.exit_code == 0, f"Failed with output:\n{result.output}"

    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_smart_merge_preserves_user_modified_files(
        self, mock_create, tmp_path: pathlib.Path
    ) -> None:
        """Test that user-modified files are preserved when template didn't change."""

        def create_template(args, output_dir, project_name, version=None):
            del version, args
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            # Same content in old and new template
            (template_dir / "README.md").write_text("# Template README")
            return True

        mock_create.side_effect = create_template

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            # User modified the README
            pathlib.Path("README.md").write_text("# My custom README", encoding="utf-8")
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            assert result.exit_code == 0, f"Failed with output:\n{result.output}"

            # Verify user's README was preserved
            assert "My custom README" in pathlib.Path("README.md").read_text(
                encoding="utf-8"
            )

    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_smart_merge_detects_conflicts(
        self, mock_create, tmp_path: pathlib.Path
    ) -> None:
        """Test that conflicts are detected when both user and template changed."""

        def create_template(args, output_dir, project_name, version=None):
            del version
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            if "--deployment-target" in args and "cloud_run" in args:
                (template_dir / "README.md").write_text("# New template README")
            else:
                (template_dir / "README.md").write_text("# Old template README")
            return True

        mock_create.side_effect = create_template

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            # User modified (different from both templates)
            pathlib.Path("README.md").write_text(
                "# User modified README", encoding="utf-8"
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            output = strip_ansi(result.output)
            assert result.exit_code == 0, f"Failed with output:\n{result.output}"
            assert "Conflict" in output
            # On conflict, user's edits win — the deployment-target switch
            # must not silently overwrite their changes.
            assert "User modified README" in pathlib.Path("README.md").read_text(
                encoding="utf-8"
            )

    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_smart_merge_adds_new_files(
        self, mock_create, tmp_path: pathlib.Path
    ) -> None:
        """Test that new files from the enhanced template are added."""

        def create_template(args, output_dir, project_name, version=None):
            del version
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            if "--deployment-target" in args and "cloud_run" in args:
                # New template has a Dockerfile that old doesn't
                (template_dir / "Dockerfile").write_text("FROM python:3.11")
            return True

        mock_create.side_effect = create_template

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            output = strip_ansi(result.output)
            assert result.exit_code == 0, f"Failed with output:\n{result.output}"
            assert "Files to add" in output
            # Verify new file was added
            assert pathlib.Path("Dockerfile").exists()

    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_smart_merge_dry_run(self, mock_create, tmp_path: pathlib.Path) -> None:
        """Test that --dry-run shows changes without applying."""

        def create_template(args, output_dir, project_name, version=None):
            del version
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            if "--deployment-target" in args and "cloud_run" in args:
                (template_dir / "Dockerfile").write_text("FROM python:3.11")
            return True

        mock_create.side_effect = create_template

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--dry-run",
                ],
            )

            output = strip_ansi(result.output)
            assert result.exit_code == 0, f"Failed with output:\n{result.output}"
            assert "Dry run" in output
            # Verify files were NOT modified
            assert not pathlib.Path("Dockerfile").exists()

    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_smart_merge_never_modifies_agent_code(
        self, mock_create, tmp_path: pathlib.Path
    ) -> None:
        """Test that agent code files are NEVER modified by smart-merge."""

        def create_template(args, output_dir, project_name, version=None):
            del version, args
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            # Template has agent code that's different from user's
            (template_dir / "app").mkdir()
            (template_dir / "app/agent.py").write_text("# Template agent code")
            (template_dir / "app/tools").mkdir()
            (template_dir / "app/tools/search.py").write_text("# Template tool")
            return True

        mock_create.side_effect = create_template

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text(
                "# MY CUSTOM AGENT CODE", encoding="utf-8"
            )
            pathlib.Path("app/tools").mkdir()
            pathlib.Path("app/tools/search.py").write_text(
                "# MY CUSTOM TOOL", encoding="utf-8"
            )

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            output = strip_ansi(result.output)
            assert result.exit_code == 0, f"Failed with output:\n{result.output}"
            assert "Skipping" in output

            # Verify agent code was NOT touched
            assert "MY CUSTOM AGENT CODE" in pathlib.Path("app/agent.py").read_text(
                encoding="utf-8"
            )
            assert "MY CUSTOM TOOL" in pathlib.Path("app/tools/search.py").read_text(
                encoding="utf-8"
            )

    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_smart_merge_preserves_config_files(
        self, mock_create, tmp_path: pathlib.Path
    ) -> None:
        """Test that config files (.env, config.yaml) are never auto-updated."""

        def create_template(args, output_dir, project_name, version=None):
            del version, args
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            # Templates have config files
            (template_dir / ".env").write_text("API_KEY=template_key")
            (template_dir / "config.yaml").write_text("setting: template_value")
            return True

        mock_create.side_effect = create_template

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")
            # User has config files with secrets
            pathlib.Path(".env").write_text("API_KEY=my_secret_key", encoding="utf-8")
            pathlib.Path("config.yaml").write_text(
                "setting: my_custom_value", encoding="utf-8"
            )

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            assert result.exit_code == 0, f"Failed with output:\n{result.output}"

            # Verify config files were NOT modified (user secrets preserved)
            assert "my_secret_key" in pathlib.Path(".env").read_text(encoding="utf-8")
            assert "my_custom_value" in pathlib.Path("config.yaml").read_text(
                encoding="utf-8"
            )
            # Should not contain template values
            assert "template_key" not in pathlib.Path(".env").read_text(encoding="utf-8")
            assert "template_value" not in pathlib.Path("config.yaml").read_text(
                encoding="utf-8"
            )

    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_smart_merge_preserves_user_dependencies(
        self, mock_create, tmp_path: pathlib.Path
    ) -> None:
        """Test that user's custom dependencies are kept when merging."""

        def create_template(args, output_dir, project_name, version=None):
            del version
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)

            if "--deployment-target" in args and "cloud_run" in args:
                # New template adds a new ACLI dependency
                (template_dir / "pyproject.toml").write_text(
                    """[project]
name = "test"
version = "0.1.0"
dependencies = [
    "google-cloud-aiplatform>=1.50.0",
    "uvicorn>=0.30.0",
]
"""
                )
            else:
                # Old template (original)
                (template_dir / "pyproject.toml").write_text(
                    """[project]
name = "test"
version = "0.1.0"
dependencies = [
    "google-cloud-aiplatform>=1.50.0",
]
"""
                )
            return True

        mock_create.side_effect = create_template

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # User's project has custom dependencies
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                """[project]
name = "test"
version = "0.1.0"
dependencies = [
    "google-cloud-aiplatform>=1.50.0",
    "my-custom-library>=2.0.0",
    "another-user-lib>=1.0.0",
]
""",
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            assert result.exit_code == 0, f"Failed with output:\n{result.output}"

            # Verify dependencies were merged correctly
            final_pyproject = pyproject.read_text(encoding="utf-8")

            # User's custom dependencies should be preserved
            assert "my-custom-library" in final_pyproject
            assert "another-user-lib" in final_pyproject

            # New ACLI dependency should be added
            assert "uvicorn" in final_pyproject

            # Original ACLI dependency should remain
            assert "google-cloud-aiplatform" in final_pyproject


class TestSmartMergePrototypeToDeployment:
    """Test enhancing a prototype project (deployment_target=none) with a deployment target.

    Regression tests for the bug where enhancing a prototype project to
    agent_runtime produced zero changes or incorrectly removed all files.
    """

    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_prototype_to_agent_runtime_adds_deployment_files(
        self, mock_create, tmp_path: pathlib.Path
    ) -> None:
        """Test that enhancing a prototype project to agent_runtime adds new files."""

        def create_template(args, output_dir, project_name, version=None):
            del version
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            (template_dir / "README.md").write_text("# README")
            if "--deployment-target" in args:
                dt_idx = args.index("--deployment-target")
                dt_value = args[dt_idx + 1] if dt_idx + 1 < len(args) else None
            else:
                dt_value = None

            if dt_value == "agent_runtime":
                # agent_runtime adds deployment files
                deploy_dir = template_dir / "deployment"
                deploy_dir.mkdir(parents=True)
                (deploy_dir / "deploy.sh").write_text("#!/bin/bash\ndeploy")
                (template_dir / "agent_runtime_app.py").write_text("# AE app")
            # Prototype (none) template has no deployment files
            return True

        mock_create.side_effect = create_template

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Simulate a prototype project (deployment_target=none)
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "none"\n'
                '  session_type: "in_memory"\n',
                encoding="utf-8",
            )
            pathlib.Path("README.md").write_text("# README", encoding="utf-8")
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "agent_runtime",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            output = strip_ansi(result.output)
            assert result.exit_code == 0, f"Failed with output:\n{output}"

            # Deployment files should be added, not removed
            assert pathlib.Path("agent_runtime_app.py").exists()
            assert pathlib.Path("deployment/deploy.sh").exists()

            # Existing files should NOT be removed
            assert pathlib.Path("README.md").exists()

            # Should not list any files for removal
            assert "Files to remove" not in output

    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_prototype_to_agent_runtime_strips_session_type(
        self, mock_create, tmp_path: pathlib.Path
    ) -> None:
        """Test that session_type is stripped when enhancing to agent_runtime.

        Prototype mode saves session_type=in_memory. Agent Runtime does not
        accept --session-type. The enhance command must strip it to avoid
        the create command silently failing.
        """
        captured_args: list[list[str]] = []

        def create_template(args, output_dir, project_name, version=None):
            del version
            captured_args.append(list(args))
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            return True

        mock_create.side_effect = create_template

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "none"\n'
                '  session_type: "in_memory"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "agent_runtime",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            # The "new" template args (second call) should NOT have --session-type
            assert len(captured_args) == 2
            new_template_args = captured_args[1]
            assert "--deployment-target" in new_template_args
            assert "agent_runtime" in new_template_args
            assert "--session-type" not in new_template_args

    def test_build_enhance_create_args_strips_session_for_agent_runtime(self) -> None:
        """Test _build_enhance_create_args strips session_type for agent_runtime."""
        config = ProjectConfig(
            deployment_target="none",
            extra={
                "base_template": "adk",
                "create_params": {
                    "session_type": "in_memory",
                },
            },
        )
        overrides = {"deployment_target": "agent_runtime"}
        args = _build_enhance_create_args(config, overrides)
        assert "--deployment-target" in args
        assert "agent_runtime" in args
        assert "--session-type" not in args
        assert "in_memory" not in args

    def test_build_enhance_create_args_preserves_deployment_target_none(self) -> None:
        """Test _build_enhance_create_args preserves deployment_target=none in old args."""
        config = ProjectConfig(
            deployment_target="none",
            extra={
                "base_template": "adk",
                "create_params": {},
            },
        )
        args = _build_enhance_create_args(config, None)
        assert "--deployment-target" in args
        assert "none" in args

    @pytest.mark.parametrize(
        "saved_target,expected_session_type",
        [
            ("agent_runtime", None),
            ("gke", "cloud_sql"),
            ("cloud_run", "cloud_sql"),
        ],
    )
    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_enhance_manifest_metadata_after_adding_cicd(
        self,
        mock_create: MagicMock,
        saved_target: str,
        expected_session_type: str | None,
        tmp_path: pathlib.Path,
    ) -> None:
        """Manifest keeps session_type for cloud_run/gke, drops it for agent_runtime."""

        # smart-merge calls run_create_command twice — first for the "old"
        # template (saved args), then for the "new" enhanced template.
        # Producing different trees gives smart-merge a diff to act on so it
        # reaches the metadata update step.
        old_files = {"pyproject.toml": '[project]\nname = "test"\ndependencies = []'}
        new_files = {**old_files, ".github/workflows.yml": "runner: ci\n"}
        templates = iter([old_files, new_files])

        def create_template(args, output_dir, project_name, version=None):
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            for rel_path, content in next(templates).items():
                path = template_dir / rel_path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
            return True

        mock_create.side_effect = create_template

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pathlib.Path("pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                f'  deployment_target: "{saved_target}"\n'
                '  session_type: "cloud_sql"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--cicd-runner",
                    "github_actions",
                    "--auto-approve",
                    "--skip-checks",
                ],
            )

            assert result.exit_code == 0, f"Failed with output:\n{result.output}"

            data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
            create_params = data["create_params"]
            assert create_params["deployment_target"] == saved_target
            assert create_params["cicd_runner"] == "github_actions"
            assert create_params.get("session_type") == expected_session_type


class TestSmartMergeFallback:
    """Test fallback behavior when smart-merge can't be used."""

    @patch(
        "google.agents.cli.scaffold.commands.enhance.check_and_execute_with_saved_config"
    )
    def test_force_flag_skips_smart_merge(
        self, mock_saved_config, tmp_path: pathlib.Path
    ) -> None:
        """Test that --force bypasses smart-merge and uses standard overwrite."""
        # Prevent subprocess execution of saved config
        mock_saved_config.return_value = False

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # Create project with metadata (smart-merge would normally activate)
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            with patch(
                "google.agents.cli.scaffold.commands.enhance.create"
            ) as mock_create:
                runner.invoke(
                    enhance,
                    [
                        ".",
                        "--force",
                        "--auto-approve",
                        "--cicd-runner",
                        "skip",
                        "--skip-checks",
                    ],
                )

                # With --force, should fall through to create command
                mock_create.assert_called_once()

    @patch(
        "google.agents.cli.scaffold.commands.enhance.check_and_execute_with_saved_config"
    )
    def test_force_strips_datastore_none_from_saved_config(
        self, mock_saved_config, tmp_path: pathlib.Path
    ) -> None:
        """Test that --force does not replay datastore='none' from saved prototype config."""
        mock_saved_config.return_value = False

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "none"\n'
                '  datastore: "none"\n'
                '  session_type: "in_memory"\n'
                '  cicd_runner: "skip"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            with patch(
                "google.agents.cli.scaffold.commands.enhance.create"
            ) as mock_create:
                runner.invoke(
                    enhance,
                    [
                        ".",
                        "--force",
                        "--deployment-target",
                        "agent_runtime",
                        "--auto-approve",
                        "--cicd-runner",
                        "google_cloud_build",
                        "--skip-checks",
                    ],
                )

                mock_create.assert_called_once()
                call_kwargs = mock_create.call_args
                # datastore="none" should be stripped, not passed through
                assert call_kwargs.kwargs.get("datastore") != "none"
                # session_type should be stripped for agent_runtime
                assert call_kwargs.kwargs.get("session_type") is None

    @patch(
        "google.agents.cli.scaffold.commands.enhance.check_and_execute_with_saved_config"
    )
    def test_no_metadata_falls_back_to_standard_mode(
        self, mock_saved_config, tmp_path: pathlib.Path
    ) -> None:
        """Test that enhance falls back to standard mode when no metadata exists."""
        mock_saved_config.return_value = False

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            # No pyproject.toml - no metadata
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            with patch(
                "google.agents.cli.scaffold.commands.enhance.create"
            ) as mock_create:
                result = runner.invoke(
                    enhance,
                    [
                        ".",
                        "--deployment-target",
                        "cloud_run",
                        "--auto-approve",
                        "--cicd-runner",
                        "skip",
                        "--skip-checks",
                    ],
                )

                output = strip_ansi(result.output)
                assert "No saved metadata found" in output
                # Should fall through to create command
                mock_create.assert_called_once()

    def test_dry_run_without_overrides_shows_error(self, tmp_path: pathlib.Path) -> None:
        """Test that --dry-run without CLI overrides and no metadata shows an error."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--dry-run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            output = strip_ansi(result.output)
            assert "--dry-run requires saved project metadata" in output

    def test_dry_run_without_metadata_shows_error(self, tmp_path: pathlib.Path) -> None:
        """Test that --dry-run with overrides but no metadata shows an error."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--dry-run",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            output = strip_ansi(result.output)
            assert "--dry-run requires saved project metadata" in output

    def test_dry_run_with_force_shows_error(self, tmp_path: pathlib.Path) -> None:
        """Test that --dry-run with --force shows an error."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\nbase_template: "adk"\nacli_version: "0.30.0"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--dry-run",
                    "--force",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            output = strip_ansi(result.output)
            assert "--dry-run is not compatible with --force" in output

    @patch(
        "google.agents.cli.scaffold.commands.enhance.check_and_execute_with_saved_config"
    )
    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_smart_merge_failure_falls_back(
        self, mock_run_create, mock_saved_config, tmp_path: pathlib.Path
    ) -> None:
        """Test that smart-merge failure falls back to standard mode."""
        # Make template generation fail
        mock_run_create.return_value = False
        mock_saved_config.return_value = False

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            with patch(
                "google.agents.cli.scaffold.commands.enhance.create"
            ) as mock_create_cmd:
                result = runner.invoke(
                    enhance,
                    [
                        ".",
                        "--deployment-target",
                        "cloud_run",
                        "--auto-approve",
                        "--cicd-runner",
                        "skip",
                    ],
                )

                output = strip_ansi(result.output)
                assert "falling back" in output.lower()
                # Should fall through to create command
                mock_create_cmd.assert_called_once()

    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_smart_merge_no_file_changes_needed(
        self, mock_create, tmp_path: pathlib.Path
    ) -> None:
        """Test smart-merge when templates differ in params but produce same files."""

        def create_template(args, output_dir, project_name, version=None):
            del version, args
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            return True

        mock_create.side_effect = create_template

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            output = strip_ansi(result.output)
            assert result.exit_code == 0, f"Failed with output:\n{result.output}"
            assert "No file changes needed" in output or "No changes" in output

    @patch(
        "google.agents.cli.scaffold.commands.enhance.check_and_execute_with_saved_config"
    )
    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_same_params_runs_smart_merge(
        self, mock_run_create, mock_saved_config, tmp_path: pathlib.Path
    ) -> None:
        """Test that same params as saved config runs smart-merge (shows results)."""
        mock_saved_config.return_value = False
        # Smart-merge generates one template and uses it as both old and new
        mock_run_create.return_value = True

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n'
                '  cicd_runner: "skip"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "agent_runtime",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            # Same params → smart-merge runs with one template as both old and new
            mock_run_create.assert_called_once()
            output = strip_ansi(result.output)
            assert result.exit_code == 0, f"Failed with output:\n{result.output}"
            assert "No file changes needed" in output or "No changes" in output


class TestCustomizeSmartMerge:
    """Test the customize → smart-merge flow."""

    @patch("google.agents.cli.scaffold.commands.enhance._run_smart_merge")
    @patch("google.agents.cli.scaffold.commands.enhance._prompt_customize_overrides")
    @patch("google.agents.cli.scaffold.commands.enhance._display_saved_config")
    @patch("google.agents.cli.scaffold.commands.enhance.get_current_version")
    def test_customize_routes_to_smart_merge(
        self,
        mock_version: MagicMock,
        mock_display: MagicMock,
        mock_customize: MagicMock,
        mock_smart_merge: MagicMock,
        tmp_path: pathlib.Path,
    ) -> None:
        """Test that interactive customization routes overrides to smart-merge."""
        mock_version.return_value = "0.30.0"
        mock_customize.return_value = {"deployment_target": "cloud_run"}
        mock_smart_merge.return_value = True

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [".", "--skip-checks", "--interactive"],
            )

            assert result.exit_code == 0, f"Failed with output:\n{result.output}"
            mock_customize.assert_called_once()
            mock_smart_merge.assert_called_once()
            # Verify smart-merge was called with the customize overrides
            call_args = mock_smart_merge.call_args
            assert call_args.kwargs["cli_overrides"] == {"deployment_target": "cloud_run"}

    @patch("google.agents.cli.scaffold.commands.enhance._run_smart_merge")
    @patch("google.agents.cli.scaffold.commands.enhance._prompt_customize_overrides")
    @patch("google.agents.cli.scaffold.commands.enhance._display_saved_config")
    @patch("google.agents.cli.scaffold.commands.enhance.get_current_version")
    def test_customize_no_changes_runs_smart_merge(
        self,
        mock_version: MagicMock,
        mock_display: MagicMock,
        mock_customize: MagicMock,
        mock_smart_merge: MagicMock,
        tmp_path: pathlib.Path,
    ) -> None:
        """Test that empty overrides still runs smart-merge (same-config comparison)."""
        mock_version.return_value = "0.30.0"
        mock_customize.return_value = {}
        mock_smart_merge.return_value = True

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [".", "--skip-checks", "--interactive"],
            )

            assert result.exit_code == 0, f"Failed with output:\n{result.output}"
            mock_customize.assert_called_once()
            mock_smart_merge.assert_called_once()
            # Smart-merge called with None overrides (no changes)
            call_args = mock_smart_merge.call_args
            assert call_args.kwargs["cli_overrides"] is None

    @patch("google.agents.cli.scaffold.commands.enhance._run_smart_merge")
    @patch("google.agents.cli.scaffold.commands.enhance._prompt_customize_overrides")
    @patch("google.agents.cli.scaffold.commands.enhance._display_saved_config")
    @patch("google.agents.cli.scaffold.commands.enhance.get_current_version")
    def test_customize_smart_merge_fallback(
        self,
        mock_version: MagicMock,
        mock_display: MagicMock,
        mock_customize: MagicMock,
        mock_smart_merge: MagicMock,
        tmp_path: pathlib.Path,
    ) -> None:
        """Test that smart-merge failure after customize shows fallback message."""
        mock_version.return_value = "0.30.0"
        mock_customize.return_value = {"deployment_target": "cloud_run"}
        mock_smart_merge.return_value = False

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [".", "--skip-checks", "--interactive"],
                input="n\n",  # Cancel the brute-force confirmation prompt
            )

            output = strip_ansi(result.output)
            assert "falling back" in output.lower()

    @patch("google.agents.cli.scaffold.commands.enhance.prompt_cicd_runner_selection")
    @patch("google.agents.cli.scaffold.commands.enhance.prompt_session_type_selection")
    @patch("google.agents.cli.scaffold.commands.enhance.prompt_deployment_target")
    @patch("google.agents.cli.scaffold.commands.enhance.display_base_template_selection")
    @patch("google.agents.cli.scaffold.commands.enhance.load_template_config")
    @patch("google.agents.cli.scaffold.commands.enhance.get_deployment_targets")
    def test_prompt_customize_overrides_returns_only_changes(
        self,
        mock_targets: MagicMock,
        mock_load_config: MagicMock,
        mock_agent_select: MagicMock,
        mock_deploy_prompt: MagicMock,
        mock_session_prompt: MagicMock,
        mock_cicd_prompt: MagicMock,
    ) -> None:
        """Test that _prompt_customize_overrides returns only changed params."""
        mock_targets.return_value = ["agent_runtime", "cloud_run"]
        mock_load_config.return_value = {"settings": {"requires_session": True}}
        mock_agent_select.return_value = "adk"  # same as current
        mock_deploy_prompt.return_value = "cloud_run"  # changed
        mock_session_prompt.return_value = "in_memory"  # same
        mock_cicd_prompt.return_value = "skip"  # same

        config = ProjectConfig(
            deployment_target="agent_runtime",
            extra={
                "base_template": "adk",
                "create_params": {
                    "session_type": "in_memory",
                    "cicd_runner": "skip",
                },
            },
        )

        result = _prompt_customize_overrides(config)
        assert result == {"deployment_target": "cloud_run"}

    @patch("google.agents.cli.scaffold.commands.enhance.prompt_cicd_runner_selection")
    @patch("google.agents.cli.scaffold.commands.enhance.prompt_session_type_selection")
    @patch("google.agents.cli.scaffold.commands.enhance.prompt_deployment_target")
    @patch("google.agents.cli.scaffold.commands.enhance.display_base_template_selection")
    @patch("google.agents.cli.scaffold.commands.enhance.load_template_config")
    @patch("google.agents.cli.scaffold.commands.enhance.get_deployment_targets")
    def test_prompt_customize_overrides_session_type_gated_on_cloud_run(
        self,
        mock_targets: MagicMock,
        mock_load_config: MagicMock,
        mock_agent_select: MagicMock,
        mock_deploy_prompt: MagicMock,
        mock_session_prompt: MagicMock,
        mock_cicd_prompt: MagicMock,
    ) -> None:
        """Test that session_type is only prompted when deployment is cloud_run."""
        mock_targets.return_value = ["agent_runtime", "cloud_run"]
        mock_load_config.return_value = {"settings": {"requires_session": True}}
        mock_agent_select.return_value = "adk"  # same
        mock_deploy_prompt.return_value = "agent_runtime"  # same
        mock_cicd_prompt.return_value = "skip"  # same

        config = ProjectConfig(
            deployment_target="agent_runtime",
            extra={
                "base_template": "adk",
                "create_params": {
                    "cicd_runner": "skip",
                },
            },
        )

        result = _prompt_customize_overrides(config)
        assert result == {}
        # session_type prompt should NOT have been called
        mock_session_prompt.assert_not_called()

    @patch("google.agents.cli.scaffold.commands.enhance.prompt_cicd_runner_selection")
    @patch("google.agents.cli.scaffold.commands.enhance.prompt_session_type_selection")
    @patch("google.agents.cli.scaffold.commands.enhance.prompt_deployment_target")
    @patch("google.agents.cli.scaffold.commands.enhance.display_base_template_selection")
    @patch("google.agents.cli.scaffold.commands.enhance.load_template_config")
    @patch("google.agents.cli.scaffold.commands.enhance.get_deployment_targets")
    def test_prompt_customize_overrides_agent_change(
        self,
        mock_targets: MagicMock,
        mock_load_config: MagicMock,
        mock_agent_select: MagicMock,
        mock_deploy_prompt: MagicMock,
        mock_session_prompt: MagicMock,
        mock_cicd_prompt: MagicMock,
    ) -> None:
        """Test that changing agent type is returned as an override."""
        mock_targets.return_value = ["cloud_run"]
        mock_load_config.return_value = {"settings": {"requires_session": False}}
        mock_agent_select.return_value = "agentic_rag"  # changed from adk
        mock_cicd_prompt.return_value = "skip"  # same

        config = ProjectConfig(
            deployment_target="cloud_run",
            extra={
                "base_template": "adk",
                "create_params": {
                    "cicd_runner": "skip",
                },
            },
        )

        result = _prompt_customize_overrides(config)
        assert result == {"base_template": "agentic_rag"}
        # Only 1 deployment target available, so prompt_deployment_target not called
        mock_deploy_prompt.assert_not_called()
        # Agent doesn't require sessions
        mock_session_prompt.assert_not_called()

    @patch("google.agents.cli.scaffold.commands.enhance._run_smart_merge")
    @patch("google.agents.cli.scaffold.commands.enhance._prompt_customize_overrides")
    @patch("google.agents.cli.scaffold.commands.enhance._display_saved_config")
    @patch("google.agents.cli.scaffold.commands.enhance.get_current_version")
    def test_dry_run_with_customize(
        self,
        mock_version: MagicMock,
        mock_display: MagicMock,
        mock_customize: MagicMock,
        mock_smart_merge: MagicMock,
        tmp_path: pathlib.Path,
    ) -> None:
        """Test that --dry-run works with interactive customization and smart-merge preview."""
        mock_version.return_value = "0.30.0"
        mock_customize.return_value = {"deployment_target": "cloud_run"}
        mock_smart_merge.return_value = True

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [".", "--dry-run", "--skip-checks", "--interactive"],
            )

            assert result.exit_code == 0, f"Failed with output:\n{result.output}"
            mock_smart_merge.assert_called_once()
            # Verify dry_run was passed through to smart-merge
            call_args = mock_smart_merge.call_args
            assert call_args.kwargs["dry_run"] is True  # dry_run parameter

    def test_dry_run_auto_approve_no_overrides_with_metadata_shows_error(
        self,
        tmp_path: pathlib.Path,
    ) -> None:
        """Test --dry-run + --auto-approve + no CLI overrides with saved config shows error."""
        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [".", "--dry-run", "--auto-approve", "--skip-checks"],
            )

            output = strip_ansi(result.output)
            assert "--dry-run requires specifying what to change" in output


class TestSmartMergeBackup:
    """Test that smart-merge creates backups before applying changes."""

    @patch("google.agents.cli.scaffold.commands.enhance.create_project_backup")
    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_smart_merge_creates_backup(
        self, mock_create, mock_backup, tmp_path: pathlib.Path
    ) -> None:
        """Verify create_project_backup is called before apply_changes."""

        def create_template(args, output_dir, project_name, version=None):
            del version
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            if "--deployment-target" in args and "cloud_run" in args:
                (template_dir / "Dockerfile").write_text("FROM python:3.11")
            return True

        mock_create.side_effect = create_template
        mock_backup.return_value = tmp_path / "backup"

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--skip-checks",
                ],
            )

            assert result.exit_code == 0, f"Failed with output:\n{result.output}"
            mock_backup.assert_called_once()

    @patch("google.agents.cli.scaffold.commands.enhance.create_project_backup")
    @patch("google.agents.cli.scaffold.utils.merge.run_create_command")
    def test_smart_merge_skips_backup_on_dry_run(
        self, mock_create, mock_backup, tmp_path: pathlib.Path
    ) -> None:
        """Verify no backup is created during dry-run."""

        def create_template(args, output_dir, project_name, version=None):
            del version
            template_dir = output_dir / project_name
            template_dir.mkdir(parents=True)
            (template_dir / "pyproject.toml").write_text(
                '[project]\nname = "test"\ndependencies = []'
            )
            if "--deployment-target" in args and "cloud_run" in args:
                (template_dir / "Dockerfile").write_text("FROM python:3.11")
            return True

        mock_create.side_effect = create_template

        runner = CliRunner()

        with runner.isolated_filesystem(temp_dir=tmp_path):
            pyproject = pathlib.Path("pyproject.toml")
            pyproject.write_text(
                '[project]\nname = "test"\ndependencies = []\n',
                encoding="utf-8",
            )
            manifest = pathlib.Path("agents-cli-manifest.yaml")
            manifest.write_text(
                'name: "test"\n'
                'base_template: "adk"\n'
                'acli_version: "0.30.0"\n'
                "create_params:\n"
                '  deployment_target: "agent_runtime"\n',
                encoding="utf-8",
            )
            pathlib.Path("app").mkdir()
            pathlib.Path("app/agent.py").write_text("root_agent = None", encoding="utf-8")

            result = runner.invoke(
                enhance,
                [
                    ".",
                    "--deployment-target",
                    "cloud_run",
                    "--auto-approve",
                    "--cicd-runner",
                    "skip",
                    "--dry-run",
                ],
            )

            assert result.exit_code == 0, f"Failed with output:\n{result.output}"
            mock_backup.assert_not_called()


class TestBackfillCreateParamsFromConfig:
    """Tests for _backfill_create_params_from_config."""

    @patch("google.agents.cli.scaffold.commands.enhance.get_project_acli_config")
    def test_no_saved_config_returns_input(
        self, mock_get_config: MagicMock, tmp_path: pathlib.Path
    ) -> None:
        """When no saved config exists, returns cli_params unchanged."""
        mock_get_config.return_value = None
        cli_params = {"deployment_target": None, "datastore": None}
        result = _backfill_create_params_from_config(tmp_path, cli_params)
        assert result == {"deployment_target": None, "datastore": None}

    @patch("google.agents.cli.scaffold.commands.enhance.get_project_acli_config")
    def test_no_create_params_returns_input(
        self, mock_get_config: MagicMock, tmp_path: pathlib.Path
    ) -> None:
        """When saved config has no create_params, returns cli_params unchanged."""
        mock_get_config.return_value = ProjectConfig(extra={"base_template": "adk"})
        cli_params = {"deployment_target": None, "datastore": None}
        result = _backfill_create_params_from_config(tmp_path, cli_params)
        assert result == {"deployment_target": None, "datastore": None}

    @patch("google.agents.cli.scaffold.commands.enhance.get_project_acli_config")
    def test_backfills_none_params_from_saved(
        self, mock_get_config: MagicMock, tmp_path: pathlib.Path
    ) -> None:
        """None CLI params are backfilled from saved create_params."""
        mock_get_config.return_value = ProjectConfig(
            deployment_target="cloud_run",
            extra={
                "create_params": {
                    "datastore": "agent_platform_vector_search",
                    "session_type": "cloud_sql",
                    "cicd_runner": "github_actions",
                }
            },
        )
        cli_params = {
            "deployment_target": None,
            "cicd_runner": None,
            "session_type": None,
            "datastore": None,
        }
        result = _backfill_create_params_from_config(tmp_path, cli_params)
        assert result == {
            "deployment_target": "cloud_run",
            "cicd_runner": "github_actions",
            "session_type": "cloud_sql",
            "datastore": "agent_platform_vector_search",
        }

    @patch("google.agents.cli.scaffold.commands.enhance.get_project_acli_config")
    def test_cli_value_takes_precedence(
        self, mock_get_config: MagicMock, tmp_path: pathlib.Path
    ) -> None:
        """Explicitly provided CLI values are not overwritten by saved config."""
        mock_get_config.return_value = ProjectConfig(
            deployment_target="cloud_run",
            extra={
                "create_params": {
                    "datastore": "agent_platform_vector_search",
                }
            },
        )
        cli_params = {
            "deployment_target": "agent_runtime",
            "datastore": None,
        }
        result = _backfill_create_params_from_config(tmp_path, cli_params)
        assert result["deployment_target"] == "agent_runtime"
        assert result["datastore"] == "agent_platform_vector_search"

    @patch("google.agents.cli.scaffold.commands.enhance.get_project_acli_config")
    def test_deployment_target_none_string_preserved(
        self, mock_get_config: MagicMock, tmp_path: pathlib.Path
    ) -> None:
        """deployment_target='none' (prototype mode) is a valid saved value."""
        mock_get_config.return_value = ProjectConfig(
            deployment_target="none",
            extra={"create_params": {}},
        )
        cli_params = {"deployment_target": None}
        result = _backfill_create_params_from_config(tmp_path, cli_params)
        assert result["deployment_target"] == "none"

    @patch("google.agents.cli.scaffold.commands.enhance.get_project_acli_config")
    def test_does_not_mutate_input(
        self, mock_get_config: MagicMock, tmp_path: pathlib.Path
    ) -> None:
        """Input dict is not mutated."""
        mock_get_config.return_value = ProjectConfig(
            extra={"create_params": {"datastore": "agent_platform_search"}}
        )
        cli_params = {"datastore": None}
        result = _backfill_create_params_from_config(tmp_path, cli_params)
        assert cli_params["datastore"] is None
        assert result["datastore"] == "agent_platform_search"


class TestGetProjectAcliConfig:
    """Tests for get_project_acli_config."""

    def test_reads_manifest_create_params(self, tmp_path: pathlib.Path) -> None:
        """Test that get_project_acli_config correctly extracts nested create_params."""
        manifest = tmp_path / "agents-cli-manifest.yaml"
        manifest.write_text(
            'name: "test-agent"\n'
            'base_template: "test-template"\n'
            'acli_version: "0.30.0"\n'
            'agent_directory: "agent-dir"\n'
            "create_params:\n"
            '  deployment_target: "cloud_run"\n'
            '  session_type: "cloud_sql"\n'
            '  cicd_runner: "github_actions"\n'
            "  include_data_ingestion: true\n"
            "  is_a2a: true\n"
            '  datastore: "agent_platform_vector_search"\n'
            '  agent_guidance_filename: "CUSTOM_GUIDANCE.md"\n',
            encoding="utf-8",
        )

        config = get_project_acli_config(tmp_path)

        assert config is not None
        assert config.project_name == "test-agent"
        assert config.base_template == "test-template"
        assert config.acli_version == "0.30.0"
        assert config.agent_directory == "agent-dir"
        assert config.create_params == {
            "deployment_target": "cloud_run",
            "session_type": "cloud_sql",
            "cicd_runner": "github_actions",
            "include_data_ingestion": True,
            "is_a2a": True,
            "datastore": "agent_platform_vector_search",
            "agent_guidance_filename": "CUSTOM_GUIDANCE.md",
        }
