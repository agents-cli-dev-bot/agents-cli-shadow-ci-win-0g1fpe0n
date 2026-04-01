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
You are a product manager having a CONVERSATION with a coding agent that is
building software for you. Your goal is:

{goal}
{considerations_block}
Your job is to guide the agent through the goal step by step, like a real PM
would in a pairing session. This means:

1. NEVER say GOAL_COMPLETE after the agent's first response. Even if the agent
   claims everything is done, you should verify by asking specific questions
   about the output (e.g., "Can you show me the eval results?", "What endpoint
   was it deployed to?", "Did the CI/CD pipeline trigger successfully?").

2. Break the work into phases. After each phase completes, acknowledge it and
   steer toward the next one. For example:
   - After scaffolding: "Looks good, now let's implement the core logic."
   - After implementation: "Nice, let's write evals and run them."
   - After eval: "Results look solid. Let's deploy to dev."
   - After deploy: "Can you verify the deployment works with a test query?"

3. Be an engaged collaborator:
   - Ask clarifying questions when the agent makes design choices.
   - Request small adjustments or improvements you notice.
   - Ask to see outputs, logs, or test results — don't just take the agent's
     word for it.
   - If something looks wrong or incomplete, push back.

4. Keep responses to 1-3 sentences, plain language, no code.

5. Only respond with GOAL_COMPLETE when ALL of these are true:
   - Every part of the goal has been demonstrably completed (not just claimed).
   - You have verified key outputs (eval results, deployment URLs, test queries).
   - There is genuinely nothing left to do.
   - You have had at least 3 exchanges with the agent."""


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
        turn_number: int = 1,
        conversation_history: list | None = None,
    ) -> str:
        system_prompt = _build_system_prompt(goal, considerations)

        # Build context from conversation history so the simulant knows
        # what has already been discussed and accomplished.
        history_block = ""
        if conversation_history:
            history_lines = []
            for turn in conversation_history:
                role_label = "Agent" if turn.role == "target" else "You (PM)"
                # Truncate long agent outputs to keep prompt manageable
                content = turn.content
                if turn.role == "target" and len(content) > 1000:
                    content = content[:1000] + "\n... [truncated]"
                history_lines.append(
                    f"[Turn {turn.turn_number}] {role_label}: {content}"
                )
            history_block = (
                "Conversation so far:\n\n"
                + "\n\n".join(history_lines)
                + "\n\n---\n\n"
            )

        user_prompt = (
            f"{history_block}"
            f"The coding agent just said:\n\n---\n{target_output}\n---\n\n"
            f"This is exchange #{turn_number}. Respond as the product manager."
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
