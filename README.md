# Contract clause review

A Dash app for checking what a model found in business contracts: its answer, its confidence and the
passage the answer comes from.

**[Open the live demo](https://contract-clause-review-7xon.onrender.com)** (the first visit can take
about a minute).

It shows real data: 102 public contracts, and what a published RoBERTa model answered about eight
clause types in each of them. Legal experts marked the same contracts, so the app can also show how
often the model is right.

![A recording in the dark mode: a point moves along a curve, and a sentence says how many errors a person finds who checks that many answers](docs/images/planner.gif)

![The review page in the dark mode: the list shows the answers with the wrong passage, and the contract shows that the model marked the effective date and the experts the termination date](docs/images/review.jpg)

![The overview in the light mode: how many answers are right, the three kinds of error, and the review planner](docs/images/overview.jpg)

![A chart in the dark mode with one dot per answer: the confidence of each clause type, its median, and the label of one answer](docs/images/confidence.jpg)

- **Overview** shows how often the model is right, with a link to the answers of each kind of error,
  and how many errors a person finds who checks only some answers. Move the point, and a link opens
  these answers. Other charts show where the model found nothing or is uncertain. A click on a bar
  opens its answers in the list, and a click on a dot opens one answer with its passage. Each chart
  has a table with its numbers.
- **Review** lists all answers, the lowest confidence first. Beside the list is the contract, with the
  source passage marked and in view. Each answer can be accepted or rejected.
- **Compare with the experts** is a switch above the contract. It says if the answer is right and why,
  and marks what the experts marked. It starts switched off, so that you can judge for yourself first.
- **Light and dark mode:** the app starts in the mode of the system, and a switch changes it.

## Quick start

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and `make`.

```bash
git clone https://github.com/schwedeErik/contract-clause-review.git
cd contract-clause-review
make run
```

Then open <http://127.0.0.1:8050>. It needs no account, no settings and no Node. With Docker instead:
[docs/hosting.md](docs/hosting.md).

The review page works without a mouse:

| Key | What it does |
|---|---|
| Arrow keys, `Space` | Move in the list, open the answer |
| `Tab` | Go on from the list to the buttons and the contract |
| `A`, `R` | Accept or reject the shown answer. The same key again takes the decision back. |
| `N` | Open the next answer without a decision |

## How good the answers are

```bash
make score   # error rate per clause type, and the kinds of error
```

| | |
|---|---:|
| Answers, one per contract and clause type | 816 |
| Wrong answers | 207 (25.4%) |
| of these: a clause found that is not there | 170 |
| of these: the wrong passage | 34 |
| of these: a clause missed | 3 |
| Wrong if the answer were always "no clause found" | 45.8% |

- **The model rarely misses a clause, but often finds one that is not there.** So it can help a
  person who checks each answer, but it cannot replace them.
- **For three of the eight clause types, it is wrong more often than "no clause found" would be.**
- **For a passage, the confidence says little below 99%:** between 50% and 90%, 58 of 144 passages are
  right. So a reviewer should check all of them, and not only the uncertain ones.
- **Somebody with little time should start with the lowest confidence.** The first 204 answers, a
  quarter, hold 95 of the 207 errors. A random quarter would hold about 52. Cap On Liability is an
  exception: there, the first quarter holds 6 of 31 errors, and a random one about 8.

[docs/results.md](docs/results.md) has the numbers per clause type and per confidence, the rule for
"right", and how to run the model again.

## How it works

```mermaid
flowchart TB
    subgraph before["Done once, the results are in data/"]
        direction LR
        cuad["CUAD: contracts<br>and expert labels"] --> prepare["make data"] --> ask["make answers"]
        model["Published<br>RoBERTa model"] --> ask
    end
    before --> files[("Parquet files")]
    files -- "make databricks" --> tables[("Databricks tables")]

    subgraph server["Python server"]
        direction LR
        data["<b>data</b><br>one interface,<br>two sources"] --> domain["<b>domain</b><br>rules without<br>a framework"] --> ui["<b>ui</b><br>Dash pages,<br>Plotly charts"]
    end
    files --> server
    tables -. "if set up, and while fast and equal" .-> server

    subgraph browser["Browser"]
        direction LR
        viewer["<b>viewer</b> in React and TypeScript:<br>contract, decisions, review planner"] --> storage[("Local storage")]
    end
    server --> browser
```

| Folder | Job |
|---|---|
| `src/clause_review/domain` | Contracts, answers and rules. Imports no framework. |
| `src/clause_review/data` | Reads and writes contracts, answers and expert labels. |
| `src/clause_review/ui` | The Dash pages. All charts share the Plotly template in `chart_template.py`, which has the colours for both modes. |
| `src/clause_review/model` | Reads the published model and runs it. Not used by the app. |
| `viewer` | The contract viewer, the visitor's decisions and the review planner, in React and TypeScript, with their tests. |
| `src/contract_viewer` | The same as Dash uses them from Python. Built from `viewer`. |
| `scripts` | The check of the Docker image. |

### Main decisions

1. [An answer is right from half of the words](docs/decisions/0001-scoring-rule.md). The rule is the
   one of the CUAD authors, with a list of what it hides.
2. [The contract viewer is a component of its own](docs/decisions/0002-contract-viewer-component.md),
   because Dash cannot scroll to a passage inside an element.
3. [All windows of a contract compete for one answer](docs/decisions/0003-one-answer-per-question.md).
   That defines the confidence. Nothing was tuned on the test contracts.
4. [Databricks is used only while it is fast and holds the same data](docs/decisions/0004-databricks-with-a-copy.md).
   Otherwise the Parquet files answer, and the page says which source is active.
5. [Decisions stay in the browser, outside Dash](docs/decisions/0005-decisions-stay-in-the-browser.md),
   because Dash sends what a callback names to the server.
6. [The review planner uses Plotly.js directly](docs/decisions/0006-review-planner-component.md), so a
   point can be dragged along a curve without asking the server. Its look comes from Python.

### Databricks

The app works without it. With the settings, it starts with the Parquet files and reads contracts from
Databricks once that has answered and holds the same data. If Databricks is slow, fails or has no
quota left, the files answer again. [docs/databricks.md](docs/databricks.md) has the setup for the
Free Edition, the tables and the tokens.

```bash
make databricks          # load contracts, answers and labels into three tables
make run                 # read the contracts from there, if .env has the settings
make compare-databricks  # compare the tables with the files and time the reads
```

## Tests

```bash
make check   # format, lint, types, tests and build, for Python and TypeScript
make fix     # format the code and repair what the linter can repair
```

This needs [Node 24](https://nodejs.org/en/download) too. The first run downloads a browser for the
tests, which takes 300 MB on the disk. GitHub Actions runs `make check` and `make image` on every pull
request. The tests need no network and no Databricks, and use invented contracts.

Most tests are about the rules in `domain` and the logic in `viewer`. Some run both data sources
through the same cases. A few follow the main paths in a real browser, also at the width of a phone,
and check the pages with [axe-core](https://github.com/dequelabs/axe-core) for accessibility.

These run on request:

```bash
make image             # build the Docker image and check it with the limits of the free host
make check-databricks  # test the loading in a real workspace, needs the settings
make check-model       # test the code around the model, installs PyTorch first
make viewer            # build the browser code again after a change in viewer/
```

## Known limits

- **Nobody has corrected the answers.** About one in four is wrong.
- **One answer per contract and clause type.** If a contract has several such clauses, only the
  comparison with the experts shows the others.
- **Decisions are for the visitor alone.** They are not sent, shared or exported, and deleting the
  data of the site deletes them.
- **No login and no roles.** The app shows public data and stores nothing on the server.
- **The live demo reads the Parquet files.** It has no settings for Databricks.
- **Checked in Chromium only.** No other browser, real phone or real screen reader was used.

## Data, model and licence

The code is under the [MIT](LICENSE) licence. The files in `data/` are under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and [data/README.md](data/README.md)
describes them and their changes:

- The contracts and labels come from CUAD by The Atticus Project: Hendrycks, Burns, Chen and Ball,
  [CUAD: An Expert-Annotated NLP Dataset for Legal Contract Review](https://arxiv.org/abs/2103.06268),
  2021.
- The answers come from a model by the same authors:
  [CUAD Finetuned Models](https://zenodo.org/records/4599830), 2021.

The fonts are [Instrument Sans](https://github.com/Instrument/instrument-sans) and
[Source Serif 4](https://github.com/adobe-fonts/source-serif), both under the SIL Open Font License.
Their licences are next to them in `src/clause_review/ui/assets/fonts`.
