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

#!/usr/bin/env python3

"""
Script to delete orphaned logging resources (sinks, log buckets, and linked
datasets) from E2E test projects.

Targets resources with names starting with 'test-' or 'support-' — these are
left behind by E2E deployment tests that create telemetry infrastructure.

Environment Variables:
- E2E_PROJECT_IDS: Comma-separated list of E2E project IDs
- CICD_PROJECT_ID: CICD project ID

Example usage:
    export E2E_PROJECT_IDS="e2e-dev,e2e-stg,e2e-prd"
    export CICD_PROJECT_ID="cicd-project"
    python delete_logging_resources.py
"""

import json
import logging
import os
import subprocess
import sys
import time

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

PREFIXES = ("test-", "support-")
MAX_RETRIES = 3
RETRY_DELAY = 5


def get_project_ids() -> list[str]:
    """Get project IDs from environment variables."""
    project_ids = []

    env_projects = os.getenv("PROJECT_IDS")
    if env_projects:
        project_ids = [p.strip() for p in env_projects.split(",") if p.strip()]
    else:
        e2e = os.getenv("E2E_PROJECT_IDS", "")
        project_ids = [p.strip() for p in e2e.split(",") if p.strip()]
        cicd = os.getenv("CICD_PROJECT_ID", "").strip()
        if cicd and cicd not in project_ids:
            project_ids.append(cicd)

    if not project_ids:
        raise ValueError(
            "No project IDs found. Set PROJECT_IDS or E2E_PROJECT_IDS."
        )
    return project_ids


def run_gcloud(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess:
    """Run a gcloud command and return the result."""
    return subprocess.run(
        ["gcloud"] + args, capture_output=True, text=True, timeout=timeout
    )


def delete_sinks(project_id: str) -> int:
    """Delete log sinks matching PREFIXES. Returns count deleted."""
    result = run_gcloud(
        ["logging", "sinks", "list", "--project", project_id, "--format", "json"]
    )
    if result.returncode != 0:
        logger.error(f"Failed to list sinks in {project_id}: {result.stderr}")
        return 0

    sinks = json.loads(result.stdout)
    deleted = 0
    for sink in sinks:
        name = sink.get("name", "").split("/")[-1]
        if not any(name.startswith(p) for p in PREFIXES):
            continue

        logger.info(f"🗑️  Deleting sink: {name}")
        r = run_gcloud(
            ["logging", "sinks", "delete", name, "--project", project_id, "--quiet"]
        )
        if r.returncode == 0:
            deleted += 1
        else:
            logger.warning(f"Failed to delete sink {name}: {r.stderr.strip()}")
    return deleted


def delete_log_buckets(project_id: str) -> int:
    """Delete log buckets matching PREFIXES (deleting linked datasets first).
    Returns count deleted."""
    result = run_gcloud(
        ["logging", "buckets", "list", "--project", project_id, "--format", "json"]
    )
    if result.returncode != 0:
        logger.error(f"Failed to list log buckets in {project_id}: {result.stderr}")
        return 0

    buckets = json.loads(result.stdout)
    deleted = 0
    for bucket in buckets:
        full_name = bucket.get("name", "")
        short_name = full_name.split("/")[-1]
        state = bucket.get("lifecycleState", "")

        if not any(short_name.startswith(p) for p in PREFIXES):
            continue

        # Skip already-deleting buckets
        if state != "ACTIVE":
            continue

        # Extract location from the full resource name
        parts = full_name.split("/")
        location = parts[3] if len(parts) > 3 else "global"

        # Delete linked datasets first
        _delete_links(project_id, short_name, location)

        # Delete the bucket
        logger.info(f"🗑️  Deleting log bucket: {short_name} ({location})")
        r = run_gcloud(
            [
                "logging", "buckets", "delete", short_name,
                "--location", location, "--project", project_id, "--quiet",
            ],
            timeout=180,
        )
        if r.returncode == 0:
            deleted += 1
        else:
            logger.warning(
                f"Failed to delete bucket {short_name}: {r.stderr.strip()}"
            )
    return deleted


def _delete_links(project_id: str, bucket_name: str, location: str) -> None:
    """Delete all linked datasets for a log bucket."""
    result = run_gcloud(
        [
            "logging", "links", "list",
            "--bucket", bucket_name,
            "--location", location,
            "--project", project_id,
            "--format", "value(name)",
        ]
    )
    if result.returncode != 0 or not result.stdout.strip():
        return

    for link_line in result.stdout.strip().splitlines():
        link_id = link_line.strip().split("/")[-1]
        if not link_id:
            continue
        logger.info(f"  Deleting linked dataset: {link_id}")
        run_gcloud(
            [
                "logging", "links", "delete", link_id,
                "--bucket", bucket_name,
                "--location", location,
                "--project", project_id,
                "--quiet",
            ],
            timeout=300,
        )
        # Links can take time to propagate
        time.sleep(2)


def cleanup_project(project_id: str) -> tuple[int, int]:
    """Clean up logging resources in a project. Returns (sinks_deleted, buckets_deleted)."""
    logger.info(f"🔍 Cleaning logging resources in {project_id}...")

    sinks_deleted = delete_sinks(project_id)
    buckets_deleted = delete_log_buckets(project_id)

    logger.info(
        f"✅ {project_id}: deleted {sinks_deleted} sink(s), {buckets_deleted} bucket(s)"
    )
    return sinks_deleted, buckets_deleted


def main():
    logger.info("🚀 Starting logging resource cleanup...")

    try:
        project_ids = get_project_ids()
    except ValueError as e:
        logger.error(f"❌ {e}")
        sys.exit(1)

    logger.info(f"🎯 Target projects: {', '.join(project_ids)}")

    total_sinks = 0
    total_buckets = 0
    failed = []

    for project_id in project_ids:
        try:
            s, b = cleanup_project(project_id)
            total_sinks += s
            total_buckets += b
        except Exception as e:
            logger.error(f"❌ Failed to process {project_id}: {e}")
            failed.append(project_id)

    logger.info("\n" + "=" * 60)
    logger.info("📊 LOGGING CLEANUP SUMMARY")
    logger.info("=" * 60)
    logger.info(f"🗑️  Sinks deleted: {total_sinks}")
    logger.info(f"🗑️  Log buckets deleted: {total_buckets}")
    logger.info(
        f"📁 Projects processed: {len(project_ids) - len(failed)}/{len(project_ids)}"
    )

    if failed:
        logger.warning(f"⚠️ Failed projects: {', '.join(failed)}")
        sys.exit(1)

    logger.info("🎉 Logging cleanup complete!")


if __name__ == "__main__":
    main()
