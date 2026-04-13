# Agents CLI Benchmark Report - 2026-03-25

**Executive Summary**

This benchmark run (ID: `2026-03-25_14-38-38_agents-cli-standard-rerun_agents-cli-standard`) evaluates the `google-agents` CLI across 23 cases using cost-efficient models: **Claude Haiku 4.5** and **Gemini Flash 3**. The overall pass rate is **63%** (29/46 runs passing).

The results demonstrate a stark contrast between explicit and implicit prompting. While the CLI workflow is highly effective when guided by explicit instructions (**91%** pass rate), agents struggle significantly with independent command discovery in implicit scenarios (**38%** pass rate). Gemini Flash, in particular, achieved a perfect **100%** on explicit prompts but fell to **25%** on implicit ones. The primary bottleneck remains the `install` step, which is frequently skipped after `init`. 

---

## Run Details

*   **Report Date:** 2026-03-25
*   **Run ID:** [2026-03-25_14-38-38_agents-cli-standard-rerun_agents-cli-standard](https://35.190.77.236.nip.io/runs/2026-03-25_14-38-38_agents-cli-standard-rerun_agents-cli-standard)
*   **Generators Tested:**
    *   `Interactive_claude_agents-cli` (claude-haiku-4-5)
    *   `Interactive_gemini_agents-cli` (gemini-3-flash-preview)
*   **Simulant model:** `gemini-3.1-pro-preview`
*   **Case set:** `agents-cli-standard`
*   **Total runs:** 46 (23 cases × 2 generators)
*   **Run duration:** 607s (~10 min)

---

## Overall Results

| Metric                    | Current Value       | Previous Week's Value | Trend          | Notes                                  |
| :------------------------ | :------------------ | :-------------------- | :------------- | :------------------------------------- |
| **Pass rate**             | **29/46 (63%)**     | -                     | -              | Stable baseline for low-cost models.   |
| Consistently passing      | 9 cases             | -                     | -              | Both generators passed.                |
| Consistently failing      | 6 cases             | -                     | -              | Both generators failed.                |
| Mixed                     | 8 cases             | -                     | -              | One generator passed, one failed.      |

### Per-Generator Results

| Generator               | Overall             | Explicit            | Implicit            |
| :---------------------- | :------------------ | :------------------ | :------------------ |
| **Claude (Haiku 4.5)**  | 15/23 (65%)         | 9/11 (82%)          | 6/12 (50%)          |
| **Gemini (Flash 3)**    | 14/23 (61%)         | 11/11 (100%)        | 3/12 (25%)          |
| **Combined**            | 29/46 (63%)         | 20/22 (91%)         | 9/24 (38%)          |

---

## Per-Case Breakdown (Selected)

| Case ID         | Variant  | Claude (Haiku)   | Gemini (Flash)   | Avg Latency | Notes                 |
| :-------------- | :------- | :--------------- | :--------------- | :---------- | :-------------------- |
| `CLI-INFO-001`  | Implicit | ✅ 2/2            | ✅ 2/2            | 205s        |                       |
| `CLI-INIT-001`  | Implicit | ✅ 3/3            | ✅ 3/3            | 290s        |                       |
| [`CLI-EVAL-001`](https://35.190.77.236.nip.io/runs/2026-03-25_14-38-38_agents-cli-standard-rerun_agents-cli-standard/Interactive_gemini_agents-cli%3A%3ACLI-EVAL-001) | Implicit | ✅ 2/2            | ❌ 0/3            | 472s        | Gemini: Import error  |
| `CLI-DEV-001-E` | Explicit | ❌ 2/4            | ✅ 3/3            | 377s        | Claude: Missing data  |
| [`CLI-UPG-001`](https://35.190.77.236.nip.io/runs/2026-03-25_14-38-38_agents-cli-standard-rerun_agents-cli-standard/Interactive_gemini_agents-cli%3A%3ACLI-UPG-001)   | Implicit | ❌ 1/2            | ❌ 1/2            | 188s        | Skipped `install`     |
| [`E2E-CS-PROJ-001`](https://35.190.77.236.nip.io/runs/2026-03-25_14-38-38_agents-cli-standard-rerun_agents-cli-standard/Interactive_gemini_agents-cli%3A%3AE2E-CS-PROJ-001) | Implicit | ❌ 3/4            | ❌ 3/4            | 298s        | Complex E2E task      |

---

## Per-Command Status

### Table 1: Discovery (Recall)

| Command     | Claude (Implicit) | Claude (Explicit) | Gemini (Implicit) | Gemini (Explicit) |
| :---------- | :---------------- | :---------------- | :---------------- | :---------------- |
| `init`      | 7/12              | 11/11             | 5/12              | 11/11             |
| `install`   | 7/12              | 11/11             | 5/12              | 11/11             |
| `enhance`   | 0/1 (🔴)          | 1/1 (🟢)          | 0/1 (🔴)          | 1/1 (🟢)          |
| `setup`     | 0/1 (🔴)          | 1/1 (🟢)          | 0/1 (🔴)          | 1/1 (🟢)          |

### Table 2: Effectiveness (When called, does it work?)

| Command     | Claude (Implicit) | Claude (Explicit) | Gemini (Implicit) | Gemini (Explicit) |
| :---------- | :---------------- | :---------------- | :---------------- | :---------------- |
| `init`      | 6/7               | 10/11             | 3/5               | 11/11             |
| `install`   | 6/7               | 10/11             | 3/5               | 11/11             |
| `run`       | 1/1               | 1/1               | 1/1               | 1/1               |

---

## Issues Found

1.  **🔴 google-agents install frequently skipped (8 failures)**
    *   **Severity:** Critical
    *   **Description:** Agents often skip `google-agents install` after `init`, assuming initialization covers setup. Subsequent commands fail due to missing dependencies.
    *   **Affected cases:** `CLI-EXT-001`, `CLI-UPG-001`, `CLI-ENH-001`, `CLI-LINT-001`, `CLI-DEV-001`, `CLI-EVAL-001` (Implicit)

2.  **🔴 CLI-SETUP-001: setup command not discovered**
    *   **Severity:** High
    *   **Description:** Neither agent recognizes `setup` as a distinct command from `init` in implicit prompts.

3.  **⚠️ Harness/Module structure errors (Gemini only)**
    *   **Severity:** Medium
    *   **Description:** Gemini occasionally generates `app/agent.py` without correctly exporting the expected `app` entry point, causing harness import failures.

---

## Key Takeaways

1.  **Instruction following is excellent:** Gemini Flash is 100% successful when given explicit steps.
2.  **Discovery is the primary bottleneck:** The low implicit pass rate (38%) highlights a need for better discoverability of the CLI workflow.
3.  **`install` is the critical failure point:** Automating or reinforcing this step would resolve most implicit failures.

---

## Recommended Next Steps

*   **CLI Improvement:** Consider making `google-agents init` run `install` automatically.
*   **Skill Updates:** Enhance the `google-agents-scaffold` and `dev-guide` skills to explicitly distinguish `init` from `setup` and reinforce the mandatory `install` step.
*   **Harness Investigation:** Verify the `customer_orders` dataset provisioning for `CLI-DEV-001-EXP`.
*   **Coverage Expansion:** Design cases for `compare` and plan for a GCP-authenticated environment to test remaining 12 commands.
