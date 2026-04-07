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
│   ├── cmd_lint.py          # agents-cli lint — ruff check + format
│   ├── cmd_test.py          # agents-cli test — pytest
│   └── cmd_install.py       # agents-cli install — uv sync
│
├── data/                    # Data/RAG commands
│   ├── _helpers.py             # Shared helpers (resolve_project_id, require_rag_project, …)
│   ├── cmd_setup_datastore.py  # agents-cli setup-datastore
│   └── cmd_data_ingestion.py   # agents-cli data-ingestion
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
├── publish/                 # Publish commands
│   └── cmd_publish.py       # agents-cli publish gemini-enterprise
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
| CI/CD changes | `.github/` | May also need to adjust integration or e2e tests |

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
agents-cli publish gemini-enterprise  # Register with Gemini Enterprise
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

`tools/simulator/cloudbuild/` contains relevant cloud build files, and `tools/simulator/containers/` contains Docker images.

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

### Testing Conventions

- **Test the public API, not private functions.** Avoid writing dedicated test classes for `_`-prefixed helpers — they couple tests to implementation details and break on refactors. Instead, test the public command/function and let it exercise internals. If a private function is complex enough to need its own test grid, consider promoting it to a public function in its own module.
- **Mock at boundaries, not internals.** Avoid `@mock.patch` on private functions from the same module — it makes tests brittle because any refactor (rename, inline, extract) breaks them. Mock at external boundaries instead: `subprocess.run`, network calls, filesystem.
- **Use pyfakefs for filesystem tests.** Prefer the `fs` fixture (from pyfakefs) over `tmp_path` + mocks. It provides a fake in-memory filesystem that isolates tests without touching disk:
  ```python
  def test_reads_config(self, fs):
      fs.create_file("/project/pyproject.toml", contents='[project]\nname = "my-agent"\n')
      cfg = read_project_config("/project")
      assert cfg.project_name == "my-agent"
  ```
- **Keep test files aligned with source.** Tests for `src/.../publish/cmd_publish.py` belong in `tests/.../test_publish.py`, not scattered across unrelated directories.
- **Don't over-test.** Prefer a few focused tests on the public function over many small test classes for each private helper. Redundant tests add maintenance burden without improving coverage.

---

## CI/CD Integration

### GitHub Actions (`.github/workflows/`)

All CI/CD pipelines run on GitHub Actions using self-hosted runners with Workload Identity Federation for GCP auth.

### E2E Test Bot Account

The E2E deployment tests use a GitHub bot account (`agents-cli-dev-bot`). The bot password is stored in Secret Manager: `projects/569187589892/secrets/GH_BOT_PASSWORD`. This is needed to set up the GitHub account and access test repositories created during E2E runs.

### Terraform (`.github/terraform/`)

Manages GitHub Actions WIF, service accounts, APIs, storage, and IAM for the CI/CD infrastructure using `agents-cli-test-*` projects.

> **Note on Terraform changes:** Validate locally with `cd .github/terraform && terraform init -backend=false && terraform validate`, and use `terraform plan` to preview changes against the real state.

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

## Code Conventions

- **Single source of truth for constants.** Extract magic strings and repeated values into module-level constants. Import the constant rather than duplicating the string. Example: `METADATA_FILE` is defined once in `deploy/_operation.py` and imported wherever needed.
- **Don't silently swallow exceptions.** Avoid bare `except Exception: pass`. At minimum, log the error with `logging.warning()`. If a silent fallback is intentional (e.g., graceful degradation for optional features), add a comment explaining the rationale.
- **Use `logging.warning()` for all warnings.** Don't use `click.echo(..., err=True)` for warnings — we are converging on `logging` everywhere (see b/499673325). Use `click.echo()` only for normal user-facing CLI output (stdout).
- **Provide actionable error messages.** Tell the user what went wrong AND how to fix it. Example: *"data_ingestion folder is missing — rerun `agents-cli enhance` to restore it"* is better than *"folder not found"*.
- **Comment non-obvious behavior.** If code does something surprising (e.g., overriding a URL because of kubectl port-forward semantics), add a brief comment explaining why. Don't comment obvious code.
- **Python 3.10 compatibility.** The project requires `>=3.10`. Avoid 3.11+ APIs — e.g., use `datetime.timezone.utc` instead of `datetime.UTC`.
- **CLI flag naming.** Follow gcloud conventions. Use `--yes` / `--auto-approve` (via the `@require_confirmation()` decorator in `_trust.py`) for non-interactive mode. Use `--force` only for overwrite/destructive semantics, not as a synonym for auto-approve.
- **Config key placement.** New project-level configuration goes under `[tool.agents-cli.create_params]` in pyproject.toml, not at the `[tool.agents-cli]` top level.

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

### PR Review Guidelines

- **Keep PRs small and focused.** Separate functional changes (renames, refactors, feature additions) into distinct PRs. Don't combine unrelated changes — it makes review harder and increases risk.
- **Check ripple effects.** When renaming a flag, constant, or file, search the entire codebase — templates, tests, docs, and CI configs — for all references. A partial rename is worse than no rename.
