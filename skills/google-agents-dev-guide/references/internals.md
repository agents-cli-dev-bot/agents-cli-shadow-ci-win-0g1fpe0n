# Underlying Commands Reference

`google-agents` wraps lower-level tools. When you need flags or behavior not exposed
by the CLI — for debugging, customization, or edge cases — use these directly.

## Scaffolding

The `init`, `enhance`, and `upgrade` commands are the top-level CLI wrappers. They use `cookiecutter` internally to render templates from `src/google/agents/cli/scaffold/`. There is no simpler underlying command — see the source at `src/google/agents/cli/scaffold/commands/`.

Full flag reference:
```bash
uvx google-agents init --help
uvx google-agents enhance --help
uvx google-agents infra prod --help
```

## Dev & Testing

| `google-agents` command | Underlying command |
|---|---|
| `uvx google-agents dev` | `uv run adk web .` |
| `uvx google-agents run "prompt"` | `echo "prompt" \| uv run adk run .` |
| `uvx google-agents dev --port PORT` | `uv run adk web . --port PORT` |
| `uvx google-agents serve` | `uv run uvicorn {agent_dir}.fast_api_app:app --host localhost --port 8000 --reload` |
| `uvx google-agents serve --host HOST --port PORT` | `uv run uvicorn {agent_dir}.fast_api_app:app --host HOST --port PORT --reload` |
| `uvx google-agents test` | `uv run pytest tests/unit tests/integration` |
| `uvx google-agents test --unit-only` | `uv run pytest tests/unit` |
| `uvx google-agents test --integration-only` | `uv run pytest tests/integration` |
| `uvx google-agents lint` | `uv run ruff check . && uv run ruff format . --check` |
| `uvx google-agents lint --fix` | `uv run ruff check . --fix && uv run ruff format .` |
| `uvx google-agents lint --mypy` | `uv run ruff check . && uv run ruff format . --check && uv run mypy .` |
| `uvx google-agents infra dev` | `terraform init + apply in deployment/terraform/dev/` |
| `uvx google-agents deploy` | `google-agents deploy` |

## Evaluation (ADK CLI)

| `google-agents` command | Underlying command |
|---|---|
| `uvx google-agents eval` | `uv run adk eval ./{agent_dir} {evalset} --config_file_path {config}` |
| `uvx google-agents eval --evalset PATH` | `uv run adk eval ./{agent_dir} PATH --config_file_path {default_config}` |
| `uvx google-agents eval --all` | `uv run adk eval ./{agent_dir} {each_evalset} --config_file_path {config}` for each `.evalset.json` in `tests/eval/evalsets/` |

For advanced eval control, use `adk eval` directly:
```bash
# Run with full flag control
adk eval ./app <evalset.json> \
  --config_file_path=tests/eval/eval_config.json \
  --print_detailed_results \
  --eval_storage_uri gs://my-bucket/evals

# Run specific cases from a set
adk eval ./app my_evalset.json:eval_1,eval_2

# Manage eval sets
adk eval_set create <agent_path> <eval_set_id>
adk eval_set add_eval_case <agent_path> <eval_set_id> \
  --scenarios_file conversation_scenarios.json \
  --session_input_file session_input.json
```

## Secrets (gcloud)

| `google-agents` command | Underlying command |
|---|---|
| `uvx google-agents secret set KEY` | `echo -n VALUE \| gcloud secrets create KEY --data-file=-` |
| `uvx google-agents secret list` | `gcloud secrets list` |

## Rollback (gcloud)

There is no `google-agents rollback` command. Use `gcloud run services update-traffic` directly:

```bash
gcloud run services update-traffic SERVICE --to-revisions=R=100 --region=REGION
```

List available revisions:
```bash
gcloud run revisions list --service=SERVICE_NAME --region=REGION
```
