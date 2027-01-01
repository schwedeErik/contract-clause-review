# The tables in Databricks

`make databricks` loads the Parquet files in `data/` into three tables. This page explains the
setup in Databricks Free Edition, the tables, and why they are loaded this way.

**Not tried in a real workspace yet.** The steps and permissions come from the Databricks
documentation, read on 31 December 2026. The tests use an imitation of Databricks.

## Setup

1. Create an account for [Free Edition](https://docs.databricks.com/aws/en/getting-started/free-edition).
   It comes with a workspace and allows one SQL warehouse, size 2X-Small.
2. In the sidebar under **SQL**, open **SQL Warehouses**, click the warehouse and open
   **Connection details**. Note **Server hostname** and **HTTP path**.
3. In the sidebar, open **Catalog** and note the name of the catalog for your own data. It is often
   `workspace`. The command creates the schema in it, but not the catalog.
4. Create the token for loading, as described below.
5. Copy `.env.example` to `.env` and fill in the five `DATABRICKS_` lines. Git ignores `.env`.
6. Run `make check-databricks`. It loads invented data into a schema of its own, checks it and
   removes that schema.
7. Run `make databricks`.

If the settings are in another file, add its path: `make databricks ENV_FILE=path/to/file`.

## Tokens

Click your user name, then **Settings**, **Developer**, and **Manage** next to **Access tokens**.
Click **Generate new token**. The documentation does not say whether Free Edition allows these
tokens. If the button is missing or refuses, stop here: this project has no other way to sign in
yet.

| | For loading | For reading only |
|---|---|---|
| Used by | `make databricks`, `make check-databricks` | the app, once it reads from Databricks |
| Scope type | **Other APIs** | **BI Tools** |
| Scope | `sql` with **Full access** | `sql:restricted-query`, which this type adds by itself |
| Allows | every SQL statement, also changes to warehouses | only queries; `INSERT`, `CREATE` and `DROP` fail |
| Lifetime | 1 day, and a new one for the next load | as short as the app allows |

- `sql` comes with **Restricted query** selected, which cannot load. Change it to **Full access**.
- If the page offers **Auto-scope tokens**, turn it off. Such a token can do everything at first.
- The documentation does not say whether the upload needs more than `sql`. If only the upload is
  refused, add the scope `files` with **Full access**.
- A scope only limits a token. The user behind it also needs the rights in the catalog:
  `USE CATALOG` and `CREATE SCHEMA`, and **Can use** on the warehouse. The schema and what is in it
  then belong to that user.
- A token without a lifetime expires after 14 days, and one that is not used for 90 days is revoked.

Sources: [personal access tokens](https://docs.databricks.com/aws/en/dev-tools/auth/pat),
[scope modifiers](https://docs.databricks.com/aws/en/dev-tools/auth/scope-modifiers),
[API scopes](https://docs.databricks.com/api/workspace/scopes).

## Tables

All columns have these explanations in Databricks too (`DESCRIBE TABLE`).

**`contracts`**: one row per contract.

| Column | Type | Meaning |
|---|---|---|
| `contract_id` | `STRING` | short id, unique |
| `title` | `STRING` | title in CUAD |
| `text` | `STRING` | full text, unchanged |

**`answers`**: what the model found, one row per contract and clause type.

| Column | Type | Meaning |
|---|---|---|
| `answer_id` | `STRING` | id of the answer, unique |
| `contract_id`, `clause_type` | `STRING` | the question: which clause in which contract |
| `confidence` | `DOUBLE` | how sure the model is, from 0 to 1 |
| `start`, `end`, `text` | `BIGINT`, `BIGINT`, `STRING` | the passage, or all three null for "no clause found" |

**`labels`**: one row per passage that legal experts marked. No row means they marked nothing.

| Column | Type | Meaning |
|---|---|---|
| `contract_id`, `clause_type` | `STRING` | which clause in which contract |
| `start`, `end`, `text` | `BIGINT`, `BIGINT`, `STRING` | the passage |

`start` and `end` count characters from 0, and `end` is exclusive. In Python the passage is
`text[start:end]`. SQL counts from 1: ``substring(text, start + 1, `end` - start)``.

The schema also has a volume named `upload` with the last uploaded files.

## How loading works

1. Read the three files and check them: no file is missing or empty, no id is there twice, and every
   passage is at its position in the contract. Nothing is sent before that.
2. Create the schema, the volume and the empty tables if they do not exist.
3. Upload the files to the volume.
4. In one transaction, replace the rows of each table from its file, read all rows back and compare
   them with the file. Commit only if every row is equal.

If anything fails, the transaction is discarded and the tables keep their earlier rows. After a
first run that fails, they are empty or do not exist.

| Option | Why it was chosen or not |
|---|---|
| Upload the files, then `INSERT OVERWRITE` | **Chosen.** A contract has up to 300,768 characters, and here no text passes through an SQL statement. Repeating it replaces the rows. |
| `COPY INTO` | Made for adding new files. It skips a file it has already loaded, even if the file has changed since, so a second load would keep old rows. |
| `INSERT` with parameters | Needs many statements, and each carries long texts. |

The transaction covers all three tables, so answers never belong to other contracts than the ones
next to them. It needs tables with
[catalog commits](https://docs.databricks.com/aws/en/tables/features/catalog-commits), which the
command turns on when it creates them.

## Limits

- Free Edition has a daily quota. After it is used up, nothing runs until the next day. A load that
  is cut off this way changes nothing and can be repeated.
- An existing table keeps its columns and explanations. After a change to them in
  `databricks_tables.py`, drop the table and load again.
- Free Edition is for non-commercial use, and Databricks may delete accounts that are not used for a
  long time. The Parquet files stay the source.
