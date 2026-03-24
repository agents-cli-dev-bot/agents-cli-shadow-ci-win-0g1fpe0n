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

"""google-agents inspector command — launch the A2A Inspector."""

import pathlib

import click

from google.agents.cli._project import (
    read_project_config,
    require_a2a_project,
    require_project_root,
)
from google.agents.cli._runner import run

_INSPECTOR_DIR = pathlib.Path("tools/a2a-inspector")
_INSPECTOR_REPO = "https://github.com/a2aproject/a2a-inspector.git"
_INSPECTOR_COMMIT = "893e4062f6fbd85a8369228ce862ebbf4a025694"


@click.command("inspector")
@click.option(
    "--agent-url",
    default=None,
    help="URL of the A2A agent to connect to.",
)
def cmd_inspector(agent_url):
    """Launch the A2A Inspector for testing A2A agents.

    \b
    Clones the inspector repo if not present, installs dependencies,
    builds the frontend, and starts the backend server.
    """
    require_project_root()
    cfg = read_project_config()
    require_a2a_project(cfg)
    # Step 1: Clone if not present
    if not _INSPECTOR_DIR.exists():
        click.echo("📥 Cloning A2A Inspector...")
        _INSPECTOR_DIR.parent.mkdir(parents=True, exist_ok=True)
        run(
            ["git", "clone", _INSPECTOR_REPO, str(_INSPECTOR_DIR)],
            check_err_msg="Failed to clone A2A Inspector",
        )
        run(
            ["git", "checkout", _INSPECTOR_COMMIT],
            check_err_msg="Failed to checkout inspector commit",
            cwd=str(_INSPECTOR_DIR),
        )

    # Step 2: Install backend dependencies
    click.echo("📦 Installing inspector dependencies...")
    run(
        ["uv", "sync"],
        check_err_msg="Failed to install inspector backend dependencies",
        cwd=str(_INSPECTOR_DIR),
    )

    # Step 3: Install and build frontend
    frontend_dir = _INSPECTOR_DIR / "frontend"
    frontend_bundle = frontend_dir / "public" / "script.js"
    if frontend_dir.exists():
        run(
            ["npm", "install"],
            check_err_msg="Failed to install inspector frontend dependencies",
            cwd=str(frontend_dir),
        )
        if not frontend_bundle.exists():
            click.echo("🔨 Building inspector frontend...")
            run(
                ["npm", "run", "build"],
                check_err_msg="Failed to build inspector frontend",
                cwd=str(frontend_dir),
            )

    # Step 4: Run the inspector backend
    click.echo("\n🔍 Starting A2A Inspector...")
    click.echo("   Open http://localhost:8501 in your browser")
    if agent_url:
        click.echo(f"   Connecting to agent at: {agent_url}")
    click.echo("   Press Ctrl+C to stop\n")

    backend_dir = _INSPECTOR_DIR / "backend"
    run(
        ["uv", "run", "app.py"],
        check_err_msg="Inspector backend failed",
        cwd=str(backend_dir),
    )
