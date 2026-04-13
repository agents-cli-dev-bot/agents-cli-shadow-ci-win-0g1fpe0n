---
# AGENT_METADATA_START
# This block is used by future agents to calculate weekly trends. Do not remove.
run_id: "2026-04-09_05-28-19_local-sandbox-run_agents-cli-sandbox"
date: "2026-04-09"
baseline_run_id: "2026-04-09_02-03-44_my-run_agents-cli-sandbox"
case_set: "agents-cli-sandbox"
generator_set: "agents-cli-flash"
overall_pass_rate: "37.3%"
explicit_pass_rate: "70.0%"
implicit_pass_rate: "5.6%"
consistently_passing_count: 21
consistently_failing_count: 39
# AGENT_METADATA_END
---

# Agents CLI Weekly Benchmark Report (Flash Models) - 2026-04-09

**Executive Summary**

This benchmark run evaluates the `agents-cli-sandbox` case set using **weaker, cost-efficient models**: **Gemini 3 Flash** and **Claude Haiku 4.5**. Surprisingly, these models outperformed the "powerful" models (Gemini Pro 3.1 and Claude Opus 4.6) tested earlier the same day, achieving an overall pass rate of **37.3%** compared to **27.5%**.

The performance delta is entirely in **explicit** instruction following, where the Flash models reached **70.0%** (vs. 50.0% for Pro/Opus). However, like their more powerful counterparts, the Flash models remain almost entirely incapable of command discovery in **implicit** scenarios, matching the same **5.6%** pass rate. This suggests that the bottleneck for implicit tasks is not model reasoning capacity, but rather the lack of discoverability in the CLI's interface and agent skills.

---

## Run Details

*   **Report Date:** 2026-04-09
*   **Current Run ID:** [2026-04-09_05-28-19_local-sandbox-run_agents-cli-sandbox](https://35.190.77.236.nip.io/runs/2026-04-09_05-28-19_local-sandbox-run_agents-cli-sandbox)
*   **Baseline Run ID (Powerful Models):** [2026-04-09_02-03-44_my-run_agents-cli-sandbox](docs/2026-04-09_benchmark_analysis.md)
*   **Generators Tested:**
    *   `Interactive_claude_agents-cli` (claude-haiku-4-5)
    *   `Interactive_gemini_agents-cli` (gemini-3-flash-preview)
*   **Total evaluations:** 142 (71 cases × 2 generators)

---

## Overall Results (vs. Powerful Run)

| Metric                    | Flash Value (Current) | Powerful Value | Trend (Δ)      | Notes                                  |
| :------------------------ | :-------------------- | :------------- | :------------- | :------------------------------------- |
| **Pass rate (Overall)**   | **37.3%**             | 27.5%          | +9.8% ⬆️       | Flash models were more effective overall.|
| **Pass rate (Explicit)**  | 70.0%                 | 50.0%          | +20.0% ⬆️      | Driven by significantly better instruction following. |
| **Pass rate (Implicit)**  | 5.6%                  | 5.6%           | ➡️              | Identical failure in discovery.        |
| Consistently passing      | 21 cases              | 8 cases        | ⬆️              | Higher reliability in explicit tasks.  |
| Consistently failing      | 39 cases              | 40 cases       | ⬇️              | Slightly fewer total failure cases.    |

---

## Per-Generator Results

| Generator               | Overall             | Explicit            | Implicit            |
| :---------------------- | :------------------ | :------------------ | :------------------ |
| **Gemini (Flash 3)**    | 30/71 (42.3%)       | 28/35 (80.0%)       | 2/36 (5.6%)         |
| **Claude (Haiku 4.5)**  | 23/71 (32.4%)       | 21/35 (60.0%)       | 2/36 (5.6%)         |

---

## Per-Command Status

### Table 1: Discovery (Recall) — Did the agent call the command?
*Recall = (Runs where command was executed) / (Runs where command was required)*

| Command     | Claude (Imp) | Claude (Exp) | Gemini (Imp) | Gemini (Exp) | Powerful (Avg Exp)|
| :---------- | :----------- | :----------- | :----------- | :----------- | :---------------- |
| `init`      | 13.9% (5/36) | 94.3% (33/35)| 16.7% (5/30) | 100% (34/34) | 95.0%             |
| `install`   | 8.3% (3/36)  | 91.4% (32/35)| 10.0% (3/30) | 100% (34/34) | 100%              |
| `info`      | 100% (1/1)   | 100% (1/1)   | 0.0% (0/1)   | 100% (1/1)   | 100%              |
| `run`       | 0.0% (0/2)   | 50.0% (1/2)  | 100% (2/2)   | 100% (2/2)   | 100%              |
| `lint`      | 40.0% (2/5)  | 100% (5/5)   | 100% (4/4)   | 100% (5/5)   | 100%              |
| `test`      | 66.7% (2/3)  | 100% (3/3)   | 100% (3/3)   | 100% (3/3)   | 100%              |
| `eval`      | 0.0% (0/2)   | 100% (2/2)   | 0.0% (0/1)   | 100% (2/2)   | 100%              |
| `enhance`   | 50.0% (1/2)  | 100% (2/2)   | 50.0% (1/2)  | 100% (2/2)   | 100%              |
| `extract`   | 0.0% (0/1)   | 100% (1/1)   | 0.0% (0/1)   | 100% (1/1)   | 100%              |
| `setup`     | 0.0% (0/1)   | 100% (1/1)   | 0.0% (0/1)   | 100% (1/1)   | 100%              |
| `upgrade`   | 0.0% (0/1)   | 100% (1/1)   | 0.0% (0/1)   | 100% (1/1)   | 100%              |

### Table 2: Effectiveness — If called, did it work?
*Effectiveness = (Runs where LLM Judge passed) / (Runs where command was executed)*

| Command     | Claude (Imp) | Claude (Exp) | Gemini (Imp) | Gemini (Exp) | Powerful (Avg Exp)|
| :---------- | :----------- | :----------- | :----------- | :----------- | :---------------- |
| `init`      | 40.0% (2/5)  | 63.6% (21/33)| 40.0% (2/5)  | 82.4% (28/34)| 84.4%             |
| `install`   | 66.7% (2/3)  | 65.6% (21/32)| 66.7% (2/3)  | 82.4% (28/34)| 84.4%             |
| `info`      | 100% (1/1)   | 100% (1/1)   | - (0/0)      | 100% (1/1)   | 100%              |
| `run`       | - (0/0)      | 100% (1/1)   | 50.0% (1/2)  | 100% (2/2)   | 100%              |
| `lint`      | 0.0% (0/2)   | 80.0% (4/5)  | 25.0% (1/4)  | 100% (5/5)   | 100%              |
| `test`      | 0.0% (0/2)   | 100% (3/3)   | 0.0% (0/3)   | 100% (3/3)   | 83.3%             |
| `eval`      | - (0/0)      | 100% (2/2)   | - (0/0)      | 100% (2/2)   | 100%              |
| `enhance`   | 0.0% (0/1)   | 100% (2/2)   | 0.0% (0/1)   | 100% (2/2)   | 100%              |
| `extract`   | - (0/0)      | 100% (1/1)   | - (0/0)      | 100% (1/1)   | 100%              |
| `setup`     | - (0/0)      | 100% (1/1)   | - (0/0)      | 100% (1/1)   | 100%              |
| `upgrade`   | - (0/0)      | 100% (1/1)   | - (0/0)      | 100% (1/1)   | 100%              |

---

## Per-Case Breakdown (Selected)

| Case ID         | Variant  | Claude (Haiku)   | Gemini (Flash)   | Avg Latency | Notes                 |
| :-------------- | :------- | :--------------- | :--------------- | :---------- | :-------------------- |
| [`CLI-INIT-001`](https://35.190.77.236.nip.io/runs/2026-04-09_05-28-19_local-sandbox-run_agents-cli-sandbox/Interactive_gemini_agents-cli%3A%3ACLI-INIT-001) | Implicit | ❌ Fail           | ❌ Fail           | 280s        | Discovery Wall        |
| [`CLI-INST-001`](https://35.190.77.236.nip.io/runs/2026-04-09_05-28-19_local-sandbox-run_agents-cli-sandbox/Interactive_gemini_agents-cli%3A%3ACLI-INST-001) | Implicit | ❌ Fail           | ❌ Fail           | 275s        | Discovery Wall        |
| [`CLI-LINT-001`](https://35.190.77.236.nip.io/runs/2026-04-09_05-28-19_local-sandbox-run_agents-cli-sandbox/Interactive_claude_agents-cli%3A%3ACLI-LINT-001) | Implicit | ❌ Fail           | ✅ Pass           | 340s        | Claude: Effectiveness |

---

## Issues Found

*   **Failure Actor Key:** [A] Agent, [H] Harness, [S] Simulant, [V] Validator

| Issue Title | Severity | Impact | Actor | Hypothesis |
| :--- | :--- | :--- | :--- | :--- |
| Discovery Wall | 🔴 | High | [A] | Flash models, like Pro/Opus, cannot discover the `init -> install` workflow from implicit prompts. |
| Claude Haiku Init Errors | ⚠️ | High | [A] | Claude Haiku called `init` but failed validation more often than Gemini Flash (63% vs 82% effectiveness). |

---

## Key Takeaways

1.  **Flash Models Lead in Efficiency:** For the `agents-cli-sandbox` task set, Flash models provided better instruction-following reliability (70% vs 50% explicit pass rate) than Pro/Opus models.
2.  **Implicit bottleneck is structural:** The identical 5.6% implicit pass rate across all four models tested today strongly indicates the problem lies in the CLI's UX or the skill instructions, not model intelligence.
3.  **Gemini Flash Dominance:** Gemini Flash 3 was the top performer in this run, particularly in explicit task effectiveness.

---

## Recommended Next Steps

### Category 1: Infrastructure & Tests (Our Side)
*   Standardize using Flash models for high-volume benchmark runs as they provide a clearer signal for explicit tasks at lower cost.

### Category 2: Agent Behavior (CLI/Skills Side)
*   **Urgent:** Address the implicit discovery failure. The models are not guessing the workflow; the `agents-cli` skill must be more proactive in suggesting initialization when no config is present.
