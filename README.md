# agents-cli

Unified CLI for the full ADK agent development lifecycle: **scaffold, develop, evaluate, and deploy** agents on Google Cloud.

## Prerequisites

- Python 3.10+
- [uv](https://docs.astral.sh/uv/)

## Setup

**For development (working on this repo):**

```bash
uv sync
```

**For global installation (makes `agents-cli` available system-wide):**

```bash
uv run agents-cli setup --dev
```

This installs `agents-cli` as a `uv` tool (global CLI access) and installs bundled ADK development skills to any detected coding agents (Claude Code, Gemini CLI, Cursor, Windsurf, etc.).

Options:
- `--dev` — also installs `agents-cli` as a `uv` tool for global CLI access
- `--dry-run` — preview what would happen without executing
- `--workspace` — install skills at project level instead of globally
- `--skip-auth` — skip the authentication step
- `-i`, `--interactive` — enable interactive authentication prompt if not already authenticated

## CLI Commands

| Phase | Command | Description |
|-------|---------|-------------|
| **Setup** | `agents-cli setup` | Install bundled skills to coding agents |
| | `agents-cli login` | Authenticate with Google Cloud or AI Studio |
| | `agents-cli status` | Show authentication status |
| **Scaffold** | `agents-cli init <name>` | Scaffold a new agent project |
| | `agents-cli enhance` | Add deployment, CI/CD, or RAG to a project |
| | `agents-cli upgrade` | Upgrade project to a newer agents-cli version |
| | `agents-cli extract` | Extract a minimal shareable agent from a project |
| **Develop** | `agents-cli install` | Install project dependencies |
| | `agents-cli dev` | Start local ADK playground |
| | `agents-cli run "prompt"` | Run agent with a single prompt |
| | `agents-cli serve` | Start local agent backend server |
| | `agents-cli inspector` | Launch the A2A Inspector |
| | `agents-cli lint` | Run code quality checks |
| | `agents-cli test` | Run unit and integration tests |
| | `agents-cli info` | Show project configuration and CLI version |
| **Data** | `agents-cli setup-datastore` | Provision datastore infrastructure for RAG agents |
| | `agents-cli data-ingestion` | Run data ingestion for RAG agents |
| | `agents-cli sync-data` | Sync data for Vertex AI Search datastores |
| **Evaluate** | `agents-cli eval` | Run agent evaluations |
| | `agents-cli compare` | Compare two eval result files |
| **Deploy** | `agents-cli secret` | Secret Manager commands |
| | `agents-cli infra dev` | Provision dev infrastructure (optional) |
| | `agents-cli infra prod` | Set up CI/CD pipeline + staging/prod infrastructure |
| | `agents-cli deploy` | Deploy the agent to Google Cloud |
| | `agents-cli register-gemini-enterprise` | Register a deployed agent with Gemini Enterprise |
| **Maintain** | `agents-cli update` | Force reinstall skills to all IDEs |
| | `agents-cli remove` | Remove skills from IDEs |
| | `agents-cli logout` | Remove authentication credentials |

## Project Layout

```
src/google/agents/cli/
  main.py              # Root Click group, registers all commands
  _output.py           # Structured output (emit(), ExitCode)
  _project.py          # read_project_config() — reads [tool.agents-cli] from pyproject.toml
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
- **Config key** — generated projects use `[tool.agents-cli]` in `pyproject.toml`, with creation parameters nested under `[tool.agents-cli.create_params]`.

## Testing

```bash
uv run pytest tests/unittests/ -v     # Unit tests
uv run pytest tests/integration/ -v   # Integration tests
```
