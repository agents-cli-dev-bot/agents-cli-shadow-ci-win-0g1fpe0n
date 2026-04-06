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

"""Tests for agents secret commands."""

from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from google.agents.cli.main import main


class TestSecretHelp:
    """Tests that secret subcommands are registered and show help."""

    def test_secret_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["secret", "--help"])
        assert result.exit_code == 0
        assert "Secret Manager" in result.output

    def test_secret_set_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["secret", "set", "--help"])
        assert result.exit_code == 0
        assert "secret" in result.output.lower()

    def test_secret_list_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["secret", "list", "--help"])
        assert result.exit_code == 0

    def test_secret_delete_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["secret", "delete", "--help"])
        assert result.exit_code == 0


class TestSecretSet:
    """Tests for secret set command."""

    def test_secret_set_calls_gcloud_create(self):
        """secret set calls gcloud secrets create."""
        mock_result = MagicMock(returncode=0, stdout="", stderr="")
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            result = runner.invoke(
                main, ["secret", "set", "MY_SECRET", "--value", "my_value"]
            )
            assert result.exit_code == 0
            call_args = mock_run.call_args[0][0]
            assert "gcloud" in call_args
            assert "secrets" in call_args
            assert "create" in call_args
            assert "MY_SECRET" in call_args

    def test_secret_set_falls_back_to_versions_add(self):
        """secret set falls back to gcloud secrets versions add if create fails."""

        # First call (create) fails, second call (versions add) succeeds
        # (Ignore any other subprocess.run calls)
        def mock_run_side_effect(args, **kwargs):
            if args[:3] == ["gcloud", "secrets", "create"]:
                return MagicMock(returncode=1, stdout="", stderr=b"already exists")
            if args[:4] == ["gcloud", "secrets", "versions", "add"]:
                return MagicMock(returncode=0, stdout="", stderr=b"")
            return MagicMock()

        with patch(
            "google.agents.cli._runner.subprocess.run",
            side_effect=mock_run_side_effect,
        ) as mock_run:
            runner = CliRunner()
            result = runner.invoke(
                main, ["secret", "set", "MY_SECRET", "--value", "my_value"]
            )
            assert result.exit_code == 0
            assert mock_run.call_count == 2
            calls = [c[0][0] for c in mock_run.call_args_list]
            assert any("create" in cmd for cmd in calls)
            assert any("versions" in cmd and "add" in cmd for cmd in calls)
            create_idx = next(i for i, c in enumerate(calls) if "create" in c)
            add_idx = next(
                i for i, c in enumerate(calls) if "versions" in c and "add" in c
            )
            assert create_idx < add_idx

    def test_secret_set_with_project(self):
        """secret set passes --project to gcloud."""
        mock_result = MagicMock(returncode=0, stdout="", stderr="")
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            runner.invoke(
                main,
                [
                    "secret",
                    "set",
                    "MY_SECRET",
                    "--value",
                    "val",
                    "--project",
                    "my-project",
                ],
            )
            call_args = mock_run.call_args[0][0]
            assert "--project" in call_args
            assert "my-project" in call_args

    def test_secret_set_fails_on_both_errors(self):
        """secret set exits non-zero when both gcloud calls fail."""
        fail_result = MagicMock(returncode=1, stdout="", stderr=b"error")
        with patch("google.agents.cli._runner.subprocess.run", return_value=fail_result):
            runner = CliRunner()
            result = runner.invoke(main, ["secret", "set", "MY_SECRET", "--value", "val"])
            assert result.exit_code != 0


class TestSecretList:
    """Tests for secret list command."""

    def test_secret_list_calls_gcloud(self):
        """secret list calls gcloud secrets list."""
        mock_result = MagicMock(returncode=0, stdout="", stderr="")
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            result = runner.invoke(main, ["secret", "list"])
            assert result.exit_code == 0
            call_args = mock_run.call_args[0][0]
            assert "gcloud" in call_args
            assert "secrets" in call_args
            assert "list" in call_args

    def test_secret_list_with_project(self):
        """secret list passes --project to gcloud."""
        mock_result = MagicMock(returncode=0, stdout="", stderr="")
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            runner.invoke(main, ["secret", "list", "--project", "my-project"])
            call_args = mock_run.call_args[0][0]
            assert "--project" in call_args
            assert "my-project" in call_args


class TestSecretDelete:
    """Tests for secret delete command."""

    def test_secret_delete_calls_gcloud(self):
        """secret delete calls gcloud secrets delete with --quiet."""
        mock_result = MagicMock(returncode=0, stdout="", stderr="")
        with patch(
            "google.agents.cli._runner.subprocess.run", return_value=mock_result
        ) as mock_run:
            runner = CliRunner()
            result = runner.invoke(main, ["secret", "delete", "MY_SECRET"])
            assert result.exit_code == 0
            call_args = mock_run.call_args[0][0]
            assert "gcloud" in call_args
            assert "secrets" in call_args
            assert "delete" in call_args
            assert "MY_SECRET" in call_args
            assert "--quiet" in call_args
