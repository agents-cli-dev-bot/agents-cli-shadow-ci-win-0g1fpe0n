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

"""Tests for tool resolution utilities."""

import os
from unittest.mock import patch

import pytest

from google.agents.cli._tools import (
    ToolNotFoundError,
    _get_cleaned_path,
    _tool_paths,
    get_gcloud_path,
    get_gh_path,
    get_git_path,
    get_npx_path,
    get_terraform_path,
    require_tool,
)

MOCK_PYTHON_PATH = "/usr/bin/python3"
MOCK_TOOL_PATH = "/path/to/mock_tool"
MOCK_USR_BIN = "/usr/bin"


@pytest.fixture(autouse=True)
def mock_global_check():
    """Disable the global mock_global_check fixture for this file."""
    yield


class TestRequireTool:
    @pytest.fixture(autouse=True)
    def _clear_state(self):
        _tool_paths.clear()
        _get_cleaned_path.cache_clear()
        yield

    @pytest.fixture
    def windows_env(self):
        with patch("google.agents.cli._tools.os.name", "nt"):
            with patch.dict("os.environ", {"LOCALAPPDATA": "/mock/localappdata"}):
                yield

    def test_passes_for_installed_tool(self):
        with patch(
            "google.agents.cli._tools.shutil.which",
            return_value=MOCK_PYTHON_PATH,
        ):
            path = require_tool("python3")
            assert path == MOCK_PYTHON_PATH

    def test_fails_for_missing_tool(self):
        with pytest.raises(ToolNotFoundError):
            require_tool("not_a_real_tool")

    def test_uses_default_hint(self):
        with patch("google.agents.cli._tools.shutil.which", return_value=None):
            with pytest.raises(ToolNotFoundError) as exc_info:
                require_tool("npm")
            assert "Install Node.js" in str(exc_info.value)

    def test_caches_resolved_path(self):
        # Mock shutil.which to return a fake path
        with patch(
            "google.agents.cli._tools.shutil.which", return_value=MOCK_TOOL_PATH
        ) as mock_which:
            # First call should call shutil.which
            path1 = require_tool("mock_tool")
            assert path1 == MOCK_TOOL_PATH
            assert mock_which.call_count == 1

            # Second call should use cache and NOT call shutil.which
            path2 = require_tool("mock_tool")
            assert path2 == MOCK_TOOL_PATH
            assert mock_which.call_count == 1

    @pytest.mark.parametrize(
        "messy_input, expected_output",
        [
            ('"/path/one"', "/path/one"),
            ("'/path/one'", "/path/one"),
            ('"C:\\Program Files"', "C:\\Program Files"),
            (
                f'"C:\\Program Files"{os.pathsep}"D:\\Tools"',
                f"C:\\Program Files{os.pathsep}D:\\Tools",
            ),
        ],
    )
    def test_cleans_path_before_search(self, messy_input, expected_output, windows_env):
        with patch.dict("os.environ", {"PATH": messy_input}):
            with patch("google.agents.cli._tools.shutil.which") as mock_which:
                mock_which.side_effect = [None, "/path/to/some_tool"]
                require_tool("some_tool")

                assert mock_which.call_count == 2
                _, kwargs = mock_which.call_args_list[1]
                passed_path = kwargs.get("path")
                assert passed_path == expected_output

    def test_handles_empty_path(self, windows_env):
        with patch.dict("os.environ", {"PATH": ""}):
            with patch("google.agents.cli._tools.shutil.which") as mock_which:
                mock_which.side_effect = [None, "/path/to/some_tool"]
                require_tool("some_tool")

                # Second call should receive path=""
                _, kwargs = mock_which.call_args_list[1]
                assert kwargs.get("path") == ""

    def test_returns_path_when_found_on_windows(self, fs, windows_env):
        fake_path = "/mock/localappdata/Google/Cloud SDK/google-cloud-sdk/bin/gcloud.cmd"
        fs.create_file(fake_path)

        with patch("google.agents.cli._tools.shutil.which") as mock_which:
            mock_which.side_effect = [None, None]
            path = require_tool("gcloud")
            assert path == fake_path

    def test_returns_none_when_not_found_on_windows(self, fs, windows_env):
        with patch("google.agents.cli._tools.shutil.which") as mock_which:
            mock_which.side_effect = [None, None]
            with pytest.raises(ToolNotFoundError):
                require_tool("gcloud")


@pytest.mark.parametrize(
    "getter_func, tool_name",
    [
        (get_npx_path, "npx"),
        (get_gcloud_path, "gcloud"),
        (get_terraform_path, "terraform"),
        (get_gh_path, "gh"),
        (get_git_path, "git"),
    ],
)
def test_get_tool_path_success(getter_func, tool_name):
    _tool_paths.clear()
    expected_path = f"/path/to/{tool_name}"
    with patch(
        "google.agents.cli._tools.shutil.which",
        return_value=expected_path,
    ):
        assert getter_func() == expected_path
