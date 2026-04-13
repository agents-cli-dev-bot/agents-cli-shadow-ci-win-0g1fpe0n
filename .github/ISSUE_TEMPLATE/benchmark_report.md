---
name: Benchmark Report
about: Weekly Agents CLI benchmark analysis and performance trends.
title: "[Benchmark] Weekly Report - YYYY-MM-DD"
labels: benchmark, regression-watch
assignees: ''
---

# AGENT_METADATA_START
# This block is used by future agents to calculate weekly trends. Do not remove.
run_id: "[[Run ID]]"
date: "[[YYYY-MM-DD]]"
baseline_run_id: "[[Previous Week Run ID or 'N/A']]"
case_set: "[[Case Set Name]]"
generator_set: "[[Generator Set Name]]"
overall_pass_rate: "[[Pass Rate %]]"
explicit_pass_rate: "[[Explicit %]]"
implicit_pass_rate: "[[Implicit %]]"
consistently_passing_count: [[#]]
consistently_failing_count: [[#]]
# AGENT_METADATA_END
---

# Agents CLI Weekly Benchmark Report - [[Date]]

<!-- 
AGENT INSTRUCTIONS FOR REPORT GENERATION:
1. Data Source: Parse 'results_summary.json.gz' and 'run_metadata.json' for the current run.
2. Trend Analysis: If a baseline_run_id exists, locate the corresponding registry entries or legacy reports.
3. Variance: Identify cases as "Explicit" if the ID ends in '-EXP' or '-E', otherwise "Implicit".
4. Recall Calculation: (Runs with 'cli_command_check' PASS) / (Total runs where objective exists).
5. Effectiveness Calculation: (Runs with 'llm_judge' PASS) / (Runs with 'cli_command_check' PASS).
6. Viewer Deep Links: Link specific cases using the pattern: `https://35.190.77.236.nip.io/runs/[[Run ID]]/[[Generator]]%3A%3A[[Case ID]]`
7. Command Aliases: 'init' is matched as 'scaffold create', 'dev' as 'playground'.
-->

**Executive Summary**

[A high-level summary. Highlight key wins, major regressions, and critical issues. Compare overall performance against the baseline.]

This week's benchmark run shows a [stable/improving/regressing] overall pass rate of **[Pass Rate]%**, compared to **[Baseline Pass Rate]%** in the baseline report. 

---

## Run Details

*   **Report Date:** [[Date]]
*   **Current Run ID:** [[Run ID]]
*   **Benchmark Viewer:** [View Results](https://35.190.77.236.nip.io/runs/[[Run ID]])
*   **GitHub Actions Run:** [View Workflow](https://github.com/google-corp/agents-cli/actions/workflows/eval-daily.yml)
*   **Baseline Run ID:** [[Baseline ID Link or "N/A"]]
*   **Generators Tested:**
    *   `Interactive_claude_agents-cli` ([Model])
    *   `Interactive_gemini_agents-cli` ([Model])
*   **Total evaluations:** [Total #] ([# cases] cases × [ # generators] generators)

---

## Overall Results (vs. Previous Week)

| Metric                    | Current Value       | Previous Week  | Trend (Δ)      | Notes                                  |
| :------------------------ | :------------------ | :------------- | :------------- | :------------------------------------- |
| **Pass rate (Overall)**   | **[##]%**           | [##]%          | [+##% / -##%]  | Overall percentage of passing runs.    |
| **Pass rate (Explicit)**  | [##]%               | [##]%          | [+##% / -##%]  | Workflow following capability.         |
| **Pass rate (Implicit)**  | [##]%               | [##]%          | [+##% / -##%]  | Command discovery capability.          |
| Consistently passing      | [ # ] cases         | [ # ] cases    | [⬆️/⬇️/➡️]      | Both generators passed.                |
| Consistently failing      | [ # ] cases         | [ # ] cases    | [⬆️/⬇️/➡️]      | Both generators failed.                |

---

## Per-Generator Results

| Generator               | Overall             | Explicit            | Implicit            |
| :---------------------- | :------------------ | :------------------ | :------------------ |
| **Claude ([Model])**    | [ # ]/[ # ] ([##]%) | [ # ]/[ # ] ([##]%) | [ # ]/[ # ] ([##]%) |
| **Gemini ([Model])**    | [ # ]/[ # ] ([##]%) | [ # ]/[ # ] ([##]%) | [ # ]/[ # ] ([##]%) |

---

## Per-Case Breakdown (Selected)

| Case ID         | Variant  | Claude (Result) | Gemini (Result) | Avg Latency | Notes                 |
| :-------------- | :------- | :-------------- | :-------------- | :---------- | :-------------------- |
| [[[Case ID]]](https://35.190.77.236.nip.io/runs/[[Run ID]]/[[Claude_Generator]]%3A%3A[[Case ID]]) | [Variant] | [[#/#]] | [[#/#]] | [##]s | [Notes] |

---

## Per-Command Status

### Table 1: Discovery (Recall) — Did the agent call the command?
*Recall = (Runs where command was executed) / (Runs where command was required)*

| Command            | Claude (Imp) | Claude (Exp) | Gemini (Imp) | Gemini (Exp) | Prev Week (Imp) |
| :----------------- | :----------- | :----------- | :----------- | :----------- | :-------------- |
| `scaffold create`  | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `install`          | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `info`             | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `run`              | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `lint`             | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `eval run`         | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `scaffold enhance` | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `setup`            | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `scaffold upgrade` | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |

### Table 2: Effectiveness — If called, did it work?
*Effectiveness = (Runs where LLM Judge passed) / (Runs where command was executed)*

| Command            | Claude (Imp) | Claude (Exp) | Gemini (Imp) | Gemini (Exp) | Prev Week (Exp) |
| :----------------- | :----------- | :----------- | :----------- | :----------- | :-------------- |
| `scaffold create`  | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `install`          | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `info`             | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `run`              | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `lint`             | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `eval run`         | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `scaffold enhance` | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `setup`            | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |
| `scaffold upgrade` | [##]%        | [##]%        | [##]%        | [##]%        | [##]%           |

---

## Issues Found

*   **Failure Actor Key:** [A] Agent, [H] Harness, [S] Simulant, [V] Validator

| Issue Title | Severity | Impact | Actor | Hypothesis |
| :--- | :--- | :--- | :--- | :--- |
| `install` skipped | 🔴 | [X]/[Y] runs | [A] | Agents assume `init` handles dependencies. |
| [Case ID] Regression | ⚠️ | [X] gens | [H/V] | Potential provisioning or validator bug. |

---

## Key Takeaways

1.  **Discovery Bottleneck:** [Implicit Pass Rate]% vs [Explicit Pass Rate]%. 
2.  **Top Failure:** `[Command Name]` is the least discovered command.
3.  **Model Variance:** [Gemini/Claude] outperformed on [Explicit/Implicit] tasks by [X]%.

---

## Recommended Next Steps

### Category 1: Infrastructure & Tests (Our Side)
*   [e.g., Fix dataset provisioning in Case X]
*   [e.g., Update validator for Case Y to handle Z variant]

### Category 2: Agent Behavior (CLI Side)
*   [e.g., Update CLI to print hints after 'create']

### Category 3: Agent Behavior (Skills Side)
*   [e.g., Add 'install' reminder to 'agents-cli-scaffold' skill]
