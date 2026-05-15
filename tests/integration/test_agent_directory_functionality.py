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

import os
import pathlib
import shutil
import tempfile
from datetime import datetime

import pytest
from rich.console import Console

from tests.integration.utils import run_command

console = Console()


class TestAgentDirectoryFunctionality:
    """Integration tests for the configurable agent directory feature."""

    @pytest.mark.parametrize("config_type", ["manifest", "legacy"])
    def test_create_with_custom_agent_directory_via_remote_template(
        self, config_type: str
    ) -> None:
        """Test creating a project with custom agent directory from remote template."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = pathlib.Path(temp_dir)

            # Create a mock remote template with custom agent directory
            remote_template = temp_path / "mock_remote_template"
            remote_template.mkdir(parents=True)

            # Create template structure
            (remote_template / ".template").mkdir()

            # Create base pyproject.toml
            pyproject_content = """[project]
name = "test-remote-template"
version = "0.1.0"
description = "Test template with custom agent directory"
dependencies = ["google-adk>=1.8.0"]
"""

            if config_type == "manifest":
                (remote_template / "pyproject.toml").write_text(pyproject_content)
                manifest_content = """name: Custom Agent Directory Test
description: Test template with custom agent directory
base_template: adk
settings:
  agent_directory: my_chatbot
  deployment_targets: ["agent_runtime"]
"""
                (remote_template / "agents-cli-manifest.yaml").write_text(
                    manifest_content
                )
            elif config_type == "legacy":
                legacy_content = (
                    pyproject_content
                    + """

[tool.agents-cli]
base_template = "adk"
name = "Custom Agent Directory Test"
description = "Test template with custom agent directory"

[tool.agents-cli.settings]
agent_directory = "my_chatbot"
deployment_targets = ["agent_runtime"]
"""
                )
                (remote_template / "pyproject.toml").write_text(legacy_content)
            else:
                raise ValueError(
                    f"Invalid config_type in test parameterization: {config_type}"
                )

            # Create agent files in custom directory
            agent_dir = remote_template / "my_chatbot"
            agent_dir.mkdir()

            agent_content = '''from google.adk.agents import Agent

def greet(name: str = "World") -> str:
    """Greet someone."""
    return f"Hello, {name}! From custom agent directory."

root_agent = Agent(
    name="test_agent",
    model="gemini-flash-latest",
    instruction="You are a helpful assistant.",
    tools=[greet],
)
'''
            (agent_dir / "agent.py").write_text(agent_content)

            # Generate project name

            timestamp = datetime.now().strftime("%H%M%S%f")[
                :8
            ]  # Include microseconds for uniqueness, shorter
            project_name = f"test-dir-{timestamp}"
            # Account for name normalization (underscores become hyphens)
            normalized_project_name = project_name.replace("_", "-")
            project_path = temp_path / normalized_project_name

            try:
                # Run create command with local remote template
                cmd = [
                    "python",
                    "-m",
                    "google.agents.cli.main",
                    "create",
                    project_name,
                    "--agent",
                    f"local@{remote_template}",
                    "--deployment-target",
                    "agent_runtime",
                    "--auto-approve",
                    "--skip-checks",
                    "--output-dir",
                    str(temp_path),
                ]

                result = run_command(
                    cmd, cwd=pathlib.Path.cwd(), message="Running CLI command"
                )

                # Verify the command succeeded
                assert result.returncode == 0, f"Create command failed: {result.stderr}"

                # Verify project was created
                assert project_path.exists(), "Project directory was not created"

                # Verify custom agent directory was created (not "app")
                chatbot_dir = project_path / "my_chatbot"
                app_dir = project_path / "app"

                assert chatbot_dir.exists(), (
                    "Custom agent directory 'my_chatbot' was not created"
                )
                assert not app_dir.exists(), "Default 'app' directory should not exist"

                # Verify agent.py exists in custom directory
                agent_py = chatbot_dir / "agent.py"
                assert agent_py.exists(), "agent.py not found in custom directory"

                # Verify the content is correct
                agent_content_generated = agent_py.read_text()
                # The App name should match the agent directory
                assert 'name="my_chatbot"' in agent_content_generated, (
                    "App name should match the custom agent directory"
                )

                # Verify configuration uses custom directory
                if config_type == "manifest":
                    manifest_generated = project_path / "agents-cli-manifest.yaml"
                    assert manifest_generated.exists(), (
                        "agents-cli-manifest.yaml not created"
                    )
                    manifest_content_generated = manifest_generated.read_text()
                    assert "my_chatbot" in manifest_content_generated, (
                        "agents-cli-manifest.yaml should reference custom agent directory"
                    )
                else:
                    pyproject_toml = project_path / "pyproject.toml"
                    assert pyproject_toml.exists(), "pyproject.toml not created"

                    pyproject_content_generated = pyproject_toml.read_text()
                    assert '"my_chatbot"' in pyproject_content_generated, (
                        "pyproject.toml should reference custom agent directory"
                    )
                    assert '"app"' not in pyproject_content_generated, (
                        "pyproject.toml should not reference default app directory"
                    )

                console.print(
                    f"✅ Successfully created project with custom agent directory: {project_name}"
                )

            finally:
                # Cleanup
                if project_path.exists():
                    shutil.rmtree(project_path, ignore_errors=True)

    def test_enhance_with_custom_agent_directory_cli_param(self) -> None:
        """Test enhance command with --agent-directory parameter."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = pathlib.Path(temp_dir)

            # Create a mock existing project
            project_dir = temp_path / "existing_project"
            project_dir.mkdir()

            # Create custom agent directory
            agent_dir = project_dir / "assistant"
            agent_dir.mkdir()

            # Create basic agent.py
            agent_py = agent_dir / "agent.py"
            agent_py.write_text("""# Basic agent implementation
def main():
    print("Hello from assistant!")
""")

            # Create basic pyproject.toml
            pyproject_toml = project_dir / "pyproject.toml"
            pyproject_toml.write_text("""[project]
name = "existing-project"
version = "0.1.0"

[tool.hatch.build.targets.wheel]
packages = ["assistant"]
""")

            # Change to project directory
            original_cwd = pathlib.Path.cwd()

            try:
                os.chdir(project_dir)

                # Run scaffold enhance command with custom agent directory
                cmd = [
                    "python",
                    "-m",
                    "google.agents.cli.main",
                    "scaffold",
                    "enhance",
                    ".",
                    "--agent-directory",
                    "assistant",
                    "--auto-approve",
                    "--skip-checks",
                    "--cicd-runner",
                    "skip",
                ]

                result = run_command(
                    cmd, cwd=pathlib.Path.cwd(), message="Running CLI command"
                )

                # Verify the command succeeded
                assert result.returncode == 0, f"Enhance command failed: {result.stderr}"

                # Verify the assistant directory still exists and wasn't replaced by app
                assert agent_dir.exists(), "Custom agent directory should still exist"
                assert not (project_dir / "app").exists(), (
                    "Default app directory should not be created"
                )

                console.print(
                    "✅ Successfully enhanced project with custom agent directory via CLI"
                )

            finally:
                os.chdir(original_cwd)

    def test_enhance_uses_agent_directory_from_manifest(self) -> None:
        """Test that enhance uses agent directory specified in agents-cli-manifest.yaml."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = pathlib.Path(temp_dir)

            # Create a mock existing project
            project_dir = temp_path / "existing_project"
            project_dir.mkdir()

            # Create custom agent directory
            agent_dir = project_dir / "bot"
            agent_dir.mkdir()

            # Create basic agent.py
            agent_py = agent_dir / "agent.py"
            agent_py.write_text("""# Basic agent implementation
def main():
    print("Hello from bot!")
""")

            # Create pyproject.toml
            pyproject_toml = project_dir / "pyproject.toml"
            pyproject_toml.write_text("""[project]
name = "existing-project"
version = "0.1.0"

[tool.hatch.build.targets.wheel]
packages = ["bot", "frontend"]
""")

            # Create agents-cli-manifest.yaml with custom agent directory setting
            manifest_yaml = project_dir / "agents-cli-manifest.yaml"
            manifest_yaml.write_text("""name: existing-project
base_template: adk
agent_directory: bot
create_params:
  deployment_target: cloud_run
  session_type: in_memory
""")

            # Change to project directory
            original_cwd = pathlib.Path.cwd()

            try:
                os.chdir(project_dir)

                # Run scaffold enhance without CLI agent directory (should read from manifest)
                cmd = [
                    "python",
                    "-m",
                    "google.agents.cli.main",
                    "scaffold",
                    "enhance",
                    ".",
                    "--auto-approve",
                    "--skip-checks",
                    "--cicd-runner",
                    "skip",
                    "--force",  # Force regeneration since this is testing metadata reading
                ]

                result = run_command(
                    cmd, cwd=pathlib.Path.cwd(), message="Running CLI command"
                )

                # Verify the command succeeded
                assert result.returncode == 0, f"Enhance command failed: {result.stderr}"

                # Verify the bot directory still exists
                assert agent_dir.exists(), "Custom agent directory should still exist"
                assert not (project_dir / "app").exists(), (
                    "Default app directory should not be created"
                )

                console.print(
                    "✅ Successfully enhanced project with agent directory from agents-cli-manifest.yaml"
                )

            finally:
                os.chdir(original_cwd)

    @pytest.mark.parametrize("deployment_target", ["cloud_run", "agent_runtime"])
    def test_enhance_with_yaml_config_agent(self, deployment_target: str) -> None:
        """Test that enhance generates working agent.py shim for root_agent.yaml."""
        output_dir = pathlib.Path("target")
        os.makedirs(output_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%H%M%S%f")[:8]
        project_name = f"yaml-{deployment_target[:3]}-{timestamp}"
        project_path = output_dir / project_name

        # Create project directory with YAML config agent
        # Use "my_agent" to avoid conflict with tests/integration/test_agent.py
        project_path.mkdir(parents=True)
        agent_dir = project_path / "my_agent"
        agent_dir.mkdir()

        # Create root_agent.yaml
        yaml_content = """name: my_agent
model: gemini-2.5-flash
instruction: You are a helpful assistant.
"""
        (agent_dir / "root_agent.yaml").write_text(yaml_content)

        # Run scaffold enhance with YAML agent directory
        cmd = [
            "python",
            "-m",
            "google.agents.cli.main",
            "scaffold",
            "enhance",
            ".",
            "--agent-directory",
            "my_agent",
            "--base-template",
            "adk",
            "--deployment-target",
            deployment_target,
            "--auto-approve",
            "--skip-checks",
            "--cicd-runner",
            "skip",
        ]

        run_command(cmd, cwd=project_path, message="Running enhance command")

        # Verify critical files were created
        assert (agent_dir / "__init__.py").exists(), (
            f"__init__.py not found in {agent_dir}"
        )
        assert (agent_dir / "agent.py").exists(), f"agent.py not found in {agent_dir}"

        # Install dependencies and run tests via CLI
        run_command(
            ["python", "-m", "google.agents.cli.main", "install"],
            project_path,
            "Installing dependencies",
            stream_output=False,
        )

        test_env = os.environ.copy()
        test_env["INTEGRATION_TEST"] = "TRUE"

        run_command(
            [
                "uv",
                "run",
                "pytest",
                "tests/integration",
                "--ignore=tests/integration/test_agent.py",
                "-v",
            ],
            project_path,
            "Running integration tests",
            env=test_env,
        )

        console.print(
            f"[bold green]✓[/] YAML config agent test passed for {deployment_target}"
        )

    @pytest.mark.parametrize("deployment_target", ["cloud_run", "agent_runtime"])
    def test_agent_directory_in_different_deployment_targets(
        self, deployment_target: str
    ) -> None:
        """Test that custom agent directories work with different deployment targets."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = pathlib.Path(temp_dir)

            # Generate project name

            timestamp = datetime.now().strftime("%H%M%S%f")[
                :8
            ]  # Include microseconds for uniqueness, shorter
            project_name = f"test-{deployment_target[:3]}-{timestamp}"  # Shorten deployment target name too
            # Account for name normalization (underscores become hyphens)
            normalized_project_name = project_name.replace("_", "-")
            project_path = temp_path / normalized_project_name

            # Create a mock remote template with custom agent directory
            remote_template = temp_path / "mock_remote_template"
            remote_template.mkdir(parents=True)

            # Create template structure
            (remote_template / ".template").mkdir()

            # Create pyproject.toml
            pyproject_content = f"""[project]
name = "test-remote-template"
version = "0.1.0"
description = "Test template with custom agent directory for {deployment_target}"
dependencies = ["google-adk>=1.8.0"]
"""
            (remote_template / "pyproject.toml").write_text(pyproject_content)

            # Create agents-cli-manifest.yaml
            manifest_content = f'''base_template: adk
settings:
  agent_directory: service
  deployment_targets: ["{deployment_target}"]
'''
            (remote_template / "agents-cli-manifest.yaml").write_text(manifest_content)

            # Create agent files in custom directory
            agent_dir = remote_template / "service"
            agent_dir.mkdir()
            (agent_dir / "agent.py").write_text("# Test agent")

            try:
                # Run create command
                cmd = [
                    "python",
                    "-m",
                    "google.agents.cli.main",
                    "create",
                    project_name,
                    "--agent",
                    f"local@{remote_template}",
                    "--deployment-target",
                    deployment_target,
                    "--auto-approve",
                    "--skip-checks",
                    "--output-dir",
                    str(temp_path),
                ]

                result = run_command(
                    cmd, cwd=pathlib.Path.cwd(), message="Running CLI command"
                )

                # Verify the command succeeded
                assert result.returncode == 0, (
                    f"Create command failed for {deployment_target}: {result.stderr}"
                )

                # Verify custom agent directory exists
                service_dir = project_path / "service"
                assert service_dir.exists(), (
                    f"Custom agent directory 'service' not created for {deployment_target}"
                )

                # Verify deployment-specific files use custom directory
                if deployment_target == "cloud_run":
                    dockerfile = project_path / "Dockerfile"
                    if dockerfile.exists():
                        dockerfile_content = dockerfile.read_text()
                        assert "service" in dockerfile_content, (
                            f"Dockerfile should reference custom agent directory for {deployment_target}"
                        )

                console.print(
                    f"✅ Successfully tested custom agent directory with {deployment_target}"
                )

            finally:
                # Cleanup
                if project_path.exists():
                    shutil.rmtree(project_path, ignore_errors=True)
