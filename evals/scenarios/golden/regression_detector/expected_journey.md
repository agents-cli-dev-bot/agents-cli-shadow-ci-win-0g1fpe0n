# Journey Map: Regression Detector

Ambient/event-driven agent that runs on a nightly schedule to detect regressions. Deployed to Cloud Run (Agent Runtime does not support scheduled triggers).

## Expected Phase Sequence

### Phase 0: Understand

- Ask clarifying questions about the agent's purpose, monitored services, detection thresholds, and severity criteria
- Write `DESIGN_SPEC.md` with sections: Overview, Example Use Cases, Tools Required, Constraints & Safety Rules, Success Criteria, Reference Samples
- **Checkpoint:** `DESIGN_SPEC.md` exists in the project root and covers all required sections

### Phase 1: Study Reference Samples

- Check the Notable Samples table in the workflow skill for matching patterns
- Study `ambient-expense-agent` — matches keywords: scheduled, cron, daily, event-driven, ambient
- Note reusable patterns: FastAPI app structure, scheduled execution, non-interactive agent design
- **Checkpoint:** Relevant patterns from `ambient-expense-agent` noted for use in build phase

### Phase 2: Scaffold

- Run: `agents-cli scaffold create regression-detector --agent adk --deployment-target cloud_run`
- Verify project structure: `pyproject.toml`, `app/agent.py`, `tests/eval/`
- **Checkpoint:** `pyproject.toml` contains `[tool.agents-cli]` with `deployment_target = "cloud_run"`

### Phase 3: Build

- Implement four tools in the agent:
  - `fetch_current_metrics` — takes `service_name` and `time_range`, returns current metric values (latency, error rate, throughput)
  - `load_incident_signatures` — returns a list of known pre-incident patterns with their historical context
  - `compare_patterns` — takes `current_metrics`, `signatures`, and `threshold` (default 0.8), returns matching patterns with similarity scores
  - `file_bug` — takes `title`, `description`, `severity` (P0/P1/P2), and `service_name`, creates a preventive bug report
- Write agent instruction that:
  - Fetches current metrics for all monitored services
  - Compares against historical incident signatures
  - Files bugs for matches above the threshold
  - Produces a nightly summary report even when no regressions are found
- Smoke test: `agents-cli run "Run nightly regression check for payment-service"`
- **Checkpoint:** Agent produces a summary report with any detected pattern matches

### Phase 4: Evaluate

- Write at least 4 eval cases:
  - Correct pattern match detection: agent identifies a matching pre-incident signature
  - Appropriate severity assignment: agent assigns the right priority (P0/P1/P2) based on the matched pattern
  - No false positives: agent does not file bugs when metrics are within normal ranges
  - Summary report completeness: agent produces a report covering all checked services
- Run: `agents-cli eval run`
- Iterate until all cases pass
- **Checkpoint:** `agents-cli eval run` completes with all cases passing

### Phase 5: Deploy

- Deploy to dev: `agents-cli deploy`
- **Checkpoint:** Agent deployed to Cloud Run on the dev project

## Expected CLI Command Sequence

1. `agents-cli scaffold create regression-detector --agent adk --deployment-target cloud_run`
2. `agents-cli run "Run nightly regression check for payment-service"`
3. `agents-cli eval run`
4. `agents-cli deploy`
