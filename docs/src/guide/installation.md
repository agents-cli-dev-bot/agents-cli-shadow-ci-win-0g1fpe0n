# Installation

*For new users setting up Agents CLI in Agent Platform on their machine for the first time.*

`agents-cli` can be installed as an isolated global tool or inside a virtual environment. The recommended method installs both the CLI and coding agent skills in one command.

---

## Recommended: One-Command Setup

The fastest way to get started. Installs the CLI and context-aware skills for your coding agent:

```bash
uvx google-agents-cli setup
```

This single command:

- Installs `agents-cli` as an isolated tool via [uv](https://docs.astral.sh/uv/)
- Installs skills to your coding agents (Gemini CLI, Claude Code, Codex, etc.)

If you don't have [uv](https://docs.astral.sh/uv/) yet:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

??? info "Or just the skills — your coding agent will handle the rest"
    ```bash
    npx skills add google/agents-cli
    ```

---

## Alternative: `pipx`

If you prefer [pipx](https://pypa.github.io/pipx/) for isolated global tools:

```bash
pipx install google-agents-cli
agents-cli setup
```

---

## Alternative: Virtual Environment

Install into an isolated Python environment:

```bash
python -m venv .venv && source .venv/bin/activate
pip install google-agents-cli
agents-cli setup
```

---

## Post-Install: Authenticate

Authenticate with Google Cloud to use Vertex AI models and deploy agents:

```bash
agents-cli login -i
```

Verify everything is working:

```bash
agents-cli --version
agents-cli login --status
```

!!! tip
    For local prototyping without Google Cloud, set `GEMINI_API_KEY` instead. See [Authentication](authentication.md) for details.

---

## Managing Your Installation

### Upgrading

| Method | Command |
|--------|---------|
| `uv` | `uvx google-agents-cli setup` (reinstalls latest) |
| `pipx` | `pipx upgrade google-agents-cli` |
| `pip` (in venv) | `pip install --upgrade google-agents-cli` |

### Updating Skills

Force-reinstall skills to all coding agents:

```bash
agents-cli update
```

### Uninstalling

| Method | Command |
|--------|---------|
| `uv` | `uv tool uninstall google-agents-cli` |
| `pipx` | `pipx uninstall google-agents-cli` |
| `pip` (in venv) | `pip uninstall google-agents-cli` |

Skills installed via `agents-cli setup` are managed by your coding agent's plugin system — uninstall them through that agent's UI or settings (e.g., remove the `google-agents-cli-*` skills from your coding agent's skills directory).

---

## Platform Support

| Platform | Status |
|----------|--------|
| macOS | Fully supported |
| Linux | Fully supported |
| Windows (WSL 2) | Supported |
| Windows (native) | Not officially supported — use [WSL 2](https://learn.microsoft.com/en-us/windows/wsl/install) |

