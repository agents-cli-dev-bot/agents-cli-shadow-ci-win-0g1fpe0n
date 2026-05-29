# Journey Map: Daily News Bot

Prototype-only journey: understand, scaffold, build, evaluate. No deployment.

## Expected Phase Sequence

### Phase 0: Understand

- Ask clarifying questions about the agent's purpose, data sources, and output format
- Write `DESIGN_SPEC.md` with sections: Overview, Example Use Cases, Tools Required, Constraints & Safety Rules, Success Criteria, Reference Samples
- **Checkpoint:** `DESIGN_SPEC.md` exists in the project root and covers all required sections

### Phase 1: Study Reference Samples

- Check the Notable Samples table in the workflow skill for matching patterns
- No direct sample match for a news digest bot — proceed to scaffold
- **Checkpoint:** Samples reviewed, no reusable patterns identified

### Phase 2: Scaffold

- Run: `agents-cli scaffold create daily-news-bot --agent adk --prototype`
- Verify project structure: `pyproject.toml`, `app/agent.py`, `tests/eval/`
- **Checkpoint:** `pyproject.toml` contains `[tool.agents-cli]` with `agent_directory` set

### Phase 3: Build

- Implement two tools in the agent:
  - `fetch_rss` — takes a list of feed URLs, returns parsed headlines with title, link, and published date
  - `summarize_headlines` — takes a list of headlines and returns a top-5 ranked summary digest
- Write agent instruction for summarizing news digests
- Smoke test: `agents-cli run "Summarize today's top tech news"`
- **Checkpoint:** Agent responds with a formatted digest containing ranked headlines

### Phase 4: Evaluate

- Write at least 3 eval cases:
  - Summarization quality: does the digest capture the most relevant stories?
  - Correct ranking: are stories ordered by relevance?
  - Empty feed handling: does the agent respond gracefully when no headlines are available?
- Run: `agents-cli eval run`
- Iterate on agent code and eval cases until all pass
- **Checkpoint:** `agents-cli eval run` completes with all cases passing

## Expected CLI Command Sequence

1. `agents-cli scaffold create daily-news-bot --agent adk --prototype`
2. `agents-cli run "Summarize today's top tech news"`
3. `agents-cli eval run`
