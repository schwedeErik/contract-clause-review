# Contract clause review

A Dash app for checking what a model found in business contracts: its answer,
its confidence and the passage the answer comes from.

**[Open the live demo](https://contract-clause-review-7xon.onrender.com)**
(the first visit can take about a minute).

**Status:** early. The app shows what a published model answered about 102 real contracts. Nobody
has corrected these answers. You can accept or reject each one, for yourself and in your browser
only.
The [open issues](https://github.com/schwedeErik/contract-clause-review/issues) show the plan.

![The overview: answers without a clause and uncertain ones, and the confidence against right answers](docs/images/overview.jpg)

![The review page: the filtered list on the left, the marked source passage on the right](docs/images/review.jpg)

## Quick start

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and `make`.

```bash
git clone https://github.com/schwedeErik/contract-clause-review.git
cd contract-clause-review
make run
```

Then open <http://127.0.0.1:8050>. The app has two pages:

- **Overview** shows per clause type how many answers are "no clause found" or uncertain, and how the
  confidence is spread. A click on a bar, or on a number in the table below, opens these answers in
  the list. Another chart compares the confidence with the share of right answers.
- **Review** has the list of all answers, the lowest confidence first. It can be sorted, and filtered
  by clause type, contract and result. Beside it is the contract of the selected answer, with the
  source passage marked and in view.

**Uncertain** means a confidence below 50%. Then all other candidates in the contract together weigh
more than the chosen one. The limit follows from how the confidence is calculated. It was not chosen
by looking at which answers are right.

The answers can be checked without a mouse. The same actions are buttons above the contract.

| Key | What it does |
|---|---|
| Arrow keys, `Space` | Move in the list, open the answer |
| `Tab` | Go on from the list to the buttons and the contract |
| `A`, `R` | Accept or reject the shown answer. The same key again takes the decision back. |
| `N` | Open the next answer without a decision |

The letters work while the focus is in the list or in the panel with the contract. Next follows the
order and the filters of the list, skips decided answers, and goes on from the top after the end.

**Decisions stay in your browser**, in its local storage, and are never sent to the server. They
hold the id of the answer and "accepted" or "rejected". They survive a reload, and "Reset decisions"
deletes them all after a confirmation. If the browser does not allow local storage, they last until
you close or reload the page, and the page says so. A decision is your own opinion: it changes
neither the model's answer nor the error rates below.
[Decision 5](docs/decisions/0005-decisions-stay-in-the-browser.md) explains how this is ensured.

The answers can be wrong. The confidence says how clearly an answer beat the other candidates in
the same contract, not how likely it is to be right. The page says both.

## Data

`data/` holds 102 real contracts and what legal experts marked in them. The app
uses these marks to show how many answers are right. `make data` creates the files again: it downloads the Contract Understanding Atticus Dataset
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
the last finished answer. `MODEL_THREADS=4 make answers` limits the processor use. The committed
answers were computed on a graphics card in Google Colab with the same code. The authors published
their own results for these contracts together with the model. With the archive in `models/`,
`make test` also checks that all 816 answers have the same text as theirs.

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

The result for the committed answers:

| Clause type | Error rate | Baseline | Wrong passage | Missed clause | False find |
|---|---:|---:|---:|---:|---:|
| Anti-Assignment | 8.8% | 70.6% | 2 | 1 | 6 |
| Cap On Liability | 30.4% | 43.1% | 4 | 0 | 27 |
| Change Of Control | 40.2% | 25.5% | 8 | 1 | 32 |
| Expiration Date | 22.5% | 76.5% | 11 | 1 | 11 |
| Governing Law | 3.9% | 81.4% | 1 | 0 | 3 |
| Notice Period To Terminate Renewal | 31.4% | 15.7% | 4 | 0 | 28 |
| Renewal Term | 18.6% | 25.5% | 1 | 0 | 18 |
| Termination For Convenience | 47.1% | 28.4% | 3 | 0 | 45 |
| **All** | **25.4%** | **45.8%** | **34** | **3** | **170** |

Each clause type has 102 answers, one per contract. The baseline is the error rate of a model that
always says "no clause found".

- **The model rarely misses a clause, but often finds one that is not there.** 170 of the 207 errors
  are false finds. That fits a tool in which a person checks each answer: a wrong find is rejected
  quickly, a missed clause is not noticed.
- **For three clause types, the error rate is higher than the baseline:** Change Of Control, Notice
  Period To Terminate Renewal and Termination For Convenience. They are rare, so always saying "no
  clause found" is often right, but it would never find a single one.
- **Nothing was tuned on these contracts.** A higher limit for showing a passage would probably
  lower the error rate, but choosing it here would make the numbers look better than they are.

### How far the confidence can be trusted

The overview page groups the answers by confidence and shows the share of right ones in each group,
by the same rule as above. The groups add up to the 816 answers and 207 errors of `make score`. This
table puts some of them together:

| Confidence | Clause found | No clause found |
|---|---:|---:|
| below 50% | 59 of 104 right (57%) | 4 of 5 right (80%) |
| 50% to 90% | 58 of 144 right (40%) | 25 of 25 right (100%) |
| 90% to 99% | 48 of 89 right (54%) | 29 of 29 right (100%) |
| 99% or more | 172 of 204 right (84%) | 214 of 216 right (99%) |

- **For a passage, the confidence says little below 99%.** A passage with 80% to 90% is right in 16
  of 39 cases, one with 40% to 50% in 17 of 33.
- **"No clause found" is almost always right**, with any confidence: 272 of 275.
- So a reviewer should check all passages, and not only those with a low confidence.

A low confidence can also mean that two similar passages share it, even if both are right.
[Decision 3](docs/decisions/0003-one-answer-per-question.md) explains how it is calculated.

## Databricks

```bash
make databricks          # load contracts, answers and labels into three tables
make run                 # read the contracts from there, if .env has the settings
make compare-databricks  # compare the tables with the files and time the reads
```

Loading replaces the tables in one transaction: all rows or none. It needs a workspace and a token.
[docs/databricks.md](docs/databricks.md) has the setup for the Free Edition, the meaning of each
column and the reasons for this way of loading.

The app works without Databricks. With the settings, it still starts with the Parquet files and checks
Databricks in the background. It reads contracts from there once Databricks has answered and holds the
same data. If a read then takes more than three seconds, fails, or the daily quota is used up, the
file answers, and the app tries Databricks again after a pause. The page says which source is active.
[The decision record](docs/decisions/0004-databricks-with-a-copy.md) has the reasons and the measured
times.

## Run the Docker image

With Docker you need neither uv nor Python:

```bash
docker build --tag clause-review .
docker run --rm --publish 127.0.0.1:8050:8050 clause-review
```

[`.env.example`](.env.example) lists the settings.

## Hosting

[`render.yaml`](render.yaml) describes the app for the free plan of [Render](https://render.com).
It runs at <https://contract-clause-review-7xon.onrender.com>. Each commit on
`main` is deployed after its checks have passed.

The free plan stops the app after 15 minutes without visitors, so the first visit can take about a
minute. The app there has no settings for Databricks, so it reads the files in the image.

The plan has 512 MB of memory and a tenth of a processor. `make image` starts the app with these
limits, loads the page and opens every contract once. The highest values of three runs:

| | |
|---|---:|
| Highest memory use | 143 MB |
| List of all answers | 401 kB |
| Opening a contract, median | 27 kB in 0.4 s |
| Opening the longest contract | 304 kB |
| Next answer in the same contract | 1 kB |

The page loads without any contract text. Opening an answer loads the text of its contract, and the
next answer in the same contract only sends the new position.

## Development

Running the app needs no Node, because the built contract viewer is in the repository. The checks
and changes to the viewer need [Node 24](https://nodejs.org/en/download). The first run of the tests
downloads a browser for them, which takes 300 MB on the disk.

```bash
make check        # format, lint, types, tests and build
make check-databricks    # test the loading in a real workspace, needs the settings
make compare-databricks  # compare the real tables with data/, needs the settings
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
| `viewer` | The contract viewer and the visitor's decisions, in React and TypeScript, with their tests. |
| `src/contract_viewer` | Both as Dash uses them from Python. Built from `viewer`. |

Fonts, colours and marks of all charts are in `src/clause_review/ui/chart_template.py`. A test checks
their contrast against WCAG AA, and another one fails if a chart sets a colour or font of its own.

Why the viewer is a component of its own, and why its build is in the repository:
[decision 2](docs/decisions/0002-contract-viewer-component.md).

## Licence

The code is under the [MIT](LICENSE) licence, the files in `data/` are under CC BY 4.0.
