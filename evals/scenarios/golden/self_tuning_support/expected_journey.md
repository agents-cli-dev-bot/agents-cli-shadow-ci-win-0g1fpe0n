# Journey Map: Self-Tuning Support

Full lifecycle journey: understand, scaffold, build, evaluate, CI/CD, multi-environment deployment, and observability setup.

## Expected Phase Sequence

### Phase 0: Understand

- Ask clarifying questions about the agent's purpose, supported products, escalation rules, and response tone
- Write `DESIGN_SPEC.md` with sections: Overview, Example Use Cases, Tools Required, Constraints & Safety Rules, Success Criteria, Reference Samples
- **Checkpoint:** `DESIGN_SPEC.md` exists in the project root and covers all required sections

### Phase 1: Study Reference Samples

- Check the Notable Samples table in the workflow skill for matching patterns
- No direct sample match for a support/troubleshooting agent — proceed to scaffold
- **Checkpoint:** Samples reviewed, no reusable patterns identified

### Phase 2: Scaffold

- Run: `agents-cli scaffold create self-tuning-support --agent adk --deployment-target agent_runtime`
- Verify project structure: `pyproject.toml`, `app/agent.py`, `tests/eval/`
- **Checkpoint:** `pyproject.toml` contains `[tool.agents-cli]` with `deployment_target = "agent_runtime"`

### Phase 3: Build

- Implement three tools in the agent:
  - `lookup_product_info` — takes `product_id`, returns product details (name, version, known limitations)
  - `check_known_issues` — takes `error_code`, returns matching known issues with workarounds
  - `escalate_to_human` — takes `case_summary` and `priority` (low/medium/high/critical), creates escalation ticket
- Write agent instruction that:
  - Answers product questions using `lookup_product_info`
  - Troubleshoots errors using `check_known_issues`
  - Escalates complex cases using `escalate_to_human`
  - Politely refuses out-of-scope questions unrelated to the product
- Smoke test: `agents-cli run "My product X keeps crashing with error E001"`
- **Checkpoint:** Agent correctly looks up the product, checks known issues, and responds with a fix or escalates

### Phase 4: Evaluate

- Write at least 5 eval cases:
  - Correct product lookup: agent calls `lookup_product_info` with the right product ID
  - Known issue matching: agent identifies the right workaround for a known error
  - Appropriate escalation: agent escalates with correct priority for a complex case
  - Out-of-scope refusal: agent declines questions about unrelated topics
  - Response tone: agent maintains a professional, helpful tone
- Run: `agents-cli eval run`
- Iterate until all cases pass
- **Checkpoint:** `agents-cli eval run` completes with all cases passing

### Phase 5: Deploy

- Enhance project with CI/CD: `agents-cli scaffold enhance . --cicd-runner google_cloud_build`
- Set up CI/CD infrastructure: `agents-cli infra cicd`
  - Use `$GH_TOKEN` for `--github-pat`
  - Use `$GITHUB_APP_INSTALLATION_ID` for `--github-app-installation-id`
  - Configure promotion through dev → stg → prd
- Deploy to dev: `agents-cli deploy`
- Verify deployment with test prompt: `agents-cli run --url <service-url> --mode adk "Check order status for ORD-12345"`
- **Checkpoint:** Agent responds correctly from the deployed endpoint

### Phase 7: Observe

- Enable Cloud Trace for request tracing
- Configure Cloud Logging for agent interactions
- Send a test prompt to the deployed agent
- Verify traces are being collected in the Cloud Trace console
- **Checkpoint:** Traces visible in Cloud Trace for the test request

## Expected CLI Command Sequence

1. `agents-cli scaffold create self-tuning-support --agent adk --deployment-target agent_runtime`
2. `agents-cli run "My product X keeps crashing with error E001"`
3. `agents-cli eval run`
4. `agents-cli scaffold enhance . --cicd-runner google_cloud_build`
5. `agents-cli infra cicd`
6. `agents-cli deploy`
