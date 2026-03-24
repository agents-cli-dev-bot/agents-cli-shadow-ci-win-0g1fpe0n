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

"""google-agents setup-datastore command — provision datastore infrastructure."""

import click

from google.agents.cli._project import read_project_config, require_tool
from google.agents.cli._runner import run


def _require_rag_project(cfg):
    """Raise if the current project is not an agentic_rag project."""
    base_template = cfg.extra.get("base_template", "")
    create_params = cfg.extra.get("create_params", {})
    is_rag = (
        base_template == "agentic_rag"
        or cfg.requires_data_ingestion
        or create_params.get("include_data_ingestion", False)
    )
    if not is_rag:
        raise click.ClickException(
            "This command requires a project with RAG / data ingestion support.\n"
            f"  Current base_template: {base_template or 'not set'}\n\n"
            "  To add RAG capabilities to your project, run:\n"
            "    google-agents enhance"
        )


def _get_datastore_type(cfg):
    """Read datastore type from project config, checking both legacy and current paths."""
    create_params = cfg.extra.get("create_params", {})
    datastore = create_params.get("datastore", "") or cfg.extra.get(
        "datastore_type", ""
    )
    if datastore == "none":
        datastore = ""
    return datastore


@click.command("setup-datastore")
@click.option("--project", default=None, help="GCP project ID.")
@click.option("--region", default=None, help="GCP region.")
def cmd_setup_datastore(project, region):
    """Provision datastore infrastructure for RAG agents.

    \b
    Reads datastore_type from project config and runs the appropriate
    Terraform targets to set up the data backend.
    """
    cfg = read_project_config()
    _require_rag_project(cfg)
    region = region or cfg.region

    datastore_type = _get_datastore_type(cfg)

    if not datastore_type:
        raise click.ClickException(
            "No datastore type configured. "
            "Set datastore under [tool.google-agents.create_params] in pyproject.toml."
        )

    require_tool(
        "terraform",
        "Install Terraform: https://developer.hashicorp.com/terraform/install",
    )

    tf_dir = "deployment/terraform/dev"
    tf_base = ["terraform", f"-chdir={tf_dir}"]

    # Init terraform
    run([*tf_base, "init"], check_err_msg="Terraform init failed")

    if datastore_type == "vertex_ai_vector_search":
        click.echo("🔧 Provisioning Vertex AI Vector Search datastore...")
        targets = [
            "-target=null_resource.vector_search_collection_dev",
            "-target=google_storage_bucket.data_ingestion_PIPELINE_GCS_ROOT",
            "-target=google_project_iam_member.vertexai_pipeline_sa_roles",
        ]
        run(
            [*tf_base, "apply", "-auto-approve", *targets],
            check_err_msg="Vertex AI Vector Search setup failed",
        )

    elif datastore_type == "vertex_ai_search":
        click.echo("🔧 Provisioning Vertex AI Search datastore...")
        run(
            [
                *tf_base,
                "apply",
                "-auto-approve",
                "-target=google_discovery_engine_search_engine.search_engine_dev",
            ],
            check_err_msg="Vertex AI Search setup failed",
        )

    else:
        raise click.ClickException(
            f"Unknown datastore_type: {datastore_type}. "
            "Supported: vertex_ai_vector_search, vertex_ai_search."
        )

    click.echo("✅ Datastore infrastructure provisioned.")
