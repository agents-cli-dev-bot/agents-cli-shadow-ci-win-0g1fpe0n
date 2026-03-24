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

"""google-agents run command — run agent with a single prompt."""

# TODO: add multimodal support (images, audio, video, PDFs) via the ADK Runner
# API directly (types.Part with inline_data or file_uri) once text-only is stable.

import asyncio
import json
import tempfile

import click

from google.agents.cli._project import (
    ProjectConfig,
    read_project_config,
    require_agent_directory,
    require_deployment_target,
    require_project_root,
)
from google.agents.cli._runner import run


@click.command("run")
@click.argument("message")
@click.option(
    "--remote",
    is_flag=True,
    default=False,
    help="Query the deployed agent instead of running locally.",
)
@click.option(
    "--metadata-file",
    default="deployment_metadata.json",
    show_default=True,
    help="Path to Agent Engine deployment metadata file.",
)
def cmd_run(message: str, remote: bool, metadata_file: str):
    """Run the agent with a single prompt (non-interactive).

    MESSAGE is the prompt to send to the agent.

    \b
    Local mode (default):
      Runs: uv run adk run {agent_dir} --replay <temp_file>

    \b
    Remote mode (--remote):
      Queries the deployed agent (Agent Engine or Cloud Run).
    """
    require_project_root()
    cfg = read_project_config()

    if not remote:
        _run_local(message, cfg)
    else:
        require_deployment_target(cfg)
        if cfg.deployment_target == "agent_engine":
            _run_remote_agent_engine(message, metadata_file, cfg)
        elif cfg.deployment_target == "cloud_run":
            _run_remote_cloud_run(message, cfg)
        elif cfg.deployment_target == "gke":
            raise click.ClickException(
                "Remote run is not yet supported for GKE deployments."
            )
        else:
            raise click.ClickException(
                f"Unknown deployment target: {cfg.deployment_target}"
            )


def _run_local(message: str, cfg: ProjectConfig) -> None:
    """Run the agent locally via adk replay."""
    require_agent_directory(cfg)

    replay_data = json.dumps({"state": {}, "queries": [message]})

    with tempfile.NamedTemporaryFile(
        encoding="utf-8", mode="w", suffix=".json", delete=False
    ) as f:
        f.write(replay_data)
        replay_path = f.name

    run(
        ["uv", "run", "adk", "run", cfg.agent_directory, "--replay", replay_path],
        check_err_msg="Agent run failed",
    )


def _run_remote_agent_engine(
    message: str, metadata_file: str, cfg: ProjectConfig
) -> None:
    """Query a deployed Agent Engine instance via streaming."""
    from pathlib import Path

    meta_path = Path(metadata_file)
    if not meta_path.exists():
        raise click.ClickException(
            f"Deployment metadata file not found: {metadata_file}\n"
            "  Deploy your agent first with: google-agents deploy\n"
            "  Or specify a custom path with: --metadata-file <path>"
        )

    with open(meta_path, encoding="utf-8") as f:
        metadata = json.load(f)

    engine_id = metadata.get("remote_agent_engine_id")
    if not engine_id:
        raise click.ClickException(
            f"No 'remote_agent_engine_id' found in {metadata_file}.\n"
            "  Re-deploy your agent to regenerate this file."
        )

    # Extract location from resource name: projects/P/locations/L/reasoningEngines/E
    parts = engine_id.split("/")
    if len(parts) >= 4 and parts[2] == "locations":
        location = parts[3]
    else:
        location = cfg.region

    click.echo(f"Querying Agent Engine: {engine_id}")

    import vertexai

    client = vertexai.Client(location=location)
    agent = client.agent_engines.get(name=engine_id)

    async def _stream() -> None:
        async for event in agent.async_stream_query(
            message=message, user_id="cli-user"
        ):
            # Events may have various structures — print text content
            if hasattr(event, "content") and hasattr(event.content, "parts"):
                for part in event.content.parts:
                    if hasattr(part, "text") and part.text:
                        click.echo(part.text, nl=False)
            elif isinstance(event, dict):
                content = event.get("content")
                if isinstance(content, dict):
                    for part in content.get("parts", []):
                        text = part.get("text")
                        if text:
                            click.echo(text, nl=False)
            elif hasattr(event, "text"):
                click.echo(event.text, nl=False)

    asyncio.run(_stream())
    click.echo()


def _run_remote_cloud_run(message: str, cfg: ProjectConfig) -> None:
    """Query a deployed Cloud Run agent via SSE."""
    import requests

    service_name = cfg.project_name or "agent"
    region = cfg.region

    # Get service URL via gcloud
    result = run(
        [
            "gcloud",
            "run",
            "services",
            "describe",
            service_name,
            f"--region={region}",
            "--format=value(status.url)",
        ],
        capture=True,
        print_cmd=False,
        check=False,
    )
    if result.returncode != 0 or not result.stdout.strip():
        raise click.ClickException(
            f"Could not determine Cloud Run service URL for '{service_name}'"
            f" in region '{region}'.\n"
            "  Ensure the service is deployed and you have the correct permissions."
        )
    service_url = result.stdout.strip()

    # Get identity token for authentication
    token_result = run(
        ["gcloud", "auth", "print-identity-token"],
        capture=True,
        print_cmd=False,
        check=False,
    )
    if token_result.returncode != 0 or not token_result.stdout.strip():
        raise click.ClickException(
            "Could not obtain identity token.\n  Run: gcloud auth login"
        )
    token = token_result.stdout.strip()

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    click.echo(f"Querying Cloud Run service: {service_url}")

    # Create a session
    session_url = f"{service_url}/apps/app/users/cli-user/sessions"
    session_resp = requests.post(session_url, headers=headers, json={}, timeout=30)
    if not session_resp.ok:
        raise click.ClickException(
            f"Failed to create session (HTTP {session_resp.status_code}):\n"
            f"  {session_resp.text}"
        )
    session_data = session_resp.json()
    session_id = session_data.get("id")

    # Send message via SSE
    run_url = f"{service_url}/run_sse"
    payload = {
        "app_name": "app",
        "user_id": "cli-user",
        "session_id": session_id,
        "new_message": {
            "role": "user",
            "parts": [{"text": message}],
        },
    }

    with requests.post(
        run_url, headers=headers, json=payload, stream=True, timeout=120
    ) as resp:
        if not resp.ok:
            raise click.ClickException(
                f"Failed to run agent (HTTP {resp.status_code}):\n  {resp.text}"
            )
        for line in resp.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data: "):
                continue
            data_str = line[len("data: ") :]
            try:
                event = json.loads(data_str)
            except json.JSONDecodeError:
                continue
            content = event.get("content")
            if isinstance(content, dict):
                for part in content.get("parts", []):
                    text = part.get("text")
                    if text:
                        click.echo(text, nl=False)

    click.echo()
