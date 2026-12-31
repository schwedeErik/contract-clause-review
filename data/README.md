# Prepared contracts and expert labels

`make data` writes the Parquet files in this folder.

| File | One row per | Columns |
|---|---|---|
| `contracts.parquet` | contract | `contract_id`, `title`, `text` |
| `labels.parquet` | passage marked by the experts | `contract_id`, `clause_type`, `start`, `end`, `text` |

`start` and `end` are Python string indexes into the contract's `text`, and `end` is exclusive:
`text[start:end]` is the text of the label. A contract without a row for a clause type is one in
which the experts marked nothing.

## Source and licence

The contracts and labels come from the
[Contract Understanding Atticus Dataset](https://www.atticusprojectai.org/cuad) (CUAD) by
The Atticus Project, published under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/):

> Dan Hendrycks, Collin Burns, Anya Chen, Spencer Ball. CUAD: An Expert-Annotated NLP Dataset for
> Legal Contract Review. 2021. <https://arxiv.org/abs/2103.06268>

Changes: only the test set and eight of the 41 clause types are kept, contracts have a short id,
and the format is Parquet instead of JSON. Contract texts and labels are unchanged.
