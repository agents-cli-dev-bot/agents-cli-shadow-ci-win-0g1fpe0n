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

"""Tests for the _local_server module."""

import json
import os
import socket
import subprocess
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

from google.agents.cli.run._local_server import (
    _start_server,
    ensure_server,
    stop_server,
)

_PID_FILE = ".google-agents-cli/run_server.json"


def _write_pid(root, *, pid, port=18080, last_activity=None, trace_to_cloud=False):
    """Write a PID file directly for test setup."""
    now = last_activity or datetime.now(UTC).isoformat()
    path = root / _PID_FILE
    path.parent.mkdir(exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "pid": pid,
                "port": port,
                "started_at": now,
                "last_activity": now,
                "trace_to_cloud": trace_to_cloud,
            }
        )
    )


def _read_pid(root) -> dict | None:
    """Read PID file directly for test assertions."""
    path = root / _PID_FILE
    if not path.exists():
        return None
    return json.loads(path.read_text())


@pytest.fixture
def project_root(tmp_path):
    """Create a temporary project root with .google-agents-cli directory."""
    adk_dir = tmp_path / ".google-agents-cli"
    adk_dir.mkdir()
    return tmp_path


class TestEnsureServer:
    def test_reuses_existing_server(self, project_root):
        """When a server is already running, ensure_server returns its port."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 19950))
            s.listen(1)
            _write_pid(project_root, pid=os.getpid(), port=19950)

            port = ensure_server(project_root, "app")
            assert port == 19950

    def test_reuses_server_updates_activity(self, project_root):
        """Reusing a server should update last_activity timestamp."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 19951))
            s.listen(1)
            _write_pid(project_root, pid=os.getpid(), port=19951)
            info_before = _read_pid(project_root)

            ensure_server(project_root, "app")
            info_after = _read_pid(project_root)

            assert info_after is not None
            assert info_before is not None
            assert info_after["last_activity"] >= info_before["last_activity"]
            assert info_after["pid"] == info_before["pid"]

    def test_starts_new_when_no_pid_file(self, project_root):
        """When no PID file exists, ensure_server starts a new server."""
        with (
            patch(
                "google.agents.cli.run._local_server._start_server",
                return_value=12345,
            ),
            patch(
                "google.agents.cli.run._local_server._wait_for_port",
            ),
        ):
            port = ensure_server(project_root, "app")
            assert 18080 <= port <= 18089
            info = _read_pid(project_root)
            assert info is not None
            assert info["pid"] == 12345
            assert info["port"] == port
            assert "started_at" in info
            assert "last_activity" in info

    def test_replaces_stale_server(self, project_root):
        """When PID file points to a dead process, starts a new server."""
        _write_pid(project_root, pid=99999999, port=19952)
        with (
            patch(
                "google.agents.cli.run._local_server._start_server",
                return_value=54321,
            ),
            patch(
                "google.agents.cli.run._local_server._wait_for_port",
            ),
        ):
            ensure_server(project_root, "app")
            info = _read_pid(project_root)
            assert info is not None
            assert info["pid"] == 54321

    def test_picks_next_port_when_base_occupied(self, project_root):
        """When the base port is occupied, ensure_server picks the next one."""
        with (
            patch(
                "google.agents.cli.run._local_server._find_free_port",
                return_value=19941,
            ),
            patch(
                "google.agents.cli.run._local_server._start_server",
                return_value=11111,
            ),
            patch(
                "google.agents.cli.run._local_server._wait_for_port",
            ),
        ):
            port = ensure_server(project_root, "app")
            assert port == 19941

    def test_replaces_idle_server(self, project_root):
        """When a server has been idle beyond the timeout, replace it."""
        # Create a server with last_activity 1 hour ago
        old_time = (datetime.now(UTC) - timedelta(hours=1)).isoformat()

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 19953))
            s.listen(1)
            _write_pid(
                project_root,
                pid=os.getpid(),
                port=19953,
                last_activity=old_time,
            )

            with (
                patch(
                    "google.agents.cli.run._local_server._cleanup",
                ),
                patch(
                    "google.agents.cli.run._local_server._start_server",
                    return_value=99999,
                ),
                patch(
                    "google.agents.cli.run._local_server._wait_for_port",
                ),
            ):
                # Use a short idle timeout so the old server is considered stale
                ensure_server(project_root, "app", idle_timeout=60)

                # Should have started a new server, not reused the old one
                info = _read_pid(project_root)
                assert info is not None
                assert info["pid"] == 99999

    def test_keeps_active_server(self, project_root):
        """A server within idle timeout should be reused, not replaced."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 19954))
            s.listen(1)
            # last_activity is "now" by default
            _write_pid(project_root, pid=os.getpid(), port=19954)

            port = ensure_server(project_root, "app", idle_timeout=60)
            assert port == 19954
            # PID unchanged — server was reused
            info = _read_pid(project_root)
            assert info is not None
            assert info["pid"] == os.getpid()


class TestStartServerTraceToCloud:
    @patch.object(subprocess, "Popen")
    def test_trace_to_cloud_appends_flag(self, mock_popen, project_root):
        """_start_server includes --trace_to_cloud when trace_to_cloud=True."""
        mock_popen.return_value = MagicMock(pid=12345)
        _start_server(project_root, "app", 18080, trace_to_cloud=True)
        cmd = mock_popen.call_args[0][0]
        assert "--trace_to_cloud" in cmd
        # The agents directory "." must remain the last positional arg.
        assert cmd[-1] == "."

    @patch.object(subprocess, "Popen")
    def test_no_trace_to_cloud_by_default(self, mock_popen, project_root):
        """_start_server omits --trace_to_cloud by default."""
        mock_popen.return_value = MagicMock(pid=12345)
        _start_server(project_root, "app", 18080)
        cmd = mock_popen.call_args[0][0]
        assert "--trace_to_cloud" not in cmd

    @patch("google.agents.cli.run._local_server._wait_for_port")
    @patch(
        "google.agents.cli.run._local_server._start_server",
        return_value=12345,
    )
    def test_ensure_server_forwards_trace_to_cloud(
        self, mock_start, _mock_wait, project_root
    ):
        """ensure_server passes trace_to_cloud through to _start_server."""
        ensure_server(project_root, "app", trace_to_cloud=True)
        mock_start.assert_called_once()
        assert mock_start.call_args.kwargs.get("trace_to_cloud") is True

    def test_reuse_warns_when_trace_to_cloud_requested(self, project_root, capsys):
        """Reusing a non-tracing server with trace_to_cloud=True should warn."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 19955))
            s.listen(1)
            _write_pid(project_root, pid=os.getpid(), port=19955, trace_to_cloud=False)

            port = ensure_server(project_root, "app", trace_to_cloud=True)
            assert port == 19955  # server reused, not restarted
            captured = capsys.readouterr()
            assert "without --trace-to-cloud" in captured.err
            assert "--stop-server" in captured.err

    def test_reuse_no_warn_when_server_already_tracing(self, project_root, capsys):
        """Reusing a tracing server with trace_to_cloud=True should NOT warn."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 19956))
            s.listen(1)
            _write_pid(project_root, pid=os.getpid(), port=19956, trace_to_cloud=True)

            port = ensure_server(project_root, "app", trace_to_cloud=True)
            assert port == 19956  # server reused, not restarted
            captured = capsys.readouterr()
            assert "without --trace-to-cloud" not in captured.err


class TestStopServer:
    def test_returns_false_when_no_server(self, project_root):
        """stop_server returns False when no PID file exists."""
        assert stop_server(project_root) is False

    def test_stops_running_server(self, project_root):
        """stop_server terminates processes and removes PID file."""
        _write_pid(project_root, pid=99999999, port=18080)
        result = stop_server(project_root)
        assert result is True
        assert _read_pid(project_root) is None

    def test_stop_then_ensure_starts_fresh(self, project_root):
        """After stopping, ensure_server starts a brand new server."""
        _write_pid(project_root, pid=99999999, port=18080)
        stop_server(project_root)

        with (
            patch(
                "google.agents.cli.run._local_server._start_server",
                return_value=77777,
            ),
            patch(
                "google.agents.cli.run._local_server._wait_for_port",
            ),
        ):
            ensure_server(project_root, "app")
            info = _read_pid(project_root)
            assert info is not None
            assert info["pid"] == 77777
