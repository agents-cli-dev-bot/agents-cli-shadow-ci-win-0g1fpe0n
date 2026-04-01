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

"""Pydantic models for the simulator."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class GcpProjects(BaseModel):
    dev: str = "acli-test-dev"
    cicd: str | None = None
    stg: str | None = None
    prd: str | None = None


class Config(BaseModel):
    gcp_projects: GcpProjects = Field(default_factory=GcpProjects)
    target_model: str = "gemini-3-flash-preview"
    simulant_model: str = "claude-sonnet-4-6"
    vertex_project: str | None = None
    vertex_region: str = "europe-west1"
    max_turns: int = 100
    timeout_seconds: int = 3600


class Scenario(BaseModel):
    name: str
    goal: str
    considerations: list[str] = Field(default_factory=list)
    config: Config = Field(default_factory=Config)

    @classmethod
    def from_yaml(cls, path: Path) -> Scenario:
        with open(path, encoding="utf-8") as f:
            return cls.model_validate(yaml.safe_load(f))


class ConversationTurn(BaseModel):
    role: str  # "target" or "simulant"
    content: str
    turn_number: int
    elapsed_seconds: float
    events: list[dict[str, Any]] = Field(default_factory=list)


class ValidationCheck(BaseModel):
    name: str
    passed: bool
    detail: str = ""


class SimulationResult(BaseModel):
    scenario: str
    success: bool
    turns: list[ConversationTurn] = Field(default_factory=list)
    validations: list[ValidationCheck] = Field(default_factory=list)
    error: str | None = None
    total_seconds: float = 0.0
