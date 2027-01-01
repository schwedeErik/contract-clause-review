# Contracts, expert labels and model answers

`make data` writes the contracts and labels in this folder, `make answers` the answers.

| File | One row per | Columns |
|---|---|---|
| `contracts.parquet` | contract | `contract_id`, `title`, `text` |
| `labels.parquet` | passage marked by the experts | `contract_id`, `clause_type`, `start`, `end`, `text` |
| `answers.parquet` | contract and clause type | `answer_id`, `contract_id`, `clause_type`, `confidence`, `start`, `end`, `text` |

`start` and `end` are Python string indexes into the contract's `text`, and `end` is exclusive:
`text[start:end]` is the text of the label or answer. A contract without a label for a clause type
is one in which the experts marked nothing. An answer without `start`, `end` and `text` is "no
clause found".

## What is in it

The test set has 102 contracts. `make data` prints these numbers:

| Clause type | Contracts with it | Labels |
|---|---:|---:|
| Expiration Date | 78 | 83 |
| Renewal Term | 26 | 31 |
| Notice Period To Terminate Renewal | 16 | 18 |
| Governing Law | 83 | 90 |
| Termination For Convenience | 29 | 41 |
| Anti-Assignment | 72 | 137 |
| Change Of Control | 26 | 62 |
| Cap On Liability | 44 | 118 |

Notice Period To Terminate Renewal is in only 16 contracts. One contract more or less changes a
share of them by about six percentage points, so results for this type are only a rough hint.

## Names of the contracts

`title` is the title from CUAD. Most titles are names of files, such as
`HERTZGLOBALHOLDINGS,INC_07_07_2016-EX-10.4-INTELLECTUAL PROPERTY AGREEMENT`. The page shows a name
instead: "Hertz Global Holdings: Intellectual Property Agreement".

The names are written by hand in
[contract_names.csv](../src/clause_review/data/contract_names.csv), because no rule can find the
words in `HERTZGLOBALHOLDINGS`. They say who published the contract and what it is, and leave out
the legal form, the date and the number of the exhibit. Where one company has two contracts of the
same kind, a number from the title stays. `tests/test_contract_names.py` compares each name with its
title and text.

## Source and licence

The contracts and labels come from the
[Contract Understanding Atticus Dataset](https://www.atticusprojectai.org/cuad) (CUAD) by
The Atticus Project, published under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/):

> Dan Hendrycks, Collin Burns, Anya Chen, Spencer Ball. CUAD: An Expert-Annotated NLP Dataset for
> Legal Contract Review. 2021. <https://arxiv.org/abs/2103.06268>

Changes: only the test set and eight of the 41 clause types are kept, contracts have a short id,
and the format is Parquet instead of JSON. Contract texts, titles and labels are unchanged.

The answers come from `roberta-base`, a model that the same authors trained on the other CUAD
contracts and published under the same licence:

> Dan Hendrycks, Collin Burns, Anya Chen, Spencer Ball. CUAD Finetuned Models. 2021.
> <https://zenodo.org/records/4599830>

Nobody has corrected them, so many are wrong. `make score` shows how many.
