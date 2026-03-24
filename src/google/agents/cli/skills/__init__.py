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

"""Bundled ADK development skills for IDE installation."""

from pathlib import Path

# When running from source the project root is 6 levels above this file:
#   src/google/agents/cli/skills/__init__.py → ../../../../../../
_PROJECT_ROOT = Path(__file__).parent.parent.parent.parent.parent.parent
_ROOT_SKILLS = _PROJECT_ROOT / "skills"

# Use root skills/ when running from source; fall back to a bundled copy
# (data/ alongside this file) when installed as a wheel.
SKILLS_DATA_DIR = (
    _ROOT_SKILLS if _ROOT_SKILLS.is_dir() else Path(__file__).parent / "data"
)


def get_bundled_skills() -> dict[str, dict[str, str]]:
    """Return all bundled skills as {skill_name: {filename: content}}.

    Each skill is a directory under data/ containing SKILL.md
    and optional supporting files.
    """
    skills = {}
    if not SKILLS_DATA_DIR.is_dir():
        return skills

    for skill_dir in sorted(SKILLS_DATA_DIR.iterdir()):
        if not skill_dir.is_dir():
            continue
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue

        files = {}
        for f in sorted(skill_dir.rglob("*")):
            if f.is_file():
                rel_path = str(f.relative_to(skill_dir))
                try:
                    files[rel_path] = f.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError):
                    continue

        skills[skill_dir.name] = files

    return skills
