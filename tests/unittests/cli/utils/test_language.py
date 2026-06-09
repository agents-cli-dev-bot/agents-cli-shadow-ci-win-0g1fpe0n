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

"""Tests for shared language utilities."""

import pathlib

import pytest

from google.agents.cli.scaffold.utils.language import (
    LANGUAGE_CONFIGS,
    find_agent_file,
    get_agent_file_hint,
    get_language_config,
    get_project_version,
    validate_agent_file,
)


class TestLanguageConfigs:
    """Tests for LANGUAGE_CONFIGS structure."""

    def test_all_configs_have_required_keys(self) -> None:
        """Test that all language configs have consistent structure."""
        required_keys = [
            "lock_file",
            "lock_command",
            "lock_command_name",
            "strip_dependencies",
            "display_name",
            "agent_file",
            "agent_variable",
            "agent_in_subdirectory",
        ]
        for lang, config in LANGUAGE_CONFIGS.items():
            for key in required_keys:
                assert key in config, f"Language '{lang}' missing key '{key}'"


class TestGetLanguageConfig:
    """Tests for get_language_config function."""

    def test_returns_python_config(self) -> None:
        """Test getting Python configuration."""
        config = get_language_config("python")
        assert config["display_name"] == "Python"

    def test_returns_go_config(self) -> None:
        """Test getting Go configuration."""
        config = get_language_config("go")
        assert config["display_name"] == "Go"

    def test_returns_java_config(self) -> None:
        """Test getting Java configuration."""
        config = get_language_config("java")
        assert config["display_name"] == "Java"

    def test_returns_python_for_unknown(self) -> None:
        """Test that unknown language falls back to Python config."""
        config = get_language_config("unknown")
        assert config["display_name"] == "Python"


class TestFindAgentFile:
    """Tests for find_agent_file function."""

    def test_find_python_agent_file(self, tmp_path: pathlib.Path) -> None:
        """Test finding agent.py in Python project."""
        agent_dir = tmp_path / "app"
        agent_dir.mkdir()
        (agent_dir / "agent.py").write_text("root_agent = Agent()")

        result = find_agent_file(tmp_path, "python", "app")

        assert result is not None
        assert result.name == "agent.py"
        assert result.exists()

    def test_find_go_agent_file(self, tmp_path: pathlib.Path) -> None:
        """Test finding agent.go in Go project."""
        agent_dir = tmp_path / "agent"
        agent_dir.mkdir()
        (agent_dir / "agent.go").write_text("var RootAgent Agent")

        result = find_agent_file(tmp_path, "go", "agent")

        assert result is not None
        assert result.name == "agent.go"
        assert result.exists()

    def test_find_java_agent_file_in_subdirectory(self, tmp_path: pathlib.Path) -> None:
        """Test finding Agent.java in Java package subdirectory."""
        # Create Java package structure
        java_dir = tmp_path / "src" / "main" / "java"
        package_dir = java_dir / "com" / "example" / "agent"
        package_dir.mkdir(parents=True)
        (package_dir / "Agent.java").write_text("public static Agent ROOT_AGENT;")

        result = find_agent_file(tmp_path, "java", "src/main/java")

        assert result is not None
        assert result.name == "Agent.java"
        assert result.exists()

    def test_find_yaml_agent_file(self, tmp_path: pathlib.Path) -> None:
        """Test finding root_agent.yaml takes precedence."""
        agent_dir = tmp_path / "app"
        agent_dir.mkdir()
        (agent_dir / "root_agent.yaml").write_text("name: my_agent")
        (agent_dir / "agent.py").write_text("root_agent = Agent()")

        result = find_agent_file(tmp_path, "python", "app")

        assert result is not None
        assert result.name == "root_agent.yaml"

    def test_find_agent_file_missing_directory(self, tmp_path: pathlib.Path) -> None:
        """Test that missing agent directory returns None."""
        result = find_agent_file(tmp_path, "python", "app")
        assert result is None

    def test_find_agent_file_missing_file(self, tmp_path: pathlib.Path) -> None:
        """Test that missing agent file returns None."""
        agent_dir = tmp_path / "app"
        agent_dir.mkdir()
        # Directory exists but no agent file

        result = find_agent_file(tmp_path, "python", "app")
        assert result is None


class TestValidateAgentFile:
    """Tests for validate_agent_file function."""

    def test_validate_python_agent_file_valid(self, tmp_path: pathlib.Path) -> None:
        """Test validating Python agent file with root_agent."""
        agent_file = tmp_path / "agent.py"
        agent_file.write_text("root_agent = MyAgent()")

        is_valid, error_msg = validate_agent_file(agent_file, "python")

        assert is_valid is True
        assert error_msg is None

    def test_validate_python_agent_file_invalid(self, tmp_path: pathlib.Path) -> None:
        """Test validating Python agent file without root_agent."""
        agent_file = tmp_path / "agent.py"
        agent_file.write_text("agent = MyAgent()")

        is_valid, error_msg = validate_agent_file(agent_file, "python")

        assert is_valid is False
        assert error_msg is not None
        assert "root_agent" in error_msg

    def test_validate_go_agent_file_valid(self, tmp_path: pathlib.Path) -> None:
        """Test validating Go agent file with RootAgent."""
        agent_file = tmp_path / "agent.go"
        agent_file.write_text("var RootAgent = NewAgent()")

        is_valid, error_msg = validate_agent_file(agent_file, "go")

        assert is_valid is True
        assert error_msg is None

    def test_validate_java_agent_file_valid(self, tmp_path: pathlib.Path) -> None:
        """Test validating Java agent file with ROOT_AGENT."""
        agent_file = tmp_path / "Agent.java"
        agent_file.write_text("public static final Agent ROOT_AGENT = new Agent();")

        is_valid, error_msg = validate_agent_file(agent_file, "java")

        assert is_valid is True
        assert error_msg is None

    def test_validate_java_agent_file_invalid(self, tmp_path: pathlib.Path) -> None:
        """Test validating Java agent file without ROOT_AGENT."""
        agent_file = tmp_path / "Agent.java"
        agent_file.write_text("public class Agent { }")

        is_valid, error_msg = validate_agent_file(agent_file, "java")

        assert is_valid is False
        assert error_msg is not None
        assert "ROOT_AGENT" in error_msg

    def test_validate_yaml_agent_file_always_valid(self, tmp_path: pathlib.Path) -> None:
        """Test that YAML config agents are always valid."""
        agent_file = tmp_path / "root_agent.yaml"
        agent_file.write_text("name: my_agent")

        is_valid, error_msg = validate_agent_file(agent_file, "python")

        assert is_valid is True
        assert error_msg is None


class TestGetAgentFileHint:
    """Tests for get_agent_file_hint function."""

    def test_hint_for_python_agent(self, tmp_path: pathlib.Path) -> None:
        """Test hint generation for Python agent.py."""
        (tmp_path / "agent.py").write_text("root_agent = Agent()")

        hint = get_agent_file_hint(tmp_path)

        assert hint == " (has agent.py)"

    def test_hint_for_go_agent(self, tmp_path: pathlib.Path) -> None:
        """Test hint generation for Go agent.go."""
        (tmp_path / "agent.go").write_text("var RootAgent Agent")

        hint = get_agent_file_hint(tmp_path)

        assert hint == " (has agent.go)"

    def test_hint_for_java_agent_in_subdirectory(self, tmp_path: pathlib.Path) -> None:
        """Test hint generation for Java Agent.java in subdirectory."""
        package_dir = tmp_path / "com" / "example"
        package_dir.mkdir(parents=True)
        (package_dir / "Agent.java").write_text("public class Agent {}")

        hint = get_agent_file_hint(tmp_path)

        assert hint == " (has Agent.java)"

    def test_hint_for_yaml_agent(self, tmp_path: pathlib.Path) -> None:
        """Test hint generation for YAML config agent."""
        (tmp_path / "root_agent.yaml").write_text("name: my_agent")

        hint = get_agent_file_hint(tmp_path)

        assert hint == " (has root_agent.yaml)"

    def test_hint_yaml_takes_precedence(self, tmp_path: pathlib.Path) -> None:
        """Test that YAML config takes precedence in hint."""
        (tmp_path / "root_agent.yaml").write_text("name: my_agent")
        (tmp_path / "agent.py").write_text("root_agent = Agent()")

        hint = get_agent_file_hint(tmp_path)

        assert hint == " (has root_agent.yaml)"

    def test_hint_for_empty_directory(self, tmp_path: pathlib.Path) -> None:
        """Test hint for directory without agent files."""
        hint = get_agent_file_hint(tmp_path)
        assert hint == ""

    def test_hint_for_non_directory(self, tmp_path: pathlib.Path) -> None:
        """Test hint for non-directory path returns empty."""
        file_path = tmp_path / "some_file.txt"
        file_path.write_text("content")

        hint = get_agent_file_hint(file_path)

        assert hint == ""


class TestGetProjectVersion:
    """Tests for get_project_version function."""

    def test_extracts_version_from_pep621_pyproject(self, tmp_path: pathlib.Path) -> None:
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text('[project]\nname = "test"\nversion = "1.2.3"\n')
        assert get_project_version(tmp_path) == "1.2.3"

    def test_returns_defaults_when_pyproject_missing(
        self, tmp_path: pathlib.Path
    ) -> None:
        assert get_project_version(tmp_path) == "0.0.0"
        assert get_project_version(tmp_path, "9.9.9") == "9.9.9"

    def test_returns_defaults_when_version_missing(self, tmp_path: pathlib.Path) -> None:
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text('[project]\nname = "test"\n')
        assert get_project_version(tmp_path) == "0.0.0"
        assert get_project_version(tmp_path, "7.7.7") == "7.7.7"

    def test_warning_names_pyproject_and_fallback(
        self, tmp_path: pathlib.Path, caplog
    ) -> None:
        with caplog.at_level("WARNING"):
            get_project_version(tmp_path, "3.2.1")
        assert "pyproject.toml" in caplog.text
        assert "3.2.1" in caplog.text


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
