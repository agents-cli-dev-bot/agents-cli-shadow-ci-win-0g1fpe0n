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

"""agents-cli infra command — infrastructure provisioning."""

from pathlib import Path

import click

from google.agents.cli._project import require_tool
from google.agents.cli._runner import run


@click.group("infra")
def infra_group():
    """Provision infrastructure for dev or production environments.

    \b
    Subcommands:
      dev   Optional — replicate prod-like infra in your dev environment
      prod  Set up CI/CD pipelines and staging/prod infrastructure
    """
    pass


@infra_group.command("dev")
@click.option("--project", default=None, help="GCP project ID.")
@click.option(
    "--auto-approve",
    "--yes",
    "-y",
    is_flag=True,
    default=False,
    help="Skip Terraform plan confirmation.",
)
@click.option(
    "--interactive",
    "-i",
    is_flag=True,
    default=False,
    help="Enable interactive confirmation prompt.",
)
def cmd_infra_dev(project, auto_approve, interactive):
    """Provision dev infrastructure (optional).

    Runs Terraform in deployment/terraform/dev/ to set up service accounts,
    IAM bindings, and telemetry resources. This is NOT required for deploying —
    use it only when you want prod-like infrastructure in your dev environment.

    \b
    Runs: terraform init + terraform apply in deployment/terraform/dev/
    """
    if not Path("pyproject.toml").exists():
        raise click.UsageError(
            "Run this command from your project root (where pyproject.toml lives)."
        )

    require_tool(
        "terraform",
        "Install Terraform: https://developer.hashicorp.com/terraform/install",
    )

    tf_dir = "deployment/terraform/dev"

    if not Path(tf_dir).is_dir():
        raise click.ClickException(
            f"Terraform directory '{tf_dir}' not found.\n"
            "  Ensure your project was scaffolded with a deployment target that includes Terraform.\n"
            "  Run 'agents-cli enhance' to add deployment infrastructure."
        )

    run(
        ["terraform", f"-chdir={tf_dir}", "init"],
        check_err_msg="Terraform init failed for dev",
    )

    if interactive:
        if not click.confirm("Apply Terraform changes?", default=False):
            click.echo("Aborted.")
            return

    apply_args = ["terraform", f"-chdir={tf_dir}", "apply"]
    if auto_approve:
        apply_args.append("-auto-approve")
    if project:
        apply_args.extend(["-var", f"dev_project_id={project}"])

    run(apply_args, check_err_msg="Terraform apply failed for dev")
