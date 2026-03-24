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

"""google-agents secret command — manage GCP Secret Manager secrets."""

import sys

import click

from google.agents.cli._runner import run


@click.group("secret")
def secret_group():
    """Secret Manager commands."""
    pass


@secret_group.command("set")
@click.argument("key")
@click.option(
    "--value",
    default=None,
    help="Secret value. If not provided, reads from stdin.",
)
@click.option(
    "--project",
    default=None,
    help="GCP project ID.",
)
def cmd_secret_set(key, value, project):
    """Create or update a secret in GCP Secret Manager.

    Equivalent to:
        echo -n VALUE | gcloud secrets create KEY --data-file=-

    If KEY already exists, creates a new version instead.
    """
    if value is not None:
        data = value.encode()
    else:
        click.echo(f"Enter value for '{key}' (Ctrl-D to finish):")
        data = sys.stdin.buffer.read()

    # Try create first, then versions add if it already exists
    create_args = ["gcloud", "secrets", "create", key, "--data-file=-"]
    if project:
        create_args.extend(["--project", project])
    result = run(
        create_args,
        capture=True,
        print_cmd=False,
        check=False,
        input_data=data,
    )
    if result.returncode == 0:
        click.secho(f"  ✅ Secret '{key}' created.", fg="green")
        return

    # Secret may already exist — add a new version
    versions_args = ["gcloud", "secrets", "versions", "add", key, "--data-file=-"]
    if project:
        versions_args.extend(["--project", project])
    result2 = run(
        versions_args,
        capture=True,
        print_cmd=False,
        check=False,
        input_data=data,
    )
    if result2.returncode == 0:
        click.secho(f"  ✅ Secret '{key}' updated.", fg="green")
    else:
        stderr2 = (
            result2.stderr
            if isinstance(result2.stderr, str)
            else result2.stderr.decode()
        )
        stderr1 = (
            result.stderr if isinstance(result.stderr, str) else result.stderr.decode()
        )
        error = stderr2 or stderr1
        click.secho(f"  ❌ Failed to set secret '{key}': {error}", fg="red")
        raise SystemExit(1)


@secret_group.command("list")
@click.option(
    "--project",
    default=None,
    help="GCP project ID.",
)
def cmd_secret_list(project):
    """List secrets in GCP Secret Manager.

    Equivalent to: gcloud secrets list
    """
    args = ["gcloud", "secrets", "list"]
    if project:
        args += ["--project", project]
    run(args, check_err_msg="Failed to list secrets", print_cmd=False)


@secret_group.command("delete")
@click.argument("secret_name")
@click.option("--project", default=None, help="GCP project ID.")
@click.option(
    "--interactive",
    "-i",
    is_flag=True,
    default=False,
    help="Prompt for confirmation.",
)
def cmd_secret_delete(secret_name, project, interactive):
    """Delete a secret from Secret Manager."""
    if interactive:
        if not click.confirm(f"Delete secret '{secret_name}'?", default=False):
            click.echo("Aborted.")
            return
    args = ["gcloud", "secrets", "delete", secret_name, "--quiet"]
    if project:
        args.extend(["--project", project])
    run(args, check_err_msg=f"Failed to delete secret '{secret_name}'", print_cmd=False)
    click.secho(f"  Secret '{secret_name}' deleted.", fg="green")
