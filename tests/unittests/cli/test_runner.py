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
import sys
from unittest.mock import MagicMock, patch

import click
import pytest

from google.agents.cli._runner import popen_resolved, run, run_resolved


class TestRun:
    """Tests for run()."""

    def test_capture(self):
        # Use python -c for platform-agnostic echo
        result = run(
            [sys.executable, "-c", "print('hello')"], capture=True, print_cmd=False
        )
        assert result.returncode == 0
        assert "hello" in result.stdout

    def test_with_input_data(self):
        # Use python -c to read stdin for platform-agnostic cat
        result = run(
            [sys.executable, "-c", "import sys; print(sys.stdin.read(), end='')"],
            capture=True,
            print_cmd=False,
            check=False,
            input_data=b"test input",
        )
        assert result.returncode == 0
        assert result.stdout == b"test input"

    def test_with_env(self):
        # Use python -c to print env var for platform-agnostic printenv
        result = run(
            [
                sys.executable,
                "-c",
                "import os; print(os.environ.get('TEST_AGENTS_VAR', ''))",
            ],
            capture=True,
            print_cmd=False,
            env={"TEST_AGENTS_VAR": "hello_agents"},
        )
        assert result.returncode == 0
        assert "hello_agents" in result.stdout

    def test_env_merges_with_os_environ(self):
        """Custom env should merge with existing env, not replace it."""
        # PATH should still exist
        result = run(
            [sys.executable, "-c", "import os; print('PATH' in os.environ)"],
            capture=True,
            print_cmd=False,
            env={"TEST_EXTRA": "value"},
        )
        assert result.returncode == 0
        assert "True" in result.stdout

    def test_check_raises_click_exception(self):
        with pytest.raises(click.ClickException):
            run(
                [sys.executable, "-c", "import sys; sys.exit(1)"],
                check_err_msg="test failed",
                print_cmd=False,
            )

    def test_check_false_does_not_raise(self):
        result = run(
            [sys.executable, "-c", "import sys; sys.exit(1)"],
            check=False,
            print_cmd=False,
        )
        assert result.returncode != 0

    def test_success_no_raise(self):
        # Should not raise
        run([sys.executable, "-c", "import sys; sys.exit(0)"], print_cmd=False)

    def test_with_env_no_raise(self):
        # Should not raise
        run(
            [sys.executable, "-c", "import os; assert os.environ['TEST_VAR'] == 'value'"],
            print_cmd=False,
            env={"TEST_VAR": "value"},
        )

    def test_escapes_whitespace_in_output(self, capsys):
        """Arguments with spaces should be escaped in both printed commands and error messages."""
        # Use a non-existent file path that has spaces
        fake_path = "does not exist"
        with pytest.raises(click.ClickException) as exc_info:
            # On Windows, 'ls' might not exist, but we just need something that fails
            # and returns an error message containing the args.
            # We use python to ensure it fails predictably.
            run(
                [sys.executable, "-c", "import sys; sys.exit(1)", fake_path],
                capture=True,
                print_cmd=True,
            )

        captured = capsys.readouterr()

        # Check printed command contains escaped path
        assert f"'{fake_path}'" in captured.out

        # Check error message contains escaped path
        assert f"'{fake_path}'" in str(exc_info.value)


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


class TestPopenResolved:
    """Tests for popen_resolved()."""

    @pytest.fixture(autouse=True)
    def _setup_mocks(self):
        with (
            patch("subprocess.Popen") as mock_popen,
            patch("google.agents.cli._tools.require_tool") as mock_require,
        ):
            self.mock_sub_popen = mock_popen
            self.mock_sub_popen.return_value = MagicMock()

            self.mock_require = mock_require
            self.mock_require.return_value = "/usr/bin/echo"

            yield

    def test_resolve_executable_default(self):
        popen_resolved(["echo", "hello"], stdout=subprocess.PIPE)

        self.mock_sub_popen.assert_called_once_with(
            ["/usr/bin/echo", "hello"], stdout=subprocess.PIPE
        )

    def test_resolve_executable_false(self):
        popen_resolved(["./my_script.sh", "hello"], resolve_executable=False)

        self.mock_sub_popen.assert_called_once_with(["./my_script.sh", "hello"])
