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
def mock_uv_present():
    """Global fixture to mock require_tool('uv') for all tests in this directory.

    This is needed because require_tool('uv') is now a global preflight check
    in main.py, and many unit tests don't have 'uv' installed in their environment.
    """
    with patch("google.agents.cli.main.require_tool"):
        yield
