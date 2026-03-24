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

"""Read/write helpers for .deploy_operation.json.

When ``deploy --no-wait`` starts a long-running deployment, the operation
name and metadata are persisted to this file so that ``deploy --status``
can poll it later.
"""

from __future__ import annotations

import datetime
import json
import os
from typing import Any

OPERATION_FILE = ".deploy_operation.json"


def write_operation(
    operation_name: str,
    project: str,
    location: str,
    deployment_target: str,
) -> None:
    """Persist a pending deploy operation to disk."""
    data = {
        "operation_name": operation_name,
        "project": project,
        "location": location,
        "deployment_target": deployment_target,
        "started_at": datetime.datetime.now(tz=datetime.UTC).isoformat(),
    }
    with open(OPERATION_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def read_operation() -> dict[str, Any] | None:
    """Read a previously saved operation, or return None if none exists."""
    if not os.path.exists(OPERATION_FILE):
        return None
    with open(OPERATION_FILE, encoding="utf-8") as f:
        return json.load(f)


def clear_operation() -> None:
    """Remove the operation file after completion."""
    if os.path.exists(OPERATION_FILE):
        os.remove(OPERATION_FILE)
