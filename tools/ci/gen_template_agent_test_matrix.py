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

# Base paths that should trigger all templated agent tests
GLOBAL_TRIGGER_PATTERNS = [
    "pyproject.toml",
    "uv.lock",
    ".github/workflows/test-templated-agents.yml",
    "tests/integration/test_templated_patterns.py",
    "src/google/agents/cli/scaffold/base_templates/_shared/**",
    "src/google/agents/cli/scaffold/commands/**",
    "src/google/agents/cli/scaffold/resources/locks/**",
    "src/google/agents/cli/scaffold/utils/**",
]

CONFIGS = [
    {
        "name": "adk-agent_engine",
        "value": "adk,agent_engine",
        "paths": [
            "src/google/agents/cli/scaffold/agents/adk/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/agent_engine/**"
        ]
    },
    {
        "name": "adk-cloud_run",
        "value": "adk,cloud_run",
        "paths": [
            "src/google/agents/cli/scaffold/agents/adk/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/cloud_run/**"
        ]
    },
    {
        "name": "agentic_rag-agent_engine-vertex_ai_search",
        "value": "agentic_rag,agent_engine,--datastore,vertex_ai_search",
        "paths": [
            "src/google/agents/cli/scaffold/agents/agentic_rag/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/agent_engine/**"
        ]
    },
    {
        "name": "agentic_rag-cloud_run-vertex_ai_vector_search",
        "value": "agentic_rag,cloud_run,--datastore,vertex_ai_vector_search",
        "paths": [
            "src/google/agents/cli/scaffold/agents/agentic_rag/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/cloud_run/**"
        ]
    },
    {
        "name": "adk_live-agent_engine",
        "value": "adk_live,agent_engine",
        "paths": [
            "src/google/agents/cli/scaffold/agents/adk_live/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/agent_engine/**"
        ]
    },
    {
        "name": "adk_live-cloud_run",
        "value": "adk_live,cloud_run",
        "paths": [
            "src/google/agents/cli/scaffold/agents/adk_live/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/cloud_run/**"
        ]
    },
    {
        "name": "adk-cloud_run-cloud_sql",
        "value": "adk,cloud_run,--session-type,cloud_sql",
        "paths": [
            "src/google/agents/cli/scaffold/agents/adk/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/cloud_run/**"
        ]
    },
    {
        "name": "adk_b-cr-agent_engine",
        "value": "adk,cloud_run,--session-type,agent_engine",
        "paths": [
            "src/google/agents/cli/scaffold/agents/adk/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/cloud_run/**"
        ]
    },
    {
        "name": "adk_a2a-agent_engine",
        "value": "adk_a2a,agent_engine",
        "paths": [
            "src/google/agents/cli/scaffold/agents/adk_a2a/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/agent_engine/**"
        ]
    },
    {
        "name": "adk_a2a-cloud_run",
        "value": "adk_a2a,cloud_run",
        "paths": [
            "src/google/agents/cli/scaffold/agents/adk_a2a/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/cloud_run/**"
        ]
    },
    # TODO: b/496962172 - Disabled since cli `test` cmd only works for python
    # {
    #     "name": "adk_go-cloud_run",
    #     "value": "adk_go,cloud_run",
    #     "paths": [
    #         "src/google/agents/cli/scaffold/agents/adk_go/**",
    #         "src/google/agents/cli/scaffold/base_templates/go/**",
    #         "src/google/agents/cli/scaffold/deployment_targets/cloud_run/**"
    #     ]
    # },
    # TODO: b/496962172 - Disabled since cli `test` cmd only works for python
    # {
    #     "name": "adk_java-cloud_run",
    #     "value": "adk_java,cloud_run",
    #     "paths": [
    #         "src/google/agents/cli/scaffold/agents/adk_java/**",
    #         "src/google/agents/cli/scaffold/base_templates/java/**",
    #         "src/google/agents/cli/scaffold/deployment_targets/cloud_run/**"
    #     ]
    # },
    # TODO: b/496962172 - Disabled since cli `test` cmd only works for python
    # {
    #     "name": "adk_ts-cloud_run",
    #     "value": "adk_ts,cloud_run",
    #     "paths": [
    #         "src/google/agents/cli/scaffold/agents/adk_ts/**",
    #         "src/google/agents/cli/scaffold/base_templates/typescript/**",
    #         "src/google/agents/cli/scaffold/deployment_targets/cloud_run/**"
    #     ]
    # },
    {
        "name": "adk-cloud_run-bq-analytics",
        "value": "adk,cloud_run,--bq-analytics",
        "paths": [
            "src/google/agents/cli/scaffold/agents/adk/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/cloud_run/**"
        ]
    },
    {
        "name": "adk-gke",
        "value": "adk,gke",
        "paths": [
            "src/google/agents/cli/scaffold/agents/adk/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/gke/**"
        ]
    },
    {
        "name": "agentic_rag-gke-vertex_ai_search",
        "value": "agentic_rag,gke,--datastore,vertex_ai_search",
        "paths": [
            "src/google/agents/cli/scaffold/agents/agentic_rag/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/gke/**"
        ]
    },
    {
        "name": "adk_live-gke",
        "value": "adk_live,gke",
        "paths": [
            "src/google/agents/cli/scaffold/agents/adk_live/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/gke/**"
        ]
    },
    {
        "name": "adk_a2a-gke",
        "value": "adk_a2a,gke",
        "paths": [
            "src/google/agents/cli/scaffold/agents/adk_a2a/**",
            "src/google/agents/cli/scaffold/base_templates/python/**",
            "src/google/agents/cli/scaffold/deployment_targets/gke/**"
        ]
    },
    # TODO: b/496962172 - Disabled since cli `test` cmd only works for python
    # {
    #     "name": "adk_go-gke",
    #     "value": "adk_go,gke",
    #     "paths": [
    #         "src/google/agents/cli/scaffold/agents/adk_go/**",
    #         "src/google/agents/cli/scaffold/base_templates/go/**",
    #         "src/google/agents/cli/scaffold/deployment_targets/gke/**"
    #     ]
    # },
    # TODO: b/496962172 - Disabled since cli `test` cmd only works for python
    # {
    #     "name": "adk_java-gke",
    #     "value": "adk_java,gke",
    #     "paths": [
    #         "src/google/agents/cli/scaffold/agents/adk_java/**",
    #         "src/google/agents/cli/scaffold/base_templates/java/**",
    #         "src/google/agents/cli/scaffold/deployment_targets/gke/**"
    #     ]
    # },
    # TODO: b/496962172 - Disabled since cli `test` cmd only works for python
    # {
    #     "name": "adk_ts-gke",
    #     "value": "adk_ts,gke",
    #     "paths": [
    #         "src/google/agents/cli/scaffold/agents/adk_ts/**",
    #         "src/google/agents/cli/scaffold/base_templates/typescript/**",
    #         "src/google/agents/cli/scaffold/deployment_targets/gke/**"
    #     ]
    # },
]

def matches_any(file, patterns):
    return any(fnmatch(file, p) for p in patterns)

def main():
    # Load changed files from environment variable (safer for large inputs)
    all_changed_files_json = os.environ.get('CHANGED_FILES')

    if not all_changed_files_json:
        if len(sys.argv) < 2:
            print("Usage: python determine_matrix.py <changed_files_json>")
            sys.exit(1)
        all_changed_files_json = sys.argv[1]

    try:
        changed_files = json.loads(all_changed_files_json)
    except json.JSONDecodeError as e:
        print(f"Error decoding JSON: {e}")
        sys.exit(1)

    # Generate the match matrix
    matched_matrix = []
    for config in CONFIGS:
        paths = GLOBAL_TRIGGER_PATTERNS + config["paths"]
        if any(matches_any(f, paths) for f in changed_files):
            matched_matrix.append({
                "name": config["name"],
                "value": config["value"]
            })

    # Fallback: if no files matched any patterns (e.g., merge_group or empty change),
    # we default to running all if it's not a pull_request to be safe.
    event_name = os.environ.get("GITHUB_EVENT_NAME")
    if event_name != "pull_request" and not matched_matrix:
        matched_matrix = [{"name": c["name"], "value": c["value"]} for c in CONFIGS]

    # Print the matrix to stdout for the workflow to capture
    print(json.dumps(matched_matrix))

if __name__ == "__main__":
    main()
