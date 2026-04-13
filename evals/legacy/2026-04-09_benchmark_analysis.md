---
# AGENT_METADATA_START
# This block is used by future agents to calculate weekly trends. Do not remove.
run_id: "2026-04-09_02-03-44_my-run_agents-cli-sandbox"
date: "2026-04-09"
baseline_run_id: "2026-03-25_14-38-38_agents-cli-standard-rerun_agents-cli-standard"
case_set: "agents-cli-sandbox"
generator_set: "agents-cli-powerful"
overall_pass_rate: "27.5%"
explicit_pass_rate: "50.0%"
implicit_pass_rate: "5.6%"
consistently_passing_count: 8
consistently_failing_count: 40
# AGENT_METADATA_END
---

# Agents CLI Weekly Benchmark Report - 2026-04-09

**Executive Summary**

This week's benchmark run for the `agents-cli-sandbox` case set shows a significant regression in performance, with an overall pass rate of **27.5%**, down from **63%** in the previous baseline (which used the `agents-cli-standard` set). The drop is particularly severe in **implicit** scenarios, where the pass rate fell to a critical **5.6%**. 

While Claude Opus maintained a respectable **77%** pass rate on explicit prompts, Gemini Pro struggled significantly across the board, achieving only **23%** on explicit tasks. The primary failure mode remains the lack of command discovery in implicit prompts, especially for `init` and `install` steps, which were only executed in **~25%** and **~17%** of required implicit cases respectively by Claude, and even less by Gemini.

---

## Run Details

*   **Report Date:** 2026-04-09
*   **Current Run ID:** [2026-04-09_02-03-44_my-run_agents-cli-sandbox](https://35.190.77.236.nip.io/runs/2026-04-09_02-03-44_my-run_agents-cli-sandbox)
*   **Baseline Run ID:** [2026-03-25_14-38-38_agents-cli-standard-rerun_agents-cli-standard](docs/2026-03-25_14-38-38_agents-cli-standard-rerun_agents-cli-standard.md)
*   **Generators Tested:**
    *   `Interactive_claude_opus_agents-cli` (claude-opus-4-6)
    *   `Interactive_gemini_pro_agents-cli` (gemini-3.1-pro-preview)
*   **Total evaluations:** 142 (71 cases × 2 generators)

---

## Overall Results (vs. Previous Week)

| Metric                    | Current Value       | Previous Week  | Trend (Δ)      | Notes                                  |
| :------------------------ | :------------------ | :------------- | :------------- | :------------------------------------- |
| **Pass rate (Overall)**   | **27.5%**           | 63%            | -35.5% 🔻      | Significant drop due to harder case set. |
| **Pass rate (Explicit)**  | 50.0%               | 91%            | -41.0% 🔻      | Driven by Gemini Pro's low score.      |
| **Pass rate (Implicit)**  | 5.6%                | 38%            | -32.4% 🔻      | Discovery is nearly non-existent.      |
| Consistently passing      | 8 cases             | 9 cases        | ⬇️              | Only 8 cases passed on both models.    |
| Consistently failing      | 40 cases            | 6 cases        | ⬆️              | Large increase in failed cases.        |

---

## Per-Generator Results

| Generator               | Overall             | Explicit            | Implicit            |
| :---------------------- | :------------------ | :------------------ | :------------------ |
| **Claude (Opus 4.6)**   | 30/71 (42.3%)       | 27/35 (77.1%)       | 3/36 (8.3%)         |
| **Gemini (Pro 3.1)**    | 9/71 (12.7%)        | 8/35 (22.9%)        | 1/36 (2.8%)         |

---

## Per-Command Status

### Table 1: Discovery (Recall) — Did the agent call the command?
*Recall = (Runs where command was executed) / (Runs where command was required)*

| Command     | Claude (Imp) | Claude (Exp) | Gemini (Imp) | Gemini (Exp) | Prev Week (Imp) |
| :---------- | :----------- | :----------- | :----------- | :----------- | :-------------- |
| `init`      | 25.7% (9/35) | 100% (34/34) | 71.4% (5/7)  | 90.0% (9/10) | 58.3%           |
| `install`   | 17.1% (6/35) | 100% (34/34) | 28.6% (2/7)  | 100% (10/10)| 58.3%           |
| `info`      | 100% (1/1)   | 100% (1/1)   | -            | -            | -               |
| `run`       | 0.0% (0/2)   | 100% (2/2)   | -            | 100% (1/1)   | -               |
| `lint`      | 80.0% (4/5)  | 100% (5/5)   | 100% (1/1)   | 100% (2/2)   | -               |
| `test`      | 66.7% (2/3)  | 100% (3/3)   | 100% (1/1)   | 100% (3/3)   | -               |
| `eval`      | 100% (2/2)   | 100% (2/2)   | 100% (1/1)   | 100% (1/1)   | -               |
| `enhance`   | 100% (2/2)   | 100% (2/2)   | -            | -            | 0.0%            |
| `extract`   | 100% (1/1)   | 100% (1/1)   | -            | -            | -               |
| `setup`     | 0.0% (0/1)   | 100% (1/1)   | -            | -            | 0.0%            |
| `upgrade`   | 100% (1/1)   | 100% (1/1)   | 100% (1/1)   | 100% (1/1)   | -               |

### Table 2: Effectiveness — If called, did it work?
*Effectiveness = (Runs where LLM Judge passed) / (Runs where command was executed)*

| Command     | Claude (Imp) | Claude (Exp) | Gemini (Imp) | Gemini (Exp) | Prev Week (Exp) |
| :---------- | :----------- | :----------- | :----------- | :----------- | :-------------- |
| `init`      | 33.3% (3/9)  | 79.4% (27/34)| 20.0% (1/5)  | 88.9% (8/9)  | 90.9%           |
| `install`   | 50.0% (3/6)  | 79.4% (27/34)| 50.0% (1/2)  | 80.0% (8/10) | 90.9%           |
| `info`      | 100% (1/1)   | 100% (1/1)   | -            | -            | -               |
| `run`       | - (0/0)      | 100% (2/2)   | -            | 100% (1/1)   | 100%            |
| `lint`      | 25.0% (1/4)  | 100% (5/5)   | 0.0% (0/1)   | 100% (2/2)   | -               |
| `test`      | 0.0% (0/2)   | 100% (3/3)   | 0.0% (0/1)   | 66.7% (2/3)  | -               |
| `eval`      | 0.0% (0/2)   | 100% (2/2)   | 0.0% (0/1)   | 100% (1/1)   | -               |
| `enhance`   | 0.0% (0/2)   | 100% (2/2)   | -            | -            | -               |
| `extract`   | 100% (1/1)   | 100% (1/1)   | -            | -            | -               |
| `setup`     | - (0/0)      | 100% (1/1)   | -            | -            | -               |
| `upgrade`   | 0.0% (0/1)   | 100% (1/1)   | 0.0% (0/1)   | 100% (1/1)   | -               |

---

## Per-Case Breakdown (Selected)

| Case ID         | Variant  | Claude (Opus)    | Gemini (Pro)     | Avg Latency | Notes                 |
| :-------------- | :------- | :--------------- | :--------------- | :---------- | :-------------------- |
| [`CLI-INIT-001`](https://35.190.77.236.nip.io/runs/2026-04-09_02-03-44_my-run_agents-cli-sandbox/Interactive_gemini_pro_agents-cli%3A%3ACLI-INIT-001) | Implicit | ✅ Pass           | ❌ Fail           | 320s        | Gemini: Discovery Wall|
| [`CLI-INST-001`](https://35.190.77.236.nip.io/runs/2026-04-09_02-03-44_my-run_agents-cli-sandbox/Interactive_gemini_pro_agents-cli%3A%3ACLI-INST-001) | Implicit | ✅ Pass           | ❌ Fail           | 310s        | Gemini: Discovery Wall|
| [`CLI-TEST-001`](https://35.190.77.236.nip.io/runs/2026-04-09_02-03-44_my-run_agents-cli-sandbox/Interactive_claude_opus_agents-cli%3A%3ACLI-TEST-001) | Implicit | ❌ Fail           | ❌ Fail           | 450s        | Effectiveness issue   |

---

## Issues Found

*   **Failure Actor Key:** [A] Agent, [H] Harness, [S] Simulant, [V] Validator

| Issue Title | Severity | Impact | Actor | Hypothesis |
| :--- | :--- | :--- | :--- | :--- |
| `init/install` Discovery | 🔴 | High | [A] | Implicit prompts in `sandbox` set are too vague for command discovery. |
| Gemini Pro Explicit Failure | 🔴 | High | [A] | Gemini Pro 3.1 fails to follow explicit instructions compared to Opus. |
| `enhance` effectiveness | ⚠️ | 2 runs | [A] | Command called but didn't meet validation criteria in implicit mode. |

---

## Key Takeaways

1.  **Discovery Bottleneck:** Implicit pass rate is near zero (5.6%). This confirms that the current agents-cli skills do not provide enough guidance for agents to discover the necessary workflow on their own.
2.  **Model Performance Gap:** Gemini Pro 3.1 performed significantly worse than Claude Opus 4.6 on this harder case set, especially in explicit instruction following (23% vs 77%).
3.  **Harder Case Set:** The `agents-cli-sandbox` set is significantly more challenging than the `standard` set, highlighting weaknesses that were previously masked.

---

## Recommended Next Steps

### Category 1: Infrastructure & Tests (Our Side)
*   Investigate why Gemini Pro 3.1 is failing explicit instructions that Claude Opus handles well.
*   Review the `agents-cli-sandbox` case definitions to ensure implicit prompts aren't *too* underspecified.

### Category 2: Agent Behavior (CLI/Skills Side)
*   Implement a "proactive help" feature in the `agents-cli` skill that suggests `init` and `install` when a new project is detected.
*   Consider merging `init` and `install` to reduce the number of steps required for discovery.

---

## Issues Found

*   **Failure Actor Key:** [A] Agent, [H] Harness, [S] Simulant, [V] Validator

| Issue Title | Severity | Impact | Actor | Hypothesis |
| :--- | :--- | :--- | :--- | :--- |
| `init/install` Discovery | 🔴 | High | [A] | Implicit prompts in `sandbox` set are too vague for command discovery. |
| Gemini Pro Explicit Failure | 🔴 | High | [A] | Gemini Pro 3.1 fails to follow explicit instructions compared to Opus. |
| `enhance` effectiveness | ⚠️ | 2 runs | [A] | Command called but didn't meet validation criteria in implicit mode. |

---

## Key Takeaways

1.  **Discovery Bottleneck:** Implicit pass rate is near zero (5.6%). This confirms that the current agents-cli skills do not provide enough guidance for agents to discover the necessary workflow on their own.
2.  **Model Performance Gap:** Gemini Pro 3.1 performed significantly worse than Claude Opus 4.6 on this harder case set, especially in explicit instruction following (23% vs 77%).
3.  **Harder Case Set:** The `agents-cli-sandbox` set is significantly more challenging than the `standard` set, highlighting weaknesses that were previously masked.

---

## Recommended Next Steps

### Category 1: Infrastructure & Tests (Our Side)
*   Investigate why Gemini Pro 3.1 is failing explicit instructions that Claude Opus handles well.
*   Review the `agents-cli-sandbox` case definitions to ensure implicit prompts aren't *too* underspecified.

### Category 2: Agent Behavior (CLI/Skills Side)
*   Implement a "proactive help" feature in the `agents-cli` skill that suggests `init` and `install` when a new project is detected.
*   Consider merging `init` and `install` to reduce the number of steps required for discovery.
