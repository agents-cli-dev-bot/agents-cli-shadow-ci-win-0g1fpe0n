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

    @patch("google.agents.cli.scaffold.utils.command.subprocess.run")
    @patch("google.agents.cli.scaffold.utils.command.get_gcloud_path")
    def test_run_gcloud_command_calls_subprocess(
        self, mock_get_path: MagicMock, mock_run: MagicMock
    ):
        """Test that run_gcloud_command calls subprocess.run with correct arguments."""
        mock_get_path.return_value = MOCK_GCLOUD_PATH
        mock_result = MagicMock()
        mock_run.return_value = mock_result

        result = run_gcloud_command(["version"])

        assert result == mock_result
        mock_run.assert_called_once_with(
            [MOCK_GCLOUD_PATH, "version"],
            check=True,
            capture_output=False,
            text=True,
            timeout=None,
            encoding="utf-8",
            errors="replace",
        )

    @patch("google.agents.cli.scaffold.utils.command.subprocess.run")
    @patch("google.agents.cli.scaffold.utils.command.get_gcloud_path")
    def test_run_gcloud_command_passes_flags(
        self, mock_get_path: MagicMock, mock_run: MagicMock
    ):
        """Test that flags are passed to subprocess.run."""
        mock_get_path.return_value = MOCK_GCLOUD_PATH

        run_gcloud_command(
            ["config", "list"], check=False, capture_output=True, timeout=60
        )

        mock_run.assert_called_once_with(
            [MOCK_GCLOUD_PATH, "config", "list"],
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
            encoding="utf-8",
            errors="replace",
        )

    @patch("google.agents.cli.scaffold.utils.command.get_gcloud_path")
    def test_run_gcloud_command_propagates_error(self, mock_get_path: MagicMock):
        """Test that run_gcloud_command propagates error from get_gcloud_path."""
        import click

        mock_get_path.side_effect = click.ClickException("Tool not found")

        with pytest.raises(click.ClickException) as exc_info:
            run_gcloud_command(["version"])

        assert "Tool not found" in str(exc_info.value)
