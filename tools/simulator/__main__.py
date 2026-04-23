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

"""Entry point: python -m tools.simulator <scenario.yaml> [-v]"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

from tools.simulator.models import Scenario
from tools.simulator.orchestrator import run_scenario


def main() -> None:
    parser = argparse.ArgumentParser(description="Run an agent simulation scenario")
    parser.add_argument(
        "scenario",
        type=Path,
        help="Path to the scenario YAML file",
    )
    parser.add_argument(
        "--base-dir",
        type=Path,
        default=Path("target/simulator"),
        help="Base directory for working directories (default: target/simulator)",
    )
    parser.add_argument(
        "--vertex-project",
        default=os.environ.get("VERTEX_PROJECT"),
        help="GCP project for Claude on Vertex AI (env: VERTEX_PROJECT)",
    )
    parser.add_argument(
        "--vertex-region",
        default=os.environ.get("VERTEX_REGION", "europe-west1"),
        help="Region for Claude on Vertex AI (env: VERTEX_REGION)",
    )
    parser.add_argument(
        "--simulant-model",
        default=os.environ.get("SIMULANT_MODEL"),
        help="Override simulant model (env: SIMULANT_MODEL)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-8s %(message)s",
        datefmt="%H:%M:%S",
    )

    scenario = Scenario.from_yaml(args.scenario)

    # CLI/env overrides (keeps scenario files portable)
    if args.vertex_project:
        scenario.config.vertex_project = args.vertex_project
        scenario.config.vertex_region = args.vertex_region
    if args.simulant_model:
        scenario.config.simulant_model = args.simulant_model

    print(f"\n{'=' * 60}")
    print(f"  Scenario: {scenario.name}")
    print(f"  Source: {args.scenario}")
    print(f"{'=' * 60}")
    print(f"  Goal: {scenario.goal.strip()}")
    if scenario.considerations:
        print("  Considerations:")
        for c in scenario.considerations:
            print(f"    - {c}")
    print(f"{'=' * 60}")
    print(f"  Target model:   {scenario.config.target_model}")
    print(f"  Simulant model: {scenario.config.simulant_model}")
    print(f"  Max turns:      {scenario.config.max_turns}")
    print(f"  Timeout:        {scenario.config.timeout_seconds}s")
    print(
        f"  GCP projects:   dev={scenario.config.gcp_projects.dev}"
        f"{f', cicd={scenario.config.gcp_projects.cicd}' if scenario.config.gcp_projects.cicd else ''}"
        f"{f', stg={scenario.config.gcp_projects.stg}' if scenario.config.gcp_projects.stg else ''}"
        f"{f', prd={scenario.config.gcp_projects.prd}' if scenario.config.gcp_projects.prd else ''}"
    )
    if scenario.config.vertex_project:
        print(
            f"  Vertex AI:      project={scenario.config.vertex_project}, region={scenario.config.vertex_region}"
        )
    print(f"{'=' * 60}\n")

    result = run_scenario(scenario, args.base_dir)

    # Summary
    print(f"\n{'=' * 60}")
    print(f"  Result: {'PASS' if result.success else 'FAIL'}")
    print(f"  Turns: {len(result.turns)}")
    print(f"  Duration: {result.total_seconds:.0f}s")
    if result.error:
        print(f"  Error: {result.error}")
    if result.validations:
        passed = sum(1 for v in result.validations if v.passed)
        print(f"  Validations: {passed}/{len(result.validations)} passed")
    print(f"  Result file: {args.base_dir / scenario.name / 'result.json'}")
    print(f"{'=' * 60}\n")

    sys.exit(0 if result.success else 1)


if __name__ == "__main__":
    main()
