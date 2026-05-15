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

"""Tests for command utilities."""

from unittest.mock import MagicMock, patch

import pytest

from google.agents.cli.scaffold.utils.command import run_gcloud_command

MOCK_GCLOUD_PATH = "/path/to/gcloud"


class TestRunGcloudCommand:
    """Tests for run_gcloud_command function."""

    @patch("google.agents.cli._runner.subprocess.run")
    @patch("google.agents.cli._runner._tools.require_tool")
    def test_run_gcloud_command_calls_subprocess(
        self, mock_require_tool: MagicMock, mock_run: MagicMock
    ):
        """Test that run_gcloud_command calls subprocess.run with correct arguments."""
        mock_require_tool.return_value = MOCK_GCLOUD_PATH
        mock_result = MagicMock()
        mock_run.return_value = mock_result

        result = run_gcloud_command(["version"])

        assert result == mock_result
        mock_require_tool.assert_called_once_with("gcloud")
        mock_run.assert_called_once_with(
            [MOCK_GCLOUD_PATH, "version"],
            check=True,
            capture_output=False,
            text=True,
            timeout=None,
            encoding="utf-8",
            errors="replace",
        )

    @patch("google.agents.cli._runner.subprocess.run")
    def test_run_gcloud_command_passes_flags(self, mock_run: MagicMock):
        """Test that flags are passed to subprocess.run."""
        run_gcloud_command(
            ["config", "list"], check=False, capture_output=True, timeout=60
        )

        mock_run.assert_called_once_with(
            ["gcloud", "config", "list"],
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
            encoding="utf-8",
            errors="replace",
        )

    @patch("google.agents.cli._runner._tools.require_tool")
    def test_run_gcloud_command_propagates_error(self, mock_require_tool: MagicMock):
        """Test that run_gcloud_command propagates error from require_tool."""
        from google.agents.cli._tools import ToolNotFoundError

        mock_require_tool.side_effect = ToolNotFoundError("gcloud not found")

        with pytest.raises(ToolNotFoundError) as exc_info:
            run_gcloud_command(["version"])

        assert "gcloud not found" in str(exc_info.value)
