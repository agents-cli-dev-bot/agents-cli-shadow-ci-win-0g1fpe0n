# {{cookiecutter.project_name}}

{{cookiecutter.agent_description}}
{%- if extracted|default(false) %}
Extracted from a project generated with `agents-cli` version `{{ cookiecutter.package_version }}`
{%- else %}
Agent generated with `agents-cli` version `{{ cookiecutter.package_version }}`
{%- endif %}

## Project Structure

```
{{cookiecutter.project_name}}/
├── {{cookiecutter.agent_directory}}/         # Core agent code
│   ├── agent.py               # Main agent logic
{%- if extracted|default(false) %}
│   └── ...                    # Custom modules
{%- else %}
{%- if cookiecutter.deployment_target in ('cloud_run', 'gke') %}
│   ├── fast_api_app.py        # FastAPI Backend server
{%- elif cookiecutter.deployment_target == 'agent_engine' %}
│   ├── agent_engine_app.py    # Agent Engine application logic
{%- endif %}
│   └── app_utils/             # App utilities and helpers
{%- if cookiecutter.is_a2a and cookiecutter.agent_name == 'custom_a2a' %}
│       ├── executor/          # A2A protocol executor implementation
│       └── converters/        # Message converters for A2A protocol
{%- endif %}
{%- if cookiecutter.cicd_runner == 'google_cloud_build' %}
├── .cloudbuild/               # CI/CD pipeline configurations for Google Cloud Build
{%- elif cookiecutter.cicd_runner == 'github_actions' %}
├── .github/                   # CI/CD pipeline configurations for GitHub Actions
{%- endif %}
{%- if cookiecutter.cicd_runner != 'skip' %}
├── deployment/                # Infrastructure and deployment scripts
{%- if cookiecutter.deployment_target == 'gke' %}
│   ├── k8s/                   # Kubernetes manifests for GKE deployment
{%- endif %}
{%- endif %}
├── tests/                     # Unit, integration, and load tests
├── GEMINI.md                  # AI-assisted development guide
{%- endif %}
└── pyproject.toml             # Project dependencies
```
{%- if not extracted|default(false) %}

> 💡 **Tip:** Use [Gemini CLI](https://github.com/google-gemini/gemini-cli) for AI-assisted development - project context is pre-configured in `GEMINI.md`.
{%- endif %}

## Requirements
{%- if extracted|default(false) %}

- **uv**: Python package manager - [Install](https://docs.astral.sh/uv/getting-started/installation/)
- **agents-cli**: ADK development CLI - Install with `uv tool install agents-cli`
{%- else %}

Before you begin, ensure you have:
- **uv**: Python package manager (used for all dependency management in this project) - [Install](https://docs.astral.sh/uv/getting-started/installation/) ([add packages](https://docs.astral.sh/uv/concepts/dependencies/) with `uv add <package>`)
- **agents-cli**: ADK development CLI - Install with `uv tool install agents-cli`
- **Google Cloud SDK**: For GCP services - [Install](https://cloud.google.com/sdk/docs/install)
{%- if cookiecutter.cicd_runner != 'skip' %}
- **Terraform**: For infrastructure deployment - [Install](https://developer.hashicorp.com/terraform/downloads)
{%- endif %}
{%- endif %}


## Quick Start
{%- if extracted|default(false) %}

```bash
agents-cli install && agents-cli dev
```
{%- else %}

Install required packages and launch the local development environment:

```bash
agents-cli install && agents-cli dev
```

{%- endif %}

## Commands

| Command              | Description                                                                                 |
| -------------------- | ------------------------------------------------------------------------------------------- |
| `agents-cli install` | Install dependencies using uv                                                         |
| `agents-cli dev`     | Launch local development environment                                                  |
| `agents-cli lint`    | Run code quality checks                                                               |
{%- if not extracted|default(false) %}
{%- if cookiecutter.settings.get("commands", {}).get("extra", {}) %}
{%- for cmd_name, cmd_value in cookiecutter.settings.get("commands", {}).get("extra", {}).items() %}
| `agents-cli run {{ cmd_name }}`       | {% if cmd_value is mapping %}{% if cmd_value.description %}{{ cmd_value.description }}{% else %}{% if cookiecutter.deployment_target in cmd_value %}{{ cmd_value[cookiecutter.deployment_target] }}{% else %}{{ cmd_value.command if cmd_value.command is string else "" }}{% endif %}{% endif %}{% else %}{{ cmd_value }}{% endif %} |
{%- endfor %}
{%- endif %}
| `agents-cli test`     | Run unit and integration tests                                                        |
{%- if cookiecutter.deployment_target in ('cloud_run', 'gke') %}
| `agents-cli deploy`  | Deploy agent to {{ 'GKE' if cookiecutter.deployment_target == 'gke' else 'Cloud Run' }}                                                                   |
| `agents-cli serve`   | Launch local development server with hot-reload                                             |
{%- elif cookiecutter.deployment_target == 'agent_engine' %}
| `agents-cli deploy`  | Deploy agent to Agent Engine                                                                |
{%- if cookiecutter.is_adk or cookiecutter.is_a2a %}
| `agents-cli register-gemini-enterprise` | Register deployed agent to Gemini Enterprise                    |
{%- endif -%}
{%- endif -%}
{%- if cookiecutter.is_a2a %}
| [A2A Inspector](https://github.com/a2aproject/a2a-inspector) | Launch A2A Protocol Inspector                                                        |
{%- endif %}
{%- if cookiecutter.cicd_runner != 'skip' %}
| `agents-cli infra dev` | Set up development environment resources using Terraform                                |
{%- endif %}
{%- if cookiecutter.data_ingestion %}
| `agents-cli data-ingestion` | Run data ingestion pipeline                                                          |
{%- endif %}

## 🛠️ Project Management

| Command | What It Does |
|---------|--------------|
{%- if extracted|default(false) %}
| `agents-cli enhance` | Add CI/CD pipelines and Terraform infrastructure |
{%- else %}
{%- if cookiecutter.cicd_runner == 'skip' %}
| `agents-cli enhance` | Add CI/CD pipelines and Terraform infrastructure |
{%- endif %}
| `agents-cli infra prod` | One-command setup of entire CI/CD pipeline + infrastructure |
{%- endif %}
| `agents-cli upgrade` | Auto-upgrade to latest version while preserving customizations |
| `agents-cli extract` | Extract minimal, shareable version of your agent |

---
{%- endif %}
{%- if not extracted|default(false) %}

## Development

Edit your agent logic in `{{cookiecutter.agent_directory}}/agent.py` and test with `agents-cli dev` - it auto-reloads on save.
See the [development guide](https://googlecloudplatform.github.io/agent-starter-pack/guide/development-guide) for the full workflow.

## Deployment

```bash
gcloud config set project <your-project-id>
agents-cli deploy
```
{%- if cookiecutter.cicd_runner == 'skip' %}

To add CI/CD and Terraform, run `agents-cli enhance`.
{%- endif %}
To set up your production infrastructure, run `agents-cli infra prod`.
See the [deployment guide](https://googlecloudplatform.github.io/agent-starter-pack/guide/deployment) for details.

## Observability

Built-in telemetry exports to Cloud Trace, BigQuery, and Cloud Logging.
See the [observability guide](https://googlecloudplatform.github.io/agent-starter-pack/guide/observability) for queries and dashboards.
{%- if cookiecutter.is_a2a %}

## A2A Inspector

This agent supports the [A2A Protocol](https://a2a-protocol.org/). Use the [A2A Inspector](https://github.com/a2aproject/a2a-inspector) to test interoperability.
See the [A2A Inspector docs](https://github.com/a2aproject/a2a-inspector) for details.
{%- endif %}
{%- endif %}
