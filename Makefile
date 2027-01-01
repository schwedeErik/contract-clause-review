.PHONY: run data score databricks check-databricks check format lint types test build image fix

# A file with settings. Without it, they come from the environment alone.
ENV_FILE ?= .env
with_settings = uv run $(if $(wildcard $(ENV_FILE)),--env-file $(ENV_FILE))

run: ## Start the app on http://127.0.0.1:8050
	uv run python -m clause_review

data: ## Download CUAD and write its contracts and expert labels to data/
	uv run python -m clause_review.prepare_data

score: ## Print the model's error rate per clause type, from the files in data/
	uv run python -m clause_review.score

databricks: ## Load contracts, answers and labels from data/ into Databricks
	$(with_settings) python -m clause_review.load_databricks

check-databricks: ## Test the loading against the real workspace, in a schema of its own
	$(with_settings) pytest tests/test_databricks_workspace.py -rs

check: format lint types test build ## Run every check except the Docker image

format:
	uv run ruff format --check .

lint:
	uv run ruff check .

types:
	uv run mypy

test:
	uv run pytest --cov --cov-report=term-missing

build:
	uv build --quiet

image: ## Build the Docker image and check it with the limits of the free host
	docker build --tag clause-review .
	uv run python -m scripts.check_image clause-review

fix: ## Format the code and repair what the linter can repair
	uv run ruff format .
	uv run ruff check --fix .
