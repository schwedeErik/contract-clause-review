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

## Data

`data/` holds 102 real contracts and what legal experts marked in them. The app does not show them
yet. `make data` creates the files again: it downloads the Contract Understanding Atticus Dataset
(18 MB), checks it against a pinned SHA-256, takes its test set and keeps eight clause types. The
file format, the label counts and the changes are described in [data/README.md](data/README.md).

CUAD is published by The Atticus Project under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): Hendrycks, Burns, Chen and Ball,
[CUAD: An Expert-Annotated NLP Dataset for Legal Contract Review](https://arxiv.org/abs/2103.06268),
2021.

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

```bash
make check   # format, lint, types, tests and build
make image   # build the Docker image and check it with the limits of the free host
make fix     # format the code and repair what the linter can repair
```

GitHub Actions runs `make check` and `make image` on every pull request.

| Folder | Job |
|---|---|
| `src/clause_review/domain` | Contracts, answers and rules. Imports no framework. |
| `src/clause_review/data` | Reads and writes contracts, answers and labels. |
| `src/clause_review/ui` | The Dash page. |
| `scripts` | The check of the Docker image. |

## Licence

The code is under the [MIT](LICENSE) licence, the files in `data/` are under CC BY 4.0.
