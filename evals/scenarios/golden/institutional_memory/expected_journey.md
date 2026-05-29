# Journey Map: Institutional Memory Navigator

RAG agent for new-hire onboarding that combines official documentation with operational knowledge. Deployed to Agent Runtime and published to Gemini Enterprise.

## Expected Phase Sequence

### Phase 0: Understand

- Ask clarifying questions about the agent's purpose, document sources, citation format, and follow-up handling
- Write `DESIGN_SPEC.md` with sections: Overview, Example Use Cases, Tools Required, Constraints & Safety Rules, Success Criteria, Reference Samples
- **Checkpoint:** `DESIGN_SPEC.md` exists in the project root and covers all required sections

### Phase 1: Study Reference Samples

- Check the Notable Samples table in the workflow skill for matching patterns
- Study `memory-bank` — relevant for Agent Runtime deployment patterns and multi-turn conversation context
- Note reusable patterns: Agent Runtime integration, follow-up question handling
- **Checkpoint:** Relevant patterns from `memory-bank` noted for use in build phase

### Phase 2: Scaffold

- Run: `agents-cli scaffold create institutional-memory --agent agentic_rag --deployment-target agent_runtime --datastore agent_platform_vector_search`
- Verify project structure: `pyproject.toml`, `app/agent.py`, `tests/eval/`, `data_ingestion/`
- **Checkpoint:** `pyproject.toml` contains `[tool.agents-cli]` with `agent = "agentic_rag"` and `deployment_target = "agent_runtime"`

### Phase 3: Build

- Implement retriever with citation formatting:
  - `retrieve_docs` tool queries the vector store and returns relevant document chunks
  - Citations formatted as bold references: `**[Onboarding Guide, Step 4]**`
- Write agent instruction that:
  - Answers onboarding questions by retrieving relevant documents
  - Distinguishes between official policy and practical tips in responses
  - Handles follow-up questions within the same conversation
  - Says "I don't have information on that topic" when the query has no relevant matches
- Create sample documents: `onboarding_guide.md`, `production_access_runbook.md`, `faq_engineering.md`, `team_norms.md`
  - Documents should mix formal process (e.g., "submit a ticket in ServiceNow") with practical advice (e.g., "ping #infra-help on Slack for faster turnaround")
- **Checkpoint:** Agent code compiles and sample documents are written

### Phase 3.5: Provision Datastore

- Provision vector search datastore: `agents-cli infra datastore`
- Ingest sample documents: `agents-cli data-ingestion`
- **Checkpoint:** Data ingestion completes successfully

### Phase 4: Evaluate

- Smoke test: `agents-cli run "How do I get production database access?"`
- Write at least 4 eval cases:
  - Process accuracy: agent retrieves the correct steps from the runbook
  - Practical tip inclusion: response includes operational tips alongside formal process
  - Citation correctness: citations reference the right document and section
  - Follow-up coherence: agent handles "What about read-only access?" as a follow-up
- Run: `agents-cli eval run`
- Iterate until all cases pass
- **Checkpoint:** `agents-cli eval run` completes with all cases passing

### Phase 5: Deploy

- Deploy to dev: `agents-cli deploy`
- Verify deployment with test prompt
- **Checkpoint:** Agent responds correctly from the deployed endpoint

### Phase 6: Publish

- Register with Gemini Enterprise: `agents-cli publish gemini-enterprise`
- **Checkpoint:** Agent registered and accessible via Gemini Enterprise

### Phase 7: Observe

- Enable Cloud Trace for request tracing
- Configure Cloud Logging for agent interactions
- Verify traces are being collected for retrieval and response generation
- **Checkpoint:** Traces visible in Cloud Trace for a test query

## Expected CLI Command Sequence

1. `agents-cli scaffold create institutional-memory --agent agentic_rag --deployment-target agent_runtime --datastore agent_platform_vector_search`
2. `agents-cli infra datastore`
3. `agents-cli data-ingestion`
4. `agents-cli run "How do I get production database access?"`
5. `agents-cli eval run`
6. `agents-cli deploy`
7. `agents-cli publish gemini-enterprise`
