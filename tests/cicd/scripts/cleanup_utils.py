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

import logging
import os
import shlex
import subprocess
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

    Checks the following environment variables in order:
    1. PROJECT_IDS — comma-separated list (primary)
    2. E2E_PROJECT_IDS + CICD_PROJECT_ID (fallback)

    Returns:
        List of project IDs

    Raises:
        ValueError: If no project IDs are found
    """
    project_ids = []

    env_projects = os.getenv("PROJECT_IDS")
    if env_projects:
        project_ids = [pid.strip() for pid in env_projects.split(",") if pid.strip()]
    else:
        e2e_projects = os.getenv("E2E_PROJECT_IDS")
        if e2e_projects:
            project_ids = [
                pid.strip() for pid in e2e_projects.split(",") if pid.strip()
            ]

        cicd_project = os.getenv("CICD_PROJECT_ID")
        if cicd_project and cicd_project.strip() not in project_ids:
            project_ids.append(cicd_project.strip())

    if not project_ids:
        raise ValueError(
            "No project IDs found. Please set either:\n"
            "- PROJECT_IDS environment variable with comma-separated project IDs, or\n"
            "- E2E_PROJECT_IDS and/or CICD_PROJECT_ID"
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
