# Contract clause review

A Dash app for checking what a model found in business contracts: its answer,
its confidence and the passage the answer comes from.

**Status:** early. The app runs with one made-up contract, and no model is involved yet.
The [open issues](https://github.com/schwedeErik/contract-clause-review/issues) show the plan.

![The answer list on the left and the marked source passage on the right](docs/images/review.jpg)

## Quick start

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and `make`.

```bash
git clone https://github.com/schwedeErik/contract-clause-review.git
cd contract-clause-review
make run
```

Then open <http://127.0.0.1:8050> and select an answer in the list. By keyboard, move with the
arrow keys, select with the space bar and go on to the contract with the tab key.

## Data

`data/` holds 102 real contracts and what legal experts marked in them. The app does not show them
yet. `make data` creates the files again: it downloads the Contract Understanding Atticus Dataset
(18 MB), checks it against a pinned SHA-256, takes its test set and keeps eight clause types. The
file format, the label counts and the changes are described in [data/README.md](data/README.md).

CUAD is published by The Atticus Project under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): Hendrycks, Burns, Chen and Ball,
[CUAD: An Expert-Annotated NLP Dataset for Legal Contract Review](https://arxiv.org/abs/2103.06268),
2021.

## Model answers

```bash
make answers   # ask the model about every contract and write data/answers.parquet
```

The model is a RoBERTa that the authors of CUAD trained to find clauses. For each of the 102
contracts and eight clause types, it gives one answer: a passage or "no clause found", with a
confidence. [The decision record](docs/decisions/0003-one-answer-per-question.md) explains how the
answer is chosen and what the confidence does not say.

Before the first run, download
[`roberta-base.zip`](https://zenodo.org/records/4599830/files/roberta-base.zip) (447 MB) and save it
as `models/roberta-base.zip`. The command checks it against a pinned checksum. The model libraries
are in a dependency group of their own, so neither the app nor its Docker image contains them.

The run takes hours without a graphics card. If it is interrupted, the same command continues after
the last finished answer. `MODEL_THREADS=4 make answers` limits the processor use.

The model is published under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): Hendrycks,
Burns, Chen and Ball, [CUAD Finetuned Models](https://zenodo.org/records/4599830), 2021.

## Scoring

```bash
make score   # error rate per clause type, with the number of answers and the kinds of error
```

An answer is right if it shares enough words with a passage that the experts marked: at least half
of all words in the two texts. "No clause found" is right if the experts marked nothing. The rule
comes from the authors of [CUAD](https://github.com/TheAtticusProject/cuad).
[The decision record](docs/decisions/0001-scoring-rule.md) explains it and what it hides.

The command reads `data/answers.parquet` and `data/labels.parquet`. The answers are not in the
repository yet, so there are no results to show.

## Run the Docker image

With Docker you need neither uv nor Python:

```bash
docker build --tag clause-review .
docker run --rm --publish 127.0.0.1:8050:8050 clause-review
```

[`.env.example`](.env.example) lists the settings.

## Hosting

[`render.yaml`](render.yaml) describes the app for the free plan of [Render](https://render.com).
There is no public link yet.

The free plan stops the app after 15 minutes without visitors, so the first visit can take about a
minute.

The plan has 512 MB of memory and a tenth of a processor. With these limits, the app used
63 MB at its highest, while the page loaded and every answer was selected once. `make image`
repeats this measurement.

## Development

Running the app needs no Node, because the built contract viewer is in the repository. The checks
and changes to the viewer need [Node 24](https://nodejs.org/en/download).

```bash
make check        # format, lint, types, tests and build
make check-model  # test the code around the model, installs PyTorch first
make image        # build the Docker image and check it with the limits of the free host
make fix          # format the code and repair what the linter can repair
make viewer       # build the contract viewer again after a change in viewer/
```

GitHub Actions runs `make check` and `make image` on every pull request. The tests of
`make check-model` are skipped there, because PyTorch is not installed.

| Folder | Job |
|---|---|
| `src/clause_review/domain` | Contracts, answers and rules. Imports no framework. |
| `src/clause_review/data` | Reads and writes contracts, answers and expert labels. |
| `src/clause_review/model` | Reads the published model and runs it. Not used by the app. |
| `src/clause_review/ui` | The Dash page. |
| `scripts` | The check of the Docker image. |
| `viewer` | The contract viewer, a React component in TypeScript, with its tests. |
| `src/contract_viewer` | The viewer as Dash uses it from Python. Built from `viewer`. |

Why the viewer is a component of its own, and why its build is in the repository:
[decision 2](docs/decisions/0002-contract-viewer-component.md).

## Licence

The code is under the [MIT](LICENSE) licence, the files in `data/` are under CC BY 4.0.
