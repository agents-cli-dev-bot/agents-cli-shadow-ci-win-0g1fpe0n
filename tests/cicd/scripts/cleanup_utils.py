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

"""Shared utilities for cleanup scripts."""

import json
import logging
import os
import shlex
import subprocess
import tempfile
import time

logger = logging.getLogger(__name__)

# Resource name prefixes created by e2e tests
RESOURCE_PREFIXES = ("test-", "myagent")

# Rate limiting / retry configuration
MAX_RETRIES = 3
RATE_LIMIT_DELAY = 60  # seconds to wait when hitting rate limits
RETRY_DELAY = 5  # seconds to wait between retries


def get_project_ids() -> list[str]:
    """Get project IDs from environment variables.

    Aggregates project IDs from:
    - PROJECT_IDS — comma-separated list
    - E2E_PROJECT_IDS — comma-separated list
    - CICD_PROJECT_ID — single project ID

    All three are consulted independently and merged (deduped, order preserved).
    This matters because the scheduled-cleanup workflow sets both PROJECT_IDS
    and CICD_PROJECT_ID, and the cicd project would otherwise be skipped —
    causing ephemeral test SAs to accumulate there indefinitely.

    Returns:
        List of project IDs

    Raises:
        ValueError: If no project IDs are found
    """
    project_ids: list[str] = []

    def _add(pid: str) -> None:
        pid = pid.strip()
        if pid and pid not in project_ids:
            project_ids.append(pid)

    for env_var in ("PROJECT_IDS", "E2E_PROJECT_IDS"):
        value = os.getenv(env_var)
        if value:
            for pid in value.split(","):
                _add(pid)

    cicd_project = os.getenv("CICD_PROJECT_ID")
    if cicd_project:
        _add(cicd_project)

    if not project_ids:
        raise ValueError(
            "No project IDs found. Please set at least one of:\n"
            "- PROJECT_IDS (comma-separated)\n"
            "- E2E_PROJECT_IDS (comma-separated)\n"
            "- CICD_PROJECT_ID"
        )

    return project_ids


def short_project(project_id: str) -> str:
    """Return a short label for log prefixes.

    Examples:
        'acli-test-dev' -> 'dev'
        'acli-test-stg' -> 'stg'
        'acli-test-cicd' -> 'cicd'
        'unknown-project' -> 'unknown-project'
    """
    parts = project_id.split("-")
    for keyword in ("dev", "stg", "staging", "prod", "prd", "cicd"):
        if keyword in parts:
            return keyword
    return project_id


def run_gcloud_with_retry(
    args: list[str],
    *,
    tag: str = "",
    max_retries: int = MAX_RETRIES,
    timeout: int = 120,
) -> subprocess.CompletedProcess:
    """Run a gcloud command with retry logic for transient failures.

    Retries on:
    - RESOURCE_EXHAUSTED / quota errors (waits RATE_LIMIT_DELAY)
    - Transient errors (waits RETRY_DELAY)
    - Subprocess timeouts (waits RETRY_DELAY)

    Treats NOT_FOUND as success (resource already deleted).

    Args:
        args: The gcloud command and arguments
        tag: Log prefix tag, e.g. "[dev]"
        max_retries: Maximum number of retry attempts
        timeout: Timeout in seconds for each subprocess call

    Returns:
        The CompletedProcess result on success

    Raises:
        RuntimeError: If all retries are exhausted
    """
    prefix = f"{tag} " if tag else ""
    cmd_desc = shlex.join(args[:4])  # e.g. "gcloud artifacts repositories delete"

    for attempt in range(max_retries + 1):
        try:
            result = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=timeout,
            )

            if result.returncode == 0:
                return result

            # Treat NOT_FOUND as success — resource is already gone
            if "NOT_FOUND" in result.stderr or "not found" in result.stderr.lower():
                logger.info(f"{prefix}Resource already deleted (not found)")
                return result

            # Rate limit — wait longer before retry
            if "RESOURCE_EXHAUSTED" in result.stderr or "quota" in result.stderr.lower():
                if attempt < max_retries:
                    logger.warning(
                        f"{prefix}Rate limit hit for {cmd_desc}, "
                        f"waiting {RATE_LIMIT_DELAY}s before retry "
                        f"{attempt + 1}/{max_retries}..."
                    )
                    time.sleep(RATE_LIMIT_DELAY)
                    continue

            # Other gcloud error — short retry
            if attempt < max_retries:
                logger.warning(
                    f"{prefix}Failed {cmd_desc} (attempt {attempt + 1}/{max_retries}): "
                    f"{result.stderr.strip()}"
                )
                time.sleep(RETRY_DELAY)
                continue

            # Final attempt failed
            logger.error(
                f"{prefix}Failed {cmd_desc} after {max_retries} retries: "
                f"{result.stderr.strip()}"
            )
            raise RuntimeError(
                f"gcloud command failed after {max_retries} retries: {result.stderr}"
            )

        except subprocess.TimeoutExpired:
            if attempt < max_retries:
                logger.warning(
                    f"{prefix}Timeout running {cmd_desc}, "
                    f"retrying in {RETRY_DELAY}s (attempt {attempt + 1}/{max_retries})..."
                )
                time.sleep(RETRY_DELAY)
                continue

            logger.error(
                f"{prefix}Timeout running {cmd_desc} after {max_retries} retries"
            )
            raise RuntimeError(
                f"gcloud command timed out after {max_retries} retries"
            )

    # Should not be reached, but just in case
    raise RuntimeError(f"gcloud command failed: {cmd_desc}")


def scrub_deleted_iam_members(project_id: str, max_attempts: int = 3) -> int:
    """Remove bindings for deleted service accounts from a project's IAM policy.

    When a service account is deleted, its IAM bindings remain in every project
    policy that referenced it, marked with a ``deleted:`` prefix. Each ghost
    binding still counts toward the 1,500-member per-policy limit, so policies
    that churn through ephemeral test SAs will eventually reject new bindings.

    Uses ``get-iam-policy``/``set-iam-policy``; the policy's etag protects
    against clobbering a concurrent edit. On an etag conflict we re-fetch and
    re-apply, up to ``max_attempts`` times.

    Args:
        project_id: The GCP project ID
        max_attempts: How many get→scrub→set cycles to try before giving up

    Returns:
        Number of ghost member entries removed (0 if the policy was clean)
    """
    tag = f"[{short_project(project_id)}]"
    logger.info(f"{tag} Scrubbing deleted-SA bindings from IAM policy...")

    for attempt in range(1, max_attempts + 1):
        get_result = run_gcloud_with_retry(
            [
                "gcloud",
                "projects",
                "get-iam-policy",
                project_id,
                "--format=json",
            ],
            tag=tag,
        )
        # run_gcloud_with_retry treats NOT_FOUND as success and returns the
        # original CompletedProcess with empty stdout. For get-iam-policy on a
        # missing project that signals nothing to scrub, not a crash.
        if get_result.returncode != 0 or not get_result.stdout.strip():
            logger.info(f"{tag} No IAM policy returned, skipping scrub")
            return 0

        policy = json.loads(get_result.stdout)

        removed = 0
        new_bindings = []
        for binding in policy.get("bindings", []):
            original = binding.get("members", [])
            kept = [m for m in original if not m.startswith("deleted:")]
            removed += len(original) - len(kept)
            if kept:
                binding["members"] = kept
                new_bindings.append(binding)
        policy["bindings"] = new_bindings

        if removed == 0:
            logger.info(f"{tag} No deleted-SA bindings to scrub")
            return 0

        logger.info(
            f"{tag} Removing {removed} ghost binding entr(ies) (attempt {attempt}/{max_attempts})"
        )
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as tmp:
            json.dump(policy, tmp)
            tmp_path = tmp.name

        try:
            set_result = subprocess.run(
                [
                    "gcloud",
                    "projects",
                    "set-iam-policy",
                    project_id,
                    tmp_path,
                    "--format=json",
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
        finally:
            os.unlink(tmp_path)

        if set_result.returncode == 0:
            logger.info(f"{tag} ✅ Scrubbed {removed} ghost binding entr(ies)")
            return removed

        # Etag conflict means the policy changed between get and set — re-fetch.
        if "ABORTED" in set_result.stderr or "etag" in set_result.stderr.lower():
            logger.warning(
                f"{tag} Etag conflict on attempt {attempt}, refetching policy"
            )
            continue

        logger.error(f"{tag} set-iam-policy failed: {set_result.stderr.strip()}")
        raise RuntimeError(
            f"set-iam-policy failed for {project_id}: {set_result.stderr}"
        )

    logger.error(
        f"{tag} Failed to scrub IAM policy after {max_attempts} etag conflicts"
    )
    raise RuntimeError(
        f"set-iam-policy hit {max_attempts} etag conflicts for {project_id}"
    )
