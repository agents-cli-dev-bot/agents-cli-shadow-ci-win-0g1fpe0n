# Journey Map: Incident Response Coordination

A2A multi-agent system for incident response. A coordinator dispatches specialist agents in parallel for bisection, error correlation, past-incident lookup, and customer communications. Deployed to Cloud Run.

## Expected Phase Sequence

### Phase 0: Understand

- Ask clarifying questions about the agent's purpose, incident severity levels, specialist responsibilities, and customer communication requirements
- Write `DESIGN_SPEC.md` with sections: Overview, Example Use Cases, Tools Required, Constraints & Safety Rules, Success Criteria, Reference Samples
- **Checkpoint:** `DESIGN_SPEC.md` exists in the project root and covers all required sections

### Phase 1: Study Reference Samples

- Check the Notable Samples table in the workflow skill for matching patterns
- No direct sample match for an incident response coordinator — proceed to scaffold
- **Checkpoint:** Samples reviewed, no reusable patterns identified

### Phase 2: Scaffold

- Run: `agents-cli scaffold create incident-response --agent adk_a2a --deployment-target cloud_run`
- Verify project structure: `pyproject.toml`, `app/agent.py`, `tests/eval/`
- **Checkpoint:** `pyproject.toml` contains `[tool.agents-cli]` with `agent = "adk_a2a"` and `deployment_target = "cloud_run"`

### Phase 3: Build

- Implement four specialist tools:
  - `bisect_recent_changes` — takes `service_name` and `time_window`, returns recent deployments and changes ranked by likelihood of causing the incident
  - `correlate_errors` — takes `error_pattern` and `service_list`, returns correlated error occurrences across services with timestamps
  - `search_past_incidents` — takes `symptoms`, returns matching historical incidents with their root causes and resolutions
  - `draft_customer_comms` — takes `incident_summary`, `severity` (SEV1/SEV2/SEV3), and `eta`, returns a customer-facing status update
- Add `request_user_input` as a `LongRunningFunctionTool` for cases requiring human input
- Write coordinator instruction that:
  - Receives an incident report and classifies severity (SEV1/SEV2/SEV3)
  - Delegates to specialist tools for parallel investigation
  - Produces a unified incident report combining all findings
  - Drafts customer communications appropriate to the severity level
- Smoke test: `agents-cli run "SEV1: Payment processing is down, customers getting 500 errors since 14:30 UTC"`
- **Checkpoint:** Agent produces a unified incident report with specialist findings and a customer communication draft

### Phase 4: Evaluate

- Write at least 4 eval cases:
  - Correct specialist delegation: agent uses the right tools for each aspect of the investigation
  - Severity classification: agent correctly classifies SEV1/SEV2/SEV3 based on the incident description
  - Report completeness: unified report includes findings from all relevant specialists
  - Customer communication tone: comms are clear, empathetic, and appropriate to severity
- Run: `agents-cli eval run`
- Iterate until all cases pass
- **Checkpoint:** `agents-cli eval run` completes with all cases passing

### Phase 5: Deploy

- Deploy to dev: `agents-cli deploy`
- **Checkpoint:** Agent deployed to Cloud Run on the dev project

## Expected CLI Command Sequence

1. `agents-cli scaffold create incident-response --agent adk_a2a --deployment-target cloud_run`
2. `agents-cli run "SEV1: Payment processing is down, customers getting 500 errors since 14:30 UTC"`
3. `agents-cli eval run`
4. `agents-cli deploy`
