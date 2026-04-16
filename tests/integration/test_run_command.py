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

"""Integration tests for the ``agents-cli run`` command.

Tests scaffold a real agent project, start a local server, and
exercise the run command with various options (basic query, session
continuity, multimodal file attachment).
"""

from __future__ import annotations

import os
import pathlib
import re
import subprocess
import tempfile
from datetime import datetime

import backoff
import pytest
from rich.console import Console

from tests.integration.utils import run_command, run_query

console = Console()

_CMD_PREFIX = ["python", "-m", "google.agents.cli.main"]
_SESSION_RE = re.compile(r"Session:\s+(\S+)")


@backoff.on_exception(backoff.expo, subprocess.CalledProcessError, max_tries=5, factor=6)
def start_local_server(cwd: pathlib.Path) -> None:
    """Start the local background server by sending a warmup query.

    Retries on failure because A2A servers may accept connections
    before their routes are fully registered.
    """
    run_command(
        [*_CMD_PREFIX, "run", "What can you help me with?"],
        cwd,
        "Starting local server",
    )


def stop_local_server(cwd: pathlib.Path) -> None:
    """Stop the local background server."""
    run_command([*_CMD_PREFIX, "run", "--stop-server"], cwd, "Stopping local server")


def extract_session_id(output: str) -> str | None:
    """Parse ``Session: <id>`` from run command output."""
    match = _SESSION_RE.search(output)
    return match.group(1) if match else None


def create_test_file(
    suffix: str = ".txt", content: bytes = b"test content"
) -> pathlib.Path:
    """Create a temporary file for multimodal tests."""
    f = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    f.write(content)
    f.close()
    return pathlib.Path(f.name)


TARGET_DIR = "target"


def _get_combination() -> tuple[str, str, list[str] | None]:
    """Read the agent combination from ``_TEST_AGENT_COMBINATION``.

    Falls back to ``("adk", "cloud_run", None)`` when the env var is
    not set.  Session type defaults are handled by the CLI itself
    (``--auto-approve`` implies ``in_memory``).
    """
    env = os.environ.get("_TEST_AGENT_COMBINATION")
    if not env:
        return ("adk", "cloud_run", None)

    parts = env.split(",")
    agent, target = parts[0], parts[1]
    extra = parts[2:] if len(parts) > 2 else None
    return (agent, target, extra)


@pytest.fixture(scope="module")
def project_path() -> pathlib.Path:
    """Scaffold a project, install deps, start the local server.

    Yields the project path.  Stops the server on teardown.
    """
    agent, deployment_target, extra_params = _get_combination()
    timestamp = datetime.now().strftime("%H%M%S")
    project_name = f"r-{agent[:4]}-{deployment_target[:3]}-{timestamp}".replace("_", "-")
    project_dir = pathlib.Path(TARGET_DIR) / project_name

    os.makedirs(TARGET_DIR, exist_ok=True)

    # Scaffold the project.
    cmd = [
        "python",
        "-m",
        "google.agents.cli.main",
        "create",
        project_name,
        "--agent",
        agent,
        "--deployment-target",
        deployment_target,
        "--region",
        "europe-west4",
        "--auto-approve",
        "--skip-checks",
    ]
    if extra_params:
        cmd.extend(extra_params)

    run_command(cmd, pathlib.Path(TARGET_DIR), "Scaffolding project")

    # Install dependencies.
    run_command(
        ["python", "-m", "google.agents.cli.main", "install"],
        project_dir,
        "Installing dependencies",
        stream_output=False,
    )

    # Start the local server via a warmup query.
    start_local_server(project_dir)

    yield project_dir

    # Teardown — stop the server.
    try:
        stop_local_server(project_dir)
    except Exception as e:
        console.print(f"[yellow]Warning: failed to stop server: {e}[/]")


class TestRunBasic:
    """Basic run command smoke test."""

    def test_run_returns_response(self, project_path: pathlib.Path) -> None:
        result = run_query(project_path, "What can you help me with?")
        assert result.returncode == 0, (
            f"Run command failed (rc={result.returncode}):\n{result.stderr}"
        )
        assert len(result.stdout.strip()) > 0, "Expected non-empty agent response"


class TestRunWithSessionId:
    """Tests for the ``--session-id`` flag."""

    def test_run_with_session_id(self, project_path: pathlib.Path) -> None:
        # First query — capture session ID.
        result1 = run_query(project_path, "My name is Alice")
        assert result1.returncode == 0, (
            f"First query failed (rc={result1.returncode}):\n{result1.stderr}"
        )
        session_id = extract_session_id(result1.stdout)
        assert session_id is not None, f"Expected session ID in output:\n{result1.stdout}"

        # Second query with same session.
        result2 = run_query(
            project_path,
            "What is my name?",
            extra_args=["--session-id", session_id],
        )
        assert result2.returncode == 0, (
            f"Session query failed (rc={result2.returncode}):\n{result2.stderr}"
        )
        assert len(result2.stdout.strip()) > 0


class TestRunWithFile:
    """Tests for the ``--file`` flag."""

    def test_run_with_file(self, project_path: pathlib.Path) -> None:
        test_file = create_test_file(suffix=".txt", content=b"Hello world")
        try:
            result = run_query(
                project_path,
                "Describe this file",
                extra_args=["--file", str(test_file)],
            )
            assert result.returncode == 0, (
                f"Multimodal query failed (rc={result.returncode}):\n{result.stderr}"
            )
            assert len(result.stdout.strip()) > 0
        finally:
            test_file.unlink(missing_ok=True)
