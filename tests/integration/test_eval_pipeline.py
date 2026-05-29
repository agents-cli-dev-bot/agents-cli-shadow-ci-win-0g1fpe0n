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

"""End-to-end integration test for the `agents-cli eval` pipeline.

Covers the deterministic stages of the Quality Flywheel against a real
scaffolded ADK project hitting real Vertex models:

    eval generate   -> populated traces
    eval grade      -> graded results (JSON + sibling HTML)
    eval analyze    -> failure-cluster report (JSON and HTML formats)
    eval compare    -> diff between two graded results

All stages are exercised by a single test function so the expensive
``generate`` + ``grade`` Vertex calls happen once each. Each stage's
assertions are grouped in a clearly-labelled block; a failure pinpoints
the stage that broke.
"""

from __future__ import annotations

import json
import os
import pathlib
from collections.abc import Iterator
from datetime import datetime

import google.auth
import pytest
from rich.console import Console

from tests.integration.utils import run_command

# Mirror the auth/env defaults used by tests/integration/test_pipeline_parity.py.
try:
    _, _project_id = google.auth.default()
    if _project_id:
        os.environ.setdefault("GOOGLE_CLOUD_PROJECT", _project_id)
    os.environ.setdefault("GOOGLE_CLOUD_LOCATION", "global")
    os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "True")
except Exception:
    pass

console = Console()

_CMD_PREFIX = ["python", "-m", "google.agents.cli.main"]
_TARGET_DIR = "target"

_AGENT = "adk"
_DEPLOYMENT_TARGET = "cloud_run"
_REGION = "europe-west4"

# Versioned form (``_v1``) is the actual key stored in the EvaluationResult
# JSON by ``eval grade``; ``eval analyze`` looks it up by exact name.
_METRIC = "multi_turn_task_success_v1"

_TRACES_SUBDIR = pathlib.Path("artifacts") / "traces"
_GRADE_RESULTS_SUBDIR = pathlib.Path("artifacts") / "grade_results"


@pytest.fixture(scope="module")
def project_path() -> Iterator[pathlib.Path]:
    """Scaffold an ADK project once for the whole module."""
    timestamp = datetime.now().strftime("%H%M%S")
    project_name = f"eval-pipeline-{timestamp}"
    project_dir = pathlib.Path(_TARGET_DIR) / project_name

    os.makedirs(_TARGET_DIR, exist_ok=True)

    run_command(
        [
            *_CMD_PREFIX,
            "create",
            project_name,
            "--agent",
            _AGENT,
            "--deployment-target",
            _DEPLOYMENT_TARGET,
            "--region",
            _REGION,
            "--auto-approve",
            "--skip-checks",
        ],
        pathlib.Path(_TARGET_DIR),
        "Scaffolding eval-pipeline test project",
    )

    run_command(
        [*_CMD_PREFIX, "install"],
        project_dir,
        "Installing project dependencies",
        stream_output=False,
    )

    seed_dataset = project_dir / "tests" / "eval" / "datasets" / "basic-dataset.json"
    assert seed_dataset.exists(), (
        f"Scaffolded project is missing the expected seed dataset at {seed_dataset}."
    )

    yield project_dir


def _latest_file(directory: pathlib.Path, *, suffix: str = ".json") -> pathlib.Path:
    """Return the most recently modified file with *suffix* under *directory*."""
    assert directory.exists(), f"Expected directory not found: {directory}"
    candidates = sorted(
        (p for p in directory.iterdir() if p.is_file() and p.suffix == suffix),
        key=lambda p: p.stat().st_mtime,
    )
    assert candidates, f"No '*{suffix}' files found under {directory}"
    return candidates[-1]


def _assert_valid_html(html_file: pathlib.Path) -> None:
    """Assert *html_file* exists and contains an HTML document."""
    assert html_file.exists(), f"Expected HTML file not found: {html_file}"
    content = html_file.read_text(encoding="utf-8")
    assert content.strip(), f"HTML file is empty: {html_file}"
    # Accept either a full doctype or just an <html> element. Both eval HTML
    # producers (grade + analyze) embed full documents today, but the
    # assertion stays permissive so harmless wrapper changes don't break it.
    lowered = content.lower()
    assert "<html" in lowered or "<!doctype html" in lowered, (
        f"HTML file does not look like an HTML document:\n"
        f"  file: {html_file}\n"
        f"  first 200 chars: {content[:200]!r}"
    )


def test_eval_pipeline(project_path: pathlib.Path) -> None:
    """Run generate -> grade -> analyze -> compare end-to-end.

    Consolidated into a single test function so the expensive Vertex
    calls (``generate`` + ``grade``) happen once. Each stage's
    assertions are grouped below; a failure message identifies the
    stage that broke.
    """
    # ------------------------------------------------------------------ #
    # Stage 1: generate -> populated traces                              #
    # ------------------------------------------------------------------ #
    run_command(
        [*_CMD_PREFIX, "eval", "generate"],
        project_path,
        "Running `agents-cli eval generate`",
    )
    traces_dir = (project_path / _TRACES_SUBDIR).resolve()
    traces_file = _latest_file(traces_dir)

    traces_data = json.loads(traces_file.read_text(encoding="utf-8"))
    assert "eval_cases" in traces_data, (
        f"[generate] traces file is missing the 'eval_cases' key:\n"
        f"  file: {traces_file}\n"
        f"  keys: {list(traces_data)}"
    )
    assert traces_data["eval_cases"], (
        f"[generate] traces file has an empty 'eval_cases' list:\n  file: {traces_file}"
    )
    first_case = traces_data["eval_cases"][0]
    assert "agent_data" in first_case, (
        f"[generate] case is missing populated 'agent_data':\n"
        f"  file: {traces_file}\n"
        f"  case keys: {list(first_case)}"
    )

    # ------------------------------------------------------------------ #
    # Stage 2: grade -> JSON results + sibling HTML report               #
    # ------------------------------------------------------------------ #
    run_command(
        [*_CMD_PREFIX, "eval", "grade", "--metrics", _METRIC],
        project_path,
        "Running `agents-cli eval grade`",
    )
    grade_dir = (project_path / _GRADE_RESULTS_SUBDIR).resolve()
    grade_file = _latest_file(grade_dir)

    grade_text = grade_file.read_text(encoding="utf-8")
    grade_data = json.loads(grade_text)
    assert isinstance(grade_data, dict) and grade_data, (
        f"[grade] result is empty or not a JSON object:\n  file: {grade_file}"
    )
    assert _METRIC in grade_text, (
        f"[grade] result does not mention the requested metric '{_METRIC}':\n"
        f"  file: {grade_file}"
    )

    # Grade always writes ``results_<ts>.json`` and ``results_<ts>.html``
    # side by side (see save_evaluation_artifacts in eval_utils.py).
    _assert_valid_html(grade_file.with_suffix(".html"))

    # ------------------------------------------------------------------ #
    # Stage 3: analyze -> JSON failure-cluster report                    #
    # ------------------------------------------------------------------ #
    analyze_json = (project_path / "artifacts" / "analyze_result.json").resolve()
    run_command(
        [
            *_CMD_PREFIX,
            "eval",
            "analyze",
            "--eval-result",
            str(grade_file),
            "--metric",
            _METRIC,
            "--output",
            str(analyze_json),
            "--output-format",
            "json",
        ],
        project_path,
        "Running `agents-cli eval analyze` (json)",
    )
    assert analyze_json.exists(), (
        f"[analyze json] did not produce the expected output file: {analyze_json}"
    )
    analyze_data = json.loads(analyze_json.read_text(encoding="utf-8"))
    assert analyze_data is not None, "[analyze json] wrote an empty/null JSON payload."

    # ------------------------------------------------------------------ #
    # Stage 4: analyze -> HTML failure-cluster report                    #
    # ------------------------------------------------------------------ #
    analyze_html = (project_path / "artifacts" / "analyze_result.html").resolve()
    run_command(
        [
            *_CMD_PREFIX,
            "eval",
            "analyze",
            "--eval-result",
            str(grade_file),
            "--metric",
            _METRIC,
            "--output",
            str(analyze_html),
            "--output-format",
            "html",
        ],
        project_path,
        "Running `agents-cli eval analyze` (html)",
    )
    _assert_valid_html(analyze_html)

    # ------------------------------------------------------------------ #
    # Stage 5: compare -> diff baseline vs synthetic mutated candidate   #
    #                                                                    #
    # Mutating one existing top-level value and adding a new top-level   #
    # key gives deterministic, known changes (and one known non-change)  #
    # so the assertions exercise the diff logic rather than relying on   #
    # LLM nondeterminism between two real grade runs.                    #
    # ------------------------------------------------------------------ #
    mutated_key = next(
        (k for k, v in grade_data.items() if not isinstance(v, dict)),
        None,
    )
    assert mutated_key is not None, (
        f"[compare] baseline has no top-level scalar key to mutate:\n"
        f"  keys: {list(grade_data)}"
    )
    added_key = "__test_only_added_key__"
    assert added_key not in grade_data

    candidate_data = dict(grade_data)
    candidate_data[mutated_key] = "__test_only_mutated_value__"
    candidate_data[added_key] = "__test_only_added_value__"

    candidate_grade = grade_file.with_name("candidate.json")
    candidate_grade.write_text(json.dumps(candidate_data), encoding="utf-8")

    # 5a) Real diff: baseline vs mutated candidate.
    result = run_command(
        [*_CMD_PREFIX, "eval", "compare", str(grade_file), str(candidate_grade)],
        project_path,
        "Running `agents-cli eval compare` (mutated)",
        capture=True,
    )
    try:
        diff = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"[compare] stdout is not valid JSON:\n"
            f"  stdout: {result.stdout!r}\n"
            f"  stderr: {result.stderr!r}"
        ) from exc

    differences = diff.get("differences", {})
    changed_keys = diff.get("changed_keys", [])
    unchanged_keys = diff.get("unchanged_keys", [])

    # Mutated key: reported with the right baseline/candidate values.
    assert mutated_key in changed_keys, (
        f"[compare] mutated key '{mutated_key}' missing from changed_keys:\n"
        f"  changed_keys: {changed_keys}"
    )
    mutated_entry = differences[mutated_key]
    assert mutated_entry["baseline"] == grade_data[mutated_key], mutated_entry
    assert mutated_entry["candidate"] == "__test_only_mutated_value__", mutated_entry

    # Added key: baseline is null, candidate is the sentinel.
    assert added_key in changed_keys, (
        f"[compare] added key '{added_key}' missing from changed_keys:\n"
        f"  changed_keys: {changed_keys}"
    )
    added_entry = differences[added_key]
    assert added_entry["baseline"] is None, added_entry
    assert added_entry["candidate"] == "__test_only_added_value__", added_entry

    # At least one untouched top-level key should land in unchanged_keys.
    untouched = [k for k in grade_data if k != mutated_key and k not in changed_keys]
    assert untouched, (
        f"[compare] expected at least one untouched top-level key, but every "
        f"baseline key was reported as changed:\n  changed_keys: {changed_keys}"
    )
    assert any(k in unchanged_keys for k in untouched), (
        f"[compare] none of the untouched baseline keys appear in unchanged_keys:\n"
        f"  untouched: {untouched}\n"
        f"  unchanged_keys: {unchanged_keys}"
    )

    # 5b) No-op diff: baseline vs itself produces no differences.
    self_result = run_command(
        [*_CMD_PREFIX, "eval", "compare", str(grade_file), str(grade_file)],
        project_path,
        "Running `agents-cli eval compare` (self)",
        capture=True,
    )
    self_diff = json.loads(self_result.stdout)
    assert self_diff.get("differences") == {}, (
        f"[compare self] produced unexpected differences:\n"
        f"  differences: {self_diff.get('differences')}"
    )
    assert self_diff.get("changed_keys") == [], (
        f"[compare self] produced unexpected changed_keys:\n"
        f"  changed_keys: {self_diff.get('changed_keys')}"
    )
