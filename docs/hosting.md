# Docker image and hosting

## Run the image

With Docker you need neither uv nor Python:

```bash
docker build --tag clause-review .
docker run --rm --publish 127.0.0.1:8050:8050 clause-review
```

Then open <http://127.0.0.1:8050>. [`.env.example`](../.env.example) lists the settings. None is
needed.

## The live demo

[`render.yaml`](../render.yaml) describes the app for the free plan of [Render](https://render.com).
It runs at <https://contract-clause-review-7xon.onrender.com>. Each commit on `main` is deployed after
its checks have passed.

The free plan stops the app after 15 minutes without visitors, so the first visit can take about a
minute. The app there has no settings for Databricks, so it reads the files in the image.

The plan has 512 MB of memory and a tenth of a processor. `make image` starts the app with these
limits, loads the page and opens every contract once. The highest values of three runs:

| | |
|---|---:|
| Highest memory use | 111 MB |
| List of all answers | 486 kB |
| Opening a contract, median | 27 kB in 0.3 s |
| Opening the longest contract | 304 kB |
| Next answer in the same contract | 7 kB |

The page loads without any contract text. Opening an answer loads the text of its contract, and the
next answer in the same contract only sends the passages of the model and of the experts.
