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

"""agents-cli data-ingestion command — run data ingestion pipelines."""

from pathlib import Path

import click

from google.agents.cli._project import read_project_config
from google.agents.cli._runner import run
from google.agents.cli.data.cmd_setup_datastore import (
    _get_datastore_type,
    _require_rag_project,
)


@click.command("data-ingestion")
@click.option("--project", default=None, help="GCP project ID.")
@click.option("--region", default=None, help="GCP region.")
def cmd_data_ingestion(project, region):
    """Run data ingestion for RAG agents.

    \b
    For vertex_ai_vector_search: submits the ingestion pipeline.
    For vertex_ai_search: uploads sample data and syncs connector.
    """
    cfg = read_project_config()
    _require_rag_project(cfg)
    region = region or cfg.region
    datastore_type = _get_datastore_type(cfg)

    if not datastore_type:
        raise click.ClickException(
            "No datastore type configured. "
            "Set datastore under [tool.agents-cli.create_params] in pyproject.toml."
        )

    if not Path("data_ingestion").is_dir():
        raise click.ClickException(
            "data-ingestion requires a data_ingestion/ folder but it is missing.\n"
            "  Run 'google-agents enhance' to restore it."
        )

    if datastore_type == "vertex_ai_vector_search":
        click.echo("📊 Submitting Vector Search ingestion pipeline...")
        pipeline_dir = "data_ingestion/data_ingestion_pipeline"
        run(
            ["uv", "sync"],
            cwd=pipeline_dir,
            check_err_msg="Failed to sync data ingestion dependencies",
        )
        args = [
            "uv",
            "run",
            "python",
            "submit_pipeline.py",
        ]
        if project:
            args.extend(["--project", project])
        if region:
            args.extend(["--region", region])
        collection_id = cfg.extra.get("collection_id", "")
        if collection_id:
            args.extend(["--collection-id", collection_id])
        run(args, cwd=pipeline_dir, check_err_msg="Data ingestion pipeline failed")

    elif datastore_type == "vertex_ai_search":
        click.echo("📊 Running Vertex AI Search data ingestion...")
        ingestion_dir = "data_ingestion"
        run(
            ["uv", "sync"],
            cwd=ingestion_dir,
            check_err_msg="Failed to sync data ingestion dependencies",
        )
        # Upload sample data to GCS
        run(
            [
                "uv",
                "run",
                "python",
                "-c",
                "from data_ingestion_pipeline import upload_sample_data; upload_sample_data()",
            ],
            cwd=ingestion_dir,
            check_err_msg="Sample data upload failed",
        )
        # Sync connector
        sync_script = "deployment/terraform/scripts/start_connector_run.py"
        sync_args = ["uv", "run", sync_script]
        if project:
            sync_args.extend(["--project", project])
        if region:
            sync_args.extend(["--region", region])
        collection_id = cfg.extra.get("collection_id", "")
        if collection_id:
            sync_args.extend(["--collection-id", collection_id])
        run(sync_args, check_err_msg="Connector sync failed")

    else:
        raise click.ClickException(
            f"Unknown datastore_type: {datastore_type}. "
            "Supported: vertex_ai_vector_search, vertex_ai_search."
        )

    click.echo("✅ Data ingestion complete.")
