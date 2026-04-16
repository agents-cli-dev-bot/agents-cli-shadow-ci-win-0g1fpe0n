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
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from google.agents.cli.run._local_server import ensure_server, stop_server

_PID_FILE = ".google-agents-cli/run_server.json"


def _write_pid(root, *, pid, port=18080, last_activity=None):
    """Write a PID file directly for test setup."""
    now = last_activity or datetime.now(timezone.utc).isoformat()
    path = root / _PID_FILE
    path.parent.mkdir(exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "pid": pid,
                "port": port,
                "started_at": now,
                "last_activity": now,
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
        old_time = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()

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
