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

"""Tests for LazyGroup and short_help parity with the real commands."""

import importlib

import click
from click.testing import CliRunner

from google.agents.cli._click import LazyGroup


def _make_group() -> LazyGroup:
    @click.group(cls=LazyGroup)
    def grp():
        """Test group."""

    return grp


class TestLazyGroupMechanics:
    def test_add_lazy_command_registers_name(self):
        grp = _make_group()
        grp.add_lazy_command(
            "lazy", "google.agents.cli.info.cmd_info:cmd_info", "Lazy stub"
        )
        ctx = click.Context(grp)
        assert "lazy" in grp.list_commands(ctx)

    def test_lazy_command_not_loaded_until_get(self):
        grp = _make_group()
        grp.add_lazy_command(
            "lazy", "google.agents.cli.info.cmd_info:cmd_info", "Lazy stub"
        )
        assert "lazy" not in grp.commands

        ctx = click.Context(grp)
        cmd = grp.get_command(ctx, "lazy")
        assert cmd is not None
        assert "lazy" in grp.commands  # cached after first access

    def test_format_commands_uses_cached_short_help_without_loading(self):
        grp = _make_group()
        grp.add_lazy_command(
            "lazy", "google.agents.cli.info.cmd_info:cmd_info", "Custom short help"
        )

        @grp.command("eager")
        def _eager():
            """Eager command."""

        runner = CliRunner()
        result = runner.invoke(grp, ["--help"])
        assert result.exit_code == 0
        assert "Custom short help" in result.output
        assert "Eager command." in result.output
        assert "lazy" not in grp.commands  # still not loaded

    def test_lazy_command_help_loads_and_dispatches(self):
        grp = _make_group()
        grp.add_lazy_command(
            "info", "google.agents.cli.info.cmd_info:cmd_info", "Show info"
        )
        runner = CliRunner()
        result = runner.invoke(grp, ["info", "--help"])
        assert result.exit_code == 0
        assert "Show project configuration" in result.output

    def test_lazy_command_source_path_is_patched(self):
        # patch_source_in_help should run on the real command after lazy load,
        # so its --help epilog includes the source file path.
        grp = _make_group()
        grp.add_lazy_command(
            "info", "google.agents.cli.info.cmd_info:cmd_info", "Show info"
        )
        runner = CliRunner()
        result = runner.invoke(grp, ["info", "--help"])
        assert "Source:" in result.output
        assert "cmd_info.py" in result.output

    def test_source_patched_once_when_command_shared_between_parents(self):
        # `create` is registered as lazy under both `main` (alias) and
        # `scaffold_group`. Loading it via both paths in the same process
        # must not wrap format_epilog twice (would render two `Source:` lines).
        from google.agents.cli.main import main

        runner = CliRunner()
        alias_help = runner.invoke(main, ["create", "--help"])
        scaffold_help = runner.invoke(main, ["scaffold", "create", "--help"])

        assert alias_help.output.count("Source:") == 1, alias_help.output
        assert scaffold_help.output.count("Source:") == 1, scaffold_help.output


class TestRootGroupAllLazy:
    """Every command at the root group must be registered via add_lazy_command.

    An eager `main.add_command(...)` would slow down every CLI invocation.
    """

    def test_no_eager_commands_at_root(self):
        from google.agents.cli.main import main

        # Lazy registrations live in _lazy_commands. After a lazy load, the
        # command also appears in `commands` — so the set difference catches
        # only the truly-eager registrations, regardless of test order.
        eager_only = set(main.commands) - set(main._lazy_commands)
        assert not eager_only, (
            f"Root group has eager command(s): {sorted(eager_only)}. "
            f"Use `main.add_lazy_command(name, 'module:obj', short_help)` "
            f"instead of `main.add_command(...)`."
        )

    def test_no_eager_subcommands_in_any_lazy_group(self):
        """Recursively walk every reachable lazy group and assert it has no
        eager subcommand registrations either.
        """
        from google.agents.cli.main import main

        def collect_violations(group: LazyGroup, path: str):
            eager = set(group.commands) - set(group._lazy_commands)
            if eager:
                yield (path, sorted(eager))
            for name, (import_path, _) in group._lazy_commands.items():
                module_name, attr = import_path.split(":")
                cmd = getattr(importlib.import_module(module_name), attr)
                if isinstance(cmd, LazyGroup):
                    yield from collect_violations(cmd, f"{path}.{name}")

        violations = list(collect_violations(main, "main"))
        assert not violations, "Found eager subcommands in lazy groups:\n" + "\n".join(
            f"  {path}: {names}" for path, names in violations
        )


class TestEagerStartupBudget:
    """`import google.agents.cli.main` runs on every CLI invocation. Heavy
    deps imported here (or transitively from its other top-level imports)
    show up in the latency of every command, including `--help`.
    """

    def test_rich_not_loaded_by_main_import(self):
        # Subprocess: a previous test in the same process may have imported
        # rich already (e.g. via a lazy command), polluting sys.modules.
        import subprocess
        import sys

        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "import google.agents.cli.main, sys; "
                "print(','.join(sorted("
                "m for m in sys.modules if m == 'rich' or m.startswith('rich.')"
                ")))",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        loaded = [m for m in result.stdout.strip().split(",") if m]
        assert not loaded, (
            f"`rich` modules pulled in by `import google.agents.cli.main`: "
            f"{loaded}. Move the offending import inside the function that uses it."
        )


class TestLazyShortHelpParity:
    """Lazy short_help strings must match the real command's docstring summary.

    Drift would mean the parent group's --help shows different text than the
    real subcommand's --help — confusing for users and easy to miss in review.
    """

    def _all_lazy_registrations(self):
        """Yield (group_path, name, import_path, short_help) tuples for every
        lazy registration reachable from the root `main` group, recursing into
        lazy groups (which must be loaded to inspect their own registrations)."""
        from google.agents.cli.main import main

        def walk(group: LazyGroup, path: str):
            for name, (import_path, sh) in group._lazy_commands.items():
                yield (path, name, import_path, sh)
                # If this lazy command is itself a LazyGroup, load it and recurse.
                module_name, attr = import_path.split(":")
                cmd = getattr(importlib.import_module(module_name), attr)
                if isinstance(cmd, LazyGroup):
                    yield from walk(cmd, f"{path}.{name}")
            # Also walk eagerly-attached subcommands that happen to be LazyGroups.
            for name, cmd in list(group.commands.items()):
                if isinstance(cmd, LazyGroup):
                    yield from walk(cmd, f"{path}.{name}")

        yield from walk(main, "main")

    def test_lazy_short_helps_match_real_commands(self):
        mismatches = []
        for group_path, name, import_path, short_help in self._all_lazy_registrations():
            module_name, attr = import_path.split(":")
            mod = importlib.import_module(module_name)
            real_cmd = getattr(mod, attr)
            real_short = real_cmd.get_short_help_str(limit=1000)
            if short_help != real_short:
                mismatches.append(
                    f"  {group_path}.{name} ({import_path}):\n"
                    f"    lazy: {short_help!r}\n"
                    f"    real: {real_short!r}"
                )
        assert not mismatches, "Lazy short_help drift detected:\n" + "\n".join(mismatches)
