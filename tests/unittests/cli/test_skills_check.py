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

"""Tests for skills version drift detection."""

from pathlib import Path
from unittest.mock import patch

from google.agents.cli._skills_check import (
    _find_installed_skills,
    _parse_skill_version,
    _record_skills_check,
    _skills_check_is_due,
    check_skills_version,
)

_SKILL_MD_TEMPLATE = "---\nname: google-agents-cli-workflow\nmetadata:\n  version: {version}\n---\n# Body\n"


def _create_skill(fs, path: str, version: str) -> None:
    """Create a minimal SKILL.md in the fake filesystem."""
    fs.create_file(
        f"{path}/SKILL.md",
        contents=_SKILL_MD_TEMPLATE.format(version=version),
    )


class TestParseSkillVersion:
    """Tests for _parse_skill_version()."""

    def test_extracts_version(self, fs):
        _create_skill(fs, "/skills/test", "1.2.3")
        assert _parse_skill_version(Path("/skills/test/SKILL.md")) == "1.2.3"

    def test_returns_none_for_missing_file(self, fs):
        assert _parse_skill_version(Path("/missing/SKILL.md")) is None

    def test_returns_none_for_no_frontmatter(self, fs):
        fs.create_file("/skills/SKILL.md", contents="# Just a heading\n")
        assert _parse_skill_version(Path("/skills/SKILL.md")) is None

    def test_returns_none_for_corrupt_yaml(self, fs):
        fs.create_file("/skills/SKILL.md", contents="---\n: invalid: [unclosed\n---\n")
        assert _parse_skill_version(Path("/skills/SKILL.md")) is None

    def test_returns_none_for_missing_metadata_key(self, fs):
        fs.create_file("/skills/SKILL.md", contents="---\nname: test\n---\n# Body\n")
        assert _parse_skill_version(Path("/skills/SKILL.md")) is None


class TestFindInstalledSkills:
    """Tests for _find_installed_skills()."""

    def _home(self):
        return str(Path.home())

    def test_finds_all_acli_skills(self, fs):
        home = self._home()
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-workflow", "1.0.0")
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-deploy", "1.0.0")
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-eval", "1.2.0")
        assert _find_installed_skills() == {
            "google-agents-cli-deploy": "1.0.0",
            "google-agents-cli-eval": "1.2.0",
            "google-agents-cli-workflow": "1.0.0",
        }

    def test_ignores_non_acli_skills(self, fs):
        home = self._home()
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-workflow", "1.0.0")
        _create_skill(fs, f"{home}/.agents/skills/adk-cheatsheet", "2.0.0")
        assert _find_installed_skills() == {"google-agents-cli-workflow": "1.0.0"}

    def test_skips_unparseable_skills(self, fs):
        home = self._home()
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-workflow", "1.0.0")
        fs.create_file(
            f"{home}/.agents/skills/google-agents-cli-broken/SKILL.md",
            contents="no frontmatter",
        )
        assert _find_installed_skills() == {"google-agents-cli-workflow": "1.0.0"}

    def test_returns_empty_when_no_skills_dir(self, fs):
        with patch("subprocess.run", side_effect=FileNotFoundError):
            assert _find_installed_skills() == {}

    def test_npx_fallback_when_fast_path_empty(self, fs):
        """Falls back to npx skills list when ~/.agents/skills has no acli skills."""
        import json
        import subprocess

        home = self._home()
        # Create a non-acli skill so the dir exists but fast path yields nothing
        fs.create_dir(f"{home}/.agents/skills/other-skill")

        # Set up npx response pointing to skills in a custom location
        _create_skill(fs, "/custom/google-agents-cli-workflow", "2.0.0")
        npx_output = json.dumps(
            [
                {
                    "name": "google-agents-cli-workflow",
                    "path": "/custom/google-agents-cli-workflow",
                },
                {"name": "other-skill", "path": "/ignored"},
            ]
        )
        with (
            patch(
                "google.agents.cli._runner.subprocess.run",
                return_value=subprocess.CompletedProcess(
                    args=[],
                    returncode=0,
                    stdout=npx_output,
                    stderr="",
                ),
            ),
        ):
            result = _find_installed_skills()
        assert result == {"google-agents-cli-workflow": "2.0.0"}

    def test_npx_fallback_skipped_when_fast_path_has_results(self, fs):
        """Does NOT call npx when the fast path already found skills."""
        home = self._home()
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-workflow", "1.0.0")
        with patch("google.agents.cli._runner.subprocess.run") as mock_run:
            result = _find_installed_skills()
        mock_run.assert_not_called()
        assert result == {"google-agents-cli-workflow": "1.0.0"}

    def test_npx_fallback_skips_malformed_entry(self, fs):
        """A malformed npx entry is skipped without aborting the whole scan (b/517950033)."""
        import json
        import subprocess

        home = self._home()
        fs.create_dir(f"{home}/.agents/skills/other-skill")

        _create_skill(fs, "/custom/google-agents-cli-workflow", "2.0.0")
        # First acli entry is missing the "path" key; the second is well-formed.
        npx_output = json.dumps(
            [
                {"name": "google-agents-cli-deploy"},
                {
                    "name": "google-agents-cli-workflow",
                    "path": "/custom/google-agents-cli-workflow",
                },
            ]
        )
        with patch(
            "google.agents.cli._runner.subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=[], returncode=0, stdout=npx_output, stderr=""
            ),
        ):
            result = _find_installed_skills()
        assert result == {"google-agents-cli-workflow": "2.0.0"}


class TestSkillsCheckRateLimiting:
    """Tests for _skills_check_is_due() and _record_skills_check()."""

    _STAMP = Path.home() / ".agents" / ".acli_skills_check"

    def test_due_when_no_stamp(self, fs):
        assert _skills_check_is_due() is True

    def test_due_when_stamp_is_stale(self, fs):
        import time

        fs.create_file(str(self._STAMP), contents=str(time.time() - 25 * 3600))
        assert _skills_check_is_due() is True

    def test_not_due_when_stamp_is_recent(self, fs):
        import time

        fs.create_file(str(self._STAMP), contents=str(time.time() - 3600))
        assert _skills_check_is_due() is False

    def test_due_when_stamp_is_corrupt(self, fs):
        fs.create_file(str(self._STAMP), contents="not-a-number")
        assert _skills_check_is_due() is True

    def test_record_creates_stamp(self, fs):
        import time

        _record_skills_check()
        assert Path(self._STAMP).exists()
        recorded = float(Path(self._STAMP).read_text(encoding="utf-8").strip())
        assert abs(time.time() - recorded) < 5


class TestCheckSkillsVersion:
    """Tests for check_skills_version()."""

    def _force_check_due(self):
        """Return a context manager that makes the rate limiter always allow."""
        return patch(
            "google.agents.cli._skills_check._skills_check_is_due",
            return_value=True,
        )

    def _home(self):
        return str(Path.home())

    def test_all_matching_no_warning(self, fs, capsys):
        home = self._home()
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-workflow", "1.2.3")
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-deploy", "1.2.3")
        with (
            self._force_check_due(),
            patch("google.agents.cli.__version__", "1.2.3"),
        ):
            check_skills_version()
        assert "mismatch" not in capsys.readouterr().out

    def test_one_mismatched_warns(self, fs, capsys):
        home = self._home()
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-workflow", "1.2.3")
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-deploy", "1.0.0")
        with (
            self._force_check_due(),
            patch("google.agents.cli.__version__", "1.2.3"),
        ):
            check_skills_version()
        out = capsys.readouterr().out
        assert "mismatch" in out
        assert "google-agents-cli-deploy" in out
        assert "google-agents-cli-workflow" not in out
        assert "agents-cli update" in out

    def test_multiple_mismatched_lists_all(self, fs, capsys):
        home = self._home()
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-workflow", "1.0.0")
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-deploy", "1.1.0")
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-eval", "1.2.3")
        with (
            self._force_check_due(),
            patch("google.agents.cli.__version__", "1.2.3"),
        ):
            check_skills_version()
        out = capsys.readouterr().out
        assert "2 skill(s)" in out
        assert "google-agents-cli-workflow" in out
        assert "google-agents-cli-deploy" in out
        assert "google-agents-cli-eval" not in out

    def test_no_skills_installed_silent(self, fs, capsys):
        with self._force_check_due():
            check_skills_version()
        assert capsys.readouterr().out == ""

    def test_skipped_when_rate_limited(self, fs, capsys):
        home = self._home()
        _create_skill(fs, f"{home}/.agents/skills/google-agents-cli-workflow", "1.0.0")
        with (
            patch(
                "google.agents.cli._skills_check._skills_check_is_due",
                return_value=False,
            ),
            patch("google.agents.cli.__version__", "1.2.3"),
        ):
            check_skills_version()
        assert capsys.readouterr().out == ""
