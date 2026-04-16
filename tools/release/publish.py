#!/usr/bin/env python3
# Copyright 2026 Google LLC
#
# Script for releasing `agents-cli` internally to OSS GitHub and OSS Exit Gate.

import argparse
import datetime
import logging
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Configure strict logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

# ANSI Styling
class Colors:
    BOLD = "\033[1m"
    CYAN = "\033[96m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    RESET = "\033[0m"

def log_step(msg: str):
    logging.info(f"{Colors.BOLD}{Colors.CYAN}{msg}{Colors.RESET}")

def log_info(msg: str):
    logging.info(msg)

def log_success(msg: str):
    logging.info(f"{Colors.BOLD}{Colors.GREEN}{msg}{Colors.RESET}")

def log_error(msg: str):
    logging.error(f"{Colors.BOLD}{Colors.RED}{msg}{Colors.RESET}")

def run_cmd(*args, cwd=None):
    """Executes a command securely with error bubbling."""
    cmd_str = shlex.join(args)
    log_info(f"Running: {cmd_str}" + (f" (in {cwd})" if cwd else ""))
    try:
        return subprocess.run(
            args,
            cwd=cwd,
            check=True,
            text=True,
        )
    except subprocess.CalledProcessError as e:
        log_error(f"Command {cmd_str} : failed with: {e}")
        raise e

def main():
    parser = argparse.ArgumentParser(description="Release agents-cli across OSS targets.")
    parser.add_argument("--version", required=True, help="Version string (e.g., 0.1.0)")
    parser.add_argument("--dryrun", action="store_true", help="Halt before actually pushing anything.")
    parser.add_argument("--testpypi", action="store_true", help="Target test pypi endpoint.")
    args = parser.parse_args()

    version = args.version
    branch_name = f"release/v{version}"
    tag_name = f"v{version}"

    log_step(">>> 1. Verifying local tools...")
    run_cmd("gh", "--version")
    run_cmd("ggh", "--version")
    run_cmd("git", "--version")
    run_cmd("uv", "pip", "install", "-U", "keyring", "keyrings.google-artifactregistry-auth", "twine")
    run_cmd("uv", "run", "twine", "--version")

    log_step(">>> 2. Verifying auth statuses...")
    run_cmd("gh", "auth", "status")
    run_cmd("ggh", "auth", "status")
    log_info("Checking gcloud authentication...")
    res = subprocess.run(
        ["gcloud", "auth", "application-default", "print-access-token", "--quiet"],
        capture_output=True,
    )
    if res.returncode != 0:
        log_error(f"Command gcloud auth application-default print-access-token --quiet : failed with exit code {res.returncode}")
        log_info("Run: `gcloud auth application-default login` and try again.")
        sys.exit(res.returncode)

    log_step(">>> 3. Setting up temporary workspace...")
    workspace = Path(tempfile.mkdtemp(prefix="agents-cli-release-", dir="/tmp"))
    log_info(f"Workspace created at: {workspace}")

    internal_dir = workspace / "internal"
    external_dir = workspace / "external"

    log_step(">>> 4. Cloning repositories...")
    run_cmd("ggh", "repo", "clone", "agent-platform/agents-cli", str(internal_dir))
    run_cmd("gh", "repo", "clone", "google/agents-cli", str(external_dir))

    log_step(f">>> 5. Checking out internal release tag {tag_name}...")
    run_cmd("git", "checkout", tag_name, cwd=internal_dir)

    log_step(f">>> 6. Setting up external release branch {branch_name}...")
    check_res = subprocess.run(
        ["git", "show-ref", "--verify", "--quiet", f"refs/remotes/origin/{branch_name}"],
        cwd=external_dir
    )
    if check_res.returncode == 0:
        run_cmd("git", "checkout", branch_name, cwd=external_dir)
    else:
        run_cmd("git", "checkout", "-b", branch_name, cwd=external_dir)

    log_step(">>> 7. Copying skills/ directory over from internal to external...")
    target_skills = external_dir / "skills"
    source_skills = internal_dir / "skills"
    if target_skills.exists():
        shutil.rmtree(target_skills)
    shutil.copytree(source_skills, target_skills)

    log_step(">>> 8. Staging changes in external repo...")
    run_cmd("git", "add", "skills/", cwd=external_dir)
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    run_cmd("git", "commit", "-m", f"release v{version} at {timestamp}", "--allow-empty", cwd=external_dir)
    run_cmd("git", "tag", "-a", "-f", "-m", f"Release v{version}", tag_name, cwd=external_dir)

    log_step(f">>> 9. Fetching wheel artifact for {tag_name}...")
    wheel_dir = workspace / "wheel"
    wheel_dir.mkdir(parents=True, exist_ok=True)
    try:
        run_cmd("ggh", "release", "download", tag_name, "--repo", "agent-platform/agents-cli", cwd=wheel_dir)
    except subprocess.CalledProcessError:
        log_error(f"Failed to download release wheel for {tag_name}. Ensure Release workflow completed successfully.")
        sys.exit(1)

    wheel_files = list(wheel_dir.glob("*.whl"))
    if not wheel_files:
        log_error("No .whl file discovered in download archive.")
        sys.exit(1)
    wheel_file = wheel_files[0]

    if args.dryrun:
        log_success(">>> Halting early due to dry run. Ready to publish:")
        log_info(f"External Git path: {external_dir}")
        log_info(f"Wheel path: {wheel_file}")
        sys.exit(0)

    log_step(">>> 10. Pushing external release branch and tag to remote...")
    run_cmd("git", "push", "origin", branch_name, cwd=external_dir)
    run_cmd("git", "push", "-f", "origin", tag_name, cwd=external_dir)

    log_step(">>> 11. Advancing 'main' alias branch on external...")
    run_cmd("git", "checkout", "main", cwd=external_dir)
    run_cmd("git", "pull", "origin", "main", cwd=external_dir)
    try:
        run_cmd("git", "merge", "--ff-only", branch_name, cwd=external_dir)
    except subprocess.CalledProcessError:
        log_info("Fast-forward merge failed, resetting to release branch.")
        run_cmd("git", "reset", "--hard", branch_name, cwd=external_dir)
    run_cmd("git", "push", "origin", "main", cwd=external_dir)

    log_step(">>> 12. Pushing wheel via OSS Exit Gate...")
    ar_repo = "https://us-python.pkg.dev/oss-exit-gate-prod/agents-cli--pypi"
    manifest_dest = "gs://oss-exit-gate-prod-projects-bucket/agents-cli/pypi/manifests"

    if args.testpypi:
        ar_repo = "https://us-python.pkg.dev/oss-exit-gate-prod/agents-cli--testpypi"
        manifest_dest = "gs://oss-exit-gate-prod-projects-bucket/agents-cli/testpypi/manifests"

    log_info("Uploading to Artifact Registry...")
    run_cmd("uv", "run", "twine", "upload", "--verbose", "--repository-url", ar_repo, str(wheel_file))

    log_info("Uploading Gate Manifest...")
    manifest_file = "exit_gate_publish_manifest.txtpb"
    manifest_src = internal_dir / manifest_file

    run_cmd("gcloud", "storage", "cp", str(manifest_src), f"{manifest_dest}/{manifest_file}")

    log_success(f">>> Publish pipeline finished successfully for v{version}!")
    log_info("External agents-cli repo updated, and OSS Exit Gate for pypi is triggered.")

if __name__ == "__main__":
    main()
