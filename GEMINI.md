# agents-cli — AI Coding Agent Guide

> **Scope**: This document is for AI coding agents contributing to the **agents-cli repository itself** (the CLI tool that scaffolds, develops, evaluates, and deploys ADK agents). For guidance on working with **generated projects**, see the bundled skills under `skills/`.

---

## Core Principles for AI Agents

1.  **Preserve and Isolate:** Modify *only* the code segments directly related to the user's request — preserve all surrounding code, comments, and formatting.
2.  **Follow Conventions:** Analyze existing patterns before writing new code; replicate naming, templating logic, and directory structure conventions.
3.  **Template-First Mindset:** The CLI should remain lean with good defaults. Most features belong in templates, not CLI code.
4.  **Search Comprehensively:** A single change often requires updates in multiple places across templates, CLI code, and CI/CD configuration.

---

## Project Architecture Overview

### Package Structure

```
src/google/agents/cli/
├── __init__.py              # __version__
├── main.py                  # Root Click group, registers all commands
├── _output.py               # emit(), ExitCode enum (JSON structured output)
├── _project.py              # read_project_config() — reads [tool.agents-cli] from pyproject.toml
├── _runner.py               # run() — unified subprocess helper
├── _trust.py                # require_confirmation() decorator
├── auth.py                  # Authentication helpers
│
├── setup/                   # Skills installation + auth commands
│   ├── cmd_setup.py         # agents-cli setup — install bundled skills via npx
│   ├── cmd_remove.py        # agents-cli remove — remove skills via npx
│   ├── cmd_update.py        # agents-cli update — update skills via npx
│   └── cmd_auth.py          # agents-cli login/logout/status
│
├── scaffold/                # Project scaffolding (vendored from Agent Starter Pack)
│   ├── commands/
│   │   ├── create.py        # agents-cli init
│   │   ├── enhance.py       # agents-cli enhance
│   │   └── upgrade.py       # agents-cli upgrade
│   ├── utils/               # Template processing, helpers, lock generation
│   ├── agents/              # Agent templates (adk, adk_a2a, agentic_rag)
│   ├── base_templates/      # Base project templates (python/)
│   ├── deployment_targets/  # Deployment overrides (agent_engine, cloud_run, gke)
│   └── resources/           # Locks, docs, IDX configs
│
├── dev/                     # Development commands (thin wrappers)
│   ├── cmd_dev.py           # agents-cli dev — start local playground
│   ├── cmd_run.py           # agents-cli run — run agent with a single prompt
│   ├── cmd_serve.py         # agents-cli serve — start FastAPI backend
│   ├── cmd_inspector.py     # agents-cli inspector — launch A2A Inspector
│   ├── cmd_lint.py          # agents-cli lint — ruff check + format
│   ├── cmd_test.py          # agents-cli test — pytest
│   └── cmd_install.py       # agents-cli install — uv sync
│
├── data/                    # Data/RAG commands
│   ├── cmd_setup_datastore.py  # agents-cli setup-datastore
│   ├── cmd_data_ingestion.py   # agents-cli data-ingestion
│   └── cmd_sync_data.py        # agents-cli sync-data
│
├── eval/                    # Evaluation commands
│   ├── cmd_eval.py          # agents-cli eval
│   └── cmd_compare.py       # agents-cli compare
│
├── deploy/                  # Deployment commands
│   ├── cmd_deploy.py        # agents-cli deploy — dispatches by deployment_target
│   └── agent_engine.py      # Vertex AI Agent Engine deployment logic
│
├── extract/                 # Extract command
│   └── cmd_extract.py       # agents-cli extract — extract minimal shareable agent
│
├── infra/                   # Infrastructure commands
│   ├── cmd_infra.py         # agents-cli infra dev — optional dev terraform
│   └── cmd_cicd.py          # agents-cli infra prod — CI/CD pipeline + staging/prod infra
│
├── register/                # Registration commands
│   └── cmd_register.py      # agents-cli register-gemini-enterprise
│
├── info/                    # Info command
│   └── cmd_info.py          # agents-cli info — show project config and CLI version
│
├── secret/
│   └── cmd_secret.py        # agents-cli secret set/list
│
└── skills/                  # SKILLS_DATA_DIR path resolution
    └── __init__.py          # Resolves to root skills/ (source) or bundled data/ (wheel)

skills/                      # Bundled IDE skills at repo root
├── agents-cli-workflow/
├── agents-cli-adk-code/
├── agents-cli-scaffold/
├── agents-cli-eval/
├── agents-cli-deploy/
├── agents-cli-publish/
└── agents-cli-observability/
```

### Bundled Skills

Skills are installed to coding agents via `agents-cli setup` and provide context-specific guidance for working with generated agent projects.

- **agents-cli-workflow** — Always-active development lifecycle guide. Covers the spec-driven workflow (understand, build, evaluate, deploy), code preservation rules, model selection, and troubleshooting.
- **agents-cli-adk-code** — ADK Python API quick reference. Agent types, tool definitions, orchestration patterns, callbacks, state management, and an index of all ADK documentation pages.
- **agents-cli-scaffold** — Project creation and enhancement guide. Covers `init`, `enhance`, `extract`, `upgrade` commands, template options, deployment targets, and the prototype-first workflow.
- **agents-cli-eval** — Agent evaluation methodology. Eval metrics, evalset schema, the eval-fix loop, LLM-as-judge scoring, tool trajectory matching, and common failure causes.
- **agents-cli-deploy** — Deployment to Google Cloud. Agent Engine vs Cloud Run vs GKE decision matrix, CI/CD pipelines, secrets, service accounts, and rollback.
- **agents-cli-publish** — Platform registration. Gemini Enterprise registration workflows, ADK vs A2A modes, CI/CD examples, and troubleshooting.
- **agents-cli-observability** — Production observability setup. Cloud Trace, prompt-response logging, BigQuery Agent Analytics, third-party integrations (AgentOps, Phoenix, MLflow, etc.), and troubleshooting.

---

### 3-Layer Template System

Template processing follows this hierarchy (later layers override earlier ones):

| Layer | Directory | Purpose |
|-------|-----------|---------|
| 1. Base | `scaffold/base_templates/python/` | Core Jinja scaffolding |
| 2. Deployment | `scaffold/deployment_targets/` | Environment overrides (cloud_run, gke, agent_engine) |
| 3. Agent | `scaffold/agents/*/` | Agent-specific logic and configurations |

### Available Agents and Deployment Targets

| Agent | Description | Supported Targets |
|-------|-------------|-------------------|
| `adk` | Base ADK agent | agent_engine, cloud_run, gke |
| `adk_a2a` | A2A-enabled ADK agent | agent_engine, cloud_run, gke |
| `agentic_rag` | RAG agent with datastore | agent_engine, cloud_run, gke |

### When to Modify What

| Change Type | Where to Modify | Also Check |
|-------------|-----------------|------------|
| Affects ALL generated projects | `scaffold/base_templates/python/` | Deployment targets for conflicts |
| Deployment-specific logic | `scaffold/deployment_targets/<target>/` | Base templates for shared code |
| Agent-specific feature | `scaffold/agents/<agent>/` | Other agents for consistency |
| New CLI command/flag | CLI modules under `src/google/agents/cli/` | Existing commands for patterns |
| CI/CD changes | Both `.github/` AND `.cloudbuild/` | Keep in sync |

---

## Architecture

- **Thin wrappers**: Most commands (`dev`, `run`, `serve`, `lint`, `test`, `install`) are thin wrappers that call underlying tools (`adk`, `pytest`, `ruff`, `uv`) via `run()`, which prints the command before executing.
- **Dependency sync**: `lint`, `test`, and `eval` run `uv sync` with appropriate extras before executing (matching the generated Makefile behavior).
- **Scaffolding**: The `init`, `enhance`, `extract`, `upgrade`, and `infra prod` commands use vendored scaffolding code (originally from Agent Starter Pack). All imports rewritten to `google.agents.cli.scaffold.*`.
- **Project config**: Commands read `[tool.agents-cli]` from the user's `pyproject.toml` to determine agent directory, metadata, etc. Creation parameters like `deployment_target` are nested under `[tool.agents-cli.create_params]`.
- **Skills setup**: Uses `npx skills` CLI to install/remove bundled skills. Always runs in programmatic mode (`-y --all`). Skills source is the local bundled directory at `SKILLS_DATA_DIR`.
- **Post-scaffold injection**: After `agents-cli init`, `inject_agents_cli()` adds `agents-cli` as a dev dependency (auto-detecting local vs published install) and writes the agent guidance file.

---

## CLI Commands

```bash
agents-cli setup              # Install skills to coding agents
agents-cli login              # Authenticate with Google Cloud or AI Studio
agents-cli status             # Show authentication status
agents-cli init my-agent      # Create new agent project
agents-cli dev                # Start local playground (adk web)
agents-cli run "prompt"       # Run agent with a single prompt
agents-cli serve              # Start local agent backend server
agents-cli inspector          # Launch A2A Inspector
agents-cli install            # Install project dependencies
agents-cli test               # Run tests (pytest)
agents-cli lint               # Run linting (ruff)
agents-cli info               # Show project config and CLI version
agents-cli eval               # Run evaluations
agents-cli compare            # Compare two eval result files
agents-cli deploy             # Deploy agent
agents-cli enhance            # Add deployment/CI-CD to project
agents-cli extract            # Extract minimal shareable agent
agents-cli upgrade            # Upgrade project to newer version
agents-cli infra dev          # Provision dev infrastructure
agents-cli infra prod         # Set up CI/CD pipeline
agents-cli secret             # Secret Manager commands
agents-cli setup-datastore    # Provision datastore infra for RAG
agents-cli data-ingestion     # Run data ingestion for RAG
agents-cli sync-data          # Sync Vertex AI Search data
agents-cli register-gemini-enterprise  # Register with Gemini Enterprise
agents-cli update             # Force reinstall skills to all IDEs
agents-cli remove             # Remove skills from IDEs
agents-cli logout             # Remove authentication credentials
```

---

## Building

```bash
uv build --wheel
```

---

## Template Development Workflow

Template changes require a specific workflow because you're modifying Jinja templates, not regular source files.

### Step-by-Step Process

#### 1. Generate a Test Instance

```bash
uv run agents-cli init mytest -p -s -y -d cloud_run --output-dir target
```

Flags: `-p` (prototype), `-s` (skip checks), `-y` (auto-approve), `-d` (deployment target), `--output-dir target` (gitignored output).

#### 2. Initialize Git in the Generated Project

```bash
cd target/mytest && git init && git add . && git commit -m "Initial"
```

#### 3. Develop with Tight Feedback Loops

Make changes directly in `target/mytest/`, test immediately, then use `git diff` to see exactly what changed.

#### 4. Backport Changes to Jinja Templates

Find the source template and apply your changes with appropriate Jinja conditionals.

#### 5. Validate Across Combinations

```bash
# Test your target combination
_TEST_AGENT_COMBINATION="adk,cloud_run,--session-type,in_memory" make lint-templated-agents

# Test alternate agent with same deployment
_TEST_AGENT_COMBINATION="adk_a2a,cloud_run" make lint-templated-agents

# Test same agent with alternate deployment
_TEST_AGENT_COMBINATION="adk,agent_engine" make lint-templated-agents
```

---

## Jinja Templating Rules

### Block Balancing (Critical)

Every opening Jinja block must have a corresponding closing block: `{% if %}` → `{% endif %}`, `{% for %}` → `{% endfor %}`.

### Whitespace Control

Use hyphens to control newlines: `{%-` removes whitespace before, `-%}` removes whitespace after, `{%- -%}` removes both sides.

### Critical Whitespace Patterns

**Conditional imports with blank line separation:**
```jinja
from opentelemetry.sdk.trace import TracerProvider, export
{% if cookiecutter.session_type == "agent_engine" -%}
from vertexai import agent_engines
{% endif %}

from {{cookiecutter.agent_directory}}.app_utils.gcs import create_bucket_if_not_exists
```

**File end newlines:** Ruff requires exactly ONE newline at end of every file. Watch `{%- endif %}` blocks carefully.

---

## Testing Strategy

### Testing Coverage Matrix

| Dimension | Options |
|-----------|---------|
| Agents | adk, adk_a2a, agentic_rag |
| Deployments | cloud_run, gke, agent_engine |
| Session types | in_memory, cloud_sql, agent_engine |

### Makefile Targets

```bash
make test                    # Run all tests (uv run pytest tests)
make test-templated-agents   # Run template pattern tests
make test-e2e                # Run E2E deployment tests (requires .env)
make lint                    # Ruff check/format + ty type check
make lint-templated-agents   # Lint generated templates
make generate-lock           # Regenerate uv.lock files for templates
make install                 # Install all dev dependencies (frozen)
make clean                   # Remove target/ build artifacts
make simulate                # Run agent simulator on Cloud Build (default: support_bot)
```

#### Agent Simulator

Run e2e agent-building scenarios on Cloud Build:

```bash
make simulate                          # support_bot scenario (default)
make simulate SCENARIO=smoke_test      # quick scaffold + eval only
make simulate SCENARIO=rag_agent       # RAG agent with Vector Search
make simulate PROJECT_ID=my-project    # run on a different GCP project
```

Scenarios live in `tools/simulator/scenarios/`. Results are uploaded to `gs://acli-test-cicd-logs-data/simulator/`. See `tools/simulator/README.md` for details.

### Common Test Combinations

```bash
# Cloud Run combinations
_TEST_AGENT_COMBINATION="adk,cloud_run,--session-type,in_memory" make lint-templated-agents

# Agent Engine combinations
_TEST_AGENT_COMBINATION="adk,agent_engine" make lint-templated-agents
_TEST_AGENT_COMBINATION="adk_a2a,agent_engine" make lint-templated-agents

# GKE combinations
_TEST_AGENT_COMBINATION="adk,gke,--session-type,in_memory" make lint-templated-agents

# RAG agent
_TEST_AGENT_COMBINATION="agentic_rag,agent_engine,--datastore,vertex_ai_search" make lint-templated-agents
```

### Minimum Coverage Before PR

- [ ] Your target combination
- [ ] One alternate agent with same deployment target
- [ ] One alternate deployment target with same agent

---

## CI/CD Integration

### Cloud Build (`.cloudbuild/`)

| Pipeline | Purpose |
|----------|---------|
| `ci/test.yaml` | Unit tests on PRs |
| `ci/lint.yaml` | Linting on PRs |
| `ci/test_templated_agents.yaml` | Per-combination template tests |
| `ci/lint_templated_agents.yaml` | Per-combination template linting |
| `ci/test_pipeline_parity.yaml` | Pipeline consistency checks |
| `ci/test_agent_directory.yaml` | Agent directory structure tests |
| `ci/test_remote_template.yaml` | Remote template tests |
| `ci/build_use_wheel.yaml` | Wheel build verification |
| `cd/test_e2e.yaml` | E2E deployment tests (on merge) |
| `cd/test_gemini_enterprise.yaml` | Gemini Enterprise registration (on merge) |

### GitHub Actions (`.github/workflows/`)

- `test-windows.yml` — Windows compatibility tests

### Terraform (`.cloudbuild/terraform/`)

Manages Cloud Build triggers, service accounts, scheduled cleanup, and storage for the CI/CD infrastructure using `acli-test-*` projects.

> **Note on Terraform changes:** The `test-templated-agents` and `lint-templated-agents` CI triggers won't work for validating Terraform changes directly — those pipelines test generated agent projects, not infrastructure code. When modifying Terraform files, validate locally with `cd .cloudbuild/terraform && terraform init -backend=false && terraform validate`, and use `terraform plan -var-file=vars/env.tfvars` to preview changes against the real state.

---

## Import Patterns

All internal imports use the `google.agents.cli` namespace:

```python
from google.agents.cli.scaffold.utils.template import process_template
from google.agents.cli._runner import run
from google.agents.cli._output import emit, ExitCode
```

---

## Key Files Reference

| File | Purpose |
|------|---------|
| `src/google/agents/cli/scaffold/commands/create.py` | Main create command, CLI flags |
| `src/google/agents/cli/scaffold/utils/template.py` | Template processing, `process_template()` |
| `src/google/agents/cli/scaffold/base_templates/python/pyproject.toml` | Generated project metadata |
| `src/google/agents/cli/scaffold/utils/generate_locks.py` | Lock file generation |
| `src/google/agents/cli/scaffold/utils/lock_utils.py` | Lock file path utilities |

---

## Debugging Linting Failures

1. **Identify the exact error** from the diff output
2. **Find the generated file** in `target/`
3. **Trace back to template**: search `src/google/agents/cli/scaffold/` for the filename
4. **Check BOTH branches** of conditionals — test with condition true AND false

### Common Linting Errors

| Error | Cause | Fix |
|-------|-------|-----|
| Missing blank line between imports | Conditional import without proper spacing | Add blank line inside `{% if %}` block |
| Extra blank line | Jinja block creating unwanted newline | Use `{%- endif -%}` |
| Missing newline at end of file | Template ends without final newline | Ensure exactly one blank line at end |
| Line too long | Import statement exceeds limit | Split into multi-line with parentheses |

---

## Common Pitfalls

- **Namespace packages**: `src/google/__init__.py` and `src/google/agents/__init__.py` must NOT exist
- **Config key**: Generated projects use `[tool.agents-cli]` in `pyproject.toml`, with creation parameters nested under `[tool.agents-cli.create_params]`
- **Entry point**: `agents-cli` binary defined in `pyproject.toml` → `google.agents.cli.main:main`
- **Missing conditionals**: Wrap agent-specific code in proper `{% if %}` blocks
- **Dependency conflicts**: Some agents lack certain extras

---

## Pull Request Best Practices

Use `ggh` (not `gh`) for all GitHub CLI operations (creating PRs, listing checks, etc.). It has the same interface as `gh` but is configured for the corp GitHub instance.

### Commit Message Format

```
<type>: <concise summary in imperative mood>
```

**Types**: `fix`, `feat`, `refactor`, `docs`, `test`, `chore`

### PR Labels

When opening a PR that changes files under `skills/`, add the `skills` label: `ggh pr create --label skills ...`

### PR Structure

```markdown
## Summary
- Key change 1
- Key change 2

## Changes
- What was modified and why
```
