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

"""Tests for agents dev/run/lint/install commands."""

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


class TestPlaygroundCommand:
    def test_playground_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["playground", "--help"])
        assert result.exit_code == 0
        assert "playground" in result.output.lower()

    @patch(
        "google.agents.cli.dev.cmd_playground.read_project_config",
        return_value=_mock_project_config(),
    )
    @patch(
        "google.agents.cli._runner.subprocess.run", return_value=MagicMock(returncode=0)
    )
    def test_playground_calls_uv_run_adk_web(self, mock_run, mock_read_config):
        runner = CliRunner()
        runner.invoke(main, ["playground"])
        call_args = mock_run.call_args[0][0]
        assert call_args == [
            "uv",
            "run",
            "adk",
            "web",
            ".",
            "--host",
            "127.0.0.1",
            "--port",
            "8080",
            "--reload_agents",
        ]

    @patch(
        "google.agents.cli.dev.cmd_playground.read_project_config",
        return_value=_mock_project_config(),
    )
    @patch(
        "google.agents.cli._runner.subprocess.run", return_value=MagicMock(returncode=0)
    )
    def test_playground_no_reload_agents(self, mock_run, mock_read_config):
        runner = CliRunner()
        runner.invoke(main, ["playground", "--no-reload_agents"])
        call_args = mock_run.call_args[0][0]
        assert call_args == [
            "uv",
            "run",
            "adk",
            "web",
            ".",
            "--host",
            "127.0.0.1",
            "--port",
            "8080",
        ]

    @patch(
        "google.agents.cli.dev.cmd_playground.read_project_config",
        return_value=_mock_project_config(agent_directory="app"),
    )
    @patch(
        "google.agents.cli._runner.subprocess.run", return_value=MagicMock(returncode=0)
    )
    def test_playground_banner_url(self, mock_run, mock_read_config):
        """Banner URL pre-fills the agent and rewrites 0.0.0.0 to localhost."""
        runner = CliRunner()
        result = runner.invoke(
            main, ["playground", "--host", "0.0.0.0", "--port", "9090"]
        )
        assert result.exit_code == 0, result.output
        assert "http://localhost:9090/dev-ui/?app=app" in result.output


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
            assert mock_query.call_args[0][0] == "http://localhost:18080"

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
                "google.agents.cli.run.cmd_run._run_remote",
                mock_dispatch,
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main,
                ["run", "--url", "https://my-agent.run.app", "--mode", "a2a", "Hello"],
            )
            assert result.exit_code == 0, result.output
            assert mock_dispatch.call_args[0][0] == "https://my-agent.run.app"
            assert mock_dispatch.call_args[1]["mode"] == "a2a"

    def test_run_url_adk_mode(self):
        """--url --mode adk should dispatch via ADK SSE."""
        mock_dispatch = MagicMock()

        with (
            patch(
                "google.agents.cli.run.cmd_run._build_remote_headers",
                return_value={"Authorization": "Bearer fake"},
            ),
            patch(
                "google.agents.cli.run.cmd_run._run_remote",
                mock_dispatch,
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(
                main,
                ["run", "--url", "https://my-agent.run.app", "--mode", "adk", "Hello"],
            )
            assert result.exit_code == 0, result.output
            assert mock_dispatch.call_args[1]["mode"] == "adk"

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
                "google.agents.cli.run.cmd_run._run_remote",
                mock_dispatch,
            ),
        ):
            ae_url = "https://us-central1-aiplatform.googleapis.com/v1/projects/my-proj/locations/us-central1/reasoningEngines/123"
            runner = CliRunner()
            result = runner.invoke(
                main, ["run", "--url", ae_url, "--mode", "adk", "Hello"]
            )
            assert result.exit_code == 0, result.output
            assert mock_dispatch.call_args[0][0] == ae_url
            assert mock_dispatch.call_args[1]["mode"] == "adk"

    def test_run_url_custom_headers(self):
        """--header should override auto-detected auth."""
        mock_dispatch = MagicMock()

        with (
            patch(
                "google.agents.cli.run.cmd_run._run_remote",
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
            headers = mock_dispatch.call_args[0][3]
            assert headers["Authorization"] == "Bearer custom-token"


class TestLintCommand:
    def test_lint_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["lint", "--help"])
        assert result.exit_code == 0
        assert "--fix" in result.output

    def test_lint_calls_ruff_check(self):
        mock_result = MagicMock(returncode=0)
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            runner.invoke(main, ["lint"])
            calls = [c[0][0] for c in mock_run.call_args_list]
            sync_cmd = ["uv", "sync", "--dev", "--extra", "lint"]
            check_cmd = ["uv", "run", "ruff", "check", "."]
            format_cmd = ["uv", "run", "ruff", "format", ".", "--check"]
            assert sync_cmd in calls
            assert check_cmd in calls
            assert format_cmd in calls
            assert calls.index(sync_cmd) < calls.index(check_cmd)
            assert calls.index(sync_cmd) < calls.index(format_cmd)

    def test_lint_fix_mode(self):
        mock_result = MagicMock(returncode=0)
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            runner.invoke(main, ["lint", "--fix"])
            calls = [c[0][0] for c in mock_run.call_args_list]
            assert any(
                cmd[:4] == ["uv", "run", "ruff", "check"] and "--fix" in cmd
                for cmd in calls
            )

    def test_lint_calls_ty(self):
        mock_result = MagicMock(returncode=0)
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            runner.invoke(main, ["lint"])
            # verify we eventual run ty check .
            ty_calls = [c for c in mock_run.call_args_list if "ty" in c[0][0]]
            assert len(ty_calls) == 1
            assert ty_calls[0][0][0] == ["uv", "run", "ty", "check", "."]

    def test_lint_calls_codespell(self):
        mock_result = MagicMock(returncode=0)
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            runner.invoke(main, ["lint"])
            codespell_calls = [
                c for c in mock_run.call_args_list if "codespell" in c[0][0]
            ]
            assert len(codespell_calls) == 1
            assert codespell_calls[0][0][0] == ["uv", "run", "codespell"]

    def test_lint_mypy_mode(self):
        mock_result = MagicMock(returncode=0)
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            runner.invoke(main, ["lint", "--mypy"])
            mypy_calls = [c for c in mock_run.call_args_list if "mypy" in c[0][0]]
            assert len(mypy_calls) == 1

    def test_lint_skip_codespell_mode(self):
        mock_result = MagicMock(returncode=0)
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            runner.invoke(main, ["lint", "--skip-codespell"])
            codespell_calls = [
                c for c in mock_run.call_args_list if "codespell" in c[0][0]
            ]
            assert len(codespell_calls) == 0

    def test_lint_skip_ty_mode(self):
        mock_result = MagicMock(returncode=0)
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            runner.invoke(main, ["lint", "--skip-ty"])
            ty_calls = [c for c in mock_run.call_args_list if "ty" in c[0][0]]
            assert len(ty_calls) == 0


class TestInstallCommand:
    def test_install_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["install", "--help"])
        assert result.exit_code == 0

    def test_install_calls_uv_sync(self):
        mock_result = MagicMock(returncode=0)
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            runner.invoke(main, ["install"])
            call_args = mock_run.call_args[0][0]
            assert call_args == ["uv", "sync"]

    def test_install_clean_deletes_venv(self, fs):
        """Test that --clean deletes .venv when it exists."""
        from pathlib import Path

        cwd = Path.cwd()
        fs.create_dir(cwd / ".venv")

        mock_sync = MagicMock(returncode=0)

        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_sync
        ) as mock_run:
            runner = CliRunner()
            result = runner.invoke(main, ["install", "--clean"])
            assert result.exit_code == 0

            assert not (cwd / ".venv").exists()
            assert mock_run.call_args[0][0] == ["uv", "sync"]

    def test_install_clean_no_venv_skips(self, fs):
        """Test that --clean skips deletion when .venv does not exist."""

        mock_sync = MagicMock(returncode=0)

        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_sync
        ) as mock_run:
            runner = CliRunner()
            result = runner.invoke(main, ["install", "--clean"])
            assert result.exit_code == 0

            assert mock_run.call_args[0][0] == ["uv", "sync"]
