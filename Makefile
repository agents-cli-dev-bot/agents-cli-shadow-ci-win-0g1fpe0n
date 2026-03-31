test:
	uv run pytest tests

test-templated-agents:
	uv run pytest tests/integration/test_templated_patterns.py

test-e2e:
	set -a && . tests/cicd/.env && set +a && uv run pytest tests/cicd/test_e2e_deployment.py -v

generate-lock:
	uv run --no-config python -m google.agents.cli.scaffold.utils.generate_locks

lint:
	uv sync --dev --extra lint
	uv run ruff check . --config pyproject.toml --fix
	uv run ruff format . --config pyproject.toml
	uv run ty check ./src/google/agents/cli ./tests

lint-check:
	uv sync --dev --extra lint
	uv run ruff check . --config pyproject.toml
	uv run ruff format . --check --config pyproject.toml
	uv run ty check ./src/google/agents/cli ./tests

lint-templated-agents:
	uv run tests/integration/test_template_linting.py

clean:
	rm -rf target/*

install:
	uv sync --dev --extra lint --frozen

SCENARIO ?= support_bot
PROJECT_ID ?= agents-cli-test-cicd-u75kiv
REGION ?= europe-west4

simulate:
	gcloud builds submit . \
		--config .cloudbuild/cd/simulate.yaml \
		--substitutions _SCENARIO=$(SCENARIO) \
		--region $(REGION) \
		--project $(PROJECT_ID) \
		--gcs-source-staging-dir gs://$(PROJECT_ID)-logs-data/source \
		--service-account projects/$(PROJECT_ID)/serviceAccounts/wif-agents-cli-cd@$(PROJECT_ID).iam.gserviceaccount.com \
		--async
	@echo "Artifacts will be at: https://console.cloud.google.com/storage/browser/$(PROJECT_ID)-logs-data/simulator/"
