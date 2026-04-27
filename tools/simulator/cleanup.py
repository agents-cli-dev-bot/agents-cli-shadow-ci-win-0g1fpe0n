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

"""Clean up GCP resources created during a simulator run."""

from __future__ import annotations

import argparse
import logging
import shlex
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)


def _run(cmd: list[str], cwd: Path | None = None) -> None:
    """Run a command, log it, never raise."""
    log.info("Running: %s (cwd=%s)", shlex.join(cmd), cwd)
    try:
        subprocess.run(cmd, cwd=cwd, check=False, text=True)
    except Exception as e:
        log.error("Command failed: %s", e)


def _find_project_dir(workdir: Path) -> Path | None:
    """Find the generated project directory containing deployment/terraform."""
    for candidate in [workdir, *(p for p in workdir.iterdir() if p.is_dir())]:
        if (candidate / "deployment" / "terraform").is_dir():
            return candidate
    return None


def cleanup(workdir: Path) -> None:
    """Find and destroy terraform resources, Cloud Run services, and GitHub repos."""
    project_dir = _find_project_dir(workdir)

    if project_dir:
        tf_root = project_dir / "deployment" / "terraform"

        # Destroy single-project terraform first (skip if no state)
        single_project_tf = tf_root / "single-project"
        if (single_project_tf / ".terraform").exists() or (
            single_project_tf / "terraform.tfstate"
        ).exists():
            log.info("Destroying single-project terraform resources...")
            _run(
                ["terraform", "destroy", "-auto-approve", "-var-file=vars/env.tfvars"],
                cwd=single_project_tf,
            )
        else:
            log.info("No single-project terraform state, skipping")

        # Then CI/CD (skip if no state)
        cicd_tf = tf_root / "cicd"
        if (cicd_tf / ".terraform").exists() or (cicd_tf / "terraform.tfstate").exists():
            log.info("Destroying CI/CD terraform resources...")
            _run(
                ["terraform", "destroy", "-auto-approve", "-var-file=vars/env.tfvars"],
                cwd=cicd_tf,
            )
        else:
            log.info("No CI/CD terraform state, skipping")
    else:
        log.info("No deployment/terraform directory found, skipping terraform cleanup")

    # Delete GitHub repo if one was created
    for candidate in [workdir, *(p for p in workdir.iterdir() if p.is_dir())]:
        if (candidate / ".git").is_dir():
            try:
                result = subprocess.run(
                    ["git", "remote", "get-url", "origin"],
                    cwd=candidate,
                    capture_output=True,
                    text=True,
                    check=True,
                )
                repo_slug = "/".join(result.stdout.strip().rstrip(".git").split("/")[-2:])
                if repo_slug:
                    log.info("Deleting GitHub repo: %s", repo_slug)
                    _run(["gh", "repo", "delete", repo_slug, "--yes"])
            except Exception as e:
                log.info("Could not determine GitHub repo: %s", e)
            break

    # Delete Cloud Run services matching scenario name
    scenario_name = workdir.name
    log.info("Checking for Cloud Run services matching '%s'...", scenario_name)
    try:
        result = subprocess.run(
            [
                "gcloud",
                "run",
                "services",
                "list",
                "--region=us-east1",
                f"--filter=metadata.name~{scenario_name}",
                "--format=value(name)",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        for svc in result.stdout.strip().splitlines():
            if svc:
                log.info("Deleting Cloud Run service: %s", svc)
                _run(
                    [
                        "gcloud",
                        "run",
                        "services",
                        "delete",
                        svc,
                        "--region=us-east1",
                        "--quiet",
                    ]
                )
    except Exception as e:
        log.info("Cloud Run cleanup skipped: %s", e)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Clean up GCP resources created during a simulator run"
    )
    parser.add_argument("workdir", type=Path, help="Simulator working directory")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-8s %(message)s",
    )
    cleanup(args.workdir)


if __name__ == "__main__":
    main()
