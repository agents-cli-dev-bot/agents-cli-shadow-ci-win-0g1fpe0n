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

"""agents-cli run command — run agent with a single prompt."""

# TODO: add multimodal support (images, audio, video, PDFs) via the ADK Runner
# API directly (types.Part with inline_data or file_uri) once text-only is stable.

import asyncio
import json
import socket
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import click
import httpx
import requests
import vertexai
from a2a.client import ClientConfig, ClientFactory
from a2a.types import (
    AgentCard,
    Message,
    Part,
    Role,
    TaskArtifactUpdateEvent,
    TextPart,
    TransportProtocol,
)
from a2a.utils.constants import AGENT_CARD_WELL_KNOWN_PATH
from google.auth import default as google_auth_default
from google.auth.transport.requests import Request as GoogleAuthRequest

from google.agents.cli._project import (
    ProjectConfig,
    chdir_project_root,
    read_project_config,
    require_agent_directory,
    require_deployment_target,
    require_tool,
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
      Queries the deployed agent (Agent Engine, Cloud Run, or GKE).
    """
    chdir_project_root()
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
            _run_remote_gke(message, cfg)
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
    """Query a deployed Agent Engine instance."""
    meta_path = Path(metadata_file)
    if not meta_path.exists():
        raise click.ClickException(
            f"Deployment metadata file not found: {metadata_file}\n"
            "  Deploy your agent first with: agents-cli deploy\n"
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

    if cfg.is_a2a:
        _run_remote_agent_engine_a2a(message, engine_id, location)
    else:
        _run_remote_agent_engine_adk(message, engine_id, location)


def _run_remote_agent_engine_a2a(message: str, engine_id: str, location: str) -> None:
    """Query an A2A Agent Engine instance via the A2A SDK client."""
    credentials, _ = google_auth_default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    credentials.refresh(GoogleAuthRequest())

    a2a_url = f"https://{location}-aiplatform.googleapis.com/v1beta1/{engine_id}"
    card_url = f"{a2a_url}/a2a/v1/card"
    headers = {
        "Authorization": f"Bearer {credentials.token}",
        "Content-Type": "application/json",
    }

    _query_a2a(card_url, message, headers)


def _print_author_tag(author: str | None, last_author: str | None) -> str | None:
    """Print ``[author]:`` tag when author changes. Returns updated last_author."""
    if author and author != last_author:
        if last_author is not None:
            click.echo()
        click.echo(f"[{author}]: ", nl=False)
        return author
    return last_author


def _run_remote_agent_engine_adk(message: str, engine_id: str, location: str) -> None:
    """Query a non-A2A Agent Engine instance via streaming."""
    client = vertexai.Client(location=location)
    agent = client.agent_engines.get(name=engine_id)

    click.echo(f"[user]: {message}")

    async def _stream() -> None:
        last_author = None
        async for event in agent.async_stream_query(message=message, user_id="cli-user"):
            # Extract author — skip echoed-back user events
            if isinstance(event, dict):
                author = event.get("author")
            else:
                author = getattr(event, "author", None)
            if author == "user":
                continue
            last_author = _print_author_tag(author, last_author)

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
    if cfg.is_a2a:
        card_url = f"{service_url}/a2a/{cfg.agent_directory}{AGENT_CARD_WELL_KNOWN_PATH}"
        _query_a2a(card_url, message, headers)
    else:
        _query_adk_sse(service_url, message, headers)


def _run_remote_gke(message: str, cfg: ProjectConfig) -> None:
    """Query a deployed GKE agent via kubectl port-forward + SSE."""
    require_tool("kubectl", "Install kubectl: https://kubernetes.io/docs/tasks/tools/")

    service_name = cfg.project_name or "agent"

    # Verify the service exists before attempting port-forward
    check_result = run(
        ["kubectl", "get", "service", service_name, "-n", service_name],
        capture=True,
        print_cmd=False,
        check=False,
    )
    if check_result.returncode != 0:
        raise click.ClickException(
            f"Service '{service_name}' not found in namespace '{service_name}'.\n"
            "  Ensure the GKE service is deployed.\n"
            f"  Check with: kubectl get svc -n {service_name}"
        )

    # Find a free local port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        local_port = s.getsockname()[1]

    # Start kubectl port-forward in the background
    pf_proc = subprocess.Popen(
        [
            "kubectl",
            "port-forward",
            f"svc/{service_name}",
            f"{local_port}:8080",
            "-n",
            service_name,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    try:
        # Wait for port-forward to be ready
        _wait_for_port(local_port, timeout=15)

        service_url = f"http://localhost:{local_port}"
        headers = {"Content-Type": "application/json"}

        click.echo(f"Querying GKE service '{service_name}' via port-forward")
        if cfg.is_a2a:
            a2a_base = f"{service_url}/a2a/{cfg.agent_directory}"
            card_url = f"{a2a_base}{AGENT_CARD_WELL_KNOWN_PATH}"
            # Override the card's URL to route through the port-forward
            # tunnel, since the card contains the in-cluster service URL.
            _query_a2a(card_url, message, headers, url=a2a_base)
        else:
            _query_adk_sse(service_url, message, headers)
    finally:
        pf_proc.terminate()
        try:
            pf_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pf_proc.kill()


def _wait_for_port(port: int, timeout: int = 15) -> None:
    """Wait until a local port is accepting connections."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("localhost", port), timeout=1):
                return
        except OSError:
            time.sleep(0.2)
    raise click.ClickException(
        "kubectl port-forward did not become ready in time.\n"
        "  Check cluster connectivity: kubectl cluster-info"
    )


def _query_adk_sse(service_url: str, message: str, headers: dict) -> None:
    """Create a session and stream an SSE response from an ADK FastAPI agent."""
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

    click.echo(f"[user]: {message}")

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

    last_author = None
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
            author = event.get("author")
            if author == "user":
                continue
            last_author = _print_author_tag(author, last_author)
            content = event.get("content")
            if isinstance(content, dict):
                for part in content.get("parts", []):
                    text = part.get("text")
                    if text:
                        click.echo(text, nl=False)

    click.echo()


def _query_a2a(
    card_url: str, message: str, headers: dict, url: str | None = None
) -> None:
    """Query an A2A agent using the A2A SDK client.

    Fetches the agent card, creates a client, sends the message,
    and prints text from the response artifacts.

    Args:
        card_url: URL to fetch the agent card from.
        message: The user message to send.
        headers: HTTP headers (auth, content-type).
        url: Override for the agent card's URL. Needed when the card's
            URL is not directly reachable (e.g. GKE via port-forward).
    """
    asyncio.run(_query_a2a_async(card_url, message, headers, url))


async def _query_a2a_async(
    card_url: str, message: str, headers: dict, url: str | None = None
) -> None:
    """Async implementation of _query_a2a."""
    async with httpx.AsyncClient() as http_client:
        card_resp = await http_client.get(card_url, headers=headers)
    if card_resp.status_code != 200:
        raise click.ClickException(
            f"Failed to fetch agent card (HTTP {card_resp.status_code}):\n"
            f"  {card_resp.text}"
        )
    agent_card = AgentCard(**card_resp.json())
    if url:
        agent_card.url = url

    agent_name = agent_card.name or "agent"
    click.echo(f"[user]: {message}")

    async with httpx.AsyncClient(headers=headers, timeout=120) as client:
        factory = ClientFactory(
            ClientConfig(
                supported_transports=[
                    TransportProtocol.jsonrpc,
                    TransportProtocol.http_json,
                ],
                httpx_client=client,
            )
        )
        a2a_client = factory.create(agent_card)

        msg = Message(
            message_id=str(uuid.uuid4()),
            role=Role.user,
            parts=[Part(root=TextPart(text=message))],
        )

        last_author = None
        async for event in a2a_client.send_message(msg):
            if not isinstance(event, tuple):
                continue
            task, update = event
            # Handle incremental artifact updates (streaming)
            if isinstance(update, TaskArtifactUpdateEvent):
                for part in update.artifact.parts:
                    if isinstance(part.root, TextPart) and part.root.text:
                        last_author = _print_author_tag(agent_name, last_author)
                        click.echo(part.root.text, nl=False)
            # Handle completed tasks with artifacts (non-streaming)
            elif update is None and task.artifacts:
                for artifact in task.artifacts:
                    for part in artifact.parts:
                        if isinstance(part.root, TextPart) and part.root.text:
                            last_author = _print_author_tag(agent_name, last_author)
                            click.echo(part.root.text, nl=False)

    click.echo()
