# Investigating PR Benchmark Failures

If your **Eval Presubmit** job fails, follow this triage guide to quickly identify the cause.

---

## ⚡ Quick Triage (Start Here)

### 1. Open the Results
Click the link in the **GitHub Actions Job Summary** under the **"🚀 Benchmark Started"** or **"❌ Benchmark Failed"** sections.
> **Benchmark Viewer:** `https://35.190.77.236.nip.io/runs/<RUN_NAME>`

### 2. Is it a legitimate regression?
A failure in the Eval job doesn't always mean a regression in your code. The agent can sometimes generate bad responses randomly, and some cases are historically flaky or haven't passed yet.

We define a **Legitimate Regression** as a steep drop in pass rate compared to the latest **Daily Run** (Baseline). 

*   **Warning Threshold**: A drop of more than **2 standard deviations** in the pass rate of intersecting cases.
*   **Non-Agent Failures**: Check **Non-Agent Failures** in the viewer first. 
    *   **If > 0**: This is likely an **Infrastructure/Harness Error** (e.g., quota issues or runner crashing). It is probably not caused by your code changes.
    *   **If 0**: Compare results against the daily run. If the drop is within 2 SDs, it may be due to agent randomness.

### 3. The "Golden Path" to finding the bug
1.  In the sidebar, set the **Status Filter** to **"Failed"**.
2.  Select a failed case (marked with a **Red X**).
3.  Click the **"View Transcript"** button (Top Right).
4.  **Read the chat**: Search for the exact moment the agent got confused, ignored a command, or generated a Python syntax error.

---

## 🔍 Detailed Investigation Tools

### Case Detail Tabs
Once a case is selected, use these tabs to dig deeper:
*   **Case Tab**: Review the **Generation Requirements** to see what technical objectives the agent missed (e.g., *"Must call 'agents-cli install'"*). Check **Recent Runs** to see if this case is historically flaky.
*   **Code Tab**: View the actual `agent.py` the agent wrote. Copy it locally to debug syntax errors or logic bugs.
*   **Debug Tab**: Use the **Event Log** to see exactly which phase crashed (Setup, Generation, or Conversation).

### Local Analysis
If you need to run metrics or compare results locally, you can download the data from GCS:
```bash
# RUN_NAME is found in the GitHub summary
gcloud storage cp gs://acli-test-cicd-logs-data/benchmark_runs/<RUN_NAME>/results_summary.json .
python evals/analyze_results.py results_summary.json run_metadata.json
```

---

## 💡 Common Failure Modes
*   **Discovery Wall**: The agent didn't know which command to call. You may need to clarify the instructions in `skills/`.
*   **Mandatory Install**: The agent skipped `agents-cli install`. This often happens if the "create" logic or hints change.
*   **Role Confusion**: The agent thinks it is the "User" and starts asking you questions instead of executing commands. Look for this in the **Transcript**.

---

## 🔄 Re-running & Verifying
1.  Push a fix to your branch to auto-trigger the presubmit.
2.  Manual trigger: **GitHub Actions Tab > Eval Presubmit > Run workflow**.
