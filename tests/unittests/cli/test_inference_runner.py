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

"""Tests for ``_inference_runner.main`` failure handling.

The runner is the subprocess invoked by ``agents-cli eval generate``. Its
contract (so downstream ``eval grade`` never sees a corrupt artifact):

  * all cases succeed   -> write artifact, exit 0
  * some cases succeed  -> write artifact with only the successes, exit 0
  * zero cases succeed  -> DO NOT write artifact, exit 1
"""

from __future__ import annotations

import json
import sys
import types as _stdlib_types
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from google.agents.cli.eval import _inference_runner


def _fake_partial_for_case(case: dict):
    """Build a fake SDK ``run_inference`` return value for one case.

    Mirrors what ``vertexai`` returns: an object with ``eval_dataset_df``
    whose first row's ``agent_data`` contains the user prompt + a single
    model response. ``_merge_partial_into_case`` will append the model
    event to the input case's last turn.
    """
    user_event = {
        "author": "user",
        "content": {"role": "user", "parts": [{"text": "hello"}]},
    }
    model_event = {
        "author": "root_agent",
        "content": {"role": "model", "parts": [{"text": "hi back"}]},
    }
    agent_data = {
        "agents": {"root_agent": {"agent_id": "root_agent", "agent_type": "LlmAgent"}},
        "turns": [
            {
                "turn_index": 0,
                "events": [user_event, model_event],
            }
        ],
    }
    df = pd.DataFrame([{"agent_data": agent_data}])
    fake = MagicMock()
    fake.eval_dataset_df = df
    return fake


@pytest.fixture
def fake_agent():
    """A minimal stand-in for an ADK root agent."""
    agent = MagicMock()
    agent.name = "root_agent"
    return agent


@pytest.fixture(autouse=True)
def patch_agent_loader(fake_agent):
    """Avoid touching the real ADK agent loader / Vertex SDK."""
    with patch.object(_inference_runner, "_load_fresh_agent", return_value=fake_agent):
        yield


class _FakeEvalCase:
    """Stand-in for ``vertexai.types.EvalCase``.

    The runner only uses ``EvalCase.model_validate(case_dict)`` and later
    ``case.model_dump(...)`` via ``EvaluationDataset.model_dump_json``.
    A trivial wrapper around a dict is sufficient.
    """

    def __init__(self, data):
        self._data = data

    @classmethod
    def model_validate(cls, data):
        return cls(dict(data))

    def model_dump(self, *args, **kwargs):
        return dict(self._data)


class _FakeEvaluationDataset:
    """Stand-in for ``vertexai.types.EvaluationDataset``.

    The runner constructs ``EvaluationDataset(eval_cases=[...])`` and
    later calls ``model_dump_json(indent=..., exclude_none=...)`` to
    serialise the final artifact.
    """

    def __init__(self, eval_cases):
        self.eval_cases = list(eval_cases)

    def model_dump_json(self, *, indent=None, exclude_none=False):
        del exclude_none
        payload = {
            "eval_cases": [
                c.model_dump() if hasattr(c, "model_dump") else c for c in self.eval_cases
            ]
        }
        return json.dumps(payload, indent=indent)


@pytest.fixture(autouse=True)
def patch_vertexai_client(monkeypatch):
    """Inject a fake ``vertexai`` module so the runner can be tested without
    the real Vertex SDK installed.

    Each test customises ``mock_client.evals.run_inference`` to control
    per-case success/failure.
    """
    mock_client = MagicMock()

    fake_vertexai = _stdlib_types.ModuleType("vertexai")
    fake_types = _stdlib_types.ModuleType("vertexai.types")
    fake_vertexai.Client = MagicMock(return_value=mock_client)  # ty: ignore[unresolved-attribute]
    fake_vertexai.types = fake_types  # ty: ignore[unresolved-attribute]
    fake_types.EvalCase = _FakeEvalCase  # ty: ignore[unresolved-attribute]
    fake_types.EvaluationDataset = _FakeEvaluationDataset  # ty: ignore[unresolved-attribute]

    monkeypatch.setitem(sys.modules, "vertexai", fake_vertexai)
    monkeypatch.setitem(sys.modules, "vertexai.types", fake_types)
    yield mock_client


_PROMPT_ONLY_CASE = {
    "prompt": {"role": "user", "parts": [{"text": "hello"}]},
}


def _write_dataset(tmp_path: Path, cases: list[dict]) -> Path:
    """Write an eval dataset with the given ``cases`` to a temp file."""
    dataset_path = tmp_path / "dataset.json"
    dataset_path.write_text(json.dumps({"eval_cases": cases}), encoding="utf-8")
    return dataset_path


def _argv(tmp_path: Path, dataset_path: Path) -> list[str]:
    """Build the argv expected by the runner."""
    agent_dir = tmp_path / "app"
    agent_dir.mkdir(exist_ok=True)
    output_path = tmp_path / "out" / "traces.json"
    return [str(agent_dir), str(dataset_path), str(output_path)]


class TestAllSuccess:
    def test_writes_artifact_and_returns_zero(
        self, tmp_path, capsys, patch_vertexai_client
    ):
        cases = [dict(_PROMPT_ONLY_CASE), dict(_PROMPT_ONLY_CASE)]
        dataset_path = _write_dataset(tmp_path, cases)
        argv = _argv(tmp_path, dataset_path)
        output_path = Path(argv[2])

        patch_vertexai_client.evals.run_inference.side_effect = lambda src, agent: (
            _fake_partial_for_case(src.eval_cases[0].model_dump())
        )

        exit_code = _inference_runner.main(argv)

        assert exit_code == 0
        assert output_path.exists()
        written = json.loads(output_path.read_text(encoding="utf-8"))
        assert len(written["eval_cases"]) == 2

        err = capsys.readouterr().err
        assert "Failed cases" not in err


class TestPartialFailure:
    def test_writes_only_successful_cases_and_returns_zero(
        self, tmp_path, capsys, patch_vertexai_client
    ):
        cases = [dict(_PROMPT_ONLY_CASE) for _ in range(3)]
        dataset_path = _write_dataset(tmp_path, cases)
        argv = _argv(tmp_path, dataset_path)
        output_path = Path(argv[2])

        call_count = {"n": 0}

        def fake_run_inference(src, agent):
            call_count["n"] += 1
            if call_count["n"] == 2:
                raise RuntimeError("404 Model Not Found")
            return _fake_partial_for_case(src.eval_cases[0].model_dump())

        patch_vertexai_client.evals.run_inference.side_effect = fake_run_inference

        exit_code = _inference_runner.main(argv)

        assert exit_code == 0
        assert output_path.exists(), "Partial-success path must still write an artifact."
        written = json.loads(output_path.read_text(encoding="utf-8"))
        assert len(written["eval_cases"]) == 2, (
            "Only the 2 successful cases should be in the artifact."
        )

        captured = capsys.readouterr()
        assert "Inference summary: 2/3 succeeded" in captured.err
        assert "case[1]" in captured.err
        assert "404 Model Not Found" in captured.err
        assert "Artifact contains only the 2 successful case(s)" in captured.err


class TestSilentFailure:
    """When ``run_inference`` returns without raising but produces no new
    agent events (e.g. ADK retried and swallowed errors), the runner must
    treat the case as a failure instead of writing a stub ``agent_data: {}``.
    """

    def _empty_partial(self):
        agent_data = {
            "agents": {"root_agent": {"agent_id": "root_agent"}},
            "turns": [
                {
                    "turn_index": 0,
                    "events": [
                        {
                            "author": "user",
                            "content": {
                                "role": "user",
                                "parts": [{"text": "hello"}],
                            },
                        }
                    ],
                }
            ],
        }
        df = pd.DataFrame([{"agent_data": agent_data}])
        fake = MagicMock()
        fake.eval_dataset_df = df
        return fake

    def test_all_silent_failures_writes_no_artifact_and_returns_one(
        self, tmp_path, capsys, patch_vertexai_client
    ):
        cases = [dict(_PROMPT_ONLY_CASE), dict(_PROMPT_ONLY_CASE)]
        dataset_path = _write_dataset(tmp_path, cases)
        argv = _argv(tmp_path, dataset_path)
        output_path = Path(argv[2])

        patch_vertexai_client.evals.run_inference.side_effect = lambda src, agent: (
            self._empty_partial()
        )

        exit_code = _inference_runner.main(argv)

        assert exit_code == 1
        assert not output_path.exists()

        err = capsys.readouterr().err
        assert "0/2 succeeded" in err
        assert "no agent events" in err

    def test_mixed_silent_and_explicit_failure(
        self, tmp_path, capsys, patch_vertexai_client
    ):
        """One case raises, one returns empty -- both should be reported and
        no artifact should be written (zero successes)."""
        cases = [dict(_PROMPT_ONLY_CASE), dict(_PROMPT_ONLY_CASE)]
        dataset_path = _write_dataset(tmp_path, cases)
        argv = _argv(tmp_path, dataset_path)
        output_path = Path(argv[2])

        call_count = {"n": 0}

        def fake_run_inference(src, agent):
            call_count["n"] += 1
            if call_count["n"] == 1:
                raise RuntimeError("boom")
            return self._empty_partial()

        patch_vertexai_client.evals.run_inference.side_effect = fake_run_inference

        exit_code = _inference_runner.main(argv)
        assert exit_code == 1
        assert not output_path.exists()
        err = capsys.readouterr().err
        assert "0/2 succeeded" in err
        assert "boom" in err
        assert "no agent events" in err


class TestAllFail:
    def test_does_not_write_artifact_and_returns_one(
        self, tmp_path, capsys, patch_vertexai_client
    ):
        cases = [dict(_PROMPT_ONLY_CASE), dict(_PROMPT_ONLY_CASE)]
        dataset_path = _write_dataset(tmp_path, cases)
        argv = _argv(tmp_path, dataset_path)
        output_path = Path(argv[2])

        patch_vertexai_client.evals.run_inference.side_effect = RuntimeError(
            "403 Permission Denied"
        )

        exit_code = _inference_runner.main(argv)

        assert exit_code == 1
        assert not output_path.exists(), (
            "All-fail path must NOT write any artifact; downstream "
            "`eval grade` relies on this invariant."
        )

        err = capsys.readouterr().err
        assert "0/2 succeeded" in err
        assert "case[0]" in err
        assert "case[1]" in err
        assert "403 Permission Denied" in err
        assert "No artifact written" in err


class TestErrorMessageQuality:
    def test_summary_includes_exception_type(
        self, tmp_path, capsys, patch_vertexai_client
    ):
        """Per-case errors should include the exception class for easier triage."""
        cases = [dict(_PROMPT_ONLY_CASE)]
        dataset_path = _write_dataset(tmp_path, cases)
        argv = _argv(tmp_path, dataset_path)

        class CustomBoom(Exception):
            pass

        patch_vertexai_client.evals.run_inference.side_effect = CustomBoom("nope")

        exit_code = _inference_runner.main(argv)

        assert exit_code == 1
        err = capsys.readouterr().err
        assert "CustomBoom" in err
        assert "nope" in err


class TestResponsesPopulation:
    """`_merge_partial_into_case` must populate ``responses`` from the final
    agent text so SDK metric handlers (LLMMetric and custom_function alike)
    can read ``instance.response`` without erroring on missing content.
    """

    def test_final_response_extracted_from_events(self):
        events = [
            {
                "author": "root_agent",
                "content": {
                    "role": "model",
                    "parts": [
                        {"function_call": {"name": "lookup", "args": {}}},
                    ],
                },
            },
            {
                "author": "root_agent",
                "content": {
                    "role": "model",
                    "parts": [{"text": "the weather is sunny"}],
                },
            },
        ]
        result = _inference_runner._final_response_content_from_events(events)
        assert result == {
            "role": "model",
            "parts": [{"text": "the weather is sunny"}],
        }

    def test_no_text_returns_none(self):
        events = [
            {
                "author": "root_agent",
                "content": {
                    "role": "model",
                    "parts": [{"function_call": {"name": "lookup", "args": {}}}],
                },
            },
        ]
        assert _inference_runner._final_response_content_from_events(events) is None

    def test_empty_events_returns_none(self):
        assert _inference_runner._final_response_content_from_events([]) is None

    def test_concatenates_multiple_text_parts_in_same_event(self):
        events = [
            {
                "author": "root_agent",
                "content": {
                    "role": "model",
                    "parts": [{"text": "hello "}, {"text": "world"}],
                },
            },
        ]
        result = _inference_runner._final_response_content_from_events(events)
        assert result == {"role": "model", "parts": [{"text": "hello world"}]}

    def test_merge_populates_responses(self):
        original_case = dict(_PROMPT_ONLY_CASE)
        partial = _fake_partial_for_case(original_case)
        merged = _inference_runner._merge_partial_into_case(original_case, partial)
        assert merged.get("responses") == [
            {"response": {"role": "model", "parts": [{"text": "hi back"}]}}
        ]

    def test_merge_skips_responses_when_no_text(self):
        original_case = dict(_PROMPT_ONLY_CASE)
        agent_data = {
            "agents": {"root_agent": {"agent_id": "root_agent"}},
            "turns": [
                {
                    "turn_index": 0,
                    "events": [
                        {
                            "author": "user",
                            "content": {"role": "user", "parts": [{"text": "hi"}]},
                        },
                        {
                            "author": "root_agent",
                            "content": {
                                "role": "model",
                                "parts": [{"function_call": {"name": "x", "args": {}}}],
                            },
                        },
                    ],
                }
            ],
        }
        df = pd.DataFrame([{"agent_data": agent_data}])
        partial = MagicMock()
        partial.eval_dataset_df = df
        merged = _inference_runner._merge_partial_into_case(original_case, partial)
        assert "responses" not in merged

    def test_merge_appends_to_existing_responses(self):
        original_case = {
            **_PROMPT_ONLY_CASE,
            "responses": [{"response": {"role": "model", "parts": [{"text": "prior"}]}}],
        }
        partial = _fake_partial_for_case(original_case)
        merged = _inference_runner._merge_partial_into_case(original_case, partial)
        assert merged["responses"] == [
            {"response": {"role": "model", "parts": [{"text": "prior"}]}},
            {"response": {"role": "model", "parts": [{"text": "hi back"}]}},
        ]


class _WorkflowAgentStub:
    """A workflow-style agent: has ``name`` and ``sub_agents`` but no
    ``tools`` field, mirroring an ADK ``BaseAgent`` subclass
    (``SequentialAgent``/``ParallelAgent``/``LoopAgent``).
    """

    def __init__(self, name, sub_agents=None, tools=None):
        self.name = name
        self.sub_agents = sub_agents or []
        if tools is not None:
            self.tools = tools


class TestWorkflowAgentToolsShim:
    """Workflow agents have no ``tools`` field, but the Vertex eval SDK's
    ``AgentConfig.from_agent`` iterates ``agent.tools`` unconditionally. The
    runner must inject an empty ``tools`` so inference doesn't AttributeError.
    See https://github.com/googleapis/python-aiplatform/issues/6865.
    """

    def test_ensure_eval_compatible_recurses_without_clobbering(self):
        leaf_with_tools = _WorkflowAgentStub("leaf_a", tools=["real_tool"])
        leaf_without = _WorkflowAgentStub("leaf_b")
        root = _WorkflowAgentStub("root", sub_agents=[leaf_with_tools, leaf_without])

        _inference_runner._ensure_eval_compatible(root)

        assert root.tools == []  # injected on the tool-less workflow root
        assert leaf_without.tools == []  # injected on the tool-less sub-agent
        assert leaf_with_tools.tools == ["real_tool"]  # real tools left untouched

    def test_agent_passed_to_run_inference_has_tools(
        self, tmp_path, monkeypatch, patch_vertexai_client
    ):
        root = _WorkflowAgentStub("root_agent", sub_agents=[_WorkflowAgentStub("leaf")])
        monkeypatch.setattr(_inference_runner, "_load_fresh_agent", lambda *a, **k: root)

        captured = {}

        def fake_run_inference(src, agent):
            captured["agent"] = agent
            return _fake_partial_for_case(src.eval_cases[0].model_dump())

        patch_vertexai_client.evals.run_inference.side_effect = fake_run_inference

        dataset_path = _write_dataset(tmp_path, [dict(_PROMPT_ONLY_CASE)])
        argv = _argv(tmp_path, dataset_path)

        exit_code = _inference_runner.main(argv)

        assert exit_code == 0
        assert captured["agent"].tools == []
        assert captured["agent"].sub_agents[0].tools == []


class TestArgvSnapshot:
    """Guard against accidental refactoring of the argv contract.

    ``cmd_generate`` invokes the runner with exactly three positional args
    in this order: agent_dir, dataset_path, output_path. The CLI
    integration test (test_generate.py::TestGenerateCommand) pins the
    *outer* contract; this one pins the runner's side of the same wire.
    """

    def test_reads_three_positional_args(
        self, tmp_path, patch_vertexai_client, monkeypatch
    ):
        cases = [dict(_PROMPT_ONLY_CASE)]
        dataset_path = _write_dataset(tmp_path, cases)
        argv = _argv(tmp_path, dataset_path)

        patch_vertexai_client.evals.run_inference.side_effect = lambda src, agent: (
            _fake_partial_for_case(src.eval_cases[0].model_dump())
        )

        # Sanity: when argv=None, the runner reads sys.argv[1:].
        monkeypatch.setattr(sys, "argv", ["_inference_runner.py", *argv])
        exit_code = _inference_runner.main()
        assert exit_code == 0
