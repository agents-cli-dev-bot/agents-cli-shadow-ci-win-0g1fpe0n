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

"""
Integration test for Gemini Enterprise registration.

This test validates the full workflow for both ADK and A2A agents:
1. Templating a sample agent
2. Installing dependencies
3. Deploying to Agent Engine (uses gcloud default project)
4. Registering with Gemini Enterprise
5. Cleaning up (deleting Gemini Enterprise registration and Agent Engine)

Tests:
- ADK agent registration workflow
- A2A agent registration workflow (with agent card fetching)

Environment variables required:
- ID: The Gemini Enterprise app resource name (or GEMINI_ENTERPRISE_APP_ID for backward compatibility)

Prerequisites:
- Authenticated with gcloud (gcloud auth application-default login)
- Default project set (gcloud config set project <PROJECT_ID>)
"""

import json
import logging
import os
import subprocess
from collections.abc import Generator
from datetime import datetime
from pathlib import Path

import pytest
import requests
import vertexai
from google.auth import default
from google.auth.transport.requests import Request as GoogleAuthRequest

from google.agents.cli.register.cmd_register import (
    parse_agent_engine_id,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

DEFAULT_REGION = "us-central1"
TARGET_DIR = "target"


def run_command(
    cmd: list[str],
    capture_output: bool = False,
    check: bool = True,
    cwd: str | None = None,
    env: dict | None = None,
) -> subprocess.CompletedProcess:
    """Run a shell command with enhanced error handling"""
    cmd_str = " ".join(cmd)
    logger.info(f"\n▶ Running command: {cmd_str}")

    command_env = os.environ.copy()
    if env:
        command_env.update(env)

    try:
        if capture_output:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=check,
                cwd=cwd,
                env=command_env,
            )
        else:
            result = subprocess.run(
                cmd, check=check, cwd=cwd, env=command_env, text=True
            )

        return result

    except subprocess.CalledProcessError as e:
        error_msg = (
            f"\n❌ Command failed with exit code {e.returncode}\nCommand: {cmd_str}"
        )
        if e.stdout:
            error_msg += f"\nStdout: {e.stdout}"
        if e.stderr:
            error_msg += f"\nStderr: {e.stderr}"
        logger.error(error_msg)
        raise
    except Exception as e:
        error_msg = (
            f"\n❌ Unexpected error running command\nCommand: {cmd_str}\nError: {e!s}"
        )
        logger.error(error_msg)
        raise


@pytest.mark.skipif(
    not os.environ.get("RUN_GEMINI_ENTERPRISE_TEST"),
    reason="Gemini Enterprise test is skipped by default. Set RUN_GEMINI_ENTERPRISE_TEST=1 to run.",
)
class TestGeminiEnterpriseRegistration:
    """Test class for Gemini Enterprise registration workflow (ADK and A2A agents)"""

    @pytest.fixture
    def registered_agent(self) -> Generator[tuple[str, str | None, Path], None, None]:
        """
        Fixture that creates, deploys, and registers an ADK agent with Gemini Enterprise.

        Yields:
            Tuple of (agent_engine_id, agent_resource_name, project_path)
        """
        gemini_app_id = os.environ.get("ID") or os.environ.get(
            "GEMINI_ENTERPRISE_APP_ID"
        )
        if not gemini_app_id:
            pytest.skip(
                "ID or GEMINI_ENTERPRISE_APP_ID environment variable is required for this test"
            )

        logger.info("\n" + "=" * 80)
        logger.info("🚀 Starting Gemini Enterprise Registration Test Setup")
        logger.info("=" * 80)

        existing_agent_engine_id = os.environ.get("EXISTING_AGENT_ENGINE_ID")
        skip_deployment = existing_agent_engine_id is not None

        agent_engine_id = None
        agent_resource_name = None
        project_path = None

        try:
            if skip_deployment:
                logger.info(
                    f"⏩ Using existing Agent Engine ID: {existing_agent_engine_id}"
                )
                agent_engine_id = existing_agent_engine_id
                project_path = Path(TARGET_DIR) / "existing-agent"
                os.makedirs(project_path, exist_ok=True)

                metadata = {"remote_agent_engine_id": agent_engine_id}
                with open(
                    project_path / "deployment_metadata.json", "w", encoding="utf-8"
                ) as f:
                    json.dump(metadata, f)

            else:
                os.makedirs(TARGET_DIR, exist_ok=True)

                timestamp = datetime.now().strftime("%H%M%S%f")[:8]
                project_name = f"gemini-test-{timestamp}"
                project_path = Path(TARGET_DIR) / project_name

                logger.info(f"\n📦 Step 1: Creating agent project: {project_name}")
                run_command(
                    [
                        "uv",
                        "run",
                        "google-agents",
                        "init",
                        project_name,
                        "--agent",
                        "adk",
                        "--deployment-target",
                        "agent_engine",
                        "--output-dir",
                        TARGET_DIR,
                        "--auto-approve",
                        "--skip-checks",
                    ]
                )

                assert project_path.exists(), (
                    f"Project directory {project_path} was not created"
                )
                logger.info(f"✅ Project created at {project_path}")

                logger.info("\n📥 Step 2: Installing dependencies")
                run_command(
                    ["uv", "run", "google-agents", "install"], cwd=str(project_path)
                )
                logger.info("✅ Dependencies installed")

                logger.info("\n🚀 Step 3: Deploying to Agent Engine")
                run_command(
                    ["uv", "run", "google-agents", "deploy"],
                    cwd=str(project_path),
                )

                metadata_file = project_path / "deployment_metadata.json"
                assert metadata_file.exists(), (
                    "deployment_metadata.json was not created"
                )

                with open(metadata_file, encoding="utf-8") as f:
                    metadata = json.load(f)

                agent_engine_id = metadata.get("remote_agent_engine_id")
                assert agent_engine_id, (
                    "Agent Engine ID not found in deployment metadata"
                )
                logger.info(f"✅ Agent deployed to Agent Engine: {agent_engine_id}")

            logger.info("\n🔗 Step 4: Registering with Gemini Enterprise")
            register_result = run_command(
                [
                    "uv",
                    "run",
                    "google-agents",
                    "register-gemini-enterprise",
                ],
                cwd=str(project_path),
                env={"ID": gemini_app_id},
                capture_output=True,
            )

            lines = register_result.stdout.splitlines()
            for i, line in enumerate(lines):
                if "Agent Name:" in line:
                    name_parts = []
                    for j in range(i + 1, len(lines)):
                        next_line = lines[j].strip()
                        if (
                            not next_line
                            or next_line.startswith("🔗")
                            or next_line.startswith("http")
                        ):
                            break
                        name_parts.append(next_line)
                    if name_parts:
                        agent_resource_name = "".join(name_parts)
                    break

            logger.info("✅ Agent successfully registered with Gemini Enterprise")
            if agent_resource_name:
                logger.info(f"   Agent Resource Name: {agent_resource_name}")

            yield agent_engine_id, agent_resource_name, project_path

        finally:
            logger.info("\n🧹 Cleanup: Deleting deployed resources")

            if agent_resource_name:
                try:
                    logger.info(
                        f"Deleting Gemini Enterprise registration: {agent_resource_name}"
                    )

                    credentials, _ = default()
                    auth_req = GoogleAuthRequest()
                    credentials.refresh(auth_req)
                    access_token = credentials.token

                    if agent_engine_id:
                        project_id = agent_engine_id.split("/")[1]
                    else:
                        project_id = agent_resource_name.split("/")[1]

                    url = f"https://discoveryengine.googleapis.com/v1alpha/{agent_resource_name}"
                    headers = {
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json",
                        "X-Goog-User-Project": project_id,
                    }

                    response = requests.delete(url, headers=headers, timeout=30)
                    response.raise_for_status()

                    logger.info(
                        "✅ Gemini Enterprise registration deleted successfully"
                    )
                except Exception as e:
                    logger.error(
                        f"Failed to delete Gemini Enterprise registration: {e}"
                    )

            if agent_engine_id and not skip_deployment:
                try:
                    parsed = parse_agent_engine_id(agent_engine_id)
                    if parsed:
                        project_id = parsed["project"]
                        location = parsed["location"]

                        client = vertexai.Client(project=project_id, location=location)

                        logger.info(f"Deleting Agent Engine: {agent_engine_id}")
                        client.agent_engines.delete(name=agent_engine_id)
                        logger.info("✅ Agent Engine deleted successfully")
                    else:
                        logger.warning(
                            f"Could not parse Agent Engine ID: {agent_engine_id}"
                        )

                except Exception as e:
                    logger.error(f"Failed to cleanup Agent Engine: {e}")
            elif skip_deployment:
                logger.info("⏩ Skipping Agent Engine cleanup (using existing)")

            logger.info("\n" + "=" * 80)
            logger.info("✅ Cleanup Completed")
            logger.info("=" * 80)

    def test_adk_registration_workflow(
        self, registered_agent: tuple[str, str | None, Path]
    ) -> None:
        """Test the full workflow of ADK agent registration with Gemini Enterprise."""
        agent_engine_id, agent_resource_name, project_path = registered_agent

        assert agent_engine_id, "Agent Engine ID should not be empty"
        assert "/" in agent_engine_id, "Agent Engine ID should be a resource path"
        logger.info(f"✅ Verified Agent Engine ID: {agent_engine_id}")

        assert agent_resource_name, "Agent resource name should not be empty"
        assert "projects/" in agent_resource_name, (
            "Agent resource name should be a resource path"
        )
        logger.info(
            f"✅ Verified Gemini Enterprise registration: {agent_resource_name}"
        )

        assert project_path.exists(), "Project directory should exist"
        logger.info(f"✅ Verified project directory: {project_path}")

        metadata_file = project_path / "deployment_metadata.json"
        assert metadata_file.exists(), "deployment_metadata.json should exist"
        logger.info("✅ Verified deployment metadata file exists")

        logger.info("\n" + "=" * 80)
        logger.info("✅ ADK (Agent Engine) Gemini Enterprise Registration Test Passed")
        logger.info("=" * 80)

    @pytest.fixture
    def registered_a2a_agent(
        self,
    ) -> Generator[tuple[str, str | None, Path, str], None, None]:
        """
        Fixture that creates, deploys, and registers an A2A agent with Gemini Enterprise.
        Uses Cloud Run deployment for A2A agents.

        Yields:
            Tuple of (service_url, agent_resource_name, project_path, agent_card_url)
        """
        gemini_app_id = os.environ.get("ID") or os.environ.get(
            "GEMINI_ENTERPRISE_APP_ID"
        )
        if not gemini_app_id:
            pytest.skip(
                "ID or GEMINI_ENTERPRISE_APP_ID environment variable is required for this test"
            )

        logger.info("\n" + "=" * 80)
        logger.info("🚀 Starting A2A Gemini Enterprise Registration Test Setup")
        logger.info("=" * 80)

        existing_service_url = os.environ.get("EXISTING_SERVICE_URL")
        skip_deployment = existing_service_url is not None

        service_url = None
        service_name = None
        agent_resource_name = None
        project_path = None
        agent_card_url = None

        try:
            if skip_deployment:
                logger.info(f"⏩ Using existing service URL: {existing_service_url}")
                service_url = existing_service_url
                service_name = None
                project_path = Path(TARGET_DIR) / "existing-service"
                os.makedirs(project_path, exist_ok=True)

                project_id_result = run_command(
                    ["gcloud", "config", "get-value", "project"],
                    capture_output=True,
                )
                gcp_project_id = project_id_result.stdout.strip()

                agent_card_url = f"{service_url}/a2a/app/.well-known/agent-card.json"
                logger.info(f"✅ Agent card URL: {agent_card_url}")

            else:
                os.makedirs(TARGET_DIR, exist_ok=True)

                timestamp = datetime.now().strftime("%H%M%S%f")[:8]
                project_name = f"a2a-test-{timestamp}"
                project_path = Path(TARGET_DIR) / project_name

                logger.info(f"\n📦 Step 1: Creating A2A agent project: {project_name}")
                run_command(
                    [
                        "uv",
                        "run",
                        "google-agents",
                        "init",
                        project_name,
                        "--agent",
                        "adk_a2a",
                        "--deployment-target",
                        "cloud_run",
                        "--output-dir",
                        TARGET_DIR,
                        "--auto-approve",
                        "--skip-checks",
                    ]
                )

                assert project_path.exists(), (
                    f"Project directory {project_path} was not created"
                )
                logger.info(f"✅ A2A project created at {project_path}")

                logger.info("\n📥 Step 2: Installing dependencies")
                run_command(
                    ["uv", "run", "google-agents", "install"], cwd=str(project_path)
                )
                logger.info("✅ Dependencies installed")

                logger.info("\n🚀 Step 3: Deploying A2A agent to Cloud Run")
                run_command(
                    ["uv", "run", "google-agents", "deploy"],
                    cwd=str(project_path),
                )

                project_id_result = run_command(
                    ["gcloud", "config", "get-value", "project"],
                    capture_output=True,
                )
                gcp_project_id = project_id_result.stdout.strip()

                project_number_result = run_command(
                    [
                        "gcloud",
                        "projects",
                        "describe",
                        gcp_project_id,
                        "--format=value(projectNumber)",
                    ],
                    capture_output=True,
                )
                project_number = project_number_result.stdout.strip()

                service_name = project_name

                service_url = (
                    f"https://{service_name}-{project_number}.{DEFAULT_REGION}.run.app"
                )

                logger.info(f"✅ A2A agent deployed to Cloud Run: {service_url}")

                agent_card_url = f"{service_url}/a2a/app/.well-known/agent-card.json"
                logger.info(f"✅ Agent card URL: {agent_card_url}")

            logger.info("\n🔗 Step 4: Registering A2A agent with Gemini Enterprise")
            register_result = run_command(
                [
                    "uv",
                    "run",
                    "google-agents",
                    "register-gemini-enterprise",
                ],
                cwd=str(project_path),
                env={"ID": gemini_app_id, "AGENT_CARD_URL": agent_card_url},
                capture_output=True,
            )

            lines = register_result.stdout.splitlines()
            for i, line in enumerate(lines):
                if "Agent Name:" in line:
                    name_parts = []
                    for j in range(i + 1, len(lines)):
                        next_line = lines[j].strip()
                        if (
                            not next_line
                            or next_line.startswith("🔗")
                            or next_line.startswith("http")
                        ):
                            break
                        name_parts.append(next_line)
                    if name_parts:
                        agent_resource_name = "".join(name_parts)
                    break

            logger.info("✅ A2A agent successfully registered with Gemini Enterprise")
            if agent_resource_name:
                logger.info(f"   Agent Resource Name: {agent_resource_name}")

            yield service_url, agent_resource_name, project_path, agent_card_url

        finally:
            logger.info("\n🧹 Cleanup: Deleting deployed A2A resources")

            if agent_resource_name:
                try:
                    logger.info(
                        f"Deleting Gemini Enterprise registration: {agent_resource_name}"
                    )

                    credentials, _ = default()
                    auth_req = GoogleAuthRequest()
                    credentials.refresh(auth_req)
                    access_token = credentials.token

                    project_id = agent_resource_name.split("/")[1]

                    url = f"https://discoveryengine.googleapis.com/v1alpha/{agent_resource_name}"
                    headers = {
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json",
                        "X-Goog-User-Project": project_id,
                    }

                    response = requests.delete(url, headers=headers, timeout=30)
                    response.raise_for_status()

                    logger.info(
                        "✅ Gemini Enterprise registration deleted successfully"
                    )
                except Exception as e:
                    logger.error(
                        f"Failed to delete Gemini Enterprise registration: {e}"
                    )

            if service_name:
                try:
                    logger.info(f"Deleting Cloud Run service: {service_name}")
                    run_command(
                        [
                            "gcloud",
                            "run",
                            "services",
                            "delete",
                            service_name,
                            "--region",
                            DEFAULT_REGION,
                            "--quiet",
                        ],
                        check=False,
                    )
                    logger.info("✅ Cloud Run service deleted successfully")
                except Exception as e:
                    logger.error(f"Failed to cleanup Cloud Run service: {e}")

            logger.info("\n" + "=" * 80)
            logger.info("✅ Cleanup Completed")
            logger.info("=" * 80)

    def test_a2a_registration_workflow(
        self, registered_a2a_agent: tuple[str, str | None, Path, str]
    ) -> None:
        """Test the full workflow of A2A agent registration with Gemini Enterprise."""
        service_url, agent_resource_name, project_path, agent_card_url = (
            registered_a2a_agent
        )

        assert service_url, "Service URL should not be empty"
        assert service_url.startswith("https://"), "Service URL should be HTTPS"
        logger.info(f"✅ Verified Cloud Run service URL: {service_url}")

        assert agent_card_url, "Agent card URL should not be empty"
        assert ".well-known/agent-card.json" in agent_card_url, (
            "Agent card URL should contain .well-known/agent-card.json path"
        )
        logger.info(f"✅ Verified Agent Card URL: {agent_card_url}")

        assert agent_resource_name, "Agent resource name should not be empty"
        assert "projects/" in agent_resource_name, (
            "Agent resource name should be a resource path"
        )
        logger.info(
            f"✅ Verified Gemini Enterprise registration: {agent_resource_name}"
        )

        assert project_path.exists(), "Project directory should exist"
        logger.info(f"✅ Verified project directory: {project_path}")

        logger.info("\n" + "=" * 80)
        logger.info("✅ A2A Gemini Enterprise Registration Test Passed")
        logger.info("=" * 80)
