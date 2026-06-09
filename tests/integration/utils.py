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

from __future__ import annotations

import pathlib
import subprocess

from rich.console import Console

from google.agents.cli._runner import run

console = Console()

_CMD_PREFIX = ["python", "-m", "google.agents.cli.main"]


def run_command(
    cmd: list[str],
    cwd: pathlib.Path | None,
    message: str,
    *,
    stream_output: bool = True,
    env: dict | None = None,
    capture: bool = False,
) -> subprocess.CompletedProcess:
    """Helper function to run commands using the unified runner."""
    console.print(f"\n[bold blue]{message}...[/]")
    try:
        result = run(
            cmd,
            cwd=cwd,
            capture=capture,
            env=env,
            print_cmd=False,  # We print our own message
        )
        console.print(f"[green]✓[/] {message} completed successfully")
        return result
    except Exception:
        console.print(f"[bold red]Error: {message}[/]")
        raise


def run_query(
    cwd: pathlib.Path,
    message: str,
    extra_args: list[str] | None = None,
) -> subprocess.CompletedProcess:
    """Run ``agents-cli run <message>`` and capture the output."""
    # Add --start-server by default so integration test queries can leverage
    # the same shared background server rather than creating a new one each time.
    cmd = [*_CMD_PREFIX, "run", "--start-server", message]
    if extra_args:
        cmd.extend(extra_args)

    try:
        return run_command(cmd, cwd, "Running agent query", capture=True)
    except subprocess.CalledProcessError as e:
        # Return instead of raising so callers can assert on returncode.
        return subprocess.CompletedProcess(
            cmd, e.returncode, e.stdout or "", e.stderr or ""
        )
