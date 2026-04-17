#!/usr/bin/env python3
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

"""Validate `agents-cli ...` invocations in docs and templates.

Walks the Click command tree to build the authoritative set of subcommands
and flags, then scans markdown / YAML / template files for any `agents-cli`
reference and verifies:
  1. Each subcommand in the chain exists.
  2. Group commands are not invoked bare (e.g., `agents-cli eval` instead of
     `agents-cli eval run`).
  3. Every `--flag` exists on the resolved leaf command.

Sources scanned:
  • Fenced ```bash / ```sh / ```shell / ```console code blocks in markdown
  • Inline `agents-cli ...` backticks in markdown
  • Quoted string values in YAML (e.g., evals/scenarios/*.yaml)

Prose mentions of "agents-cli" outside backticks are ignored.

Usage:
  python validate_cli_refs.py             # scan whole repo
  python validate_cli_refs.py path/...md  # scan specific files
"""

from __future__ import annotations

import re
import shlex
import sys
from dataclasses import dataclass, field
from pathlib import Path

import click

# ── CLI tree extraction ──────────────────────────────────────────────────────


@dataclass
class CmdInfo:
    is_group: bool
    flags: set[str]
    subs: set[str]


def build_cli_tree() -> dict[tuple[str, ...], CmdInfo]:
    """Walk the Click tree and capture every subcommand + flag set."""
    from google.agents.cli.main import main as cli_main

    tree: dict[tuple[str, ...], CmdInfo] = {}

    def walk(cmd: click.Command, path: tuple[str, ...]) -> None:
        is_group = isinstance(cmd, click.Group)
        flags: set[str] = set()
        for param in cmd.params:
            if isinstance(param, click.Option):
                flags.update(param.opts)
                flags.update(param.secondary_opts)
        subs: set[str] = set()
        if is_group:
            ctx = click.Context(cmd)
            for sub_name in cmd.list_commands(ctx):
                subs.add(sub_name)
        tree[path] = CmdInfo(is_group=is_group, flags=flags, subs=subs)
        if is_group:
            ctx = click.Context(cmd)
            for sub_name in cmd.list_commands(ctx):
                sub = cmd.get_command(ctx, sub_name)
                if sub is not None:
                    walk(sub, (*path, sub_name))

    walk(cli_main, ())
    return tree


# ── File discovery ───────────────────────────────────────────────────────────

EXCLUDE_DIR_PARTS = {
    ".venv",
    "__pycache__",
    "node_modules",
    "target",
    "site",
    "dist",
    ".git",
    ".claude",
    ".ruff_cache",
    ".mypy_cache",
    ".pytest_cache",
    "build",
}

# evals/legacy/ contains intentionally historical references — frozen
# point-in-time benchmarks that must not be retroactively rewritten.
EXCLUDE_PATH_PREFIXES = ("evals/legacy/",)

# Markdown is scanned wholesale. YAML is scanned only inside specific
# directories where the convention is "agents-cli mentions are real commands"
# (eval scenarios) — workflow YAMLs contain inline shell with prose strings
# that produce too many false positives.
MARKDOWN_SUFFIX = ".md"
YAML_SUFFIXES = (".yaml", ".yml")
YAML_INCLUDE_PREFIXES = ("evals/scenarios/",)


def discover_files(repo_root: Path, args: list[str]) -> list[Path]:
    if args:
        return [Path(a).resolve() for a in args]

    result: list[Path] = []
    for path in repo_root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in EXCLUDE_DIR_PARTS for part in path.parts):
            continue
        rel = path.relative_to(repo_root).as_posix()
        if any(rel.startswith(p) for p in EXCLUDE_PATH_PREFIXES):
            continue
        if path.suffix == MARKDOWN_SUFFIX:
            result.append(path)
        elif path.suffix in YAML_SUFFIXES and any(
            rel.startswith(p) for p in YAML_INCLUDE_PREFIXES
        ):
            result.append(path)
    return sorted(result)


# ── Invocation extraction ────────────────────────────────────────────────────


@dataclass
class Invocation:
    file: Path
    line: int
    raw: str  # original snippet (after agents-cli)
    tokens: list[str]  # shlex-split tokens after `agents-cli`
    source: str  # "fenced" | "inline" | "yaml-string"


_FENCE_OPEN_RE = re.compile(r"^(\s*)```\s*([\w-]*)\s*$")
_FENCE_CLOSE_RE = re.compile(r"^\s*```\s*$")
_BASH_LANGS = {"bash", "sh", "shell", "console"}

# Inline backticks — only treated as an invocation if the text inside the
# backticks STARTS with `agents-cli` (so `[tool.agents-cli]` is ignored).
_INLINE_RE = re.compile(r"`(agents-cli(?:\s+[^`\n]*)?)`")

# Inside a fenced bash block, an invocation line begins with optional
# whitespace, possibly a `$ ` prompt, possibly env-var assignments, then
# `agents-cli`. We match from the agents-cli token to end-of-line / `#` comment.
_LINE_ACLI_RE = re.compile(r"(?<![\w./-])agents-cli(?:\s+[^#\n]*)?")

# YAML quoted strings containing an agents-cli invocation.
_YAML_QUOTED_RE = re.compile(r"""(['"])\s*(agents-cli(?:\s+[^'"]*)?)\1""")


def _line_for_offset(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _has_template_marker(text: str) -> bool:
    """Skip invocations containing Jinja/cookiecutter placeholders or angle-
    bracket placeholders we can't reliably resolve."""
    if "{{" in text or "{%" in text:
        return True
    # Angle-bracket placeholders like `<your-project-id>` are common in docs;
    # they don't affect subcommand validity but can break tokenization.
    return False


def _tokenize(raw: str) -> list[str] | None:
    """Best-effort shlex split of everything after `agents-cli`."""
    cleaned = raw.strip()
    if cleaned.startswith("agents-cli"):
        cleaned = cleaned[len("agents-cli") :]
    cleaned = cleaned.strip().rstrip("\\")
    # Drop everything after a shell pipe / redirect / && / || — only validate
    # the agents-cli portion itself.
    for sep in ("|", "&&", "||", ";", ">", "#"):
        idx = cleaned.find(sep)
        if idx != -1:
            cleaned = cleaned[:idx]
    cleaned = cleaned.strip().rstrip(",.;:")
    if not cleaned:
        return []
    try:
        return shlex.split(cleaned, posix=True)
    except ValueError:
        return None


def _extract_from_markdown(path: Path, text: str) -> list[Invocation]:
    out: list[Invocation] = []
    lines = text.splitlines(keepends=False)

    # 1. Walk fenced code blocks; only collect from bash/sh/shell/console.
    in_block = False
    block_lang = ""
    for idx, line in enumerate(lines, start=1):
        if not in_block:
            m = _FENCE_OPEN_RE.match(line)
            if m:
                in_block = True
                block_lang = m.group(2).lower()
            continue
        if _FENCE_CLOSE_RE.match(line):
            in_block = False
            block_lang = ""
            continue
        if block_lang not in _BASH_LANGS:
            continue
        # Strip end-of-line bash comments. We naively split on the first `#`
        # not preceded by `\` — quoted `#` is rare in agents-cli examples.
        scan_line = re.sub(r"(?<!\\)\s+#.*$", "", line)
        for m in _LINE_ACLI_RE.finditer(scan_line):
            raw = m.group(0)
            if _has_template_marker(raw):
                continue
            toks = _tokenize(raw)
            if toks is None:
                continue
            out.append(
                Invocation(
                    file=path,
                    line=idx,
                    raw=raw,
                    tokens=toks,
                    source="fenced",
                )
            )

    # 2. Inline backtick references anywhere in the file.
    for m in _INLINE_RE.finditer(text):
        raw = m.group(1)
        if _has_template_marker(raw):
            continue
        toks = _tokenize(raw)
        if toks is None:
            continue
        out.append(
            Invocation(
                file=path,
                line=_line_for_offset(text, m.start()),
                raw=raw,
                tokens=toks,
                source="inline",
            )
        )

    return out


def _extract_from_yaml(path: Path, text: str) -> list[Invocation]:
    out: list[Invocation] = []
    for m in _YAML_QUOTED_RE.finditer(text):
        raw = m.group(2)
        if _has_template_marker(raw):
            continue
        toks = _tokenize(raw)
        if toks is None:
            continue
        out.append(
            Invocation(
                file=path,
                line=_line_for_offset(text, m.start()),
                raw=raw,
                tokens=toks,
                source="yaml-string",
            )
        )
    return out


def extract_invocations(path: Path) -> list[Invocation]:
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix == ".md":
        return _extract_from_markdown(path, text)
    if path.suffix in (".yaml", ".yml"):
        return _extract_from_yaml(path, text)
    return []


# ── Validation ───────────────────────────────────────────────────────────────


@dataclass
class Issue:
    file: Path
    line: int
    raw: str
    message: str


@dataclass
class Report:
    issues: list[Issue] = field(default_factory=list)
    checked: int = 0

    @property
    def failed(self) -> bool:
        return bool(self.issues)


_TOP_LEVEL_OPTIONS = {"--help", "-h", "--version"}
_VALUE_NOISE = {"\\"}


def validate(inv: Invocation, tree: dict[tuple[str, ...], CmdInfo]) -> str | None:
    tokens = inv.tokens

    # `agents-cli` alone (no tokens) is fine — generic reference to the tool.
    if not tokens:
        return None

    # `agents-cli --help` / `agents-cli --version` — top-level option, OK.
    if tokens[0] in _TOP_LEVEL_OPTIONS:
        return None

    # Walk the subcommand chain.
    path: tuple[str, ...] = ()
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok.startswith("-"):
            break
        # Placeholders like `<name>` or `{{ var }}` aren't real subcommands;
        # treat as positional args and stop walking the chain.
        if tok.startswith("<") or tok.startswith("{") or tok.startswith('"'):
            break
        candidate = (*path, tok)
        if candidate in tree:
            path = candidate
            i += 1
            continue
        # Token is not a valid subcommand at this level.
        current = tree.get(path)
        if current is None:
            # path == () — top-level unknown subcommand
            return f"unknown subcommand `{tok}`"
        if current.is_group:
            valid = ", ".join(sorted(current.subs))
            crumb = f"agents-cli {' '.join(path)}".strip()
            return f"unknown subcommand `{tok}` for `{crumb}` (valid: {valid})"
        # Leaf reached — remaining tokens are positional args / flags.
        break

    if path == ():
        return None

    info = tree[path]

    # Bare-group reference — `agents-cli eval` requires `run` or `compare`.
    if info.is_group:
        rest = tokens[i:]
        # `agents-cli eval --help` is a valid help invocation.
        if rest and all(t in _TOP_LEVEL_OPTIONS for t in rest):
            return None
        # Fenced bash blocks are clear command-invocation contexts → strict.
        # Inline backticks are often used as nouns ("the `agents-cli scaffold`
        # command group") → only flag bare groups when there are flags
        # attached, which signals a real (broken) invocation attempt rather
        # than a noun reference.
        if inv.source != "fenced":
            has_flag_token = any(t.startswith("-") for t in rest)
            if not has_flag_token:
                # Still validate the no-such-flag case below would catch
                # any stray flags; bare-with-positional is allowed.
                return None
        valid = ", ".join(sorted(info.subs))
        return (
            f"`agents-cli {' '.join(path)}` is a group; specify a subcommand "
            f"(valid: {valid})"
        )

    # Validate flags on the resolved leaf command.
    bad_flags: list[str] = []
    flags_set = info.flags
    j = i
    while j < len(tokens):
        tok = tokens[j]
        if not tok.startswith("-"):
            j += 1
            continue
        flag_name = tok.split("=", 1)[0]
        if flag_name == "--":
            break  # end of options
        if flag_name in _VALUE_NOISE:
            j += 1
            continue
        if flag_name in _TOP_LEVEL_OPTIONS:
            j += 1
            continue
        if flag_name not in flags_set:
            bad_flags.append(flag_name)
        j += 1

    if bad_flags:
        return (
            f"unknown flag(s) {bad_flags} for `agents-cli {' '.join(path)}` "
            f"(valid: {sorted(flags_set)})"
        )

    return None


# ── Main ─────────────────────────────────────────────────────────────────────


def main(argv: list[str]) -> int:
    repo_root = Path(__file__).resolve().parent.parent.parent
    tree = build_cli_tree()
    files = discover_files(repo_root, argv)
    if not files:
        print("No files to scan.")
        return 0

    report = Report()
    for f in files:
        try:
            invocations = extract_invocations(f)
        except Exception as e:  # pragma: no cover — defensive
            print(f"[WARN] failed to read {f}: {e}", file=sys.stderr)
            continue
        for inv in invocations:
            report.checked += 1
            err = validate(inv, tree)
            if err:
                report.issues.append(
                    Issue(file=inv.file, line=inv.line, raw=inv.raw, message=err)
                )

    for issue in report.issues:
        try:
            rel = issue.file.relative_to(repo_root)
        except ValueError:
            rel = issue.file
        print(f"[FAIL] {rel}:{issue.line}")
        print(f"        snippet: {issue.raw.strip()}")
        print(f"        reason : {issue.message}")

    if report.failed:
        print(
            f"\n{len(report.issues)} invalid `agents-cli` reference(s) "
            f"found across {report.checked} checks."
        )
        return 1

    print(f"All {report.checked} `agents-cli` references valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
