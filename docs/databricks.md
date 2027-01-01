# The tables in Databricks

`make databricks` loads the Parquet files in `data/` into three tables, and the app can read the
contracts from them. This page explains the setup in Databricks Free Edition, the tables, and why
they are loaded this way.

Loading and reading were tried in a Free Edition workspace on 31 December 2026, both with the token
for loading. **The token for reading only is untested:** what it allows comes from the Databricks
documentation.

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
8. Run `make compare-databricks`. It compares the tables with the files and changes nothing.
9. Run `make run`. The page says where the contracts are read from.

If the settings are in another file, add its path: `make databricks ENV_FILE=path/to/file`.

## Tokens

Click your user name, then **Settings**, **Developer**, and **Manage** next to **Access tokens**.
Click **Generate new token**. Free Edition allows these tokens.

| | For loading | For reading only |
|---|---|---|
| Used by | `make databricks`, `make check-databricks` | the app, `make compare-databricks` |
| Scope type | **Other APIs** | **BI Tools** |
| Scope | `sql` with **Full access** | `sql:restricted-query`, which this type adds by itself |
| Allows | every SQL statement, also changes to warehouses | only queries; `INSERT`, `CREATE` and `DROP` fail |
| Lifetime | 1 day, and a new one for the next load | 90 days, or as long as the app should use it |

- `sql` comes with **Restricted query** selected, which cannot load. Change it to **Full access**.
- If the page offers **Auto-scope tokens**, turn it off. Such a token can do everything at first.
- `sql` is enough for the upload too. The scope `files` is not needed.
- A scope only limits a token. The user behind it also needs the rights in the catalog:
  `USE CATALOG` and `CREATE SCHEMA`, and **Can use** on the warehouse. The schema and what is in it
  then belong to that user.
- A token without a lifetime expires after 14 days, and one that is not used for 90 days is revoked.
- After a token has expired, the app reads the files and logs the reason.

### The token for the app

Nobody has tried these steps yet.

1. Generate a second token with the scope type **BI Tools**, as in the table. The app only sends
   `SELECT` statements, and it may ask to cancel one that takes longer than a minute.
2. Put it into a file of its own, for example `.env.reading`, with the same other four settings. Git
   ignores only `.env`, so keep this file outside the repository.
3. Run `make compare-databricks ENV_FILE=path/to/.env.reading`. It uses the same code as the app, so
   if it passes, the token is enough.
4. Run `make databricks ENV_FILE=path/to/.env.reading`. It has to fail, because the token must not
   be able to change the tables.
5. Give the app the five `DATABRICKS_` variables. On Render they belong under **Environment** of the
   service, not into `render.yaml`. The page should then say after about a minute that contracts are
   read from Databricks. If not, the log has the reason.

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

## How the app reads

The app reads the contracts with SQL over one connection. It uses the tables only while they hold the
same answers and contracts as the files, and the files whenever Databricks is slow or fails.
[Decision 4](decisions/0004-databricks-with-a-copy.md) explains when it switches and how long it
waits. It never reads `labels`.

After a load with new data, deploy the same files. Until then the app reads the files it has, and its
log says that Databricks holds other data.

## Limits

- Free Edition has a daily quota. After it is used up, nothing runs until the next day. A load that
  is cut off this way changes nothing and can be repeated. The app then reads the files.
- An existing table keeps its columns and explanations. After a change to them in
  `databricks_tables.py`, drop the table and load again.
- Free Edition is for non-commercial use, and Databricks may delete accounts that are not used for a
  long time. The Parquet files stay the source.
