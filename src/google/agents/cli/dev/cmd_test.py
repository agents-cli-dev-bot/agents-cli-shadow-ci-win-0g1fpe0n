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

"""google-agents test command — run unit and integration tests."""

import click

from google.agents.cli._runner import run


@click.command("test")
@click.option("--unit-only", is_flag=True, default=False, help="Run only unit tests.")
@click.option(
    "--integration-only",
    is_flag=True,
    default=False,
    help="Run only integration tests.",
)
@click.argument("pytest_args", nargs=-1, type=click.UNPROCESSED)
def cmd_test(unit_only, integration_only, pytest_args):
    """Run unit and integration tests.

    \b
    Runs: uv run pytest tests/unit tests/integration
    Extra arguments are passed through to pytest.
    """
    # Sync dev dependencies before running
    run(["uv", "sync", "--dev"], check_err_msg="Failed to sync dev dependencies")

    args = ["uv", "run", "pytest"]

    if unit_only:
        args.append("tests/unit")
    elif integration_only:
        args.append("tests/integration")
    else:
        args.extend(["tests/unit", "tests/integration"])

    if pytest_args:
        args.extend(pytest_args)

    run(args, check_err_msg="Tests failed")
