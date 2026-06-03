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

import os

import pytest

from google.agents.cli._experiments import Experiment, resolve_experiment


@pytest.fixture(autouse=True)
def mock_registry(monkeypatch):
    monkeypatch.setattr(
        "google.agents.cli._experiments._REGISTRY",
        {
            "test_experiment": Experiment("test_experiment", bool, False),
            "test_string_experiment": Experiment(
                "test_string_experiment", str, "default"
            ),
            "test_float_experiment": Experiment("test_float_experiment", float, 0.0),
        },
    )


def test_resolve_experiment_default():
    # Ensure env var is not set
    if "AGENTS_CLI_EXPERIMENTS" in os.environ:
        del os.environ["AGENTS_CLI_EXPERIMENTS"]

    val = resolve_experiment("test_experiment")
    assert val is False


def test_resolve_experiment_override(monkeypatch):
    monkeypatch.setenv("AGENTS_CLI_EXPERIMENTS", '{"test_experiment": true}')

    val = resolve_experiment("test_experiment")
    assert val is True


def test_resolve_experiment_override_string(monkeypatch):
    monkeypatch.setenv("AGENTS_CLI_EXPERIMENTS", '{"test_string_experiment": "override"}')

    val = resolve_experiment("test_string_experiment")
    assert val == "override"


def test_resolve_experiment_override_float(monkeypatch):
    monkeypatch.setenv("AGENTS_CLI_EXPERIMENTS", '{"test_float_experiment": 1.5}')

    val = resolve_experiment("test_float_experiment")
    assert val == 1.5


def test_resolve_experiment_invalid_json(monkeypatch, caplog):
    monkeypatch.setenv("AGENTS_CLI_EXPERIMENTS", "invalid json")
    val = resolve_experiment("test_experiment")
    assert val is False


def test_resolve_experiment_uncastable_value(monkeypatch):
    """Valid JSON with a value that can't be cast falls through to the default."""
    monkeypatch.setenv("AGENTS_CLI_EXPERIMENTS", '{"test_float_experiment": "abc"}')
    val = resolve_experiment("test_float_experiment")
    assert val == 0.0


def test_resolve_experiment_unknown():
    with pytest.raises(ValueError, match="Unknown experiment: bogus"):
        resolve_experiment("bogus")


def test_resolve_experiment_not_in_override(monkeypatch):
    monkeypatch.setenv("AGENTS_CLI_EXPERIMENTS", '{"other_experiment": true}')
    val = resolve_experiment("test_experiment")
    assert val is False
