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

"""google-agents sync-data command — sync data for Vertex AI Search."""

import click

from google.agents.cli._project import read_project_config
from google.agents.cli._runner import run
from google.agents.cli.data.cmd_setup_datastore import (
    _get_datastore_type,
    _require_rag_project,
)


@click.command("sync-data")
@click.option("--project", default=None, help="GCP project ID.")
@click.option("--region", default=None, help="GCP region.")
def cmd_sync_data(project, region):
    """Sync data for Vertex AI Search datastores.

    \b
    Runs the connector sync script for vertex_ai_search datastore type.
    """
    cfg = read_project_config()
    _require_rag_project(cfg)
    region = region or cfg.region
    datastore_type = _get_datastore_type(cfg)

    if datastore_type != "vertex_ai_search":
        raise click.ClickException(
            "sync-data is only supported for vertex_ai_search datastore type. "
            f"Current datastore type: {datastore_type or 'not configured'}"
        )

    click.echo("🔄 Syncing Vertex AI Search data...")
    sync_script = "deployment/terraform/scripts/start_connector_run.py"
    args = ["uv", "run", sync_script]
    if project:
        args.extend(["--project", project])
    if region:
        args.extend(["--region", region])
    collection_id = cfg.extra.get("collection_id", "")
    if collection_id:
        args.extend(["--collection-id", collection_id])

    run(args, check_err_msg="Data sync failed")
    click.echo("✅ Data sync complete.")
