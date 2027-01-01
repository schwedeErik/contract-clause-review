.PHONY: run data answers score databricks check-databricks compare-databricks viewer viewer-build check check-python check-viewer check-model format lint types test browser build image fix

# A file with settings. Without it, they come from the environment alone.
ENV_FILE ?= .env
with_settings = uv run $(if $(wildcard $(ENV_FILE)),--env-file $(ENV_FILE))

# What the app needs from the build of viewer/.
VIEWER_FILES = ContractViewer.py DecisionBar.py DecisionProgress.py ReviewPlanner.py \
	contract_viewer.min.js contract_viewer.css

run: ## Start the app on http://127.0.0.1:8050
	$(with_settings) python -m clause_review

data: ## Download CUAD and write its contracts and expert labels to data/
	uv run python -m clause_review.prepare_data

answers: ## Ask the published model about all contracts, which takes hours, and write data/answers.parquet
	uv run --group model python -m clause_review.answer_contracts

score: ## Print the model's error rate per clause type, from the files in data/
	uv run python -m clause_review.score

databricks: ## Load contracts, answers and labels from data/ into Databricks
	$(with_settings) python -m clause_review.load_databricks

check-databricks: ## Test the loading against the real workspace, in a schema of its own
	$(with_settings) pytest tests/test_databricks_workspace.py -rs

compare-databricks: ## Compare the tables in Databricks with data/ and time the reads, without changing them
	$(with_settings) pytest tests/test_databricks_reading.py -rsP

check: check-python check-viewer ## Run every check except the Docker image

check-python: format lint types test build

# Not part of `check`, because it downloads PyTorch.
check-model: ## Test the code around the model with the model libraries, but without the model
	uv run --group model pytest tests/test_roberta.py

format:
	uv run ruff format --check .

lint:
	uv run ruff check .

types:
	uv run mypy

test: browser
	uv run pytest --cov --cov-report=term-missing

# The browser for the tests, 300 MB on disk. Downloads nothing if it is already there.
browser:
	uv run playwright install --only-shell chromium

# The wheel has to bring the built viewer, because the app must run without Node.
build:
	uv build --quiet --clear
	for file in $(VIEWER_FILES); do \
		uv run python -m zipfile --list dist/*.whl | grep --quiet "contract_viewer/$$file " \
			|| { echo "The wheel lacks contract_viewer/$$file."; exit 1; }; \
	done

image: ## Build the Docker image and check it with the limits of the free host
	docker build --tag clause-review .
	uv run python -m scripts.check_image clause-review

viewer: viewer-build ## Rebuild the contract viewer after a change in viewer/
	cd viewer/contract_viewer && cp $(VIEWER_FILES) ../../src/contract_viewer/

# Fails if the built files in src/ are not what viewer/ builds.
check-viewer: viewer-build
	npm --prefix viewer run lint
	npm --prefix viewer run types
	npm --prefix viewer test
	for file in $(VIEWER_FILES); do \
		cmp viewer/contract_viewer/$$file src/contract_viewer/$$file \
			|| { echo "Run make viewer and commit the result."; exit 1; }; \
	done

viewer-build: viewer/node_modules
	npm --prefix viewer run build

viewer/node_modules: viewer/package-lock.json
	npm --prefix viewer ci --ignore-scripts
	touch viewer/node_modules

fix: viewer/node_modules ## Format the code and repair what the linter can repair
	uv run ruff format .
	uv run ruff check --fix .
	npm --prefix viewer run fix
