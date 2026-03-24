# google-agents CLI

Unified CLI for the full ADK agent development lifecycle: **scaffold, develop, evaluate, and deploy** agents on Google Cloud.

## Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/)

## Setup

**For development (working on this repo):**

```bash
uv sync
```

**For global installation (makes `google-agents` available system-wide):**

```bash
uv run google-agents setup --dev
```

This installs `google-agents` as a `uv` tool (global CLI access) and installs bundled ADK development skills to any detected coding agents (Claude Code, Gemini CLI, Cursor, Windsurf, etc.).

Options:
- `--dev` — also installs `google-agents` as a `uv` tool for global CLI access
- `--dry-run` — preview what would happen without executing
- `--workspace` — install skills at project level instead of globally
- `--skip-auth` — skip the authentication step
- `-i`, `--interactive` — enable interactive authentication prompt if not already authenticated

## CLI Commands

| Phase | Command | Description |
|-------|---------|-------------|
| **Setup** | `google-agents setup` | Install bundled skills to coding agents |
| | `google-agents login` | Authenticate with Google Cloud or AI Studio |
| | `google-agents status` | Show authentication status |
| **Scaffold** | `google-agents init <name>` | Scaffold a new agent project |
| | `google-agents enhance` | Add deployment, CI/CD, or RAG to a project |
| | `google-agents upgrade` | Upgrade project to a newer google-agents version |
| | `google-agents extract` | Extract a minimal shareable agent from a project |
| **Develop** | `google-agents install` | Install project dependencies |
| | `google-agents dev` | Start local ADK playground |
| | `google-agents run "prompt"` | Run agent with a single prompt |
| | `google-agents serve` | Start local agent backend server |
| | `google-agents inspector` | Launch the A2A Inspector |
| | `google-agents lint` | Run code quality checks |
| | `google-agents test` | Run unit and integration tests |
| | `google-agents info` | Show project configuration and CLI version |
| **Data** | `google-agents setup-datastore` | Provision datastore infrastructure for RAG agents |
| | `google-agents data-ingestion` | Run data ingestion for RAG agents |
| | `google-agents sync-data` | Sync data for Vertex AI Search datastores |
| **Evaluate** | `google-agents eval` | Run agent evaluations |
| | `google-agents compare` | Compare two eval result files |
| **Deploy** | `google-agents secret` | Secret Manager commands |
| | `google-agents infra dev` | Provision dev infrastructure (optional) |
| | `google-agents infra prod` | Set up CI/CD pipeline + staging/prod infrastructure |
| | `google-agents deploy` | Deploy the agent to Google Cloud |
| | `google-agents register-gemini-enterprise` | Register a deployed agent with Gemini Enterprise |
| **Maintain** | `google-agents update` | Force reinstall skills to all IDEs |
| | `google-agents remove` | Remove skills from IDEs |
| | `google-agents logout` | Remove authentication credentials |

## Project Layout

```
src/google/agents/cli/
  main.py              # Root Click group, registers all commands
  _output.py           # Structured output (emit(), ExitCode)
  _project.py          # read_project_config() — reads [tool.google-agents] from pyproject.toml
  _runner.py           # run() — unified subprocess helper
  _trust.py            # require_confirmation() decorator
  auth.py              # Authentication helpers
  setup/               # Skills install/remove/update + auth commands
  scaffold/            # Project scaffolding (vendored from Agent Starter Pack)
    commands/          # init, enhance, upgrade
    agents/            # Agent templates (adk, adk_a2a, agentic_rag)
    base_templates/    # Base project templates
    deployment_targets/# agent_engine, cloud_run, gke
    utils/             # Template processing, GCP, merge, backup, etc.
  dev/                 # dev, run, serve, lint, test, install, inspector
  data/                # setup-datastore, data-ingestion, sync-data
  eval/                # eval, compare
  deploy/              # deploy, agent_engine
  extract/             # extract command
  infra/               # infra dev (terraform), infra prod (CI/CD)
  register/            # register-gemini-enterprise command
  info/                # info command
  secret/              # Secret Manager commands (set, list, delete)
  skills/              # SKILLS_DATA_DIR path resolution
skills/                # Bundled IDE skills at repo root (cheatsheet, dev-guide, etc.)
```

## Architecture Notes

- **Thin wrappers** — most dev commands just call underlying tools (`adk`, `pytest`, `ruff`, `uv`) via `run()`.
- **Auto dependency sync** — `lint`, `test`, and `eval` run `uv sync` with the right extras before executing.
- **Namespace packages** — `src/google/__init__.py` and `src/google/agents/__init__.py` must NOT exist.
- **Config key** — generated projects use `[tool.google-agents]` in `pyproject.toml`, with creation parameters nested under `[tool.google-agents.create_params]`.

## Testing

```bash
uv run pytest tests/unittests/ -v     # Unit tests
uv run pytest tests/integration/ -v   # Integration tests
```
