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

"""Tests for agents dev/run/serve/lint/test/install commands."""

from unittest.mock import MagicMock, patch

import click
from click.testing import CliRunner

from google.agents.cli.main import main


def _mock_project_config(**kwargs):
    """Create a mock ProjectConfig with defaults."""
    from google.agents.cli._project import ProjectConfig

    return ProjectConfig(**kwargs)


class TestDevCommand:
    def test_dev_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["dev", "--help"])
        assert result.exit_code == 0
        assert "playground" in result.output.lower()

    def test_dev_calls_uv_run_adk_web(self):
        mock_result = MagicMock(returncode=0)
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.dev.cmd_dev.read_project_config",
                return_value=_mock_project_config(),
            ),
            patch("google.agents.cli.dev.cmd_dev.require_project_root"),
            patch("google.agents.cli.dev.cmd_dev.require_agent_directory"),
        ):
            runner = CliRunner()
            runner.invoke(main, ["dev"])
            call_args = mock_run.call_args[0][0]
            assert call_args == ["uv", "run", "adk", "web", "."]


class TestRunCommand:
    def test_run_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["run", "--help"])
        assert result.exit_code == 0

    def test_run_calls_uv_run_adk_run_with_replay(self):
        mock_result = MagicMock(returncode=0)
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch("google.agents.cli.dev.cmd_run.require_project_root"),
            patch("google.agents.cli.dev.cmd_run.require_agent_directory"),
            patch(
                "google.agents.cli.dev.cmd_run.read_project_config",
                return_value=_mock_project_config(),
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["run", "Hello agent"])
            assert result.exit_code == 0
            call_args = mock_run.call_args[0][0]
            # Should use adk run with --replay flag
            assert call_args[:5] == ["uv", "run", "adk", "run", "app"]
            assert "--replay" in call_args
            # Verify replay file contains the message
            import json

            replay_path = call_args[call_args.index("--replay") + 1]
            with open(replay_path, encoding="utf-8") as f:
                replay_data = json.load(f)
            assert replay_data == {"state": {}, "queries": ["Hello agent"]}

    def test_run_remote_gke_port_forwards_and_queries_sse(self):
        mock_check_result = MagicMock(returncode=0)
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {"id": "session-123"}
        mock_sse_response = MagicMock()
        mock_sse_response.ok = True
        mock_sse_response.iter_lines.return_value = [
            'data: {"content": {"parts": [{"text": "Hello from GKE"}]}}',
        ]
        mock_sse_response.__enter__ = MagicMock(return_value=mock_sse_response)
        mock_sse_response.__exit__ = MagicMock(return_value=False)

        mock_pf_proc = MagicMock()
        mock_pf_proc.terminate = MagicMock()
        mock_pf_proc.wait = MagicMock()

        with (
            patch(
                "google.agents.cli._runner.subprocess.run",
                return_value=mock_check_result,
            ),
            patch("google.agents.cli.dev.cmd_run.require_project_root"),
            patch("google.agents.cli.dev.cmd_run.require_deployment_target"),
            patch("google.agents.cli.dev.cmd_run.require_tool"),
            patch(
                "google.agents.cli.dev.cmd_run.read_project_config",
                return_value=_mock_project_config(
                    deployment_target="gke", project_name="my-agent"
                ),
            ),
            patch(
                "google.agents.cli.dev.cmd_run.subprocess.Popen",
                return_value=mock_pf_proc,
            ) as mock_popen,
            patch("google.agents.cli.dev.cmd_run._wait_for_port"),
            patch(
                "requests.post", side_effect=[mock_response, mock_sse_response]
            ) as mock_post,
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["run", "--remote", "Hello"])
            assert result.exit_code == 0, result.output
            assert "Querying GKE service" in result.output
            assert "Hello from GKE" in result.output
            # Verify port-forward was started with correct service
            popen_args = mock_popen.call_args[0][0]
            assert "port-forward" in popen_args
            assert "svc/my-agent" in popen_args
            assert "-n" in popen_args
            # Verify session creation uses localhost
            session_url = mock_post.call_args_list[0][0][0]
            assert session_url.startswith("http://localhost:")
            assert session_url.endswith("/apps/app/users/cli-user/sessions")
            # Verify no Authorization header (GKE port-forward)
            assert "Authorization" not in mock_post.call_args_list[0][1].get(
                "headers", {}
            )
            # Verify port-forward was cleaned up
            mock_pf_proc.terminate.assert_called_once()

    def test_run_remote_cloud_run_a2a_queries_a2a_endpoint(self):
        mock_gcloud_result = MagicMock(
            returncode=0, stdout="https://my-agent-abc123.run.app"
        )
        mock_token_result = MagicMock(returncode=0, stdout="fake-token")

        mock_query_a2a = MagicMock(
            side_effect=lambda card_url, message, headers: click.echo(
                "Hello from A2A", nl=False
            )
        )

        with (
            patch(
                "google.agents.cli._runner.subprocess.run",
                side_effect=[mock_gcloud_result, mock_token_result],
            ),
            patch("google.agents.cli.dev.cmd_run.require_project_root"),
            patch("google.agents.cli.dev.cmd_run.require_deployment_target"),
            patch(
                "google.agents.cli.dev.cmd_run.read_project_config",
                return_value=_mock_project_config(
                    deployment_target="cloud_run",
                    project_name="my-agent",
                    is_a2a=True,
                    agent_directory="app",
                ),
            ),
            patch(
                "google.agents.cli.dev.cmd_run._query_a2a",
                new=mock_query_a2a,
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["run", "--remote", "Hello"])
            assert result.exit_code == 0, result.output
            assert "Hello from A2A" in result.output
            card_url = mock_query_a2a.call_args[0][0]
            assert "/a2a/app" in card_url and "agent-card" in card_url

    def test_run_remote_gke_a2a_queries_a2a_endpoint(self):
        mock_check_result = MagicMock(returncode=0)

        mock_query_a2a = MagicMock(
            side_effect=lambda card_url, message, headers, url=None: click.echo(
                "Hello from GKE A2A", nl=False
            )
        )

        mock_pf_proc = MagicMock()
        mock_pf_proc.terminate = MagicMock()
        mock_pf_proc.wait = MagicMock()

        with (
            patch(
                "google.agents.cli._runner.subprocess.run",
                return_value=mock_check_result,
            ),
            patch("google.agents.cli.dev.cmd_run.require_project_root"),
            patch("google.agents.cli.dev.cmd_run.require_deployment_target"),
            patch("google.agents.cli.dev.cmd_run.require_tool"),
            patch(
                "google.agents.cli.dev.cmd_run.read_project_config",
                return_value=_mock_project_config(
                    deployment_target="gke",
                    project_name="my-agent",
                    is_a2a=True,
                    agent_directory="app",
                ),
            ),
            patch(
                "google.agents.cli.dev.cmd_run.subprocess.Popen",
                return_value=mock_pf_proc,
            ),
            patch("google.agents.cli.dev.cmd_run._wait_for_port"),
            patch(
                "google.agents.cli.dev.cmd_run._query_a2a",
                new=mock_query_a2a,
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["run", "--remote", "Hello"])
            assert result.exit_code == 0, result.output
            assert "Hello from GKE A2A" in result.output
            card_url = mock_query_a2a.call_args[0][0]
            assert "/a2a/app" in card_url and "agent-card" in card_url
            # GKE passes url override for port-forwarded access
            assert mock_query_a2a.call_args[1]["url"] is not None
            assert "/a2a/app" in mock_query_a2a.call_args[1]["url"]

    def test_run_remote_gke_service_not_found_raises_error(self):
        mock_result = MagicMock(returncode=1, stderr="NotFound")
        with (
            patch(
                "google.agents.cli._runner.subprocess.run",
                return_value=mock_result,
            ),
            patch("google.agents.cli.dev.cmd_run.require_project_root"),
            patch("google.agents.cli.dev.cmd_run.require_deployment_target"),
            patch("google.agents.cli.dev.cmd_run.require_tool"),
            patch(
                "google.agents.cli.dev.cmd_run.read_project_config",
                return_value=_mock_project_config(
                    deployment_target="gke", project_name="my-agent"
                ),
            ),
        ):
            runner = CliRunner()
            result = runner.invoke(main, ["run", "--remote", "Hello"])
            assert result.exit_code != 0
            assert "not found" in result.output.lower()


class TestServeCommand:
    def test_serve_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["serve", "--help"])
        assert result.exit_code == 0

    def test_serve_calls_uvicorn(self):
        mock_result = MagicMock(returncode=0)
        with (
            patch(
                "google.agents.cli._runner.subprocess.run", return_value=mock_result
            ) as mock_run,
            patch(
                "google.agents.cli.dev.cmd_serve.read_project_config",
                return_value=_mock_project_config(),
            ),
            patch("google.agents.cli.dev.cmd_serve.require_project_root"),
            patch("google.agents.cli.dev.cmd_serve.require_agent_directory"),
        ):
            runner = CliRunner()
            runner.invoke(main, ["serve"])
            call_args = mock_run.call_args[0][0]
            assert "uvicorn" in call_args
            assert "app.fast_api_app:app" in call_args
            assert "--reload" in call_args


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
            # First call should be uv sync --dev --extra lint
            sync_call = mock_run.call_args_list[0][0][0]
            assert sync_call == ["uv", "sync", "--dev", "--extra", "lint"]
            # Second call should be ruff check
            check_call = mock_run.call_args_list[1][0][0]
            assert check_call == ["uv", "run", "ruff", "check", "."]
            # Third call should be ruff format --check
            fmt_call = mock_run.call_args_list[2][0][0]
            assert fmt_call == ["uv", "run", "ruff", "format", ".", "--check"]

    def test_lint_fix_mode(self):
        mock_result = MagicMock(returncode=0)
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            runner.invoke(main, ["lint", "--fix"])
            # Skip sync call (index 0), check the ruff call
            ruff_call = mock_run.call_args_list[1][0][0]
            assert "--fix" in ruff_call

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


class TestTestCommand:
    def test_test_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["test", "--help"])
        assert result.exit_code == 0
        assert "--unit-only" in result.output

    def test_test_calls_pytest(self):
        mock_result = MagicMock(returncode=0)
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            runner.invoke(main, ["test"])
            # First call syncs dev deps
            sync_call = mock_run.call_args_list[0][0][0]
            assert sync_call == ["uv", "sync", "--dev"]
            # Second call runs pytest
            pytest_call = mock_run.call_args_list[1][0][0]
            assert pytest_call == [
                "uv",
                "run",
                "pytest",
                "tests/unit",
                "tests/integration",
            ]

    def test_test_unit_only(self):
        mock_result = MagicMock(returncode=0)
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            runner.invoke(main, ["test", "--unit-only"])
            # Second call (after sync) runs pytest with unit only
            pytest_call = mock_run.call_args_list[1][0][0]
            assert pytest_call == ["uv", "run", "pytest", "tests/unit"]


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
        fs.create_file(cwd / "pyproject.toml")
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
        from pathlib import Path

        cwd = Path.cwd()
        fs.create_file(cwd / "pyproject.toml")

        mock_sync = MagicMock(returncode=0)

        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_sync
        ) as mock_run:
            runner = CliRunner()
            result = runner.invoke(main, ["install", "--clean"])
            assert result.exit_code == 0

            assert mock_run.call_args[0][0] == ["uv", "sync"]
