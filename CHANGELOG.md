# Changelog

## 1.3.0 (2027-01-01)

- **Why an answer is wrong.** A switch above the contract compares the answer with the legal experts.
  One sentence says if it is right and why, and the contract shows what the model and what the experts
  marked, also where the two overlap. Buttons go to each passage.
- **All errors are a click away.** The numbers of right and wrong answers on the overview link to the
  list, and the list has a filter for each kind of error.
- **Readable contract names,** such as "Hertz Global Holdings: Intellectual Property Agreement",
  instead of the names of files.
- **Filters that can be read on a phone.** Each one has a line of its own there.

## 1.2.0 (2027-01-01)

- **A review planner.** A point on a curve sets how many answers a person checks, the least confident
  first. A sentence says how many errors they find, also for a single clause type, and a link opens
  exactly these answers. It works with the mouse, a finger and the keyboard.
- **New charts.** They need no grid, no hatching and no legend by Plotly to be read. Bars stand on a
  track for all contracts, the share of right answers is a line with a soft area for its interval,
  and each clause type shows its median confidence.
- **From a dot to its source.** A click on a dot opens this answer with its marked passage. If the
  filters leave only one answer, it opens by itself.
- **Easier to hit and to read.** The whole row of a bar can be clicked. No text of a chart is cut off
  down to a width of 320 pixels. The third chart has a table too.

## 1.1.0 (2027-01-01)

- **A new look.** The list and the contract fill the window side by side, and each one scrolls by
  itself. The contract has a font for reading. Yellow always means "look here": the marked passage,
  the selected answer, the current page and the wrong answers.
- **A light and a dark mode.** The app starts in the mode of the system. A switch in the header
  changes it, and the browser remembers the choice. Tests check the contrast in both modes.
- **The result first.** The overview starts with the share of right answers and the three kinds of
  error. The tables below the charts are closed until somebody opens them.

## 1.0.0 (2026-12-31)

The same functions as 0.1.0, explained for somebody who sees the project for the first time.

- **A shorter README,** with a diagram of the parts, the main decisions and the known limits.
- **Details on their own pages:** [the results](docs/results.md) with the error rates and the
  confidence, and [Docker and hosting](docs/hosting.md) with the measured memory and sizes.
- **Checked numbers.** A test calculates the error rates in the README and in the results again from
  the committed answers.

## 0.1.0 (2026-12-31)

The first version: a page for checking what a published model found in 102 real, public contracts.

- **Answers with their source.** The review page lists 816 answers, one for each contract and clause
  type, with the lowest confidence first. Selecting one opens the contract with the passage marked
  and in view. The list can be filtered by clause type, contract and result.
- **Accept or reject by keyboard.** Decisions stay in the visitor's browser and never reach the
  server.
- **An overview.** It shows per clause type how many answers are uncertain or "no clause found", and
  leads to them in the list. Another chart compares the confidence with the share of right answers.
- **Real data.** The contracts and expert labels come from CUAD, and the answers from the RoBERTa
  model that its authors published. `make data` and `make answers` create the files again.
- **An honest error rate.** `make score` compares the answers with the expert labels and with a model
  that always says "no clause found".
- **Databricks with a copy.** `make databricks` loads the data into three tables. With the settings,
  the app reads the contracts from there and switches to the files if Databricks is slow, fails or
  has no quota left. The page says which source is active.
- **Easy to run.** `make run`, a Docker image, and a live demo on a free host.

Known limits: decisions cannot be shared or exported, and they change neither the answers nor the
error rates. The live demo reads the files, because it has no settings for Databricks.
