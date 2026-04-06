# Agent Simulator

End-to-end testing tool that validates the full agent-building workflow. Gemini CLI (the target agent) receives requirements from a simulated user, scaffolds a project, implements tools, runs evals, and optionally deploys — while Claude (the simulant) plays the product manager, answering questions and nudging progress.

## Architecture

```
Orchestrator (Python)
    |
    +-- Gemini CLI (target) -- full tool access, builds the agent
    |
    +-- Claude CLI (simulant) -- print mode (-p), zero tools, text only
```

The orchestrator mediates every exchange. Claude runs in print mode with no file/shell access — it receives the target's output as a string and returns a conversational response.

## Running locally

Prerequisites: `gemini` and `claude` CLIs on PATH, gcloud ADC configured, `GH_TOKEN` set if the scenario involves CI/CD.

```bash
# Run a specific scenario
make simulate-smoke-test
make simulate-support-bot

# Run any scenario by path
make simulate SCENARIO=tools/simulator/scenarios/rag_agent.yaml

# With Vertex AI for the simulant (Claude on Vertex)
uv run python -m tools.simulator tools/simulator/scenarios/smoke_test.yaml \
  --vertex-project my-project --vertex-region europe-west1 -v
```

## Running on Cloud Build

```bash
# Defaults to smoke_test scenario
make simulate-remote

# Run a specific scenario
make simulate-remote SCENARIO=support_bot

# Custom project
make simulate-remote SCENARIO=support_bot PROJECT_ID=my-cicd-project
```

The Cloud Build pipeline (`tools/simulator/cloudbuild/simulate.yaml`) installs both CLIs, builds the `agents-cli` wheel, patches `uvx`, and injects `GITHUB_PAT` from Secret Manager for CI/CD scenarios.

## CLI flags

```
python -m tools.simulator <scenario.yaml> [options]

  --base-dir DIR          Working directory root (default: target/simulator)
  --vertex-project ID     GCP project for Claude on Vertex AI
  --vertex-region REGION  Vertex AI region (default: europe-west1)
  --simulant-model MODEL  Override simulant model (default: from scenario)
  -v, --verbose           Debug logging
```

## Scenario format

Scenarios are YAML files under `tools/simulator/scenarios/`:

```yaml
name: support-bot

goal: >
  Build a customer support chatbot that checks order status, resets passwords,
  answers FAQs, and escalates to human support. Deploy it to production using
  Agent Engine across dev/stg/prd projects with CI/CD pipeline.

considerations:
  - "Order IDs follow the format ORD-XXXXX (5 digits)"
  - "Users are already authenticated — we have their email"
  - "Use Agent Engine as the deployment target"

config:
  gcp_projects:
    dev: acli-test-dev
    cicd: acli-test-cicd
    stg: acli-test-stg
    prd: acli-test-prd
  target_model: gemini-3-flash-preview
  max_turns: 100
  timeout_seconds: 3600
```

| Field | Description |
|-------|-------------|
| `name` | Scenario identifier, used as working directory name |
| `goal` | The full requirement sent to Gemini in the initial prompt |
| `considerations` | List of details the simulant uses to answer questions |
| `config.gcp_projects` | GCP projects injected into the initial prompt |
| `config.target_model` | Gemini model for the target agent |
| `config.max_turns` | Max conversation exchanges before stopping |
| `config.timeout_seconds` | Wall-clock timeout for the entire run |

## Outputs

Each run writes to `<base-dir>/<scenario-name>/`:

| File | Contents |
|------|----------|
| `result.json` | Full structured result with turns, events, and timing |
| `transcript.md` | Human-readable markdown transcript with tool calls |

On Cloud Build, results are uploaded to `gs://<project>-logs-data/simulator/<scenario>/<commit-sha>/`.

## How the simulant works

Claude is invoked with `claude -p` (print mode) — a single-shot text generator with zero tool access. It receives a system prompt containing the goal, considerations, and rules, plus the target's latest output. It responds as a product manager in 1–3 sentences. When everything in the goal is complete, it responds with `GOAL_COMPLETE` to end the loop.

A `_sanitize()` function strips any code blocks from Claude's response as a safety net.

## Existing scenarios

| Scenario | File | Scope |
|----------|------|-------|
| `smoke_test` | `scenarios/smoke_test.yaml` | Scaffold + eval only, no deploy |
| `support_bot` | `scenarios/support_bot.yaml` | Full journey: scaffold, implement, eval, CI/CD, deploy to dev/stg/prd |
| `rag_agent` | `scenarios/rag_agent.yaml` | RAG agent with Vector Search, deploy to dev only |
