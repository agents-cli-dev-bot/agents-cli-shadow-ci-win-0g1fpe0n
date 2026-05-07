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

import pathlib

import pytest

from google.agents.cli.scaffold.utils.template import (
    apply_prototype_deployment_cleanup,
    copy_flat_structure_agent_files,
    generate_java_package_vars,
    should_keep_single_project_terraform,
    validate_agent_directory_name,
)


class TestValidateAgentDirectoryName:
    """Tests for the validate_agent_directory_name function."""

    def test_valid_simple_name(self) -> None:
        """Test that simple valid names pass validation."""
        # Should not raise
        validate_agent_directory_name("app")
        validate_agent_directory_name("myagent")
        validate_agent_directory_name("agent123")

    def test_valid_name_with_underscores(self) -> None:
        """Test that names with underscores pass validation."""
        validate_agent_directory_name("my_agent")
        validate_agent_directory_name("my_cool_agent")
        validate_agent_directory_name("agent_v2")

    def test_dot_rejected_by_default(self) -> None:
        """Test that '.' is rejected without allow_dot flag."""
        with pytest.raises(ValueError, match="not valid"):
            validate_agent_directory_name(".")

    def test_dot_allowed_with_flag(self) -> None:
        """Test that '.' is allowed when allow_dot=True."""
        # Should not raise
        validate_agent_directory_name(".", allow_dot=True)

    def test_hyphenated_name_rejected(self) -> None:
        """Test that hyphenated names are rejected."""
        with pytest.raises(ValueError, match="hyphens"):
            validate_agent_directory_name("my-agent")

    def test_invalid_python_identifier_rejected(self) -> None:
        """Test that invalid Python identifiers are rejected."""
        with pytest.raises(ValueError, match="not a valid Python identifier"):
            validate_agent_directory_name("123agent")  # Starts with number

    def test_empty_string_rejected(self) -> None:
        """Test that empty string is rejected."""
        with pytest.raises(ValueError, match="not a valid Python identifier"):
            validate_agent_directory_name("")

    def test_special_characters_rejected(self) -> None:
        """Test that special characters are rejected."""
        with pytest.raises(ValueError, match="not a valid Python identifier"):
            validate_agent_directory_name("agent@home")

    def test_java_language_skips_python_validation(self) -> None:
        """Test that Java language skips Python identifier validation."""
        # These would fail for Python but should pass for Java
        validate_agent_directory_name("src/main/java", language="java")
        validate_agent_directory_name("my-agent", language="java")
        validate_agent_directory_name("123agent", language="java")

    def test_go_language_skips_python_validation(self) -> None:
        """Test that Go language skips Python identifier validation."""
        # These would fail for Python but should pass for Go
        validate_agent_directory_name("my-agent", language="go")
        validate_agent_directory_name("agent/pkg", language="go")

    def test_python_language_uses_python_validation(self) -> None:
        """Test that Python language uses Python identifier validation."""
        with pytest.raises(ValueError, match="not a valid Python identifier"):
            validate_agent_directory_name("123agent", language="python")
        with pytest.raises(ValueError, match="hyphens"):
            validate_agent_directory_name("my-agent", language="python")


class TestGenerateJavaPackageVars:
    """Tests for the generate_java_package_vars function."""

    def test_simple_project_name(self) -> None:
        """Test generation for simple project name."""
        result = generate_java_package_vars("myagent")
        assert result["java_package"] == "myagent"
        assert result["java_package_path"] == "myagent"

    def test_hyphenated_project_name(self) -> None:
        """Test that hyphens are removed (Java convention: no separators)."""
        result = generate_java_package_vars("my-agent")
        assert result["java_package"] == "myagent"
        assert result["java_package_path"] == "myagent"

    def test_dotted_project_name(self) -> None:
        """Test that dots are removed (Java convention: no separators)."""
        result = generate_java_package_vars("my.agent")
        assert result["java_package"] == "myagent"
        assert result["java_package_path"] == "myagent"

    def test_uppercase_project_name(self) -> None:
        """Test that uppercase is converted to lowercase."""
        result = generate_java_package_vars("MyAgent")
        assert result["java_package"] == "myagent"
        assert result["java_package_path"] == "myagent"

    def test_leading_digit_prefixed(self) -> None:
        """Test that leading digits get underscore prefix."""
        result = generate_java_package_vars("123agent")
        assert result["java_package"] == "_123agent"
        assert result["java_package_path"] == "_123agent"

    def test_mixed_separators(self) -> None:
        """Test project name with mixed hyphens and dots are removed."""
        result = generate_java_package_vars("my-cool.agent")
        assert result["java_package"] == "mycoolagent"
        assert result["java_package_path"] == "mycoolagent"


class TestCopyFlatStructureAgentFiles:
    """Tests for the copy_flat_structure_agent_files function."""

    def test_python_files_copied_to_agent_directory(self, tmp_path: pathlib.Path) -> None:
        """Test that Python files are copied to the agent directory."""
        # Setup source
        src = tmp_path / "src"
        src.mkdir()
        (src / "agent.py").write_text("root_agent = None")
        (src / "__init__.py").write_text("")
        (src / "utils.py").write_text("# utils")

        # Setup destination
        dst = tmp_path / "dst"
        dst.mkdir()

        copy_flat_structure_agent_files(src, dst, "myagent")

        # Verify Python files are in agent directory
        assert (dst / "myagent" / "agent.py").exists()
        assert (dst / "myagent" / "__init__.py").exists()
        assert (dst / "myagent" / "utils.py").exists()

    def test_non_python_files_copied_to_project_root(
        self, tmp_path: pathlib.Path
    ) -> None:
        """Test that non-Python files are copied to project root."""
        # Setup source
        src = tmp_path / "src"
        src.mkdir()
        (src / "agent.py").write_text("root_agent = None")
        (src / "config.yaml").write_text("key: value")
        (src / "data.json").write_text("{}")

        # Setup destination
        dst = tmp_path / "dst"
        dst.mkdir()

        copy_flat_structure_agent_files(src, dst, "myagent")

        # Verify non-Python files are in project root
        assert (dst / "config.yaml").exists()
        assert (dst / "data.json").exists()
        # Python file should be in agent directory
        assert (dst / "myagent" / "agent.py").exists()

    def test_subdirectories_copied_to_project_root(self, tmp_path: pathlib.Path) -> None:
        """Test that subdirectories are copied to project root."""
        # Setup source
        src = tmp_path / "src"
        src.mkdir()
        (src / "agent.py").write_text("root_agent = None")
        subdir = src / "resources"
        subdir.mkdir()
        (subdir / "data.txt").write_text("data")

        # Setup destination
        dst = tmp_path / "dst"
        dst.mkdir()

        copy_flat_structure_agent_files(src, dst, "myagent")

        # Verify subdirectory is in project root
        assert (dst / "resources").is_dir()
        assert (dst / "resources" / "data.txt").exists()

    def test_skipped_files_not_copied(self, tmp_path: pathlib.Path) -> None:
        """Test that pyproject.toml, README.md, etc. are not copied."""
        # Setup source
        src = tmp_path / "src"
        src.mkdir()
        (src / "agent.py").write_text("root_agent = None")
        (src / "pyproject.toml").write_text("[project]")
        (src / "README.md").write_text("# README")
        (src / "uv.lock").write_text("lock content")
        (src / ".gitignore").write_text("*.pyc")

        # Setup destination
        dst = tmp_path / "dst"
        dst.mkdir()

        copy_flat_structure_agent_files(src, dst, "myagent")

        # Verify skipped files are not copied
        assert not (dst / "pyproject.toml").exists()
        assert not (dst / "README.md").exists()
        assert not (dst / "uv.lock").exists()
        assert not (dst / ".gitignore").exists()
        # But agent.py should be copied
        assert (dst / "myagent" / "agent.py").exists()

    def test_pycache_not_copied(self, tmp_path: pathlib.Path) -> None:
        """Test that __pycache__ directories are not copied."""
        # Setup source
        src = tmp_path / "src"
        src.mkdir()
        (src / "agent.py").write_text("root_agent = None")
        pycache = src / "__pycache__"
        pycache.mkdir()
        (pycache / "agent.cpython-311.pyc").write_bytes(b"bytecode")

        # Setup destination
        dst = tmp_path / "dst"
        dst.mkdir()

        copy_flat_structure_agent_files(src, dst, "myagent")

        # Verify __pycache__ is not copied
        assert not (dst / "__pycache__").exists()
        assert not (dst / "myagent" / "__pycache__").exists()

    def test_hidden_files_not_copied(self, tmp_path: pathlib.Path) -> None:
        """Test that hidden files (starting with .) are not copied."""
        # Setup source
        src = tmp_path / "src"
        src.mkdir()
        (src / "agent.py").write_text("root_agent = None")
        (src / ".env").write_text("SECRET=value")
        (src / ".hidden_file").write_text("hidden")

        # Setup destination
        dst = tmp_path / "dst"
        dst.mkdir()

        copy_flat_structure_agent_files(src, dst, "myagent")

        # Verify hidden files are not copied
        assert not (dst / ".env").exists()
        assert not (dst / ".hidden_file").exists()

    def test_agent_directory_created_if_not_exists(self, tmp_path: pathlib.Path) -> None:
        """Test that agent directory is created if it doesn't exist."""
        # Setup source
        src = tmp_path / "src"
        src.mkdir()
        (src / "agent.py").write_text("root_agent = None")

        # Setup destination (empty)
        dst = tmp_path / "dst"
        dst.mkdir()

        copy_flat_structure_agent_files(src, dst, "new_agent")

        # Verify agent directory was created
        assert (dst / "new_agent").is_dir()
        assert (dst / "new_agent" / "agent.py").exists()


class TestShouldKeepSingleProjectTerraform:
    """Tests for the should_keep_single_project_terraform decision used during
    `agents-cli scaffold create` when `cicd_runner == "skip"`."""

    def test_no_deployment_target_no_datastore_drops_terraform(self) -> None:
        # `--prototype` with no deployment target: nothing to keep.
        assert (
            should_keep_single_project_terraform(
                deployment_target="none",
                datastore=None,
                include_data_ingestion=False,
            )
            is False
        )

    def test_no_deployment_target_with_search_datastore_keeps_terraform(self) -> None:
        # agentic_rag supports deployment_target="none" together with a datastore;
        # the datastore terraform must survive even without a deployment target.
        assert (
            should_keep_single_project_terraform(
                deployment_target="none",
                datastore="agent_platform_search",
                include_data_ingestion=True,
            )
            is True
        )
        assert (
            should_keep_single_project_terraform(
                deployment_target="none",
                datastore="agent_platform_vector_search",
                include_data_ingestion=True,
            )
            is True
        )

    def test_datastore_without_ingestion_drops_terraform(self) -> None:
        # The datastore carve-out only kicks in when data ingestion is enabled.
        assert (
            should_keep_single_project_terraform(
                deployment_target="none",
                datastore="agent_platform_search",
                include_data_ingestion=False,
            )
            is False
        )

    @pytest.mark.parametrize("deployment_target", ["agent_runtime", "cloud_run", "gke"])
    def test_real_deployment_target_keeps_terraform(self, deployment_target: str) -> None:
        # b/508193263: previously only `gke` was preserved. Now every real
        # deployment target keeps `single-project/` + `shared/` so users can
        # reach `telemetry.tf` and BigQuery schemas without running CI/CD.
        assert (
            should_keep_single_project_terraform(
                deployment_target=deployment_target,
                datastore=None,
                include_data_ingestion=False,
            )
            is True
        )


class TestApplyPrototypeDeploymentCleanup:
    """End-state tests for the prototype-mode `deployment/` cleanup invoked from
    `process_template`. Builds a fake `deployment/` tree on the filesystem and
    asserts on what survives after the cleanup runs."""

    def _make_deployment_tree(self, fs, root: str = "/p") -> pathlib.Path:
        """Set up a representative `deployment/` tree matching what scaffolding
        produces before the prototype cleanup runs."""
        fs.create_file(f"{root}/deployment/README.md", contents="docs")
        fs.create_file(f"{root}/deployment/cd/staging.yaml", contents="cd")
        fs.create_dir(f"{root}/deployment/k8s")
        fs.create_file(f"{root}/deployment/k8s/manifest.yaml", contents="k8s")
        fs.create_file(f"{root}/deployment/terraform/cicd/main.tf", contents="cicd")
        fs.create_file(
            f"{root}/deployment/terraform/single-project/main.tf",
            contents="single",
        )
        fs.create_file(
            f"{root}/deployment/terraform/shared/telemetry.tf", contents="shared"
        )
        fs.create_file(
            f"{root}/deployment/terraform/scripts/setup.sh", contents="scripts"
        )
        return pathlib.Path(f"{root}/deployment")

    def test_no_deployment_target_removes_whole_deployment_dir(self, fs) -> None:
        deployment_dir = self._make_deployment_tree(fs)

        apply_prototype_deployment_cleanup(
            deployment_dir=deployment_dir,
            deployment_target="none",
            datastore=None,
            include_data_ingestion=False,
        )

        assert not deployment_dir.exists()

    @pytest.mark.parametrize("deployment_target", ["agent_runtime", "cloud_run", "gke"])
    def test_real_deployment_target_preserves_single_project_drops_cicd(
        self, fs, deployment_target: str
    ) -> None:
        deployment_dir = self._make_deployment_tree(fs)

        apply_prototype_deployment_cleanup(
            deployment_dir=deployment_dir,
            deployment_target=deployment_target,
            datastore=None,
            include_data_ingestion=False,
        )

        # terraform/{single-project, shared, scripts} survive; cicd is dropped
        assert (deployment_dir / "terraform" / "single-project" / "main.tf").exists()
        assert (deployment_dir / "terraform" / "shared" / "telemetry.tf").exists()
        assert (deployment_dir / "terraform" / "scripts" / "setup.sh").exists()
        assert not (deployment_dir / "terraform" / "cicd").exists()
        # k8s/ survives at the deployment/ level; non-terraform/non-k8s siblings dropped
        assert (deployment_dir / "k8s" / "manifest.yaml").exists()
        assert not (deployment_dir / "cd").exists()
        assert not (deployment_dir / "README.md").exists()

    def test_search_datastore_with_no_target_preserves_terraform(self, fs) -> None:
        # agentic_rag with deployment_target="none" still needs the datastore terraform.
        deployment_dir = self._make_deployment_tree(fs)

        apply_prototype_deployment_cleanup(
            deployment_dir=deployment_dir,
            deployment_target="none",
            datastore="agent_platform_search",
            include_data_ingestion=True,
        )

        assert (deployment_dir / "terraform" / "single-project" / "main.tf").exists()
        assert (deployment_dir / "terraform" / "shared" / "telemetry.tf").exists()
        assert not (deployment_dir / "terraform" / "cicd").exists()

    def test_missing_deployment_dir_is_noop(self, fs) -> None:
        # Some scaffold paths never produce deployment/ at all; cleanup must not crash.
        apply_prototype_deployment_cleanup(
            deployment_dir=pathlib.Path("/nonexistent/deployment"),
            deployment_target="cloud_run",
            datastore=None,
            include_data_ingestion=False,
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
