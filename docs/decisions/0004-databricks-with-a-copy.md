# 4. Databricks is used only while it is fast and holds the same data

Status: accepted

## Context

The contracts and answers are in tables in Databricks and in Parquet files in the repository. The app
should read from Databricks, but the page has to work without it:

- **Free Edition has one small warehouse and a daily quota.** After ten minutes without a query the
  warehouse stops, and when the quota is used up, nothing runs until the next day.
- **The free host has a tenth of a processor.** There, the connector for Databricks is slow to load
  and to connect, but reading is not:

| | Full processor | A tenth |
|---|---:|---:|
| Load the connector | 1.4 s | 14.8 s |
| Connect and read all answers | 2.2 s | 5.7 s |
| Read one contract from Databricks, median | 0.28 s | 0.52 s |
| Read one contract from Databricks, slowest of 102 | 2.25 s | 3.41 s |
| Read one contract from the files, median | 0.03 s | 0.21 s |

`make compare-databricks` prints these times, and
`systemd-run --user --scope -p CPUQuota=10% make compare-databricks` does it with a tenth of a
processor (Linux). Measured on a laptop on 31 December 2026, with a running warehouse. When the
warehouse had stopped, the whole check took 12.4 s (timed once, at full speed, with the connector
already loaded).

- **The server loads the app and then forks** (gunicorn with `--preload`) and answers with four
  threads. A connection does not survive a fork, and two threads must not share one.
- **The tables can hold other data than the files,** for example after a load that was not deployed.

## Options

When to ask Databricks:

1. **With each click, and wait.** Simple, but the first visitor would wait for the connector and the
   warehouse, which on the free host is most of a minute.
2. **At the start of the app.** Then a wrong host name or a used-up quota delays the start, and the
   host takes an app that does not answer `/health` for broken.
3. **In the background, when somebody opens the page.** The files answer until Databricks is ready.

What to do if the data differs:

1. **Show the data of whichever source is active.** Then a switch can put an answer next to the text
   of another version. Preventing that needs a version in every request and a page that reloads.
2. **Use Databricks only while it holds the same data as the files.** Nothing on the page depends on
   the source, but data that is only in Databricks is never shown.

## Decision

Option 3 for the time, and option 2 for the data.

- **The app starts with the files** and asks nobody. `/health` never depends on Databricks.
- **The check.** When somebody opens the page, a background thread connects and compares all answers,
  all labels and the SHA-256 of every contract text, which Databricks computes. If all are equal,
  contracts come from Databricks from then on.
- **Each contract is checked again.** The tables can be loaded again at any time, so the text that
  arrives must have the SHA-256 of the file's text. Otherwise the file is shown.
- **A visitor waits at most 3 seconds.** That is several times the usual read. After that, or after
  any error, the file answers, and the app stays with the files. A rare read on a healthy warehouse
  takes longer, as the table shows. Then the visitor gets the same text from the file, which is
  better than a longer wait each time Databricks is really away.
- **The pause before the next check** is one minute after a failure and doubles up to an hour. It
  starts again at one minute only after a visitor got a contract from Databricks in time. So a short
  fault ends soon, a used-up quota is asked about once an hour, and a host that is too slow does not
  switch back and forth. Only a visitor starts a check, so an unused app does not wake the warehouse.
- **One connection, opened after the fork and kept.** Opening one for each click costs more than the
  reading. The threads take turns. After an error, the next check opens a new one.
- **Limits for what nobody waits for.** A request to Databricks ends after 30 seconds and a statement
  is cancelled after 60, because the connector's own limit is 15 minutes, and none for a statement
  that is queued.
- **The log has one line for each change,** with the reason and without the token. The connector's
  own log is off, because its lines can hold secrets.

## Consequences

- The page and the decisions of a reviewer do not depend on the source. But Databricks adds no data
  that the files lack: it shows that the app can work with a real warehouse.
- After new data is loaded, the app reads the files until it is deployed with the same files. The
  log then says that Databricks holds other data.
- On the free host, clicks are slower while the connector loads, because it shares the tenth of a
  processor with the page. This happens once per start, and only with settings for Databricks.
- The connector's client needs about 86 MB by itself
  (`/usr/bin/time -f "%M kB" .venv/bin/python -c "import databricks.sql.client"`). It is loaded with
  the first connection, so an app without settings does not pay for it.
- After ten quiet minutes the warehouse stops. The next click then waits 3 seconds and gets the file,
  and the warehouse starts again. The first click after the pause of a minute brings Databricks back.
- While a page is open, it asks the app once a minute for the active source, because another visitor
  can be the one who notices a fault. That keeps the free host awake, but only if Databricks is set
  up, and it does not ask Databricks.
