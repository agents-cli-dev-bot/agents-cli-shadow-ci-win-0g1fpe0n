# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# This is a utility specifically for dealing with templated agents integration
# tests (see .github/workflows/test-templated-agents.yml).

import json
import os
import sys
from fnmatch import fnmatch


def matches_any(file, patterns):
    return any(fnmatch(file, p) for p in patterns)


def main():
    # Load inputs from environment variables
    configs_json = os.environ.get("CONFIGS")
    global_patterns_json = os.environ.get("GLOBAL_TRIGGER_PATTERNS")
    all_changed_files_json = os.environ.get("CHANGED_FILES")

    if (
        configs_json is None
        or global_patterns_json is None
        or all_changed_files_json is None
    ):
        print(
            "Error: CONFIGS, GLOBAL_TRIGGER_PATTERNS, and CHANGED_FILES environment variables are required."
        )
        sys.exit(1)

    try:
        configs = json.loads(configs_json)
        global_trigger_patterns = json.loads(global_patterns_json)
        changed_files = json.loads(all_changed_files_json)
    except json.JSONDecodeError as e:
        print(f"Error decoding input JSON: {e}")
        sys.exit(1)

    # Keys to pass through from config to matrix output.
    # Update this list when adding new fields to CONFIGS in _e2e_shared.yml.
    matrix_keys = ["name", "value"]

    # If RUN_ALL is set (e.g., release commits), return all configurations
    if os.environ.get("RUN_ALL", "").lower() == "true":
        print(json.dumps([{k: c[k] for k in matrix_keys if k in c} for c in configs]))
        return

    # Generate the match matrix
    matched_matrix = []
    for config in configs:
        paths = global_trigger_patterns + config["paths"]
        if any(matches_any(f, paths) for f in changed_files):
            matched_matrix.append({k: config[k] for k in matrix_keys if k in config})

    # Fallback: for workflow_dispatch without a specific combo, run all configs.
    event_name = os.environ.get("GITHUB_EVENT_NAME")
    if event_name == "workflow_dispatch" and not matched_matrix:
        matched_matrix = [{k: c[k] for k in matrix_keys if k in c} for c in configs]

    # Print the matrix to stdout for the workflow to capture
    print(json.dumps(matched_matrix))


if __name__ == "__main__":
    main()
