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

"""google-agents serve command — start local agent backend."""

import click

from google.agents.cli._project import (
    read_project_config,
    require_agent_directory,
    require_project_root,
)
from google.agents.cli._runner import run


@click.command("serve")
@click.option("--host", default="localhost", help="Host to bind to.")
@click.option("--port", default=8000, help="Port to bind to.")
def cmd_serve(host, port):
    """Start the local agent backend server.

    Runs: uv run uvicorn {agent_dir}.fast_api_app:app --host HOST --port PORT --reload
    """
    require_project_root()
    cfg = read_project_config()
    require_agent_directory(cfg)
    args = [
        "uv",
        "run",
        "uvicorn",
        f"{cfg.agent_directory}.fast_api_app:app",
        "--host",
        host,
        "--port",
        str(port),
        "--reload",
    ]
    run(args, check_err_msg="Failed to start backend")
