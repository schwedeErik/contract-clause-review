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
arrow keys and select with the space bar.

## Scoring

```bash
make score   # error rate per clause type, with the number of answers and the kinds of error
```

An answer is right if it shares enough words with a passage that the experts marked: at least half
of all words in the two texts. "No clause found" is right if the experts marked nothing. The rule
comes from the authors of [CUAD](https://github.com/TheAtticusProject/cuad).
[The decision record](docs/decisions/0001-scoring-rule.md) explains it and what it hides.

The command reads `data/answers.parquet` and `data/labels.parquet`. Neither file is in the
repository yet, so there are no results to show.

## Development

```bash
make check   # format, lint, types, tests and build, the same as GitHub Actions
make fix     # format the code and repair what the linter can repair
```

| Folder | Job |
|---|---|
| `src/clause_review/domain` | Contracts, answers and rules. Imports no framework. |
| `src/clause_review/data` | Reads contracts, answers and expert labels. |
| `src/clause_review/ui` | The Dash page. |

## Licence

[MIT](LICENSE)
