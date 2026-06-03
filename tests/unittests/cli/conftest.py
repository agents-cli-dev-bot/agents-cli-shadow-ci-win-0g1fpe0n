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

import os
import sys
from unittest.mock import patch

import pytest


@pytest.fixture(autouse=True)
def configure_pyfakefs(request):
    """Configure pyfakefs to allow access to site-packages."""
    if "fs" in request.fixturenames:
        fs = request.getfixturevalue("fs")
        # Allow access to all site-packages found in sys.path
        # This is more robust than site.getsitepackages()
        for path in sys.path:
            if "site-packages" in path and os.path.exists(path):
                fs.add_real_directory(path, read_only=True)

        # Also allow access to the .venv directory if we're in one
        import site

        search_paths = site.getsitepackages()
        if site.getusersitepackages():
            search_paths.append(site.getusersitepackages())

        for path in search_paths:
            if os.path.exists(path):
                try:
                    fs.add_real_directory(path, read_only=True)
                except Exception:
                    pass


@pytest.fixture(autouse=True)
def mock_preflight_checks():
    """Globally mock preflight checks to prevent system interference.

    This is needed because require_tool('uv'), display_update_message(),
    and check_skills_version() are now global preflight checks in main.py.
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


@pytest.fixture(autouse=True)
def block_network():
    """Global fixture to block all network calls during unit tests.

    Allows localhost (127.0.0.1) for tests that use local servers.
    Any attempt to connect elsewhere will raise a RuntimeError.
    """

    def guarded_connect(address):
        host = address[0]
        if host not in ("localhost", "127.0.0.1", "::1"):
            raise RuntimeError(
                f"Real network call to {host} blocked in unit tests. "
                "Please mock the network interaction."
            )
        return None

    with patch("socket.socket.connect", side_effect=guarded_connect):
        yield


@pytest.fixture(autouse=True)
def setup_env():
    """Ensure a consistent environment for tests."""
    old_env = os.environ.copy()
    # Mask real GCP project to avoid accidental real cloud calls.
    # We use 'test-project' to match existing tests in test_dataset.py.
    os.environ["GOOGLE_CLOUD_PROJECT"] = "test-project"
    os.environ["GOOGLE_CLOUD_LOCATION"] = "us-central1"
    # Disable rich console colors/styling in tests to make output assertions easier
    os.environ["TERM"] = "dumb"
    os.environ["NO_COLOR"] = "1"
    yield
    os.environ.clear()
    os.environ.update(old_env)
