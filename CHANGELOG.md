# Changelog

## 0.1.0 (2026-12-31)

The first version: a page for checking what a published model found in 102 real, public contracts.

- **Answers with their source.** The list shows 816 answers, one for each contract and clause type,
  with the lowest confidence first. Selecting one opens the contract with the passage marked and in
  view. The list can be sorted, filtered and used by keyboard.
- **Confidence at a glance.** A chart shows the confidence of every answer by clause type.
- **Real data.** The contracts and expert labels come from CUAD, and the answers from the RoBERTa
  model that its authors published. `make data` and `make answers` create the files again.
- **An honest error rate.** `make score` compares the answers with the expert labels and with a model
  that always says "no clause found".
- **Databricks with a copy.** `make databricks` loads the data into three tables. With the settings,
  the app reads the contracts from there and switches to the files if Databricks is slow, fails or
  has no quota left. The page says which source is active.
- **Runs anywhere.** `make run`, a Docker image, and a live demo on a free host.

Known limits: nobody has corrected the answers, and the app cannot record corrections yet. The live
demo reads the files, because it has no settings for Databricks.
