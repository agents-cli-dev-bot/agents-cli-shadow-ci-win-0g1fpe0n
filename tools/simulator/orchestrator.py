# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Core conversation loop between the target agent and the user simulator."""

from __future__ import annotations

import json
import logging
import os
import shutil
import tarfile
import time
import uuid
from pathlib import Path

from tools.simulator.harness import Harness
from tools.simulator.models import (
    ConversationTurn,
    Scenario,
    SimulationResult,
)
from tools.simulator.simulant import Simulant

log = logging.getLogger(__name__)

_DONE_PHRASES = [
    "GOAL_COMPLETE",
]


def _is_done(simulant_response: str) -> bool:
    return any(phrase in simulant_response for phrase in _DONE_PHRASES)


def _build_initial_prompt(scenario: Scenario) -> str:
    """Build the first prompt sent to the target agent."""
    projects = scenario.config.gcp_projects
    project_info = f"Use GCP project {projects.dev} for development."
    if projects.cicd:
        project_info += f" CI/CD project: {projects.cicd}."
    if projects.stg:
        project_info += f" Staging project: {projects.stg}."
    if projects.prd:
        project_info += f" Production project: {projects.prd}."

    auth_info = (
        "You are already authenticated. "
        "gcloud ADC is configured, and GH_TOKEN is set for GitHub CLI — "
        "do NOT run `gcloud auth login`, `gh auth login`, or any interactive auth flows."
    )

    cicd_auth_info = ""
    if os.environ.get("GITHUB_APP_INSTALLATION_ID"):
        cicd_auth_info = (
            "\n\nCI/CD credentials are available as environment variables:\n"
            "- $GH_TOKEN — GitHub PAT (use with --github-pat)\n"
            "- $GITHUB_APP_INSTALLATION_ID — GitHub App Installation ID "
            "(use with --github-app-installation-id)"
        )

    considerations_block = ""
    if scenario.considerations:
        items = "\n".join(f"- {c}" for c in scenario.considerations)
        considerations_block = f"\n\nImplementation requirements:\n{items}"

    return f"""\
{scenario.goal}

{project_info}

{auth_info}{cicd_auth_info}{considerations_block}

Only create/modify files in the CURRENT DIRECTORY and subdirectories. \
Never use ../ or absolute paths."""


def run_scenario(scenario: Scenario, base_dir: Path) -> SimulationResult:
    # Append a short unique ID so concurrent runs don't clash on
    # GCP resources (repos, terraform state, service accounts, etc.).
    run_id = uuid.uuid4().hex[:6]
    scenario.considerations.append(
        f"Use '{scenario.name}-{run_id}' as the project name"
    )

    workdir = base_dir / scenario.name

    # Clean previous run so the target agent always starts from scratch
    if workdir.exists():
        log.info("Cleaning previous run: %s", workdir)
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True)

    harness = Harness(workdir, model=scenario.config.target_model)
    simulant = Simulant(
        model=scenario.config.simulant_model,
        vertex_project=scenario.config.vertex_project,
        vertex_region=scenario.config.vertex_region,
    )

    turns: list[ConversationTurn] = []
    start_time = time.monotonic()

    log.info("Starting scenario: %s", scenario.name)
    log.info("Working directory: %s", workdir)

    try:
        # Initial turn: send the goal to the target agent
        initial_prompt = _build_initial_prompt(scenario)

        # Save the prompt locally so the agent can re-read it at any time
        prompt_file = workdir / "PROMPT.md"
        prompt_file.write_text(initial_prompt, encoding="utf-8")
        log.info("Saved prompt to %s", prompt_file)
        harness_result = harness.send_initial(
            initial_prompt, timeout=scenario.config.timeout_seconds
        )

        elapsed = time.monotonic() - start_time
        turns.append(
            ConversationTurn(
                role="target",
                content=harness_result.text,
                turn_number=1,
                elapsed_seconds=elapsed,
                events=harness_result.events,
            )
        )
        target_text = harness_result.text
        turn_counter = 1

        # Conversation loop
        max_exchanges = scenario.config.max_turns
        while turn_counter < max_exchanges:
            elapsed = time.monotonic() - start_time
            if elapsed > scenario.config.timeout_seconds:
                log.warning("Timeout reached after %.0fs", elapsed)
                break

            # Get simulant response
            turn_counter += 1
            log.info("Turn %d: getting simulant response", turn_counter)
            simulant_response = simulant.respond(
                goal=scenario.goal,
                considerations=scenario.considerations,
                target_output=target_text,
                turn_number=turn_counter,
                conversation_history=turns,
            )

            elapsed = time.monotonic() - start_time
            turns.append(
                ConversationTurn(
                    role="simulant",
                    content=simulant_response,
                    turn_number=turn_counter,
                    elapsed_seconds=elapsed,
                )
            )

            if _is_done(simulant_response):
                log.info(
                    "Simulant signaled GOAL_COMPLETE at turn %d",
                    turn_counter,
                )
                break

            # Send simulant response to target agent
            turn_counter += 1
            log.info("Turn %d: sending to target agent", turn_counter)
            harness_result = harness.send_followup(
                simulant_response, timeout=scenario.config.timeout_seconds
            )

            elapsed = time.monotonic() - start_time
            turns.append(
                ConversationTurn(
                    role="target",
                    content=harness_result.text,
                    turn_number=turn_counter,
                    elapsed_seconds=elapsed,
                    events=harness_result.events,
                )
            )
            target_text = harness_result.text

        total = time.monotonic() - start_time
        result = SimulationResult(
            scenario=scenario.name,
            success=any(
                _is_done(t.content) for t in turns if t.role == "simulant"
            ),
            turns=turns,
            total_seconds=total,
        )

    except Exception as e:
        log.exception("Scenario failed with error")
        total = time.monotonic() - start_time
        result = SimulationResult(
            scenario=scenario.name,
            success=False,
            turns=turns,
            error=str(e),
            total_seconds=total,
        )

    # Write result + transcript exports
    result_path = workdir / "result.json"
    result_path.write_text(
        json.dumps(result.model_dump(), indent=2, default=str),
        encoding="utf-8",
    )
    log.info("Result written to %s", result_path)

    _write_transcript_md(workdir, result, scenario)
    _archive_project_code(workdir)

    return result



def _write_transcript_md(
    workdir: Path, result: SimulationResult, scenario: Scenario
) -> None:
    """Write a human-readable markdown transcript."""
    lines: list[str] = []
    lines.append(f"# Transcript: {scenario.name}")
    lines.append("")
    lines.append(f"**Goal:** {scenario.goal.strip()}")
    lines.append(f"**Target model:** {scenario.config.target_model}")
    lines.append(f"**Simulant model:** {scenario.config.simulant_model}")
    lines.append(
        f"**Result:** {'PASS' if result.success else 'FAIL'} "
        f"({len(result.turns)} turns, {result.total_seconds:.0f}s)"
    )
    if result.error:
        lines.append(f"**Error:** {result.error}")
    lines.append("")
    lines.append("---")
    lines.append("")

    for turn in result.turns:
        role_label = (
            "Target Agent (Gemini)"
            if turn.role == "target"
            else "User Simulator (Claude)"
        )
        lines.append(
            f"## Turn {turn.turn_number} — {role_label} "
            f"[{turn.elapsed_seconds:.0f}s]"
        )
        lines.append("")

        if turn.role == "target" and turn.events:
            # Render tool calls and messages from events
            for event in turn.events:
                event_type = event.get("type")
                if event_type == "tool_use":
                    tool = event.get("tool_name", "?")
                    params = event.get("parameters", {})
                    # Show command for shell commands, path for file ops
                    detail = (
                        params.get("command")
                        or params.get("file_path")
                        or params.get("dir_path")
                        or params.get("name")
                        or ""
                    )
                    if detail:
                        detail = f": `{detail[:120]}`"
                    lines.append(f"**Tool:** `{tool}`{detail}")
                    lines.append("")
                elif event_type == "tool_result":
                    status = event.get("status", "?")
                    output = event.get("output", "")
                    icon = "+" if status == "success" else "x"
                    lines.append(f"**Result [{icon}]:** {status}")
                    if output:
                        # Truncate long outputs
                        preview = output[:300]
                        if len(output) > 300:
                            preview += "..."
                        lines.append(f"```\n{preview}\n```")
                    lines.append("")
                elif event_type == "message":
                    role = event.get("role", "")
                    content = event.get("content", "")
                    if role in ("assistant", "model") and content:
                        lines.append(content)
                        lines.append("")
        else:
            # Simulant turn or target without events
            lines.append(turn.content)
            lines.append("")

        lines.append("---")
        lines.append("")

    path = workdir / "transcript.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    log.info("Transcript markdown written to %s", path)


# Directories that are simulator internals — not generated project code.
_EXCLUDE_DIRS = {".gemini-home", ".agents", ".gemini"}
# Files that are simulator outputs, not project code.
_EXCLUDE_FILES = {"result.json", "transcript.md"}


def _archive_project_code(workdir: Path) -> None:
    """Create a tarball of the generated project code in the workdir."""
    archive_path = workdir / "project-code.tar.gz"

    def _filter(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
        top = info.name.split("/")[0]
        if top in _EXCLUDE_DIRS or info.name in _EXCLUDE_FILES:
            return None
        return info

    with tarfile.open(archive_path, "w:gz") as tar:
        for child in sorted(workdir.iterdir()):
            if child.name in _EXCLUDE_DIRS | _EXCLUDE_FILES:
                continue
            if child.name == archive_path.name:
                continue
            tar.add(child, arcname=child.name, filter=_filter)

    size_mb = archive_path.stat().st_size / (1024 * 1024)
    log.info("Project code archived to %s (%.1f MB)", archive_path, size_mb)
