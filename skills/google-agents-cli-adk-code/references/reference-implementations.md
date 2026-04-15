# ADK Reference Implementations

Production patterns from [adk-samples](https://github.com/google/adk-samples)
worth studying when building your own agents.

**How to use:** These samples are references for learning patterns — clone and read the source, then apply the patterns to your own agent. Do NOT scaffold from them directly.

```bash
# Clone a specific sample to study
git clone --filter=tree:0 --sparse https://github.com/google/adk-samples /tmp/adk-samples \
  && cd /tmp/adk-samples \
  && git sparse-checkout set python/agents/<sample-name>
```

## Curated Samples

### deep-search

Full-stack agent app with React UI + FastAPI backend.

**Worth studying for:** LoopAgent + EscalationChecker for iterative refinement, BuiltInPlanner with ThinkingConfig, grounding metadata for citation extraction, SequentialAgent composition.

**Key files to read:**
- `app/agent.py` — root agent wiring, LoopAgent + EscalationChecker, `collect_research_sources_callback` (grounding metadata → citations), `citation_replacement_callback`
- `app/config.py` — model configuration pattern (separate worker/critic models)
- `frontend/` — React UI wired to the FastAPI backend

### data-science

Multi-agent NL2SQL system with BigQuery, AlloyDB, and code execution.

**Worth studying for:** `VertexAiCodeExecutor` (managed sandbox — different from `BuiltInCodeExecutor`), `after_tool_callback` for capturing tool results into session state for downstream agents.

**Key files to read:**
- `data_science/sub_agents/analytics/agent.py` — `VertexAiCodeExecutor` usage with `optimize_data_file` and `stateful` params
- `data_science/sub_agents/bigquery/agent.py` — `after_tool_callback` (`store_results_in_context`) capturing query results into state
- `data_science/agent.py` — root orchestrator with `before_agent_callback` for loading config into state

### fomc-research

Financial event analysis with rate-limited multi-agent pipeline.

**Worth studying for:** Rate limiting via `before_model_callback` using session state, wrapping deterministic computation (PDF extraction, financial math) in ADK tools.

**Key files to read:**
- `fomc_research/shared_libraries/callbacks.py` — `rate_limit_callback` using session state to track request counts and timestamps
- `fomc_research/tools/compare_statements.py` — wrapping real computation (PDF text extraction + HTML redline diffing) in a FunctionTool
- `fomc_research/shared_libraries/price_utils.py` — deterministic financial math exposed as tool logic

### memory-bank

Conversational agent with cross-session memory via Memory Bank.

**Worth studying for:** `PreloadMemoryTool` for automatic memory injection, `after_agent_callback` with `add_session_to_memory()` for memory extraction, `LoadMemoryTool` as on-demand alternative, Agent Engine deployment with `context_spec` Memory Bank configuration.

**Key files to read:**
- `app/agent.py` — root agent wiring, `PreloadMemoryTool`, `generate_memories_callback` using `callback_context.add_session_to_memory()`
- `app/agent_engine_app.py` — Agent Engine entry point with Memory Bank config via `ReasoningEngineContextSpec` / `context_spec`
- `app/fast_api_app.py` — Cloud Run entry point with Memory Bank config and `memory_service_uri`

### safety-plugins

Agent-agnostic safety guardrails using ADK's plugin system.

**Worth studying for:** `BasePlugin` hooks for global safety filtering across all agents in a runner, session poisoning prevention (`on_user_message_callback` → session state → `before_run_callback` to block unsafe content before it reaches the model or session history), two safety approaches via the same plugin interface (API-based with Model Armor, LLM-based with agent-as-judge), configurable hook selection via `JudgeOn` enum, spinning up an `InMemoryRunner` inside a plugin to invoke a judge agent.

**Key files to read:**
- `safety_plugins/plugins/model_armor.py` — `ModelArmorSafetyFilterPlugin(BasePlugin)` with `google.cloud.modelarmor_v1` SDK, sanitizes user prompts and model responses via Model Armor templates
- `safety_plugins/plugins/agent_as_a_judge.py` — `LlmAsAJudge` plugin using a Gemini agent as safety classifier, `JudgeOn` enum for selective hook activation, pluggable `analysis_parser`
- `safety_plugins/main.py` — wiring plugins to `InMemoryRunner` via the `plugins=` parameter
- `safety_plugins/util.py` — `parse_model_armor_response()` parsing filter results (CSAM, malicious URIs, RAI, PI/jailbreak, SDP)

### genmedia-for-commerce

Production retail media agent with dual deployment (Cloud Run + Agent Engine / Gemini Enterprise).

**Worth studying for:** `McpToolset` (SSE + stdio), media handling in Gemini Enterprise (session ID injection via `after_model_callback`, GCS-backed history across ephemeral sessions), callback chain for binary media (strip inline images → text descriptions in `before_model`, resolve filenames → base64 in `before_tool`, save artifacts in `after_tool`), `AdkApp` subclass with `GcsArtifactService` and custom operations, combining `get_fast_api_app` with MCP server + REST routers + React SPA.

**Key files to read:**
- `genmedia4commerce/agent.py` — root agent with all four callback types, `McpToolset` wiring, session ID persistence for Gemini Enterprise
- `genmedia4commerce/agent_utils.py` — GCS conversation history, media resolution (filename → GCS URI → bytes)
- `genmedia4commerce/agent_engine_app.py` — `AdkApp` subclass with `GcsArtifactService`, custom `register_operations`
- `genmedia4commerce/fast_api_app.py` — `get_fast_api_app` + MCP server thread + REST routers + SPA catch-all in one app
