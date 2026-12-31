.PHONY: run score check format lint types test build fix

run: ## Start the app on http://127.0.0.1:8050
	uv run python -m clause_review

score: ## Print the model's error rate per clause type, from the files in data/
	uv run python -m clause_review.score

check: format lint types test build ## Run every check that GitHub Actions runs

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

fix: ## Format the code and repair what the linter can repair
	uv run ruff format .
	uv run ruff check --fix .
