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

"""agents-cli playground command — start local agent playground."""

import click

from google.agents.cli._project import (
    chdir_project_root,
    read_project_config,
    require_agent_directory,
)
from google.agents.cli._runner import run


@click.command("playground")
@click.option("--port", default=8080, help="Port for the playground server.")
@click.option(
    "--reload_agents/--no-reload_agents",
    default=True,
    help="Enable / disable live reload when agent code changes.",
)
def cmd_playground(port, reload_agents):
    """Start the local agent playground.

    \b
    Runs: uv run adk web .
    """
    chdir_project_root()
    cfg = read_project_config()
    require_agent_directory(cfg)

    args = ["uv", "run", "adk", "web", "."]
    if port != 8080:
        args.extend(["--port", str(port)])
    if reload_agents:
        args.append("--reload_agents")
    run(args, check_err_msg="Failed to start playground")
