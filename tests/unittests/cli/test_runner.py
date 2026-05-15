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

"""Tests for agents CLI runner utilities."""

import subprocess
from typing import ClassVar
from unittest.mock import patch

import click
import pytest

from google.agents.cli._runner import run, run_resolved


class TestRun:
    """Tests for run()."""

    def test_capture(self):
        result = run(["echo", "hello"], capture=True, print_cmd=False)
        assert result.returncode == 0
        assert "hello" in result.stdout

    def test_with_input_data(self):
        result = run(
            ["cat"],
            capture=True,
            print_cmd=False,
            check=False,
            input_data=b"test input",
        )
        assert result.returncode == 0
        assert result.stdout == b"test input"

    def test_with_env(self):
        result = run(
            ["printenv", "TEST_AGENTS_VAR"],
            capture=True,
            print_cmd=False,
            env={"TEST_AGENTS_VAR": "hello_agents"},
        )
        assert result.returncode == 0
        assert "hello_agents" in result.stdout

    def test_env_merges_with_os_environ(self):
        """Custom env should merge with existing env, not replace it."""
        result = run(
            ["printenv", "PATH"],
            capture=True,
            print_cmd=False,
            env={"TEST_EXTRA": "value"},
        )
        assert result.returncode == 0
        assert len(result.stdout.strip()) > 0  # PATH should still exist

    def test_check_raises_click_exception(self):
        with pytest.raises(click.ClickException):
            run(["false"], check_err_msg="test failed", print_cmd=False)

    def test_check_false_does_not_raise(self):
        result = run(["false"], check=False, print_cmd=False)
        assert result.returncode != 0

    def test_success_no_raise(self):
        # Should not raise
        run(["true"], print_cmd=False)

    def test_with_env_no_raise(self):
        # Should not raise
        run(
            ["printenv", "TEST_VAR"],
            print_cmd=False,
            env={"TEST_VAR": "value"},
        )

    def test_escapes_whitespace_in_output(self, capsys):
        """Arguments with spaces should be escaped in both printed commands and error messages."""
        with pytest.raises(click.ClickException) as exc_info:
            run(["ls", "does not exist"], capture=True, print_cmd=True)

        captured = capsys.readouterr()

        # Check printed command
        assert "ls 'does not exist'" in captured.out

        # Check error message
        assert "ls 'does not exist'" in str(exc_info.value)


class TestRunResolved:
    """Tests for run_resolved()."""

    @pytest.fixture(autouse=True)
    def _setup_mocks(self):
        with (
            patch("subprocess.run") as mock_run,
            patch("google.agents.cli._tools.require_tool") as mock_require,
        ):
            self.mock_sub_run = mock_run
            self.mock_sub_run.return_value = subprocess.CompletedProcess(
                args=[], returncode=0
            )

            self.mock_require = mock_require
            self.mock_require.return_value = "/usr/bin/echo"

            yield

    def test_resolve_executable_default(self):
        run_resolved(["echo", "hello"], capture_output=True)

        self.mock_sub_run.assert_called_once_with(
            ["/usr/bin/echo", "hello"], capture_output=True
        )

    def test_resolve_executable_false(self):
        run_resolved(["./my_script.sh", "hello"], resolve_executable=False)

        self.mock_sub_run.assert_called_once_with(["./my_script.sh", "hello"])


class TestConventions:
    """Enforce project conventions."""

    # Files allowed to use subprocess.run directly
    # Format: { "relative/path.py": "Reason why this exception is allowed" }
    EXCEPTIONS_RUN: ClassVar[dict[str, str]] = {}

    # TODO(b/510786319): Enable this once raw Popen usages are refactored to use _runner
    # Files allowed to use subprocess.Popen directly
    # Format: { "relative/path.py": "Reason why this exception is allowed" }
    # EXCEPTIONS_POPEN: ClassVar[dict[str, str]] = {
    #     "infra/_cicd_utils.py": "Uses Popen for streaming output or async execution",
    #     "run/_local_server.py": "Starts a background server process",
    #     "setup/cmd_setup.py": "Requires low-level Popen control for interactive prompts",
    #     "deploy/cmd_deploy.py": "Uses Popen for deployment monitoring or async tasks",
    # }

    @pytest.mark.parametrize(
        "search_string, exceptions",
        [
            ("subprocess.run", EXCEPTIONS_RUN),
            # ("subprocess.Popen", EXCEPTIONS_POPEN),
        ],
    )
    def test_enforce_runner_wrappers(self, search_string, exceptions):
        """Enforce that developers use _runner wrappers instead of raw subprocess.
        Note: This test skips files in 'tests' directories to allow integration
        """
        import pathlib

        test_dir = pathlib.Path(__file__).parent
        project_root = test_dir.parent.parent.parent
        src_dir = project_root / "src" / "google" / "agents" / "cli"

        if not src_dir.exists():
            pytest.skip("Source directory not found")

        offending_files = []
        for path in src_dir.rglob("*.py"):
            if path.name == "_runner.py":
                continue

            # Skip tests bundled in templates
            if "tests" in path.parts:
                continue

            rel_path = str(path.relative_to(src_dir))
            if rel_path in exceptions:
                continue

            content = path.read_text(encoding="utf-8")
            if search_string in content:
                offending_files.append(rel_path)

        # TODO(b/510786319): Update this to recommend the correct wrapper for Popen once implemented in _runner.py
        # Recommend run_resolved for subprocess.run
        recommended_func = (
            "run_resolved"
            if search_string == "subprocess.run"
            else search_string.split(".")[-1].lower()
        )

        assert not offending_files, (
            f"Found direct usages of {search_string} in: {offending_files}. "
            f"Please use `from google.agents.cli._runner import {recommended_func}` instead."
        )
