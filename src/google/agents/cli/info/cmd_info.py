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

"""Show project configuration, paths, and CLI version."""

from __future__ import annotations

import sys
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import tomllib
    except ModuleNotFoundError:
        import tomli as tomllib

import click

import google.agents.cli as _cli_pkg
from google.agents.cli.__init__ import __version__
from google.agents.cli._output import emit
from google.agents.cli._project import check_cli_version, read_project_config
from google.agents.cli.skills import SKILLS_DATA_DIR

_CLI_INSTALL_PATH = str(Path(_cli_pkg.__file__).parent)


def _find_project_root() -> Path | None:
    """Walk up from cwd to find the nearest directory containing pyproject.toml."""
    current = Path.cwd()
    for parent in [current, *current.parents]:
        if (parent / "pyproject.toml").exists():
            return parent
    return None


@click.command()
@click.option("--json", "as_json", is_flag=True, default=False, help="Output as JSON.")
def cmd_info(as_json: bool) -> None:
    """Show project configuration, paths, and CLI version."""
    project_root = _find_project_root()

    # Check whether this is actually a generated agent project by looking
    # for [tool.google-agents] in pyproject.toml.
    is_agent_project = False
    if project_root is not None:
        pyproject = project_root / "pyproject.toml"
        if pyproject.exists():
            with open(pyproject, "rb") as f:
                data = tomllib.load(f)
            is_agent_project = "google-agents" in data.get("tool", {})

    if project_root is None or not is_agent_project:
        if as_json:
            emit(
                {
                    "cli_version": __version__,
                    "cli_install_path": _CLI_INSTALL_PATH,
                    "skills_data_dir": str(SKILLS_DATA_DIR),
                    "project": None,
                }
            )
        else:
            click.echo(f"CLI version:        {__version__}")
            click.echo(f"CLI install path:   {_CLI_INSTALL_PATH}")
            click.echo(f"Skills data dir:    {SKILLS_DATA_DIR}")
            click.echo()
            click.echo("No agent project found in the current directory or any parent.")
            click.echo("  Run this command from within a project, or create one:")
            click.echo("    google-agents init my-agent")
        return

    cfg = read_project_config(str(project_root))
    check_cli_version(cfg)
    cwd = Path.cwd()
    at_root = cwd == project_root

    info = {
        "cli_version": __version__,
        "cli_install_path": _CLI_INSTALL_PATH,
        "skills_data_dir": str(SKILLS_DATA_DIR),
        "project_root": str(project_root),
        "project_name": cfg.project_name,
        "deployment_target": cfg.deployment_target,
        "agent_directory": cfg.agent_directory,
        "is_a2a": cfg.is_a2a,
        "region": cfg.region,
    }

    if as_json:
        emit(info)
        return

    click.echo(f"CLI version:        {__version__}")
    click.echo(f"CLI install path:   {_CLI_INSTALL_PATH}")
    click.echo(f"Skills data dir:    {SKILLS_DATA_DIR}")
    click.echo()
    click.echo(f"Project root:       {project_root}")
    click.echo(f"Project name:       {cfg.project_name or '(not set)'}")
    click.echo(f"Deployment target:  {cfg.deployment_target}")
    click.echo(f"Agent directory:    {cfg.agent_directory}")
    click.echo(f"Region:             {cfg.region}")
    if cfg.is_a2a:
        click.echo("A2A:                yes")

    if not at_root:
        click.echo()
        click.echo(
            f"Note: you are in {cwd}, which is not the project root.\n"
            f"  Most commands should be run from: {project_root}"
        )
