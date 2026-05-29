# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tests for ``google.agents.cli.eval._paths``."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from google.agents.cli.eval import _paths


class TestConstants:
    def test_canonical_constant_values(self):
        assert _paths.ARTIFACTS_DIR == "artifacts"
        assert _paths.TRACES_SUBDIR == "traces"
        assert _paths.GRADE_RESULTS_SUBDIR == "grade_results"
        assert _paths.TRACES_FILE_PREFIX == "traces"
        assert _paths.DEFAULT_INPUT_DATASET == "tests/eval/datasets/basic-dataset.json"


class TestTimestamp:
    def test_timestamp_format(self):
        ts = _paths.timestamp()
        assert re.fullmatch(r"\d{8}_\d{6}", ts), f"unexpected timestamp: {ts!r}"


class TestTimestampedArtifactPath:
    def test_creates_dir_and_returns_expected_path(self, fs):
        out = _paths.timestamped_artifact_path(Path("/proj/out"), "analysis")

        assert out.parent == Path("/proj/out")
        assert out.parent.is_dir()
        assert out.name.startswith("analysis_")
        assert out.suffix == ".json"

    def test_custom_extension(self, fs):
        out = _paths.timestamped_artifact_path(Path("/proj/out"), "analysis", "html")

        assert out.suffix == ".html"
        assert out.name.startswith("analysis_")

    def test_relative_directory(self, fs, monkeypatch):
        fs.create_dir("/cwd")
        monkeypatch.chdir("/cwd")
        out = _paths.timestamped_artifact_path(Path("artifacts"), "analysis")

        assert out.parent == Path("artifacts")
        assert Path("/cwd/artifacts").is_dir()


class TestDefaultTracesPath:
    def test_creates_dir_and_returns_expected_path(self, fs):
        fs.create_dir("/proj")
        out = _paths.default_traces_path(Path("/proj"))

        assert out.parent == Path("/proj/artifacts/traces")
        assert out.parent.is_dir()
        assert out.name.startswith("traces_")
        assert out.suffix == ".json"

    def test_idempotent_when_dir_exists(self, fs):
        fs.create_dir("/proj/artifacts/traces")
        out = _paths.default_traces_path(Path("/proj"))
        assert out.parent.is_dir()


class TestResolveOutputPath:
    def _default_dir(self) -> Path:
        return Path("/proj/artifacts/traces")

    def test_none_returns_default_and_creates_dir(self, fs):
        out = _paths.resolve_output_path(
            Path("/proj"), None, default_dir=self._default_dir(), prefix="traces"
        )

        assert out.parent == Path("/proj/artifacts/traces")
        assert out.parent.is_dir()
        assert out.name.startswith("traces_")
        assert out.suffix == ".json"

    def test_existing_directory_writes_inside(self, fs):
        fs.create_dir("/proj/custom_dir")
        out = _paths.resolve_output_path(
            Path("/proj"),
            "/proj/custom_dir",
            default_dir=self._default_dir(),
            prefix="traces",
        )

        assert out.parent == Path("/proj/custom_dir")
        assert out.name.startswith("traces_")
        assert out.suffix == ".json"

    def test_explicit_file_path_used_verbatim(self, fs):
        fs.create_dir("/proj")
        out = _paths.resolve_output_path(
            Path("/proj"),
            "/tmp/out.json",
            default_dir=self._default_dir(),
            prefix="traces",
        )

        assert out == Path("/tmp/out.json")

    def test_relative_path_anchored_at_project_root(self, fs):
        fs.create_dir("/proj")
        out = _paths.resolve_output_path(
            Path("/proj"),
            "subdir/out.json",
            default_dir=self._default_dir(),
            prefix="traces",
        )

        assert out == Path("/proj/subdir/out.json")

    def test_custom_extension_applied_to_default_and_dir(self, fs):
        fs.create_dir("/proj/custom_dir")
        default_out = _paths.resolve_output_path(
            Path("/proj"),
            None,
            default_dir=self._default_dir(),
            prefix="analysis",
            ext="html",
        )
        dir_out = _paths.resolve_output_path(
            Path("/proj"),
            "/proj/custom_dir",
            default_dir=self._default_dir(),
            prefix="analysis",
            ext="html",
        )

        assert default_out.suffix == ".html"
        assert dir_out.suffix == ".html"

    @pytest.mark.parametrize("sep", ["/", os.sep])
    def test_trailing_separator_on_nonexistent_path_auto_creates(self, fs, sep):
        fs.create_dir("/proj")
        out = _paths.resolve_output_path(
            Path("/proj"),
            f"custom_traces{sep}",
            default_dir=self._default_dir(),
            prefix="traces",
        )
        assert out.parent == Path("/proj/custom_traces")
        assert out.parent.is_dir()
        assert out.name.startswith("traces_")
        assert out.suffix == ".json"

    @pytest.mark.parametrize("sep", ["/", os.sep])
    def test_trailing_separator_on_existing_dir_succeeds(self, fs, sep):
        fs.create_dir("/proj/custom_traces")
        out = _paths.resolve_output_path(
            Path("/proj"),
            f"custom_traces{sep}",
            default_dir=self._default_dir(),
            prefix="traces",
        )
        assert out.parent == Path("/proj/custom_traces")
        assert out.name.startswith("traces_")
        assert out.suffix == ".json"

    def test_no_trailing_separator_treats_as_file(self, fs):
        fs.create_dir("/proj")
        out = _paths.resolve_output_path(
            Path("/proj"),
            "custom_traces",
            default_dir=self._default_dir(),
            prefix="traces",
        )
        assert out == Path("/proj/custom_traces")


class TestDefaultTracesDir:
    def test_returns_expected_path_without_creating(self, fs):
        fs.create_dir("/proj")
        out = _paths.default_traces_dir(Path("/proj"))

        assert out == Path("/proj/artifacts/traces")
        assert not out.exists(), "default_traces_dir must not create the dir"


class TestDefaultGradeResultsDir:
    def test_returns_expected_path_without_creating(self, fs):
        fs.create_dir("/proj")
        out = _paths.default_grade_results_dir(Path("/proj"))

        assert out == Path("/proj/artifacts/grade_results")
        assert not out.exists(), "default_grade_results_dir must not create the dir"
