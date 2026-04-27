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
Script to delete all GKE resources from specified projects.

Deletes GKE clusters, firewall rules, Cloud NATs, Cloud Routers, subnets,
and VPC networks that were created by e2e tests (prefixed with 'test-' or 'myagent').

Resources must be deleted in dependency order:
  1. GKE clusters
  2. Firewall rules
  3. Cloud NATs
  4. Cloud Routers
  5. Subnets
  6. VPC networks

Environment Variables:
- PROJECT_IDS: Comma-separated list of project IDs
- E2E_PROJECT_IDS: Comma-separated list of E2E project IDs (fallback)
- CICD_PROJECT_ID: CICD project ID (fallback)

Example usage:
    export PROJECT_IDS="my-project-1,my-project-2"
    python delete_gke_resources.py
"""

import json
import logging
import shlex
import subprocess
import sys
import time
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

CLUSTER_POLL_INTERVAL = 30
CLUSTER_DELETE_TIMEOUT = 900  # 15 minutes
MAX_CONCURRENT_DELETES = 10


def run_gcloud(
    args: list[str], timeout: int = 120
) -> subprocess.CompletedProcess[str]:
    """Run a gcloud command and return the result."""
    cmd = ["gcloud"] + args
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def list_resources(
    args: list[str], tag: str, timeout: int = 15
) -> list[dict]:
    """Run a gcloud list command and parse JSON output.

    Args:
        args: gcloud arguments (without --format=json).
        tag: log prefix for messages (e.g. "[staging]").
        timeout: command timeout in seconds.
    """
    try:
        result = run_gcloud(args + ["--format=json"], timeout=timeout)
    except subprocess.TimeoutExpired:
        cmd_hint = shlex.join(args[:3])
        logger.warning(f"{tag} Timed out listing resources ({cmd_hint}), skipping")
        return []
    if result.returncode != 0:
        stderr = result.stderr.strip()
        if "message=" in stderr:
            msg = stderr.split("message=", 1)[1].split("\n")[0][:120]
        else:
            msg = stderr.splitlines()[0][:120] if stderr else "unknown error"
        logger.warning(f"{tag} Could not list resources: {msg}")
        return []
    try:
        return json.loads(result.stdout) if result.stdout.strip() else []
    except json.JSONDecodeError:
        logger.warning(f"{tag} Failed to parse resource list output, skipping")
        return []


def matches_prefix(name: str) -> bool:
    """Check if a resource name matches any of the test prefixes."""
    return any(name.startswith(prefix) for prefix in RESOURCE_PREFIXES)


# --- Phase 1: GKE Clusters ---


def delete_gke_clusters(project_id: str, region: str, tag: str) -> tuple[int, int]:
    """Delete GKE clusters matching test prefixes. Returns (deleted, total)."""
    clusters = list_resources(
        ["container", "clusters", "list", f"--project={project_id}", f"--location={region}"],
        tag,
        timeout=15,
    )

    filtered = [c for c in clusters if matches_prefix(c.get("name", ""))]
    if not filtered:
        return 0, 0

    logger.info(f"{tag} Found {len(filtered)} GKE cluster(s) in {region}")

    # Trigger async deletion for all clusters
    deleting = []
    for cluster in filtered:
        name = cluster["name"]
        logger.info(f"{tag} Deleting GKE cluster: {name}")
        result = run_gcloud(
            [
                "container",
                "clusters",
                "delete",
                name,
                f"--project={project_id}",
                f"--location={region}",
                "--quiet",
                "--async",
            ],
            timeout=120,
        )
        if result.returncode == 0:
            deleting.append(name)
        else:
            logger.error(f"{tag} Failed to trigger deletion of cluster {name}: {result.stderr}")

    if not deleting:
        return 0, len(filtered)

    # Poll until all clusters are gone or timeout
    logger.info(f"{tag} Waiting for {len(deleting)} cluster deletion(s) to complete...")
    start = time.time()
    while deleting and (time.time() - start) < CLUSTER_DELETE_TIMEOUT:
        time.sleep(CLUSTER_POLL_INTERVAL)
        still_deleting = []
        for name in deleting:
            result = run_gcloud(
                [
                    "container",
                    "clusters",
                    "describe",
                    name,
                    f"--project={project_id}",
                    f"--location={region}",
                ],
                timeout=30,
            )
            if result.returncode != 0 and "NOT_FOUND" in result.stderr:
                logger.info(f"{tag} Cluster {name} deleted successfully")
            elif result.returncode != 0:
                logger.info(f"{tag} Cluster {name} appears gone (rc={result.returncode})")
            else:
                still_deleting.append(name)
        deleting = still_deleting
        if deleting:
            elapsed = int(time.time() - start)
            logger.info(
                f"{tag} Still waiting for {len(deleting)} cluster(s)... ({elapsed}s elapsed)"
            )

    if deleting:
        logger.warning(
            f"{tag} Timed out waiting for clusters: {', '.join(deleting)}. "
            "They may still be deleting in the background."
        )

    deleted = len(filtered) - len(deleting)
    return deleted, len(filtered)


# --- Phase 2: Firewall Rules ---


def _delete_single_firewall_rule(project_id: str, name: str, tag: str) -> bool:
    """Delete a single firewall rule. Returns True if deleted."""
    try:
        run_gcloud_with_retry(
            [
                "gcloud",
                "compute",
                "firewall-rules",
                "delete",
                name,
                f"--project={project_id}",
                "--quiet",
            ],
            tag=tag,
            timeout=15,
        )
        return True
    except RuntimeError:
        return False


def delete_firewall_rules(project_id: str, tag: str) -> tuple[int, int]:
    """Delete firewall rules matching test prefixes. Returns (deleted, total)."""
    rules = list_resources(
        ["compute", "firewall-rules", "list", f"--project={project_id}"],
        tag,
    )

    # Match rules created by our terraform (test-*-allow-internal)
    # AND auto-created GKE rules on test networks (gke-test-*)
    filtered = []
    for rule in rules:
        name = rule.get("name", "")
        network = rule.get("network", "")
        if matches_prefix(name):
            filtered.append(rule)
        elif name.startswith("gke-") and any(
            f"/{prefix}" in network for prefix in RESOURCE_PREFIXES
        ):
            # GKE auto-created firewall rules on test networks
            filtered.append(rule)

    if not filtered:
        return 0, 0

    logger.info(f"{tag} Found {len(filtered)} firewall rule(s)")

    deleted = 0
    with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_DELETES) as executor:
        futures = {
            executor.submit(_delete_single_firewall_rule, project_id, rule["name"], tag): rule["name"]
            for rule in filtered
        }
        for future in as_completed(futures):
            name = futures[future]
            try:
                if future.result():
                    deleted += 1
                    logger.info(f"{tag} Deleted firewall rule: {name}")
            except Exception as e:
                logger.error(f"{tag} Error deleting firewall rule {name}: {e}")

    return deleted, len(filtered)


# --- Phase 3 & 4: Cloud NATs and Routers ---


def _delete_nats_then_router(
    project_id: str, region: str, router_name: str, tag: str
) -> tuple[int, int, bool]:
    """Delete all NATs on a router, then delete the router.
    Returns (deleted_nats, total_nats, router_deleted).
    """
    # List NATs on this router
    nats = list_resources(
        [
            "compute",
            "routers",
            "nats",
            "list",
            f"--router={router_name}",
            f"--project={project_id}",
            f"--region={region}",
        ],
        tag,
    )

    deleted_nats = 0
    for nat in nats:
        nat_name = nat["name"]
        try:
            run_gcloud_with_retry(
                [
                    "gcloud",
                    "compute",
                    "routers",
                    "nats",
                    "delete",
                    nat_name,
                    f"--router={router_name}",
                    f"--project={project_id}",
                    f"--region={region}",
                    "--quiet",
                ],
                tag=tag,
                timeout=15,
            )
            deleted_nats += 1
            logger.info(f"{tag} Deleted NAT {nat_name} on router {router_name}")
        except RuntimeError:
            logger.error(f"{tag} Failed to delete NAT {nat_name} after retries")

    # Delete the router itself
    try:
        run_gcloud_with_retry(
            [
                "gcloud",
                "compute",
                "routers",
                "delete",
                router_name,
                f"--project={project_id}",
                f"--region={region}",
                "--quiet",
            ],
            tag=tag,
            timeout=15,
        )
        logger.info(f"{tag} Deleted router: {router_name}")
        router_deleted = True
    except RuntimeError:
        logger.error(f"{tag} Failed to delete router {router_name} after retries")
        router_deleted = False

    return deleted_nats, len(nats), router_deleted


def delete_nats_and_routers(project_id: str, region: str, tag: str) -> tuple[int, int, int, int]:
    """Delete Cloud NATs and Routers matching test prefixes.
    Returns (deleted_nats, total_nats, deleted_routers, total_routers).
    """
    routers = list_resources(
        [
            "compute",
            "routers",
            "list",
            f"--project={project_id}",
            f"--regions={region}",
        ],
        tag,
    )

    filtered_routers = [r for r in routers if matches_prefix(r.get("name", ""))]
    if not filtered_routers:
        return 0, 0, 0, 0

    logger.info(f"{tag} Found {len(filtered_routers)} router(s) in {region}")

    deleted_nats = 0
    total_nats = 0
    deleted_routers = 0

    # Each router's NATs are deleted before that router, but different routers
    # are processed in parallel.
    with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_DELETES) as executor:
        futures = {
            executor.submit(
                _delete_nats_then_router, project_id, region, r["name"], tag
            ): r["name"]
            for r in filtered_routers
        }
        for future in as_completed(futures):
            router_name = futures[future]
            try:
                dn, tn, rd = future.result()
                deleted_nats += dn
                total_nats += tn
                if rd:
                    deleted_routers += 1
            except Exception as e:
                logger.error(f"{tag} Error processing router {router_name}: {e}")

    return deleted_nats, total_nats, deleted_routers, len(filtered_routers)


# --- Phase 5: Subnets ---


def _delete_single_subnet(project_id: str, region: str, name: str, tag: str) -> bool:
    """Delete a single subnet. Returns True if deleted."""
    try:
        run_gcloud_with_retry(
            [
                "gcloud",
                "compute",
                "networks",
                "subnets",
                "delete",
                name,
                f"--project={project_id}",
                f"--region={region}",
                "--quiet",
            ],
            tag=tag,
            timeout=15,
        )
        return True
    except RuntimeError:
        return False


def delete_subnets(project_id: str, region: str, tag: str) -> tuple[int, int]:
    """Delete subnets matching test prefixes. Returns (deleted, total)."""
    subnets = list_resources(
        [
            "compute",
            "networks",
            "subnets",
            "list",
            f"--project={project_id}",
            f"--regions={region}",
        ],
        tag,
    )

    filtered = [s for s in subnets if matches_prefix(s.get("name", ""))]
    if not filtered:
        return 0, 0

    logger.info(f"{tag} Found {len(filtered)} subnet(s) in {region}")

    deleted = 0
    with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_DELETES) as executor:
        futures = {
            executor.submit(_delete_single_subnet, project_id, region, s["name"], tag): s["name"]
            for s in filtered
        }
        for future in as_completed(futures):
            name = futures[future]
            try:
                if future.result():
                    deleted += 1
                    logger.info(f"{tag} Deleted subnet: {name}")
            except Exception as e:
                logger.error(f"{tag} Error deleting subnet {name}: {e}")

    return deleted, len(filtered)


# --- Phase 6: VPC Networks ---


def _delete_single_network(project_id: str, name: str, tag: str) -> bool:
    """Delete a single VPC network. Returns True if deleted."""
    try:
        run_gcloud_with_retry(
            [
                "gcloud",
                "compute",
                "networks",
                "delete",
                name,
                f"--project={project_id}",
                "--quiet",
            ],
            tag=tag,
            timeout=15,
        )
        return True
    except RuntimeError as e:
        if "is already being used" in str(e) or "in use" in str(e).lower():
            logger.warning(
                f"{tag} Network {name} still in use — will retry on next cleanup run"
            )
        return False


def delete_networks(project_id: str, tag: str) -> tuple[int, int]:
    """Delete VPC networks matching test prefixes. Returns (deleted, total)."""
    networks = list_resources(
        ["compute", "networks", "list", f"--project={project_id}"],
        tag,
    )

    filtered = [n for n in networks if matches_prefix(n.get("name", ""))]
    if not filtered:
        return 0, 0

    logger.info(f"{tag} Found {len(filtered)} VPC network(s)")

    deleted = 0
    with ThreadPoolExecutor(max_workers=MAX_CONCURRENT_DELETES) as executor:
        futures = {
            executor.submit(_delete_single_network, project_id, n["name"], tag): n["name"]
            for n in filtered
        }
        for future in as_completed(futures):
            name = futures[future]
            try:
                if future.result():
                    deleted += 1
                    logger.info(f"{tag} Deleted VPC network: {name}")
            except Exception as e:
                logger.error(f"{tag} Error deleting network {name}: {e}")

    return deleted, len(filtered)


# --- Orchestration ---


def delete_gke_resources_in_project(project_id: str) -> dict[str, tuple[int, int]]:
    """Delete all GKE-related resources in a project across all regions.

    Returns dict of resource_type -> (deleted, total).
    """
    tag = f"[{short_project(project_id)}]"

    stats: dict[str, tuple[int, int]] = {
        "clusters": (0, 0),
        "firewall_rules": (0, 0),
        "nats": (0, 0),
        "routers": (0, 0),
        "subnets": (0, 0),
        "networks": (0, 0),
    }

    logger.info(f"{tag} Starting cleanup for {project_id}")

    # Phase 1: Delete GKE clusters (per region)
    logger.info(f"{tag} Phase 1: Deleting GKE clusters...")
    for region in REGIONS:
        d, t = delete_gke_clusters(project_id, region, tag)
        cd, ct = stats["clusters"]
        stats["clusters"] = (cd + d, ct + t)

    # Phase 2: Delete firewall rules (global)
    logger.info(f"{tag} Phase 2: Deleting firewall rules...")
    stats["firewall_rules"] = delete_firewall_rules(project_id, tag)

    # Phase 3 & 4: Delete NATs and Routers (per region)
    logger.info(f"{tag} Phase 3-4: Deleting NATs and routers...")
    for region in REGIONS:
        dn, tn, dr, tr = delete_nats_and_routers(project_id, region, tag)
        cdn, ctn = stats["nats"]
        stats["nats"] = (cdn + dn, ctn + tn)
        cdr, ctr = stats["routers"]
        stats["routers"] = (cdr + dr, ctr + tr)

    # Phase 5: Delete subnets (per region)
    logger.info(f"{tag} Phase 5: Deleting subnets...")
    for region in REGIONS:
        d, t = delete_subnets(project_id, region, tag)
        cd, ct = stats["subnets"]
        stats["subnets"] = (cd + d, ct + t)

    # Phase 6: Delete VPC networks (global)
    logger.info(f"{tag} Phase 6: Deleting VPC networks...")
    stats["networks"] = delete_networks(project_id, tag)

    logger.info(f"{tag} Cleanup complete for {project_id}")
    return stats


def main():
    """Main function to delete GKE resources from all specified projects."""
    logger.info("Starting GKE resource cleanup across multiple projects...")

    try:
        project_ids = get_project_ids()
        logger.info(f"Target projects: {', '.join(project_ids)}")
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        sys.exit(1)

    totals: dict[str, tuple[int, int]] = {
        "clusters": (0, 0),
        "firewall_rules": (0, 0),
        "nats": (0, 0),
        "routers": (0, 0),
        "subnets": (0, 0),
        "networks": (0, 0),
    }
    failed_projects = []

    # Process all projects in parallel — each project's cleanup is independent.
    with ThreadPoolExecutor(max_workers=len(project_ids)) as executor:
        futures = {
            executor.submit(delete_gke_resources_in_project, pid): pid
            for pid in project_ids
        }
        for future in as_completed(futures):
            project_id = futures[future]
            try:
                stats = future.result()
                for key in totals:
                    cd, ct = totals[key]
                    d, t = stats[key]
                    totals[key] = (cd + d, ct + t)
            except Exception as e:
                logger.error(f"Failed to process project {project_id}: {e}")
                failed_projects.append(project_id)

    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("CLEANUP SUMMARY")
    logger.info("=" * 60)
    for resource_type, (deleted, found) in totals.items():
        label = resource_type.replace("_", " ").title()
        logger.info(f"  {label}: {deleted}/{found} deleted")
    logger.info(
        f"Projects processed: {len(project_ids) - len(failed_projects)}/{len(project_ids)}"
    )

    has_failures = False
    if failed_projects:
        logger.warning(f"Failed to process projects: {', '.join(failed_projects)}")
        has_failures = True

    for resource_type, (deleted, found) in totals.items():
        if found > deleted:
            has_failures = True

    if has_failures:
        logger.warning("Some resources could not be deleted")
        sys.exit(1)
    else:
        logger.info("All projects processed successfully!")
        sys.exit(0)


if __name__ == "__main__":
    main()
