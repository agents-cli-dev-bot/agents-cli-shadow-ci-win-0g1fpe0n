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

"""Post-run validation checks."""

from __future__ import annotations

import logging
from pathlib import Path

from tools.simulator.models import ValidationCheck

log = logging.getLogger(__name__)


def _find_project_root(workdir: Path) -> Path:
    """Find the generated project root inside the working directory.

    The target agent typically creates a named subdirectory (e.g. support-bot/)
    inside the working directory. Look for a pyproject.toml to identify it.
    """
    for candidate in workdir.iterdir():
        if candidate.is_dir() and (candidate / "pyproject.toml").exists():
            return candidate
    return workdir


def validate_files_exist(
    workdir: Path, paths: list[str]
) -> list[ValidationCheck]:
    root = _find_project_root(workdir)
    checks = []
    for rel in paths:
        target = root / rel
        passed = target.exists()
        checks.append(
            ValidationCheck(
                name=f"file_exists:{rel}",
                passed=passed,
                detail=str(target),
            )
        )
        if not passed:
            log.warning("Missing expected path: %s", target)
    return checks


def validate_files_contain(
    workdir: Path, file_checks: list[dict]
) -> list[ValidationCheck]:
    root = _find_project_root(workdir)
    checks = []
    for entry in file_checks:
        rel = entry["path"]
        patterns = entry.get("patterns", [])
        target = root / rel
        if not target.exists():
            for pattern in patterns:
                checks.append(
                    ValidationCheck(
                        name=f"contains:{rel}:{pattern}",
                        passed=False,
                        detail=f"File not found: {target}",
                    )
                )
            continue

        content = target.read_text(encoding="utf-8")
        for pattern in patterns:
            passed = pattern in content
            checks.append(
                ValidationCheck(
                    name=f"contains:{rel}:{pattern}",
                    passed=passed,
                    detail="found" if passed else "not found in file",
                )
            )
    return checks
