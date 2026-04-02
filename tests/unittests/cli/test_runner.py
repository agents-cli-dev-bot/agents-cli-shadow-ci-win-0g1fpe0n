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

import click
import pytest

from google.agents.cli._runner import run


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
