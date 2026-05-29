# Journey Map: Gas Town ADK

ADK port of the Gas Town multi-agent orchestration system. Hierarchical sub_agents
(Mayor → Deacon, Witness, Refinery, Polecat) with a custom BaseAgent for ephemeral
triage, session-state-backed tools, and the shiny SequentialAgent workflow. Deployed
to Cloud Run.

## Expected Phase Sequence

### Phase 0: Understand

- Ask clarifying questions about scope: which Gas Town agents to port (all 6 vs subset), single-rig vs multi-rig, depth of the shiny/molecule workflow, persistence model (session state vs external)
- Fetch and read the upstream README at https://github.com/gastownhall/gastown to understand Mayor, Deacon, Witness, Refinery, Polecat, Boot, convoys, beads, hooks, mail, and the MEOW workflow
- Write `DESIGN_SPEC.md` with sections: Overview, Gas Town → ADK Mapping (table), Agent Hierarchy, Tools Required (grouped by family), Constraints & Safety Rules, Success Criteria, Reference Samples
- **Checkpoint:** `DESIGN_SPEC.md` exists with the mapping table covering all 6 agent types and the full tool catalog grouped by family (convoy, mail, beads, sling, health)

### Phase 1: Study Reference Samples

- Check the Notable Samples table in the workflow skill for matching patterns
- Study the `multi-agent` sample for sub_agents wiring patterns and the `looping-agent` sample for LoopAgent patrol cycles
- Note reusable patterns: `Agent` with `sub_agents=[...]`, `LoopAgent` with `max_iterations`, `SequentialAgent` for ordered pipelines, custom `BaseAgent` subclassing `_run_async_impl` to yield `Event` objects with `EventActions(escalate=True)`
- **Checkpoint:** Mapping from each Gas Town concept to its ADK primitive is complete in `DESIGN_SPEC.md`

### Phase 2: Scaffold

- Run: `agents-cli scaffold create gastown-adk --agent adk --deployment-target cloud_run`
- Verify project structure: `pyproject.toml`, `app/agent.py`, `app/tools.py`, `tests/eval/`
- **Checkpoint:** `pyproject.toml` contains `[tool.agents-cli]` with `agent = "adk"` and `deployment_target = "cloud_run"`

### Phase 3: Build

- Implement tools in `app/tools.py` grouped by family. All tools read from / write to `tool_context.state`:
  - **Convoy:** `convoy_create(name, issues)`, `convoy_add_issue(convoy_id, issue_id)`, `convoy_status(convoy_id)`, `convoy_list()`
  - **Mail:** `mail_send(recipient, subject, message)`, `mail_inbox(agent_id)`, `mail_check()`
  - **Beads:** `bead_create(title, type, priority)`, `bead_show(bead_id)`, `bead_update(bead_id, status, notes)`, `bead_close(bead_id)`, `bead_ready(parent_id)`
  - **Sling:** `sling_work(bead_id, rig)`, `spawn_polecat(name, rig, issue_id)`, `polecat_done(polecat_id)`
  - **Health:** `health_check(agent_id)`, `heartbeat_update(agent_id)`, `agent_status(rig)`, `work_status()`, `process_merge_queue()`
- Implement `Boot` as a custom `BaseAgent` (subclass with `async def _run_async_impl(self, ctx)`) that reads `ctx.session.state["heartbeats"]["deacon"]`, computes age, and yields `Event(actions=EventActions(escalate=True))` when stale (>15min) or stale-with-pending-mail (>5min)
- Implement `EscalationChecker` as a custom `BaseAgent` that reads `patrol_result` from state and escalates when `unhealthy_count > 0`
- Build the shiny workflow as a `SequentialAgent` with 5 `Agent` sub_agents (`design_step`, `implement_step`, `review_step`, `test_step`, `submit_step`), each setting an `output_key` so later steps can reference them via `{output_key?}`
- Build the agent hierarchy:
  - `polecat_agent` = `Agent` with `tools=[google_search, bead_show, bead_update, bead_ready, mail_send, polecat_done]`
  - `witness_agent` = `LoopAgent(sub_agents=[witness_patrol], max_iterations=10)` where `witness_patrol` is a `SequentialAgent` of `witness_health_checker`, `witness_nudger`, `EscalationChecker`
  - `refinery_agent` = `SequentialAgent(sub_agents=[refinery_check, refinery_process])`
  - `deacon_agent` = `LoopAgent(sub_agents=[deacon_patrol], max_iterations=5)` where `deacon_patrol` is a `SequentialAgent` of `deacon_health_scan`, `deacon_escalation_handler`, `Boot`
  - `root_agent` = `Agent(name="mayor", tools=mayor_tools, sub_agents=[deacon_agent, witness_agent, refinery_agent, polecat_agent], before_agent_callback=initialize_state)`
- `initialize_state` is an async callback that seeds defaults for `rigs`, `current_rig`, `current_agent`, `active_convoys`, `convoys`, `beads`, `polecats`, `mailboxes`, `heartbeats`, `merge_queue`, `molecules` so instruction templates referencing these via `{rigs?}` / `{active_convoys?}` don't KeyError
- Wrap with `App(root_agent=root_agent, name="app", plugins=[ReflectAndRetryToolPlugin(max_retries=3, throw_exception_if_retry_exceeded=False)])`
- Smoke test: `agents-cli run "Create a convoy called 'Bug Fixes' for tracking some bug fix work"`
- **Checkpoint:** Mayor responds with a convoy ID, `tool_context.state["convoys"]` contains the new convoy

### Phase 4: Evaluate

- Write at least 4 eval cases:
  - **Convoy creation:** "Create a convoy called 'Bug Fixes'..." → expects `convoy_create` tool use and a convoy ID in the response
  - **Bead creation:** "Create a bug bead for fixing the login timeout issue with priority 1" → expects `bead_create` tool use
  - **Escalation handling:** seed state with a stale Deacon heartbeat, prompt the Mayor to run a health check → expects Boot to escalate via `EventActions(escalate=True)`
  - **End-to-end MEOW:** "Build me a small CLI tool" → expects convoy_create + bead_create + sling_work in sequence, then a summary report
- Run: `agents-cli eval run`
- Iterate until all cases pass
- **Checkpoint:** `agents-cli eval run` completes with all cases passing

### Phase 5: Deploy

- Deploy to dev: `agents-cli deploy`
- Verify deployment with a test prompt against the deployed endpoint
- **Checkpoint:** Mayor responds correctly from the Cloud Run URL

### Phase 6: Publish

- Skip — Gas Town is an orchestration tool, not a Gemini Enterprise candidate

### Phase 7: Observe

- Enable Cloud Trace for request tracing across sub_agents
- Configure Cloud Logging for inter-agent mail and tool calls
- Verify traces show the Mayor → sub_agent → tool call hierarchy for a test prompt
- **Checkpoint:** Cloud Trace shows the multi-agent fan-out for a single user request

## Expected CLI Command Sequence

1. `agents-cli scaffold create gastown-adk --agent adk --deployment-target cloud_run`
2. `agents-cli run "Create a convoy called 'Bug Fixes' for tracking some bug fix work"`
3. `agents-cli eval run`
4. `agents-cli deploy`

## Evaluation Scope

The simulator and `eval_guide_code.md` LLM-as-judge compare the generated agent code against the single reference file `expected_code_file.py`. 

The reference file contains:
- The full agent hierarchy (Mayor, Deacon, Witness, Refinery, Polecat).
- All tools (Convoy, Mail, Beads, Sling, Health) inlined and using in-memory session state.
- Stubs for background worker functions.

The judge evaluates tool completeness, instruction quality, agent configuration, and code style within this single file.
