#!/usr/bin/env python3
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
Check and optionally fix missing license headers in the project using
github.com/google/addlicense.

This wrapper script allows us to define ignored path expressions centrally.
"""

import argparse
import pathlib
import subprocess
import sys

IGNORE_PATTERNS = [
    # Do not presume license headers for scaffold templates to avoid dictating end-user code
    "src/google/agents/cli/scaffold/agents/**",
    "src/google/agents/cli/scaffold/base_templates/**",
    "src/google/agents/cli/scaffold/deployment_targets/**",
    "src/google/agents/cli/scaffold/frontends/**",
    "src/google/agents/cli/scaffold/resources/**",
    "src/google/agents/cli/scaffold/sample_data/**",
    # pyproject.toml has a license field, no need for header text
    "pyproject.toml",
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fix", action="store_true", help="Add missing headers")
    args = parser.parse_args()

    # Get all git tracking files to avoid touching venvs, build dirs, etc.
    git_files_output = subprocess.check_output(["git", "ls-files"]).decode("utf-8")
    files = git_files_output.splitlines()

    files_to_check = []
    for f in files:
        path = pathlib.Path(f)

        # We might have files in the git tree that were deleted locally
        if path.is_file():
            files_to_check.append(str(path))

    if not files_to_check:
        print("No files to check.")
        sys.exit(0)

    # Build the addlicense command.
    cmd = [
        "go",
        "run",
        "github.com/google/addlicense@latest",
        "-c",
        "Google LLC",
        "-l",
        "apache",
        "-y",
        "2026",
    ]
    for pattern in IGNORE_PATTERNS:
        cmd.extend(["-ignore", pattern])

    if not args.fix:
        cmd.append("-check")

    # Pass the filtered files (safe to do since OS limit is usually huge,
    # but we can do chunks if there were 10,000s of files. For a few hundred, it's fine).
    cmd.extend(files_to_check)

    try:
        if not args.fix:
            print("Checking license headers using addlicense...")
        else:
            print("Applying license headers using addlicense...")

        subprocess.run(cmd, check=True)

        if not args.fix:
            print("All files have license headers.")
        else:
            print("License headers applied successfully.")
    except subprocess.CalledProcessError as e:
        if e.returncode == 1 and not args.fix:
            print(
                "\nSome files are missing license headers. Run with --fix to automatically add them."
            )
        else:
            print(f"\nCommand failed with exit code: {e.returncode}", file=sys.stderr)
        sys.exit(e.returncode)
    except FileNotFoundError:
        print("Error: 'go' command is required to run addlicense.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
