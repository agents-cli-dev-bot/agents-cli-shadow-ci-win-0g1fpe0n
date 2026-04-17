# What is agents-cli?

**agents-cli** is a CLI and skills package that helps you build, evaluate, and deploy AI agents on Google Cloud. It works standalone from your terminal, or together with a coding agent like [Gemini CLI](https://github.com/google-gemini/gemini-cli), [Claude Code](https://docs.anthropic.com/en/docs/claude-code), or [Codex](https://github.com/openai/codex) — giving your coding agent the knowledge to handle the entire agent development lifecycle.

Agents are built using Google's [Agent Development Kit (ADK)](https://google.github.io/adk-docs/). agents-cli is **not** a replacement for ADK; it's a companion that handles everything around it: project scaffolding, evaluation, deployment, and observability.

---

## How to Use agents-cli

1. **With a coding agent** — install the skills, then tell your coding agent what to build. It uses the skills to make the right decisions at each step.
2. **Without a coding agent** — run all CLI commands directly from your terminal. `agents-cli create`, `eval`, `deploy`, and every other command work standalone.

### Skills

[**Skills**](https://agentskills.io/what-are-skills) are a lightweight, open format for extending AI agents with specialized knowledge and workflows. Each skill is a folder with a `SKILL.md` file containing instructions that tell an agent how to perform a specific task. Agents load only the skill name and description at startup, then read the full instructions on demand when a task matches — keeping context lean.

agents-cli bundles 7 skills that give your coding agent deep knowledge across the entire ADK lifecycle:

| Skill | What your coding agent learns |
|-------|-------------------------------|
| `google-agents-cli-workflow` | Development lifecycle, code preservation rules, model selection |
| `google-agents-cli-adk-code` | ADK Python API — agents, tools, orchestration, callbacks, state |
| `google-agents-cli-scaffold` | Project scaffolding — `create`, `enhance`, `upgrade` |
| `google-agents-cli-eval` | Evaluation methodology — metrics, evalsets, LLM-as-judge |
| `google-agents-cli-deploy` | Deployment — Agent Engine, Cloud Run, GKE, CI/CD, secrets |
| `google-agents-cli-publish` | Gemini Enterprise registration |
| `google-agents-cli-observability` | Observability — Cloud Trace, logging, third-party integrations |

---

## The Agent Lifecycle

agents-cli covers five phases of agent development:

| Phase | What happens | Key commands |
|-------|-------------|--------------|
| **Scaffold** | Create a project with agent code, tests, and eval sets | `agents-cli create` |
| **Build** | Write agent logic — instructions, tools, business logic | `agents-cli playground`, `agents-cli run` |
| **Evaluate** | Validate agent behavior with structured test cases | `agents-cli eval run`, `agents-cli eval compare` |
| **Deploy** | Ship to Google Cloud (Agent Engine, Cloud Run, or GKE) | `agents-cli deploy` |
| **Observe** | Monitor performance, traces, and token usage | Cloud Trace, BigQuery |

You don't have to use every phase. Start with scaffold and build, add evaluation when you want quality guarantees, and deploy when you're ready to go to production.

---

## What You Need to Get Started

For **local development**, you only need:

- [Python 3.10+](https://www.python.org/downloads/)
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (Python package manager)

Everything else — Google Cloud SDK, Terraform, Node.js — is optional and only needed for specific features. See the [Installation Guide](installation.md) for details.

---

## Next Steps

- [Quick Start](getting-started.md) — install and create your first project
- [Tutorial: Build Your First Agent](quickstart-tutorial.md) — build your first agent with a coding agent
