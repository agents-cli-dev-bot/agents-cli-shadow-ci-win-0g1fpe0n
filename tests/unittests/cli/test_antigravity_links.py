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

"""Tests for mirroring global skills into Antigravity's skill directories."""

import os
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from google.agents.cli.main import main
from google.agents.cli.setup._antigravity import link_skills_for_antigravity

_IDE_SUBPATH = (".gemini", "config", "skills")
_CLI_SUBPATH = (".gemini", "antigravity-cli", "skills")


def _make_skill(skills_dir: Path, name: str) -> Path:
    skill = skills_dir / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: test\n---\n# {name}\n"
    )
    return skill


def _canonical(home: Path) -> Path:
    return home / ".agents" / "skills"


class TestLinkSkillsForAntigravity:
    def test_no_op_without_gemini_dir(self, tmp_path):
        """Returns nothing and creates nothing when Antigravity is absent."""
        _make_skill(_canonical(tmp_path), "google-agents-cli-eval")

        result = link_skills_for_antigravity(home=tmp_path)

        assert result == []
        assert not (tmp_path / ".gemini").exists()

    def test_no_op_without_skills(self, tmp_path):
        (tmp_path / ".gemini").mkdir()
        assert link_skills_for_antigravity(home=tmp_path) == []

    def test_links_into_both_locations(self, tmp_path):
        (tmp_path / ".gemini").mkdir()
        _make_skill(_canonical(tmp_path), "google-agents-cli-eval")
        _make_skill(_canonical(tmp_path), "google-agents-cli-deploy")

        result = link_skills_for_antigravity(home=tmp_path)

        for subpath in (_IDE_SUBPATH, _CLI_SUBPATH):
            target = tmp_path.joinpath(*subpath)
            for name in ("google-agents-cli-eval", "google-agents-cli-deploy"):
                link = target / name
                assert link.is_symlink()
                assert (link / "SKILL.md").is_file()
        assert len(result) == 2

    def test_ignores_dirs_without_skill_md(self, tmp_path):
        (tmp_path / ".gemini").mkdir()
        _make_skill(_canonical(tmp_path), "google-agents-cli-eval")
        (_canonical(tmp_path) / "not-a-skill").mkdir()

        link_skills_for_antigravity(home=tmp_path)

        ide = tmp_path.joinpath(*_IDE_SUBPATH)
        assert (ide / "google-agents-cli-eval").is_symlink()
        assert not (ide / "not-a-skill").exists()

    def test_idempotent(self, tmp_path):
        (tmp_path / ".gemini").mkdir()
        _make_skill(_canonical(tmp_path), "google-agents-cli-eval")

        link_skills_for_antigravity(home=tmp_path)
        link_skills_for_antigravity(home=tmp_path)

        link = tmp_path.joinpath(*_IDE_SUBPATH) / "google-agents-cli-eval"
        assert link.is_symlink()
        assert (link / "SKILL.md").is_file()

    def test_prunes_dead_links_after_removal(self, tmp_path):
        (tmp_path / ".gemini").mkdir()
        skill = _make_skill(_canonical(tmp_path), "google-agents-cli-eval")
        link_skills_for_antigravity(home=tmp_path)

        # Skill removed from the canonical store; its links become dangling.
        import shutil

        shutil.rmtree(skill)
        link_skills_for_antigravity(home=tmp_path)

        for subpath in (_IDE_SUBPATH, _CLI_SUBPATH):
            assert not os.path.lexists(
                tmp_path.joinpath(*subpath) / "google-agents-cli-eval"
            )

    def test_prunes_dead_links_with_nt_prefix(self, tmp_path):
        """Pruning works even if the link target has NT prefix (Windows junction style)."""
        (tmp_path / ".gemini").mkdir()
        skill = _make_skill(_canonical(tmp_path), "google-agents-cli-eval")
        link_skills_for_antigravity(home=tmp_path)

        import shutil

        shutil.rmtree(skill)

        canonical_skill = _canonical(tmp_path) / "google-agents-cli-eval"
        nt_path = f"\\??\\{canonical_skill}"

        with patch(
            "google.agents.cli.setup._antigravity.os.readlink", return_value=nt_path
        ):
            link_skills_for_antigravity(home=tmp_path)

        for subpath in (_IDE_SUBPATH, _CLI_SUBPATH):
            assert not os.path.lexists(
                tmp_path.joinpath(*subpath) / "google-agents-cli-eval"
            )

    def test_prunes_dead_links_with_win32_device_prefix(self, tmp_path):
        """Pruning works even if the link target has Win32 device prefix (\\\\?\\ style)."""
        (tmp_path / ".gemini").mkdir()
        skill = _make_skill(_canonical(tmp_path), "google-agents-cli-eval")
        link_skills_for_antigravity(home=tmp_path)

        import shutil

        shutil.rmtree(skill)

        canonical_skill = _canonical(tmp_path) / "google-agents-cli-eval"
        win32_path = f"\\\\?\\{canonical_skill}"

        with patch(
            "google.agents.cli.setup._antigravity.os.readlink", return_value=win32_path
        ):
            link_skills_for_antigravity(home=tmp_path)

        for subpath in (_IDE_SUBPATH, _CLI_SUBPATH):
            assert not os.path.lexists(
                tmp_path.joinpath(*subpath) / "google-agents-cli-eval"
            )

    def test_refreshes_link_after_skill_recreated(self, tmp_path):
        """A re-run re-reports skills already linked (idempotent, no silent skip)."""
        (tmp_path / ".gemini").mkdir()
        _make_skill(_canonical(tmp_path), "google-agents-cli-eval")

        first = link_skills_for_antigravity(home=tmp_path)
        second = link_skills_for_antigravity(home=tmp_path)

        assert first == second
        assert all("Linked 1 skill(s)" in line for line in second)

    def test_prunes_relative_dead_link(self, tmp_path):
        """Pruning handles relative links pointing into the canonical store."""
        (tmp_path / ".gemini").mkdir()
        source_root = _canonical(tmp_path)
        source_root.mkdir(parents=True)
        target_root = tmp_path.joinpath(*_IDE_SUBPATH)
        target_root.mkdir(parents=True)

        # A relative symlink into the (empty) canonical store with a missing target.
        dead = target_root / "google-agents-cli-gone"
        rel = os.path.relpath(source_root / "google-agents-cli-gone", target_root)
        os.symlink(rel, dead)
        assert dead.is_symlink() and not dead.exists()

        link_skills_for_antigravity(home=tmp_path)

        assert not os.path.lexists(dead)

    def test_failed_link_returns_no_summary(self, tmp_path):
        """When linking is impossible, nothing is reported as linked."""
        (tmp_path / ".gemini").mkdir()
        _make_skill(_canonical(tmp_path), "google-agents-cli-eval")

        with (
            patch(
                "google.agents.cli.setup._antigravity.os.symlink",
                side_effect=OSError("denied"),
            ),
            patch(
                "google.agents.cli._runner.subprocess.run",
                side_effect=subprocess.CalledProcessError(1, "mklink"),
            ),
        ):
            result = link_skills_for_antigravity(home=tmp_path)

        assert result == []
        assert not (tmp_path.joinpath(*_IDE_SUBPATH) / "google-agents-cli-eval").exists()

    def test_does_not_clobber_real_directory(self, tmp_path):
        (tmp_path / ".gemini").mkdir()
        _make_skill(_canonical(tmp_path), "google-agents-cli-eval")
        # A real, user-managed directory already sits where we would link.
        existing = tmp_path.joinpath(*_IDE_SUBPATH) / "google-agents-cli-eval"
        existing.mkdir(parents=True)
        (existing / "user.txt").write_text("keep me")

        link_skills_for_antigravity(home=tmp_path)

        assert not existing.is_symlink()
        assert (existing / "user.txt").read_text() == "keep me"


class TestSetupTriggersLinking:
    """setup/update wire the linking into the global flow only."""

    def _mock_popen(self):
        from io import StringIO

        proc = MagicMock()
        proc.stdout = StringIO("Installed 6 skills to Claude Code\n")
        proc.stderr = MagicMock()
        proc.stderr.read.return_value = ""
        proc.wait.return_value = 0
        proc.returncode = 0
        return proc

    @patch("google.agents.cli.setup._antigravity.link_skills_for_antigravity")
    @patch("google.agents.cli._runner.subprocess.Popen")
    @patch("google.agents.cli._runner.subprocess.run")
    def test_global_setup_links(self, mock_run, mock_popen, mock_link):
        mock_run.return_value = MagicMock(returncode=0, stdout="ok\n", stderr="")
        mock_popen.return_value = self._mock_popen()
        mock_link.return_value = []
        result = CliRunner().invoke(main, ["setup", "--skip-auth"])
        assert result.exit_code == 0
        mock_link.assert_called_once()

    @patch("google.agents.cli.setup._antigravity.link_skills_for_antigravity")
    @patch("google.agents.cli._runner.subprocess.Popen")
    @patch("google.agents.cli._runner.subprocess.run")
    def test_workspace_setup_does_not_link(self, mock_run, mock_popen, mock_link):
        mock_run.return_value = MagicMock(returncode=0, stdout="ok\n", stderr="")
        mock_popen.return_value = self._mock_popen()
        result = CliRunner().invoke(main, ["setup", "--workspace", "--skip-auth"])
        assert result.exit_code == 0
        mock_link.assert_not_called()
