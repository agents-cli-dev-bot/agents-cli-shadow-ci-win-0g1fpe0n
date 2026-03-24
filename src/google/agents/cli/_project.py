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

"""Project configuration reader for agent projects."""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

import click

if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import tomllib
    except ModuleNotFoundError:
        import tomli as tomllib


@dataclass
class ProjectConfig:
    """Configuration derived from pyproject.toml [tool.google-agents]."""

    project_name: str = ""
    version: str = "0.0.0"
    deployment_target: str = "none"
    agent_directory: str = "app"
    is_a2a: bool = False
    requires_data_ingestion: bool = False
    region: str = "us-central1"
    extra: dict = field(default_factory=dict)


def read_project_config(project_dir: str | None = None) -> ProjectConfig:
    """Read project metadata from pyproject.toml.

    Looks for [tool.google-agents] section. Falls back to
    sensible defaults if the file or section doesn't exist.

    Args:
        project_dir: Directory containing pyproject.toml.
            Defaults to current working directory.

    Returns:
        ProjectConfig with values from pyproject.toml or defaults.
    """
    root = Path(project_dir) if project_dir else Path.cwd()
    pyproject = root / "pyproject.toml"

    if not pyproject.exists():
        return ProjectConfig()

    with open(pyproject, "rb") as f:
        data = tomllib.load(f)

    # Read project name and version from [project]
    project_section = data.get("project", {})
    project_name = project_section.get("name", "")
    version = project_section.get("version", "0.0.0")

    # Read ASP config from [tool.google-agents]
    asp = data.get("tool", {}).get("google-agents", {})
    create_params = asp.get("create_params", {})

    return ProjectConfig(
        project_name=project_name,
        version=version,
        deployment_target=create_params.get("deployment_target", "none"),
        agent_directory=asp.get("agent_directory", "app"),
        is_a2a=asp.get("is_a2a", False),
        requires_data_ingestion=create_params.get("include_data_ingestion", False),
        region=asp.get("region", "us-central1"),
        extra={
            k: v
            for k, v in asp.items()
            if k
            not in {
                "agent_directory",
                "is_a2a",
                "region",
                "create_params",
            }
        },
    )


def check_cli_version(cfg: ProjectConfig) -> None:
    """Warn if the running CLI version doesn't match the version that scaffolded the project.

    Compares ``asp_version`` from ``[tool.google-agents]`` with the running
    ``__version__``.  Emits a warning with upgrade guidance when there is a
    mismatch; never blocks execution.
    """
    asp_version = cfg.extra.get("asp_version")
    if not asp_version:
        return

    from google.agents.cli import __version__

    def _parse(v: str) -> tuple[int, ...]:
        return tuple(int(x) for x in v.split("."))

    try:
        project_ver = _parse(asp_version)
        cli_ver = _parse(__version__)
    except Exception:
        return

    if cli_ver < project_ver:
        click.echo(
            f"\n⚠️  Version mismatch: project was scaffolded with google-agents {asp_version},"
            f" running {__version__}.\n"
            f"   Upgrade the CLI: uv tool install google-agents@{asp_version}\n"
        )
    elif cli_ver > project_ver:
        click.echo(
            f"\n⚠️  Version mismatch: project was scaffolded with google-agents {asp_version},"
            f" running {__version__}.\n"
            "   Upgrade the project: google-agents upgrade\n"
        )


# ---------------------------------------------------------------------------
# Prerequisite guards — reusable checks for CLI commands
# ---------------------------------------------------------------------------


def require_project_root() -> None:
    """Raise if pyproject.toml is missing from the working directory."""
    if not Path("pyproject.toml").exists():
        raise click.ClickException(
            "No pyproject.toml found in the current directory.\n"
            "  Run this command from your project root, or create a project first:\n"
            "    google-agents init my-agent"
        )


def require_agent_directory(cfg: ProjectConfig) -> None:
    """Raise if the configured agent_directory doesn't exist."""
    agent_path = Path(cfg.agent_directory)
    if not agent_path.is_dir():
        raise click.ClickException(
            f"Agent directory '{cfg.agent_directory}' not found.\n"
            "  Ensure you're in the project root and that the directory exists.\n"
            "  The agent_directory is configured in [tool.google-agents] in pyproject.toml."
        )


def require_deployment_target(cfg: ProjectConfig) -> None:
    """Raise if no deployment target is configured."""
    if cfg.deployment_target in ("none", ""):
        raise click.ClickException(
            "No deployment target configured.\n"
            "  Set deployment_target in [tool.google-agents] in pyproject.toml,\n"
            "  or add deployment support to your project:\n"
            "    google-agents enhance"
        )


def require_a2a_project(cfg: ProjectConfig) -> None:
    """Raise if the project is not an A2A agent."""
    if not cfg.is_a2a:
        raise click.ClickException(
            "This command requires an A2A agent project (is_a2a = true).\n"
            "  To add A2A support to your project, run:\n"
            "    google-agents enhance"
        )


def require_tool(name: str, install_hint: str = "") -> None:
    """Raise if a CLI tool is not found on PATH."""
    if shutil.which(name) is None:
        msg = f"'{name}' is not installed or not on PATH."
        if install_hint:
            msg += f"\n  {install_hint}"
        raise click.ClickException(msg)
