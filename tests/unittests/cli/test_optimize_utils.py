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

"""Tests for EvaluationDataset to ADK EvalSet conversion utilities."""

import click
import pytest

from google.agents.cli.eval.optimize_utils import _to_adk_evalset_dict


def test_to_adk_evalset_single_turn():
    dataset = {
        "eval_cases": [
            {
                "eval_case_id": "case1",
                "prompt": "Hello",
                "reference": {"response": {"parts": [{"text": "Hi"}]}},
            }
        ]
    }
    expected = {
        "eval_set_id": "set1",
        "eval_cases": [
            {
                "eval_id": "case1",
                "conversation": [
                    {
                        "user_content": {"parts": [{"text": "Hello"}]},
                        "final_response": {"parts": [{"text": "Hi"}]},
                    }
                ],
                "session_input": {"app_name": "app", "user_id": "eval_user", "state": {}},
            }
        ],
    }
    assert _to_adk_evalset_dict(dataset, "app", "set1") == expected


def test_to_adk_evalset_multi_turn():
    dataset = {
        "eval_cases": [
            {
                "eval_case_id": "multi",
                "conversation_history": [
                    {"role": "user", "content": {"parts": [{"text": "turn1"}]}},
                    {"role": "model", "content": {"parts": [{"text": "resp1"}]}},
                ],
                "prompt": {"parts": [{"text": "turn2"}]},
                "reference": {"response": {"parts": [{"text": "resp2"}]}},
            }
        ]
    }
    expected = {
        "eval_set_id": "set1",
        "eval_cases": [
            {
                "eval_id": "multi",
                "conversation": [
                    {
                        "user_content": {"parts": [{"text": "turn1"}]},
                        "final_response": {"parts": [{"text": "resp1"}]},
                    },
                    {
                        "user_content": {"parts": [{"text": "turn2"}]},
                        "final_response": {"parts": [{"text": "resp2"}]},
                    },
                ],
                "session_input": {"app_name": "app", "user_id": "eval_user", "state": {}},
            }
        ],
    }
    assert _to_adk_evalset_dict(dataset, "app", "set1") == expected


def test_to_adk_evalset_invalid_input():
    with pytest.raises(click.ClickException):
        _to_adk_evalset_dict([], "app", "set1")  # type: ignore

    with pytest.raises(click.ClickException):
        _to_adk_evalset_dict({"wrong_key": []}, "app", "set1")


def test_to_adk_evalset_ignored_sources_warning(caplog):
    dataset = {
        "eval_cases": [
            {
                "eval_case_id": "case1",
                "prompt": "Hello",
            }
        ],
        "gcs_source": "gs://bucket/path",
        "bigquery_source": "bq://project.dataset.table",
        "eval_dataset_df": "some_dataframe_representation",
    }
    with caplog.at_level("WARNING"):
        _to_adk_evalset_dict(dataset, "app", "set1")

    assert any(
        "Sources gcs_source, bigquery_source, eval_dataset_df are not supported for local optimization runs and will be ignored."
        in record.message
        for record in caplog.records
    )


def test_to_adk_evalset_empty_rubric_warning(caplog):
    dataset = {
        "eval_cases": [
            {
                "eval_case_id": "case1",
                "prompt": "Hello",
                "rubric_groups": {
                    "general_quality": {
                        "rubrics": [
                            {
                                "rubric_id": "empty_rubric",
                                "description": "",
                                "content": {},
                            }
                        ]
                    }
                },
            }
        ]
    }
    with caplog.at_level("WARNING"):
        _to_adk_evalset_dict(dataset, "app", "set1")

    assert any(
        "Empty rubric found in case 'case1' (rubric_group: 'general_quality'): rubric_id='empty_rubric' has no text property description."
        in record.message
        for record in caplog.records
    )


def test_to_adk_evalset_rubric_no_warning(caplog):
    dataset = {
        "eval_cases": [
            {
                "eval_case_id": "case1",
                "prompt": "Hello",
                "rubric_groups": {
                    "general_quality": {
                        "rubrics": [
                            {
                                "rubric_id": "valid_rubric",
                                "content": {
                                    "property": {
                                        "description": "Check final response quality"
                                    }
                                },
                            }
                        ]
                    }
                },
            }
        ]
    }
    with caplog.at_level("WARNING"):
        _to_adk_evalset_dict(dataset, "app", "set1")

    assert not any("Empty rubric found" in record.message for record in caplog.records)


def test_to_adk_evalset_user_scenario():
    dataset = {
        "eval_cases": [
            {
                "eval_case_id": "scenario1",
                "user_scenario": {
                    "starting_prompt": "Hello",
                    "conversation_plan": "Be friendly",
                },
            }
        ]
    }
    expected = {
        "eval_set_id": "set1",
        "eval_cases": [
            {
                "eval_id": "scenario1",
                "conversation": None,
                "conversation_scenario": {
                    "starting_prompt": "Hello",
                    "conversation_plan": "Be friendly",
                },
                "session_input": {"app_name": "app", "user_id": "eval_user", "state": {}},
            }
        ],
    }
    assert _to_adk_evalset_dict(dataset, "app", "set1") == expected


def test_to_adk_evalset_system_instruction():
    dataset = {
        "eval_cases": [
            {
                "eval_case_id": "system1",
                "system_instruction": {"parts": [{"text": "Be a cat"}]},
                "prompt": "Meow?",
            }
        ]
    }
    result = _to_adk_evalset_dict(dataset, "app", "set1")
    case = result["eval_cases"][0]
    assert case["session_input"]["state"]["system_instruction"] == {
        "parts": [{"text": "Be a cat"}]
    }


def test_to_adk_evalset_already_adk_format():
    adk_dataset = {
        "eval_set_id": "original_id",
        "name": "Original Name",
        "eval_cases": [
            {
                "eval_id": "case1",
                "conversation": [{"user_content": {"parts": [{"text": "Hello"}]}}],
                "session_input": {"app_name": "app", "user_id": "eval_user", "state": {}},
            }
        ],
    }
    # Should return as-is but with updated eval_set_id
    expected = {**adk_dataset, "eval_set_id": "new_set_id"}
    assert _to_adk_evalset_dict(adk_dataset, "app", "new_set_id") == expected


def test_to_adk_evalset_already_adk_format_scenario():
    adk_dataset = {
        "eval_set_id": "original_id",
        "eval_cases": [
            {
                "eval_id": "case1",
                "conversation_scenario": {"starting_prompt": "Hello"},
            }
        ],
    }
    expected = {**adk_dataset, "eval_set_id": "new_set_id"}
    assert _to_adk_evalset_dict(adk_dataset, "app", "new_set_id") == expected


def test_to_adk_evalset_already_adk_format_empty_cases():
    adk_dataset = {"eval_set_id": "original_id", "eval_cases": []}
    expected = {**adk_dataset, "eval_set_id": "new_set_id"}
    assert _to_adk_evalset_dict(adk_dataset, "app", "new_set_id") == expected


def test_to_adk_evalset_simplified_strings():
    dataset = {
        "eval_cases": [
            {
                "eval_case_id": "simplified",
                "conversation_history": [
                    {"role": "user", "content": "turn1"},
                    {"role": "model", "content": "resp1"},
                ],
                "prompt": "turn2",
                "reference": {"response": "resp2"},
            }
        ]
    }
    expected = {
        "eval_set_id": "set1",
        "eval_cases": [
            {
                "eval_id": "simplified",
                "conversation": [
                    {
                        "user_content": {"parts": [{"text": "turn1"}]},
                        "final_response": {"parts": [{"text": "resp1"}]},
                    },
                    {
                        "user_content": {"parts": [{"text": "turn2"}]},
                        "final_response": {"parts": [{"text": "resp2"}]},
                    },
                ],
                "session_input": {"app_name": "app", "user_id": "eval_user", "state": {}},
            }
        ],
    }
    assert _to_adk_evalset_dict(dataset, "app", "set1") == expected


def test_to_adk_evalset_reference_as_string():
    dataset = {
        "eval_cases": [
            {
                "eval_case_id": "case1",
                "prompt": "Hello",
                "reference": "Hi",
            }
        ]
    }
    expected = {
        "eval_set_id": "set1",
        "eval_cases": [
            {
                "eval_id": "case1",
                "conversation": [
                    {
                        "user_content": {"parts": [{"text": "Hello"}]},
                        "final_response": {"parts": [{"text": "Hi"}]},
                    }
                ],
                "session_input": {"app_name": "app", "user_id": "eval_user", "state": {}},
            }
        ],
    }
    assert _to_adk_evalset_dict(dataset, "app", "set1") == expected


def test_to_adk_evalset_direct_rubrics():
    dataset = {
        "eval_cases": [
            {
                "eval_case_id": "rubric_test",
                "prompt": "Hello",
                "rubrics": ["The response is helpful", "The response is polite"],
            }
        ]
    }
    expected = {
        "eval_set_id": "set1",
        "eval_cases": [
            {
                "eval_id": "rubric_test",
                "conversation": [{"user_content": {"parts": [{"text": "Hello"}]}}],
                "rubrics": [
                    {
                        "rubric_id": "rubric_0",
                        "rubric_content": {"text_property": "The response is helpful"},
                    },
                    {
                        "rubric_id": "rubric_1",
                        "rubric_content": {"text_property": "The response is polite"},
                    },
                ],
                "session_input": {"app_name": "app", "user_id": "eval_user", "state": {}},
            }
        ],
    }
    assert _to_adk_evalset_dict(dataset, "app", "set1") == expected


def test_to_adk_evalset_consecutive_user_messages():
    dataset = {
        "eval_cases": [
            {
                "eval_case_id": "consecutive_users",
                "conversation_history": [
                    {"role": "user", "content": "user_msg_1"},
                    {"role": "user", "content": "user_msg_2"},
                    {"role": "model", "content": "agent_msg"},
                ],
            }
        ]
    }
    expected = {
        "eval_set_id": "set1",
        "eval_cases": [
            {
                "eval_id": "consecutive_users",
                "conversation": [
                    {
                        "user_content": {
                            "parts": [{"text": "user_msg_1"}, {"text": "user_msg_2"}]
                        },
                        "final_response": {"parts": [{"text": "agent_msg"}]},
                    }
                ],
                "session_input": {"app_name": "app", "user_id": "eval_user", "state": {}},
            }
        ],
    }
    assert _to_adk_evalset_dict(dataset, "app", "set1") == expected


def test_to_adk_evalset_consecutive_agent_messages():
    dataset = {
        "eval_cases": [
            {
                "eval_case_id": "consecutive_agents",
                "conversation_history": [
                    {"role": "user", "content": "user_msg"},
                    {"role": "model", "content": "agent_msg_1"},
                    {"role": "model", "content": "agent_msg_2"},
                ],
            }
        ]
    }
    expected = {
        "eval_set_id": "set1",
        "eval_cases": [
            {
                "eval_id": "consecutive_agents",
                "conversation": [
                    {
                        "user_content": {"parts": [{"text": "user_msg"}]},
                        "final_response": {
                            "parts": [{"text": "agent_msg_1"}, {"text": "agent_msg_2"}]
                        },
                    }
                ],
                "session_input": {"app_name": "app", "user_id": "eval_user", "state": {}},
            }
        ],
    }
    assert _to_adk_evalset_dict(dataset, "app", "set1") == expected
