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

"""Gemini CLI subprocess management.

Uses --output-format stream-json to capture the full JSONL transcript
including tool calls, tool results, and messages. Streams events to
stderr in real time for observability.

Uses GEMINI_CLI_HOME to run Gemini in an isolated environment with
only agents-cli skills — no user extensions or third-party skills.
"""

from __future__ import annotations

import json
import logging
import os
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

_REAL_GEMINI_DIR = Path.home() / ".gemini"
_AUTH_FILE = "google_accounts.json"

# Env vars whose values must be scrubbed from all output to prevent leaks.
_SECRET_ENV_KEYS = frozenset(
    {
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "GITHUB_PAT",
        "ANTHROPIC_API_KEY",
        "GOOGLE_API_KEY",
    }
)


def _collect_secrets() -> list[str]:
    """Collect current secret values from the environment for redaction."""
    return [
        v for k, v in os.environ.items() if k in _SECRET_ENV_KEYS and v and len(v) > 4
    ]


def _redact(text: str, secrets: list[str]) -> str:
    """Replace any secret value found in text with a placeholder."""
    for secret in secrets:
        text = text.replace(secret, "***REDACTED***")
    return text


@dataclass
class HarnessResult:
    """Holds both the text response and raw JSONL events from a Gemini turn."""

    text: str
    events: list[dict[str, Any]]


def _parse_and_stream(process: subprocess.Popen, secrets: list[str]) -> HarnessResult:
    """Read JSONL lines from the process stdout, stream to stderr, collect."""
    if not process.stdout:
        raise ValueError("process.stdout is None")

    events: list[dict[str, Any]] = []
    text_parts: list[str] = []

    for raw_line in process.stdout:
        line = _redact(raw_line.strip(), secrets)
        if not line:
            continue

        # Stream raw line to stderr for real-time observability
        sys.stderr.write(f"  >> {line[:200]}\n")
        sys.stderr.flush()

        try:
            event = json.loads(line)
            events.append(event)

            event_type = event.get("type")
            if event_type == "message":
                role = event.get("role", "")
                content = event.get("content", "")
                if role in ("assistant", "model") and content:
                    text_parts.append(content)
            elif event_type == "tool_use":
                tool = event.get("tool_name", "?")
                log.info("  Tool call: %s", tool)
            elif event_type == "tool_result":
                status = event.get("status", "?")
                log.info("  Tool result: %s", status)
        except json.JSONDecodeError:
            text_parts.append(line)

    process.wait()
    text = "\n".join(text_parts).strip()
    return HarnessResult(text=text, events=events)


def _setup_clean_gemini_home(base_dir: Path, skills_dir: Path, workdir: Path) -> Path:
    """Create an isolated GEMINI_CLI_HOME with only auth + our skills.

    Directory layout:
        <base_dir>/.gemini-home/
            .gemini/
                google_accounts.json   (copied from real ~/.gemini/)
                settings.json          (minimal defaults)
                projects.json          (pre-registers workdir)
            .agents/
                skills/
                    agents-cli-*/   (symlinked from our bundled skills)
    """
    gemini_home = (base_dir / ".gemini-home").resolve()
    gemini_dir = gemini_home / ".gemini"
    agents_skills = gemini_home / ".agents" / "skills"

    if gemini_home.exists():
        log.info("Removing stale Gemini home: %s", gemini_home)
        shutil.rmtree(gemini_home)

    gemini_dir.mkdir(parents=True)
    agents_skills.mkdir(parents=True)

    # Copy auth credentials
    real_auth = _REAL_GEMINI_DIR / _AUTH_FILE
    if real_auth.exists():
        shutil.copy2(real_auth, gemini_dir / _AUTH_FILE)
        log.info("Copied auth credentials to clean home")
    else:
        log.warning("No auth file found at %s", real_auth)

    # Copy settings but strip MCP servers and extensions
    real_settings = _REAL_GEMINI_DIR / "settings.json"
    if real_settings.exists():
        settings_data = json.loads(real_settings.read_text(encoding="utf-8"))
        # Remove things we don't want in the clean environment
        settings_data.pop("mcpServers", None)
        settings_data.pop("extensions", None)
        (gemini_dir / "settings.json").write_text(
            json.dumps(settings_data, indent=2) + "\n", encoding="utf-8"
        )
        log.info("Copied settings (stripped MCP/extensions)")
    else:
        (gemini_dir / "settings.json").write_text("{}\n", encoding="utf-8")

    # Pre-register the workdir in projects.json so Gemini doesn't crash
    # on getShortId lookup. Format: {"projects": {"/abs/path": "short-id"}}
    projects_data = {
        "projects": {
            str(workdir.resolve()): workdir.name,
        }
    }
    (gemini_dir / "projects.json").write_text(
        json.dumps(projects_data, indent=2) + "\n", encoding="utf-8"
    )

    # Symlink our bundled skills
    for skill_dir in sorted(skills_dir.iterdir()):
        if skill_dir.is_dir() and (skill_dir / "SKILL.md").exists():
            link = agents_skills / skill_dir.name
            link.symlink_to(skill_dir.resolve())
            log.info("  Linked skill: %s", skill_dir.name)

    log.info("Clean Gemini home created at %s", gemini_home)
    return gemini_home


class Harness:
    def __init__(
        self,
        workdir: Path,
        model: str = "gemini-flash-latest",
        skills_dir: Path | None = None,
    ) -> None:
        self.workdir = workdir
        self.model = model
        self.workdir.mkdir(parents=True, exist_ok=True)
        self._secrets = _collect_secrets()

        # Block parent-directory skill discovery by creating a local
        # .agents/skills/ in the workdir — Gemini stops walking up when
        # it finds one.
        local_agents = self.workdir / ".agents" / "skills"
        local_agents.mkdir(parents=True, exist_ok=True)

        # Clean up any .git directory brought by Cloud Build source upload
        # and set up a git identity so the agent doesn't waste turns on it.
        git_dir = self.workdir / ".git"
        if git_dir.exists():
            shutil.rmtree(git_dir)
            log.info("Removed stale .git from workdir")
        subprocess.run(
            ["git", "init"],
            cwd=self.workdir,
            capture_output=True,
            check=False,
        )
        subprocess.run(
            ["git", "config", "user.email", "simulator@test.example.com"],
            cwd=self.workdir,
            capture_output=True,
            check=False,
        )
        subprocess.run(
            ["git", "config", "user.name", "Simulator"],
            cwd=self.workdir,
            capture_output=True,
            check=False,
        )

        # Resolve skills directory (default: repo root skills/)
        if skills_dir is None:
            repo_root = Path(__file__).parent.parent.parent
            skills_dir = repo_root / "skills"
        self.skills_dir = skills_dir

        # Set up isolated Gemini environment
        self.gemini_home = _setup_clean_gemini_home(
            workdir.parent, self.skills_dir, self.workdir
        )

    def send_initial(self, prompt: str, timeout: int = 300) -> HarnessResult:
        cmd = [
            "gemini",
            "-y",
            "--model",
            self.model,
            "-o",
            "stream-json",
            prompt,
        ]
        return self._run(cmd, timeout)

    def send_followup(self, message: str, timeout: int = 300) -> HarnessResult:
        cmd = [
            "gemini",
            "-r",
            "latest",
            "-y",
            "--model",
            self.model,
            "-o",
            "stream-json",
            message,
        ]
        return self._run(cmd, timeout)

    def _run(self, cmd: list[str], timeout: int) -> HarnessResult:
        log.info("Harness running: %s", shlex.join(cmd[:6]) + " ...")
        env = {
            k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "VIRTUAL_ENV")
        }
        env["GEMINI_CLI_HOME"] = str(self.gemini_home)
        # Ensure Vertex AI auth is set (works with ADC in Cloud Build)
        env.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "true")

        process = subprocess.Popen(
            cmd,
            cwd=self.workdir,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )

        try:
            result = _parse_and_stream(process, self._secrets)
        except Exception:
            process.kill()
            raise

        stderr_out = process.stderr.read() if process.stderr else ""
        stderr_out = _redact(stderr_out, self._secrets)
        if process.returncode != 0:
            log.warning(
                "Gemini exit code %d, stderr: %s",
                process.returncode,
                stderr_out[:500],
            )

        log.info(
            "Harness captured %d events, %d chars text",
            len(result.events),
            len(result.text),
        )
        return result
