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

"""Tests for agents scaffold _inject helpers."""

import os
import tempfile

from google.agents.cli.scaffold.utils.inject import inject_agents_cli


class TestInjectAgentsCli:
    """Tests for inject_agents_cli() guidance file writing."""

    def test_writes_guidance_file(self):
        """Creates the agent guidance file in the project directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            inject_agents_cli(tmpdir, agent_guidance_filename="GEMINI.md")

            dest = os.path.join(tmpdir, "GEMINI.md")
            assert os.path.exists(dest)
            content = open(dest, encoding="utf-8").read()
            assert "# Coding Agent Guide" in content

    def test_uses_custom_guidance_filename(self):
        """Respects a custom guidance filename."""
        with tempfile.TemporaryDirectory() as tmpdir:
            inject_agents_cli(tmpdir, agent_guidance_filename="CLAUDE.md")

            assert os.path.exists(os.path.join(tmpdir, "CLAUDE.md"))
            assert not os.path.exists(os.path.join(tmpdir, "GEMINI.md"))

    def test_guidance_file_uses_uvx(self):
        """Guidance file references uvx google-agents, not uv run google-agents."""
        with tempfile.TemporaryDirectory() as tmpdir:
            inject_agents_cli(tmpdir)

            content = open(os.path.join(tmpdir, "GEMINI.md"), encoding="utf-8").read()
            assert "uvx google-agents" in content
            assert "uv run google-agents" not in content
