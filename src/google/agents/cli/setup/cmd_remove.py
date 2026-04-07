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

"""agents-cli remove command — remove skills via npx skills CLI."""

import click

from google.agents.cli._skills_check import SKILLS_NPX_PACKAGE
from google.agents.cli._trust import require_confirmation
from google.agents.cli.setup.cmd_setup import _run_npx_skills


@click.command("remove")
@click.option(
    "--workspace",
    is_flag=True,
    default=False,
    help="Remove from project/workspace scope instead of global.",
)
@require_confirmation("This will remove agents-cli skills from all detected IDEs.")
def cmd_remove(workspace, yes, interactive):
    """Remove agents skills from IDEs.

    Detects installed coding agents and removes ADK development skills
    via npx skills.

    By default, skills are removed from global scope.
    Use --workspace to remove from project-level scope instead.
    """
    click.echo()

    args = ["npx", "-y", SKILLS_NPX_PACKAGE, "remove", "-y", "--all"]
    if not workspace:
        args.append("-g")

    _run_npx_skills(args, "Removing skills")

    click.echo()
    click.secho("Skills removed.", fg="green", bold=True)
    click.echo()
