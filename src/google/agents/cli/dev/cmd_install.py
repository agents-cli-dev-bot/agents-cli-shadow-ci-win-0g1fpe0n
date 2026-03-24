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

"""google-agents install command — install project dependencies."""

import click

from google.agents.cli._runner import run


@click.command("install")
def cmd_install():
    """Install project dependencies.

    Runs: uv sync
    """
    run(["uv", "sync"], check_err_msg="Failed to install dependencies")
