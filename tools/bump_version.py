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

"""Bump version across all version locations and verify consistency.

Updates __init__.py, all SKILL.md frontmatter, and the workflow skill
body constraint. Exits non-zero if any location was not updated.

Usage:
  python tools/bump_version.py <patch|minor|major>
  python tools/bump_version.py --set 1.2.3
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INIT_PY = REPO_ROOT / "src" / "google" / "agents" / "cli" / "__init__.py"
SKILLS_DIR = REPO_ROOT / "skills"
WORKFLOW_SKILL = SKILLS_DIR / "google-agents-cli-workflow" / "SKILL.md"


def get_current_version() -> str:
    """Read __version__ from __init__.py."""
    text = INIT_PY.read_text(encoding="utf-8")
    m = re.search(r'__version__\s*=\s*"([^"]+)"', text)
    if not m:
        print(f"ERROR: could not find __version__ in {INIT_PY}")
        sys.exit(1)
    return m.group(1)


def compute_new_version(current: str, bump_type: str) -> str:
    """Compute new version from current version and bump type."""
    # Strip pre-release suffix (e.g. 0.0.1a1 -> 0.0.1)
    base = re.sub(r"[a-zA-Z].*", "", current)
    parts = base.split(".")
    if len(parts) != 3:
        print(f"ERROR: cannot parse version '{current}'")
        sys.exit(1)
    major, minor, patch = int(parts[0]), int(parts[1]), int(parts[2])
    if bump_type == "minor":
        minor += 1
        patch = 0
    elif bump_type == "patch":
        patch += 1
    return f"{major}.{minor}.{patch}"


def update_init_py(new_version: str) -> bool:
    """Update __version__ in __init__.py."""
    text = INIT_PY.read_text(encoding="utf-8")
    updated, count = re.subn(
        r'__version__\s*=\s*"[^"]+"',
        f'__version__ = "{new_version}"',
        text,
    )
    if count == 0:
        return False
    INIT_PY.write_text(updated, encoding="utf-8")
    return True


def update_skill_frontmatter(skill_md: Path, new_version: str) -> bool:
    """Update metadata.version in a SKILL.md frontmatter."""
    text = skill_md.read_text(encoding="utf-8")
    updated, count = re.subn(
        r"^(  version: ).+$",
        rf"\g<1>{new_version}",
        text,
        flags=re.MULTILINE,
    )
    if count == 0:
        return False
    skill_md.write_text(updated, encoding="utf-8")
    return True


def update_workflow_body(new_version: str) -> bool:
    """Update ~= constraint lines in the workflow skill body."""
    text = WORKFLOW_SKILL.read_text(encoding="utf-8")
    errors = 0

    # Update "google-agents-cli ~= X.Y.Z" constraint line
    updated, count = re.subn(
        r"google-agents-cli ~= .+",
        f"google-agents-cli ~= {new_version}",
        text,
    )
    if count == 0:
        errors += 1
    text = updated

    # Update "google-agents-cli~=X.Y.Z" in the install command
    updated, count = re.subn(
        r'google-agents-cli~=[^"]+',
        f"google-agents-cli~={new_version}",
        text,
    )
    if count == 0:
        errors += 1
    WORKFLOW_SKILL.write_text(updated, encoding="utf-8")

    return errors == 0


def verify(new_version: str) -> list[str]:
    """Verify all locations contain the new version. Returns list of errors."""
    errors = []

    # Check __init__.py
    text = INIT_PY.read_text(encoding="utf-8")
    if f'__version__ = "{new_version}"' not in text:
        errors.append(f"{INIT_PY}: missing __version__ = \"{new_version}\"")

    # Check every SKILL.md frontmatter
    for skill_md in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        text = skill_md.read_text(encoding="utf-8")
        if f"  version: {new_version}" not in text:
            errors.append(f"{skill_md}: missing version: {new_version} in frontmatter")

    # Check workflow skill body
    text = WORKFLOW_SKILL.read_text(encoding="utf-8")
    if f"google-agents-cli ~= {new_version}" not in text:
        errors.append(f"{WORKFLOW_SKILL}: missing ~= {new_version} constraint")
    if f"google-agents-cli~={new_version}" not in text:
        errors.append(f"{WORKFLOW_SKILL}: missing google-agents-cli~={new_version} install command")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Bump version across all locations")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("bump_type", nargs="?", choices=["patch", "minor"])
    group.add_argument("--set", dest="set_version", help="Set an explicit version")
    args = parser.parse_args()

    current = get_current_version()
    print(f"Current version: {current}")

    if args.set_version:
        new_version = args.set_version
    else:
        new_version = compute_new_version(current, args.bump_type)
    print(f"New version:     {new_version}")

    # Update all locations
    if not update_init_py(new_version):
        print(f"ERROR: failed to update __init__.py")
        return 1

    for skill_md in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        if not update_skill_frontmatter(skill_md, new_version):
            print(f"ERROR: failed to update {skill_md}")
            return 1

    if not update_workflow_body(new_version):
        print(f"ERROR: failed to update workflow skill body")
        return 1

    # Verify
    errors = verify(new_version)
    if errors:
        print(f"\n{len(errors)} verification error(s):")
        for e in errors:
            print(f"  - {e}")
        return 1

    print(f"\nAll version locations updated and verified: {new_version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
