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
import threading

from rich.console import Console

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
    """Helper function to run commands and stream output.

    When *capture* is ``True``, stdout/stderr are captured and returned
    on the ``CompletedProcess`` instead of being streamed or discarded.
    """
    console.print(f"\n[bold blue]{message}...[/]")
    try:
        if capture:
            result = subprocess.run(
                cmd,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=120,
                env=env,
                check=True,
            )
            if result.stdout:
                console.print(result.stdout, highlight=False, markup=False)
            console.print(f"[green]✓[/] {message} completed successfully")
            return result

        # Using Popen to stream output
        with subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=cwd,
            bufsize=1,  # Line-buffered
            env=env,
            encoding="utf-8",
        ) as process:
            if stream_output:
                # Stream stdout and stderr concurrently using threads
                def read_stdout():
                    if process.stdout:
                        for line in process.stdout:
                            console.print(
                                line.rstrip("\r\n"), highlight=False, markup=False
                            )

                def read_stderr():
                    if process.stderr:
                        for line in process.stderr:
                            console.print("[bold red]" + line.rstrip("\r\n"))

                stdout_thread = threading.Thread(target=read_stdout, daemon=True)
                stderr_thread = threading.Thread(target=read_stderr, daemon=True)
                stdout_thread.start()
                stderr_thread.start()
                stdout_thread.join()
                stderr_thread.join()
            else:
                # Consume the output but don't print it
                process.communicate()

            # Wait for the process to complete and get the return code
            returncode = process.wait()

        if returncode != 0:
            raise subprocess.CalledProcessError(returncode, cmd)

        console.print(f"[green]✓[/] {message} completed successfully")
        return subprocess.CompletedProcess(cmd, returncode, "", "")

    except subprocess.CalledProcessError:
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
