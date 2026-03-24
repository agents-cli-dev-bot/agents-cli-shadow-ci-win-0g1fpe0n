"""User simulator — invokes Claude in print mode (zero tool access)."""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess

log = logging.getLogger(__name__)


def _build_system_prompt(goal: str, considerations: list[str]) -> str:
    considerations_block = ""
    if considerations:
        items = "\n".join(f"- {c}" for c in considerations)
        considerations_block = f"\nImplementation considerations:\n{items}\n"

    return f"""\
You are a product manager interacting with a coding agent that is building
software for you. Your goal is:

{goal}
{considerations_block}
Rules:
- Respond as the product manager would — answer questions, confirm decisions,
  provide requirements.
- Keep responses to 1-3 sentences, plain language, no code.
- If the agent seems done with the current phase, nudge it toward the next step
  implied by the goal.
- If everything in the goal is complete, respond with exactly: GOAL_COMPLETE"""


def _sanitize(text: str) -> str:
    """Strip markdown code blocks as a safety net."""
    return re.sub(r"```[\s\S]*?```", "[code removed]", text).strip()


class Simulant:
    def __init__(
        self,
        model: str = "claude-sonnet-4-6",
        vertex_project: str | None = None,
        vertex_region: str = "europe-west1",
    ) -> None:
        self.model = model
        self.vertex_project = vertex_project
        self.vertex_region = vertex_region

    def respond(
        self,
        goal: str,
        considerations: list[str],
        target_output: str,
        timeout: int = 120,
    ) -> str:
        system_prompt = _build_system_prompt(goal, considerations)
        user_prompt = (
            f"The coding agent just said:\n\n---\n{target_output}\n---\n\n"
            "Respond as the product manager."
        )

        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}

        # Use Claude on Vertex AI when configured (ADC auth, no API key needed)
        if self.vertex_project:
            env["CLAUDE_CODE_USE_VERTEX"] = "1"
            env["ANTHROPIC_VERTEX_PROJECT_ID"] = self.vertex_project
            env["CLOUD_ML_REGION"] = self.vertex_region
            log.info("Simulant using Vertex AI (project=%s, region=%s)",
                     self.vertex_project, self.vertex_region)

        cmd = [
            "claude",
            "-p",
            "--model",
            self.model,
            "--output-format",
            "json",
            "--tools",
            "",
            "--no-session-persistence",
            "--system-prompt",
            system_prompt,
            user_prompt,
        ]

        log.debug("Simulant cmd: claude --bare -p --model %s ...", self.model)

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )

        if result.returncode != 0:
            raise RuntimeError(
                f"Claude exited with code {result.returncode}: "
                f"stderr={result.stderr} stdout={result.stdout[:500]}"
            )

        # Parse JSON output to extract the result text
        try:
            parsed = json.loads(result.stdout)
            response_text = parsed.get("result", result.stdout)
        except json.JSONDecodeError:
            response_text = result.stdout

        response = _sanitize(response_text.strip())
        log.info("Simulant response: %s", response)
        return response
