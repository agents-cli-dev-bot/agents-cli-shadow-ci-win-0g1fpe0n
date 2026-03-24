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

"""Post-scaffold injection — write coding agent guidance into a newly created project."""

import os

import click

_AGENT_GUIDE = """\
# Coding Agent Guide

---

## Development Phases

### Phase 1: Understand Requirements
Before writing any code, understand the project's requirements, constraints, and success criteria.

### Phase 2: Build and Implement
Implement agent logic in `app/`. Use `uvx google-agents dev` for interactive testing. Iterate based on user feedback.

### Phase 3: The Evaluation Loop (Main Iteration Phase)
Start with 1-2 eval cases, run `uvx google-agents eval`, iterate. Expect 5-10+ iterations.
See the **Evaluation Guide** above for metrics, evalset schema, LLM-as-judge config, and gotchas.

### Phase 4: Pre-Deployment Tests
Run `uvx google-agents test`. Fix issues until all tests pass.

### Phase 5: Deploy to Dev
**Requires explicit human approval.** Run `uvx google-agents deploy` only after user confirms.
See the **Deployment Guide** for details.

### Phase 6: Production Deployment
Ask the user: Option A (simple single-project) or Option B (full CI/CD pipeline).
See the **Deployment Guide** for step-by-step instructions for both options.

## Development Commands

| Command | Purpose |
|---------|---------|
| `uvx google-agents dev` | Interactive local testing |
| `uvx google-agents test` | Run unit and integration tests |
| `uvx google-agents eval` | Run evaluation against evalsets |
| `uvx google-agents eval --all` | Run all evalsets |
| `uvx google-agents lint` | Check code quality |
| `uvx google-agents infra dev` | Set up dev infrastructure (Terraform, optional) |
| `uvx google-agents deploy` | Deploy to dev (requires human approval) |
| `uvx google-agents deploy --prod --yes` | Deploy to production |

---

## Operational Guidelines for Coding Agents

- **Code preservation**: Only modify code directly targeted by the user's request. Preserve all surrounding code, config values (e.g., `model`), comments, and formatting.
- **NEVER change the model** unless explicitly asked. Use `gemini-3-flash-preview` or `gemini-3-pro-preview` for new agents.
- **Model 404 errors**: Fix `GOOGLE_CLOUD_LOCATION` (e.g., `global` instead of `us-central1`), not the model name.
- **ADK tool imports**: Import the tool instance, not the module: `from google.adk.tools.load_web_page import load_web_page`
- **Run Python with `uv`**: `uv run python script.py`.
- **Stop on repeated errors**: If the same error appears 3+ times, fix the root cause instead of retrying.
- **Terraform conflicts** (Error 409): Use `terraform import` instead of retrying creation.
"""


def inject_agents_cli(
    project_dir: str, agent_guidance_filename: str = "GEMINI.md"
) -> None:
    """Write coding agent guidance into a newly scaffolded project.

    Args:
        project_dir: Path to the scaffolded project directory.
        agent_guidance_filename: Name of the coding agent guidance file to write.
    """
    click.echo()
    click.secho(f"Writing {agent_guidance_filename}...", bold=True)
    dest = os.path.join(project_dir, agent_guidance_filename)
    with open(dest, "w", encoding="utf-8") as f:
        f.write(_AGENT_GUIDE)
