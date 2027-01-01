# Changelog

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
