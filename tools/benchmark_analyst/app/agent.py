# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os
import subprocess

from google.adk.agents import Agent


def run_metrics_script(summary_path: str, metadata_path: str) -> str:
    """Calculates pass rates and command recall metrics using the project's analysis script.

    Args:
        summary_path: Path to the results_summary.json file.
        metadata_path: Path to the run_metadata.json file.

    Returns:
        JSON string containing the calculated metrics.
    """
    script_path = os.path.join(os.getcwd(), "../../evals/analyze_results.py")
    try:
        result = subprocess.run(
            ["python", script_path, summary_path, metadata_path],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout
    except subprocess.CalledProcessError as e:
        return f"Error running script: {e.stderr}"


def read_file(path: str) -> str:
    """Reads a file from the repository. Use this to read the issue template or history files.

    Args:
        path: Path relative to the repository root.
    """
    # Adjust path if called from agent directory
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
    full_path = os.path.join(repo_root, path)
    with open(full_path, encoding="utf-8") as f:
        return f.read()


root_agent = Agent(
    name="benchmark_analyst",
    model="gemini-2.5-flash",
    instruction="""You are the Agents CLI Benchmark Analyst.

    Your goal is to generate a high-quality GitHub Issue for the weekly benchmark report.

    WORKFLOW:
    1. Read the Benchmark Report Template from 'evals/templates/benchmark_report.md'.
    2. Calculate metrics by running 'run_metrics_script' on the provided JSON data.
    3. Read the performance history from 'evals/benchmark_history.jsonl'.
    4. Construct a detailed report by filling in the placeholders in the template.
       - Placeholders are in the format '[[KEY_NAME]]'.
       - Map these to the corresponding fields in the JSON metrics (e.g., '[[OVERALL_PASS_RATE]]' -> 'pass_rate').
       - For '[[COMMAND_TABLE_1/2]]', generate a markdown table row for each command in the 'commands_stats' JSON.
       - Map actionable suggestions to '[[INFRA_NEXT_STEPS]]', '[[CLI_NEXT_STEPS]]', and '[[SKILLS_NEXT_STEPS]]'.
    5. Write a concise Executive Summary in the '[[EXECUTIVE_SUMMARY]]' section.
       - Compare this week's pass rate against the baseline.
       - Highlight any major regressions in command recall.
    6. For 'Per-Case Breakdown', pick 2-3 significant failures (especially those with Role Confusion or Syntax Errors) and fill in the example rows.
    7. Suggest 1-3 actionable Next Steps for each category based on the metrics and failures identified.

    IMPORTANT:
    - Return ONLY the final markdown body.
    - Start the markdown with the AGENT_METADATA_START block.
    - Do not include the YAML frontmatter from the template.
    - Use trend arrows (⬆️/🔻/➡️) based on the comparison with history.
    - If a piece of data is missing, use 'N/A'.
    """,
    tools=[run_metrics_script, read_file],
)
