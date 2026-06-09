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

"""End-to-end contract tests for ``eval dataset synthesize`` output.

Exercises the real ``_synthesize_runner`` helpers and feeds the emitted
JSON through ``cmd_grade._load_traces_eval_cases`` and the SDK strict
loader to lock the synthesize -> grade contract end-to-end.
"""

from __future__ import annotations

import datetime
import uuid

import pytest

pytest.importorskip(
    "google.adk.evaluation.eval_case",
    reason="google-adk not installed; install with `pip install google-adk`",
)

import vertexai
from google.adk.evaluation.eval_case import (
    Invocation,
    InvocationEvent,
    InvocationEvents,
)
from google.genai.types import Content, FunctionCall, FunctionResponse, Part
from vertexai import types

from google.agents.cli.eval import _synthesize_runner
from google.agents.cli.eval.cmd_grade import _load_traces_eval_cases


def _make_invocation_text_only(prompt: str, response: str) -> Invocation:
    return Invocation(
        invocation_id="inv-1",
        user_content=Content(role="user", parts=[Part(text=prompt)]),
        final_response=Content(role="model", parts=[Part(text=response)]),
        creation_timestamp=datetime.datetime.now(tz=datetime.UTC).timestamp(),
    )


def _make_invocation_with_tool_call(
    prompt: str, tool_name: str, tool_args: dict, tool_result: str, response: str
) -> Invocation:
    fc_event = InvocationEvent(
        author="root_agent",
        content=Content(
            role="model",
            parts=[
                Part(
                    function_call=FunctionCall(
                        id="call-1", name=tool_name, args=tool_args
                    )
                )
            ],
        ),
    )
    fr_event = InvocationEvent(
        author="root_agent",
        content=Content(
            role="user",
            parts=[
                Part(
                    function_response=FunctionResponse(
                        id="call-1", name=tool_name, response={"result": tool_result}
                    )
                )
            ],
        ),
    )
    return Invocation(
        invocation_id="inv-2",
        user_content=Content(role="user", parts=[Part(text=prompt)]),
        final_response=Content(role="model", parts=[Part(text=response)]),
        intermediate_data=InvocationEvents(invocation_events=[fc_event, fr_event]),
        creation_timestamp=datetime.datetime.now(tz=datetime.UTC).timestamp(),
    )


def _build_synth_eval_case(invocations: list[Invocation]) -> types.EvalCase:
    turns = _synthesize_runner._invocations_to_turns(invocations)
    agent_data = types.evals.AgentData(
        turns=[types.evals.ConversationTurn(**t) for t in turns]
    )
    return types.EvalCase(
        eval_case_id=str(uuid.uuid4()),
        user_scenario=types.evals.UserScenario(
            starting_prompt="Test scenario starting prompt",
            conversation_plan="Test conversation plan",
        ),
        agent_data=agent_data,
    )


def _write_synth_dataset(path, eval_cases: list[types.EvalCase]) -> None:
    output_dataset = types.EvaluationDataset(eval_cases=eval_cases)
    path.write_text(
        output_dataset.model_dump_json(
            indent=2,
            exclude_none=True,
            by_alias=False,
        ),
        encoding="utf-8",
    )


def test_invocations_to_turns_round_trips_text_only(tmp_path):
    inv = _make_invocation_text_only("Hi", "Hello!")
    turns = _synthesize_runner._invocations_to_turns([inv])
    assert len(turns) == 1
    turn = types.evals.ConversationTurn(**turns[0])
    authors = [e.author for e in turn.events]
    assert authors == ["user", "agent"]


def test_invocations_to_turns_round_trips_with_tool_calls(tmp_path):
    inv = _make_invocation_with_tool_call(
        prompt="weather in SF?",
        tool_name="get_weather",
        tool_args={"location": "SF"},
        tool_result="60F",
        response="It's 60F in SF.",
    )
    turns = _synthesize_runner._invocations_to_turns([inv])
    turn = types.evals.ConversationTurn(**turns[0])
    authors = [e.author for e in turn.events]
    assert authors == ["user", "root_agent", "root_agent", "agent"]
    fr_event = turn.events[2]
    assert fr_event.content.role == "user"
    assert fr_event.content.parts[0].function_response.name == "get_weather"


def test_synth_dataset_round_trips_through_grade_loader(tmp_path):
    inv_simple = _make_invocation_text_only("Hi", "Hello!")
    inv_tool = _make_invocation_with_tool_call(
        prompt="weather?",
        tool_name="get_weather",
        tool_args={"location": "SF"},
        tool_result="60F",
        response="60F.",
    )
    case_a = _build_synth_eval_case([inv_simple])
    case_b = _build_synth_eval_case([inv_simple, inv_tool])

    synth_file = tmp_path / "synth.json"
    _write_synth_dataset(synth_file, [case_a, case_b])

    loaded_cases, file_count = _load_traces_eval_cases(str(synth_file))

    assert file_count == 1
    assert len(loaded_cases) == 2
    assert all(isinstance(c, types.EvalCase) for c in loaded_cases)
    assert loaded_cases[0].user_scenario is not None
    assert loaded_cases[0].user_scenario.starting_prompt == (
        "Test scenario starting prompt"
    )
    assert loaded_cases[1].agent_data is not None
    assert len(loaded_cases[1].agent_data.turns) == 2


def test_synth_dataset_round_trips_via_vertexai_model_validate(tmp_path):
    inv = _make_invocation_with_tool_call(
        prompt="hi", tool_name="t", tool_args={}, tool_result="ok", response="done"
    )
    case = _build_synth_eval_case([inv])
    synth_file = tmp_path / "synth.json"
    _write_synth_dataset(synth_file, [case])

    text = synth_file.read_text(encoding="utf-8")
    loaded = vertexai.types.EvaluationDataset.model_validate_json(text)
    assert len(loaded.eval_cases) == 1
    assert loaded.eval_cases[0].agent_data is not None


class _WorkflowAgentStub:
    """Workflow-style agent: ``name`` + ``sub_agents`` but no ``tools`` field,
    mirroring an ADK ``BaseAgent`` subclass.
    """

    def __init__(self, name, sub_agents=None, tools=None):
        self.name = name
        self.sub_agents = sub_agents or []
        if tools is not None:
            self.tools = tools


def test_ensure_eval_compatible_injects_tools_and_recurses():
    """Workflow agents have no ``tools``; the SDK's AgentConfig.from_agent
    iterates ``agent.tools`` unconditionally. The runner must inject it
    without clobbering real tools. See
    https://github.com/googleapis/python-aiplatform/issues/6865.
    """
    leaf_with_tools = _WorkflowAgentStub("leaf_a", tools=["real_tool"])
    leaf_without = _WorkflowAgentStub("leaf_b")
    root = _WorkflowAgentStub("root", sub_agents=[leaf_with_tools, leaf_without])

    _synthesize_runner._ensure_eval_compatible(root)

    assert root.tools == []
    assert leaf_without.tools == []
    assert leaf_with_tools.tools == ["real_tool"]


def test_synth_dataset_empty_eval_cases_round_trips(tmp_path):
    synth_file = tmp_path / "synth.json"
    _write_synth_dataset(synth_file, [])

    loaded = vertexai.types.EvaluationDataset.model_validate_json(
        synth_file.read_text(encoding="utf-8")
    )
    assert loaded.eval_cases is None or loaded.eval_cases == []
