# Benchmark Documentation

This directory contains benchmark definitions for testing Agent CLI skills and commands, along with historical performance registry.

## Prerequisites

Before running evaluations locally, ensure you have:
1.  **Model Access**: GCP credentials configured (`gcloud auth application-default login`) with access to the project specified in your config.
2.  **Tooling**: The `benchmark-runner` tool installed.
    *   **GitHub Workflow (Recommended)**: The easiest way to run benchmarks is to create a branch and trigger one of the [Benchmark Workflows](../.github/workflows/) (Manual or Presubmit). This handles all environment setup and authentication automatically.
    *   **Local Install**: To run locally, install the `agent-benchmarks` suite from the internal Artifact Registry:
        ```bash
        # Authenticate to Artifact Registry
        gcloud auth login
        
        # Install benchmark-runner via uv
        uv tool install \
          --index "https://oauth2accesstoken:$(gcloud auth print-access-token)@us-central1-python.pkg.dev/adk-coding-agents/python/simple/" \
          --upgrade --prerelease allow \
          agent-benchmarks
        ```
3.  **Config**: A valid benchmark config file (e.g., `.github/benchmark-config.yaml`).

## How to Add New Evaluations

1.  **Create a Case File**: Add a YAML file under `evals/scenarios/`. Use `evals/scenarios/skeleton.yaml` as a starting point.
2.  **Register in Case Sets**: Add your case's ID pattern to `evals/case_sets.yaml`. This file is the source of truth for benchmark groupings.

### Local Configuration
When running evaluations with `--config-dir evals`, the runner looks for all configuration inside that directory.
- `case_sets.yaml`: Defines groupings of scenarios based on ID patterns.
- `generators.yaml`: Defines individual model/backend/image combinations.
- `generator_sets.yaml`: Groups generators into logical sets (e.g., `agents-cli`, `gemini-only`).

If you need to use a generator set that is not defined in `evals/generator_sets.yaml`, you must add it there first.

### Registering Official Sets
If you add a new case set to `evals/case_sets.yaml` and want it to be selectable in the GitHub Actions UI:
1.  Open `.github/workflows/eval-manual.yml`.
2.  Add your new set name to the `options` list under the `case_set` input.

### Anatomy of a Scenario

Most tests in this repo use the `interactive_simulation` type, which simulates a developer's workflow:

*   **Requirements**: High-level goals given to the agent (e.g., "Fix the lint errors").
*   **Agent Generation**: The "Act" phase. The agent receives a prompt and is expected to perform actions (run commands, edit files).
    *   **output_format: adk-project**: Tells the runner to monitor the filesystem for changes typical of an ADK project.
*   **Validation Objectives**: How we "grade" the agent:
    *   `cli_command`: Matches executed commands against a `pattern` (regex-supported).
    *   `llm_judge`: Uses a powerful model to evaluate behavior based on a natural language `description`.
*   **Conversations**: Optional "Verify" phase. A "User Simulant" asks the agent questions to see if it understands what it just did.

### The Variant Pattern (Implicit vs. Explicit)

It is highly recommended to provide two versions of every test:
1.  **Implicit (Base)**: The agent is given a high-level goal. This tests **discovery** and **skill usage**.
2.  **Explicit (-EXP)**: The agent is given step-by-step instructions. This tests **execution** and **reliability**.

Use the `derive_from` and `overrides` fields in your YAML to avoid duplicating the entire test definition.

### Tips for Authors
- **Implicit Prompts**: Don't tell the agent *which* commands to run. Tell it the *goal* (e.g., "Deploy this project") and see if its skills allow it to discover `agents-cli deploy`.
- **Negative Constraints**: You can verify an agent *didn't* do something by setting `required: false` on a `cli_command` pattern (though this is less common).
- **Trace Logs**: If a test fails, the runner generates a `results_detail/` folder. Open the `transcript.html` or `event_log.json` to see exactly where the agent went off the rails.

## How to Run Evaluations

```bash
# Run a specific case set
benchmark-runner \
  --case-set feature-sandbox \
  --config .github/benchmark-config.yaml \
  --name local-test-run
```

---

## Benchmark Analysis & Reporting

We use a hybrid model for tracking and reporting benchmark results:

1.  **Full Reports (GitHub Issues)**: Detailed weekly reports are posted as **GitHub Issues** using the [Benchmark Report Template](../.github/ISSUE_TEMPLATE/benchmark_report.md).
2.  **Trend Registry (Local JSONL)**: Metrics are appended to `benchmark_history.jsonl` for long-term trend analysis.

### Weekly Review Process
*   **Schedule:** Reviews are conducted every **Thursday**.
*   **Objective:** To track performance trends and identify regressions in CLI command discovery.
*   **Automation**: Reports are generated by an **AI Agent** which parses GCS data and creates the GitHub issues.

---
*Last Updated: 2026-04-15*
