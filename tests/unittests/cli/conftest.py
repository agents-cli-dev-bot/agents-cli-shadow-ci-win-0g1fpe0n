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

from unittest.mock import patch

import pytest


@pytest.fixture(autouse=True)
def mock_global_check():
    """Global fixture to mock all preflight checks for all tests in this directory.

    This is needed because require_tool('uv'), display_update_message(),
    and check_skills_version() are now global preflight checks in main.py,
    causing interference with test execution paths and unmocked system interactions.
    By default, it mocks require_tool to always succeed, and skips update and skills checks.
    """
    with (
        patch(
            "google.agents.cli._tools.require_tool",
            side_effect=lambda name, *args, **kwargs: name,
        ),
        patch("google.agents.cli.scaffold.utils.version.display_update_message"),
        patch("google.agents.cli._skills_check.check_skills_version"),
    ):
        yield
