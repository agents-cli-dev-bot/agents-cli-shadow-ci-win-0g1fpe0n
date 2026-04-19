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

"""Tests for the ``agents-cli run`` command."""

import os
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from google.agents.cli.main import main
from google.agents.cli.run.cmd_run import _is_agent_runtime_url


@pytest.fixture(autouse=True)
def setup_project_root(fs):
    fs.create_file("pyproject.toml", contents="[tool.agents-cli]")
    fs.create_dir("app")


def _mock_project_config(**kwargs):
    """Create a mock ProjectConfig with defaults."""
    from google.agents.cli._project import ProjectConfig

    return ProjectConfig(**kwargs)


class TestRunCommand:
    def test_run_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["run", "--help"])
        assert result.exit_code == 0
        assert "--file" in result.output
        assert "--session-id" in result.output

    def test_run_local_starts_server_and_queries(self):
        """Local run should ensure a server is up and query via ADK SSE."""
        mock_ensure = MagicMock(return_value=18080)
        mock_query = MagicMock()
        with (
            patch(
                "google.agents.cli.run.cmd_run.read_project_config",
                return_value=_mock_project_config(),
            ),
            patch("google.agents.cli.run.cmd_run.ensure_server", mock_ensure),
            patch("google.agents.cli.run.cmd_run._query_adk_sse", mock_query),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["run", "Hello agent"])
            assert result.exit_code == 0
            mock_ensure.assert_called_once()
            mock_query.assert_called_once()
            # Verify it queried localhost on the port returned by ensure_server
            assert mock_query.call_args.kwargs["service_url"] == "http://localhost:18080"

    def test_run_stop_server(self):
        """--stop-server should call stop_server and exit."""
        mock_stop = MagicMock(return_value=True)
        with (
            patch("google.agents.cli.run.cmd_run.chdir_project_root"),
            patch("google.agents.cli.run.cmd_run.stop_server", mock_stop),
        ):
            runner = CliRunner()
            runner.invoke(main, ["run", "--stop-server"])
            mock_stop.assert_called_once()

    def test_run_url_requires_mode(self):
        """--url without --mode should fail with a usage error."""
        runner = CliRunner()
        result = runner.invoke(
            main, ["run", "--url", "https://my-agent.run.app", "Hello"]
        )
        assert result.exit_code != 0
        assert "--mode is required" in result.output

    def test_run_url_a2a_mode(self):
        """--url --mode a2a should dispatch via A2A protocol."""
        mock_dispatch = MagicMock()

        with (
            patch(
                "google.agents.cli.run.cmd_run._build_remote_headers",
                return_value={"Authorization": "Bearer fake"},
            ),
            patch(
                "google.agents.cli.run.cmd_run._dispatch_query",
                mock_dispatch,
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main,
                ["run", "--url", "https://my-agent.run.app", "--mode", "a2a", "Hello"],
            )
            assert result.exit_code == 0, result.output
            assert (
                mock_dispatch.call_args.kwargs["service_url"]
                == "https://my-agent.run.app"
            )
            assert mock_dispatch.call_args.kwargs["mode"] == "a2a"

    def test_run_url_adk_mode(self):
        """--url --mode adk should dispatch via ADK SSE."""
        mock_dispatch = MagicMock()

        with (
            patch(
                "google.agents.cli.run.cmd_run._build_remote_headers",
                return_value={"Authorization": "Bearer fake"},
            ),
            patch(
                "google.agents.cli.run.cmd_run._dispatch_query",
                mock_dispatch,
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main,
                ["run", "--url", "https://my-agent.run.app", "--mode", "adk", "Hello"],
            )
            assert result.exit_code == 0, result.output
            assert mock_dispatch.call_args.kwargs["mode"] == "adk"

    def test_is_agent_runtime_url(self):
        """Agent Runtime URL detection."""
        ae = "https://us-central1-aiplatform.googleapis.com/v1/projects/p/locations/l/reasoningEngines/123"
        assert _is_agent_runtime_url(ae) is True
        assert _is_agent_runtime_url("https://my-agent.run.app") is False
        assert _is_agent_runtime_url("http://localhost:8080") is False

    def test_run_url_adk_mode_agent_runtime(self):
        """--url --mode adk with an Agent Runtime URL should dispatch via ADK."""
        mock_dispatch = MagicMock()

        with (
            patch(
                "google.agents.cli.run.cmd_run._build_remote_headers",
                return_value={"Authorization": "Bearer fake"},
            ),
            patch(
                "google.agents.cli.run.cmd_run._dispatch_query",
                mock_dispatch,
            ),
        ):
            ae_url = "https://us-central1-aiplatform.googleapis.com/v1/projects/my-proj/locations/us-central1/reasoningEngines/123"
            runner = CliRunner()
            result = runner.invoke(
                main, ["run", "--url", ae_url, "--mode", "adk", "Hello"]
            )
            assert result.exit_code == 0, result.output
            assert mock_dispatch.call_args.kwargs["service_url"] == ae_url
            assert mock_dispatch.call_args.kwargs["mode"] == "adk"

    def test_run_url_custom_headers(self):
        """--header should override auto-detected auth."""
        mock_dispatch = MagicMock()

        with (
            patch(
                "google.agents.cli.run.cmd_run._dispatch_query",
                mock_dispatch,
            ),
            patch(
                "google.agents.cli.run.cmd_run.get_id_token",
                side_effect=Exception("no creds"),
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main,
                [
                    "run",
                    "--url",
                    "https://example.com",
                    "--mode",
                    "a2a",
                    "-H",
                    "Authorization: Bearer custom-token",
                    "Hello",
                ],
            )
            assert result.exit_code == 0, result.output
            headers = mock_dispatch.call_args.kwargs["headers"]
            assert headers["Authorization"] == "Bearer custom-token"

    def test_run_url_with_app_name_skips_project_root(self, fs):
        """--url + --app-name should not require a pyproject.toml."""
        # Re-create an empty cwd with NO pyproject.toml to verify the
        # project-root requirement is bypassed when --app-name is given.
        fs.reset()
        fs.create_dir("/empty")
        os.chdir("/empty")
        mock_dispatch = MagicMock()
        with (
            patch(
                "google.agents.cli.run.cmd_run._build_remote_headers",
                return_value={"Authorization": "Bearer fake"},
            ),
            patch(
                "google.agents.cli.run.cmd_run._dispatch_query",
                mock_dispatch,
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main,
                [
                    "run",
                    "--url",
                    "https://my-agent.run.app",
                    "--mode",
                    "adk",
                    "--app-name",
                    "their_agent",
                    "Hello",
                ],
            )
            assert result.exit_code == 0, result.output
            assert mock_dispatch.call_args[1]["app_name"] == "their_agent"

    def test_run_url_missing_mode_errors_before_project_lookup(self, fs):
        """--url without --mode should fail with a usage error, not a project-not-found error."""
        fs.reset()
        fs.create_dir("/empty")
        os.chdir("/empty")
        runner = CliRunner()
        result = runner.invoke(
            main, ["run", "--url", "https://my-agent.run.app", "Hello"]
        )
        assert result.exit_code != 0
        assert "--mode is required" in result.output
        assert "pyproject" not in result.output.lower()
