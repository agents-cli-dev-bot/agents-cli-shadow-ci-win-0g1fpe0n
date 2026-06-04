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

"""
Triggers and monitors a Windows Shadow CI run on GitHub.com.

Since local development is primarily on Linux, and the main CI pipeline
may not always have Windows runners available or configured for rapid
iteration, this script provides a "Shadow CI" mechanism.

How it works:
1. It creates a temporary, private repository on GitHub.com under the
   current authenticated user's account.
2. It pushes the current local state (HEAD) of the repository to this
   temporary shadow repo.
3. The push triggers the GitHub Actions workflow defined in
   `.github/workflows/_shadow_ci_windows.yml`.
4. This script then waits for the remote workflow to start and streams
   the logs back to your local terminal using `gh run watch`.
5. Once the workflow completes, the script reports the result and
   deletes the temporary shadow repository.

Purpose:
- Verified Windows compatibility for CLI logic and unit tests.
- High-fidelity verification using real Windows runners on GHA.
- rapid iteration without waiting for main CI pipelines.

Requirements:
- GitHub CLI (`gh`) installed and authenticated.
- A valid `GH_TOKEN` or `GITHUB_TOKEN` in the environment.
"""

import json
import os
import random
import sys
import time
from pathlib import Path

from ci_utils import get_current_branch, get_github_user

from google.agents.cli._runner import run


def print_pytest_summaries(run_id: str, full_repo_path: str) -> None:
    """Fetches the full workflow logs and prints any pytest summary lines found."""
    try:
        logs_result = run(
            ["gh", "run", "view", run_id, "--repo", full_repo_path, "--log"],
            capture=True,
            print_cmd=False,
        )
        logs = logs_result.stdout
        if isinstance(logs, bytes):
            logs = logs.decode("utf-8", errors="replace")

        print("\n📊 Pytest Windows Summary:")
        printed_any = False
        for line in logs.splitlines():
            # Look for standard pytest summary lines, e.g. "==== 110 passed, 5 skipped in 4.12s ===="
            if "===" in line and any(
                x in line for x in ["passed", "failed", "skipped", "warning"]
            ):
                # Clean up the log prefix (gh run view logs are tab-prefixed with job/step info)
                clean_line = line
                if "\t" in line:
                    clean_line = line.split("\t")[-1]
                print(f"  {clean_line}")
                printed_any = True
        if not printed_any:
            print("  (Could not locate pytest summary in logs)")
    except Exception as e:
        print(f"  (Failed to fetch or parse logs: {e})")


def main():
    """Main execution function."""
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GH_TOKEN or GITHUB_TOKEN not found in environment, trying to fetch from gh CLI...")
        try:
            token_result = run(
                ["gh", "auth", "token"], capture=True, print_cmd=False
            )
            token = token_result.stdout.strip()
            if isinstance(token, bytes):
                token = token.decode("utf-8")
        except Exception as e:
            print(f"Error: Could not fetch token from gh CLI: {e}")
            print("Please set GH_TOKEN or GITHUB_TOKEN environment variable.")
            sys.exit(1)

    project_root = Path(__file__).parent.parent.parent.resolve()
    _ = get_current_branch()

    # Generate a unique name for the shadow repo
    suffix = "".join(random.choices("abcdefghijklmnopqrstuvwxyz0123456789", k=8))
    repo_name = f"shadow-ci-win-{suffix}"

    github_user = get_github_user()
    full_repo_path = f"{github_user}/{repo_name}"
    print(f"Creating shadow repository: {full_repo_path}")

    try:
        # 1. Create the temporary private repository
        run(["gh", "repo", "create", full_repo_path, "--private"])

        # Set GCP credentials as secrets on the temporary shadow repository so integration tests can authenticate
        try:
            print("Fetching GCP access token to set on shadow repo...")
            token_result = run(
                ["gcloud", "auth", "print-access-token"], capture=True, print_cmd=False
            )
            gcp_token = token_result.stdout.strip()
            if isinstance(gcp_token, bytes):
                gcp_token = gcp_token.decode("utf-8")

            project_result = run(
                ["gcloud", "config", "get-value", "project"],
                capture=True,
                print_cmd=False,
            )
            gcp_project = project_result.stdout.strip()
            if isinstance(gcp_project, bytes):
                gcp_project = gcp_project.decode("utf-8")

            if gcp_token:
                print("Setting GCP_ACCESS_TOKEN secret on shadow repo...")
                run(
                    [
                        "gh",
                        "secret",
                        "set",
                        "GCP_ACCESS_TOKEN",
                        "--repo",
                        full_repo_path,
                        "--body",
                        gcp_token,
                    ],
                    print_cmd=False,
                )
            if gcp_project:
                print("Setting GCP_PROJECT_ID secret on shadow repo...")
                run(
                    [
                        "gh",
                        "secret",
                        "set",
                        "GCP_PROJECT_ID",
                        "--repo",
                        full_repo_path,
                        "--body",
                        gcp_project,
                    ],
                    print_cmd=False,
                )
        except Exception as e:
            print(f"Warning: Could not set GCP secrets on shadow repository: {e}")

        # 2. Add remote and push
        # Use the token for the remote URL to ensure push works in FoG
        remote_url = f"https://x-access-token:{token}@github.com/{full_repo_path}.git"

        run(["git", "remote", "add", "shadow-win", remote_url], cwd=project_root)

        print("Pushing current state to shadow repo...")
        run(
            ["git", "push", "shadow-win", "HEAD:refs/heads/main", "--force"],
            cwd=project_root,
        )

        # 3. Monitor the workflow
        print("Waiting for workflow to start...")
        time.sleep(10)  # Give GHA a moment to register the push

        # We look for the workflow name defined in .github/workflows/_shadow_ci_windows.yml
        workflow_name = "Shadow CI (Windows)"

        # Use 'gh run watch' to monitor the workflow
        print(f"Monitoring workflow '{workflow_name}' on {full_repo_path}...")

        # First, find the run ID
        run_id = None
        for _ in range(18):  # Try for 3 minutes
            try:
                runs_result = run(
                    [
                        "gh",
                        "run",
                        "list",
                        "--repo",
                        full_repo_path,
                        "--workflow",
                        "_shadow_ci_windows.yml",
                        "--limit",
                        "1",
                        "--json",
                        "databaseId",
                    ],
                    capture=True,
                )
                runs = json.loads(runs_result.stdout)
                if runs:
                    run_id = str(runs[0]["databaseId"])
                    break
            except Exception:
                pass
            time.sleep(10)

        if not run_id:
            print("Error: Could not find workflow run on shadow repository.")
            sys.exit(1)

        print(f"Found workflow run: {run_id}. Watching logs...")

        # Watch the run
        watch_result = run(
            ["gh", "run", "watch", run_id, "--repo", full_repo_path, "--exit-status"],
            check=False,
        )

        if watch_result.returncode != 0:
            print("\n❌ Workflow failed. Fetching error logs...")
            try:
                print("Downloading artifacts...")
                run(
                    [
                        "gh",
                        "run",
                        "download",
                        run_id,
                        "--repo",
                        full_repo_path,
                        "--dir",
                        "target/shadow_ci_artifacts",
                    ],
                    check=False,
                )
                print("Artifacts downloaded to 'target/shadow_ci_artifacts' directory.")
            except Exception as e:
                print(f"Warning: Failed to download artifacts: {e}")

            run(
                ["gh", "run", "view", run_id, "--repo", full_repo_path, "--log-failed"],
                check=False,
            )
            print(
                f"\nFull run details: https://github.com/{full_repo_path}/actions/runs/{run_id}"
            )
            sys.exit(watch_result.returncode)

        # Print the final pytest summaries as a sanity check even on success
        print_pytest_summaries(run_id, full_repo_path)

        print("\n✅ Windows Shadow CI completed successfully!")

    finally:
        # 4. Cleanup
        print(f"Cleaning up shadow repository {full_repo_path}...")
        try:
            run(
                ["git", "remote", "remove", "shadow-win"],
                cwd=project_root,
                check=False,
            )
        except Exception:
            pass

        try:
            run(["gh", "repo", "delete", full_repo_path, "--yes"], check=False)
        except Exception as e:
            print(f"Warning: Could not delete shadow repository: {e}")


if __name__ == "__main__":
    main()
