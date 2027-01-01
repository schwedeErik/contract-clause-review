.PHONY: run data score check format lint types test build image fix

run: ## Start the app on http://127.0.0.1:8050
	uv run python -m clause_review

data: ## Download CUAD and write its contracts and expert labels to data/
	uv run python -m clause_review.prepare_data

score: ## Print the model's error rate per clause type, from the files in data/
	uv run python -m clause_review.score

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
