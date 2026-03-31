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
