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

"""
Script to delete all Artifact Registry repositories from specified projects.

Deletes Artifact Registry repositories starting with 'test-' or 'myagent' prefix
that were created by e2e tests.

Environment Variables:
- PROJECT_IDS: Comma-separated list of project IDs
- E2E_PROJECT_IDS: Comma-separated list of E2E project IDs (fallback)
- CICD_PROJECT_ID: CICD project ID (fallback)

Example usage:
    export PROJECT_IDS="my-project-1,my-project-2"
    python delete_artifact_registries.py
"""

import json
import logging
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from cleanup_utils import (
    RESOURCE_PREFIXES,
    get_project_ids,
    run_gcloud_with_retry,
    short_project,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# Regions to check (e2e tests use both)
REGIONS = ["europe-west1", "europe-west4"]


def _delete_single_repo(project_id: str, region: str, repo_id: str, tag: str) -> bool:
    """Delete a single Artifact Registry repository. Returns True if deleted."""
    try:
        run_gcloud_with_retry(
            [
                "gcloud",
                "artifacts",
                "repositories",
                "delete",
                repo_id,
                f"--project={project_id}",
                f"--location={region}",
                "--quiet",
            ],
            tag=tag,
            timeout=120,
        )
        return True
    except RuntimeError:
        return False


def delete_artifact_registries_in_project(
    project_id: str,
) -> tuple[int, int]:
    """
    Delete Artifact Registry repositories matching test prefixes in a project.

    Args:
        project_id: The GCP project ID

    Returns:
        Tuple of (successful_deletions, total_found)
    """
    tag = f"[{short_project(project_id)}]"
    logger.info(f"{tag} Checking for Artifact Registry repos in project {project_id}...")

    total_deleted = 0
    total_found = 0

    for region in REGIONS:
        try:
            result = subprocess.run(
                [
                    "gcloud",
                    "artifacts",
                    "repositories",
                    "list",
                    f"--project={project_id}",
                    f"--location={region}",
                    "--format=json",
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode != 0:
                logger.warning(
                    f"{tag} Failed to list repos in {region}: {result.stderr}"
                )
                continue

            repos = json.loads(result.stdout) if result.stdout.strip() else []

            # Filter repos matching test prefixes
            # Repository ID is the last segment of the name field
            filtered = []
            for repo in repos:
                repo_id = repo.get("name", "").split("/")[-1]
                if any(repo_id.startswith(prefix) for prefix in RESOURCE_PREFIXES):
                    filtered.append(repo)

            if not filtered:
                continue

            total_found += len(filtered)
            logger.info(
                f"{tag} Found {len(filtered)} Artifact Registry repo(s) in {region}"
            )

            with ThreadPoolExecutor(max_workers=10) as executor:
                futures = {
                    executor.submit(_delete_single_repo, project_id, region, repo["name"].split("/")[-1], tag): repo["name"].split("/")[-1]
                    for repo in filtered
                }
                for future in as_completed(futures):
                    repo_id = futures[future]
                    try:
                        if future.result():
                            total_deleted += 1
                            logger.info(f"{tag} Deleted repo: {repo_id}")
                    except Exception as e:
                        logger.error(f"{tag} Error deleting repo {repo_id}: {e}")

        except subprocess.TimeoutExpired:
            logger.error(f"{tag} Timeout listing repos in {region}")
        except json.JSONDecodeError:
            logger.error(f"{tag} Failed to parse JSON from repo list in {region}")
        except Exception as e:
            logger.error(f"{tag} Error processing {region}: {e}")

    if total_found == 0:
        logger.info(f"{tag} No matching Artifact Registry repos found")

    return total_deleted, total_found


def main():
    """Main function to delete Artifact Registry repos from all specified projects."""
    logger.info("Starting Artifact Registry cleanup across multiple projects...")

    try:
        project_ids = get_project_ids()
        logger.info(f"Target projects: {', '.join(project_ids)}")
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        sys.exit(1)

    total_deleted = 0
    total_found = 0
    failed_projects = []

    # Process all projects in parallel — each project's cleanup is independent.
    with ThreadPoolExecutor(max_workers=len(project_ids)) as executor:
        futures = {
            executor.submit(delete_artifact_registries_in_project, pid): pid
            for pid in project_ids
        }
        for future in as_completed(futures):
            project_id = futures[future]
            try:
                deleted, found = future.result()
                total_deleted += deleted
                total_found += found
            except Exception as e:
                logger.error(f"Failed to process project {project_id}: {e}")
                failed_projects.append(project_id)

    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("CLEANUP SUMMARY")
    logger.info("=" * 60)
    logger.info(f"Total Artifact Registry repos found: {total_found}")
    logger.info(f"Total Artifact Registry repos deleted: {total_deleted}")
    logger.info(f"Failed deletions: {total_found - total_deleted}")
    logger.info(
        f"Projects processed: {len(project_ids) - len(failed_projects)}/{len(project_ids)}"
    )

    if failed_projects:
        logger.warning(f"Failed to process projects: {', '.join(failed_projects)}")
        sys.exit(1)
    elif total_found > total_deleted:
        logger.warning("Some Artifact Registry repos could not be deleted")
        sys.exit(1)
    else:
        logger.info("All projects processed successfully!")
        sys.exit(0)


if __name__ == "__main__":
    main()
