# What the model answered, and how good it is

## The answers

```bash
make data      # download CUAD, and write its contracts and labels to data/
make answers   # ask the model about every contract, and write data/answers.parquet
```

Both files are in the repository, so the app needs neither command.

`make data` downloads the Contract Understanding Atticus Dataset (18 MB), checks it against a pinned
SHA-256, takes its test set and keeps eight clause types.

The model is a RoBERTa that the authors of CUAD trained to find clauses. For each of the 102
contracts and eight clause types, it gives one answer: a passage or "no clause found", with a
confidence. [Decision 3](decisions/0003-one-answer-per-question.md) explains how the answer is chosen
and what the confidence does not say.

Before the first run of `make answers`, download
[`roberta-base.zip`](https://zenodo.org/records/4599830/files/roberta-base.zip) (447 MB) and save it
as `models/roberta-base.zip`. The command checks it against a pinned checksum. The model libraries
are in a dependency group of their own, so neither the app nor its Docker image contains them.

The run takes hours without a graphics card. If it is interrupted, the same command continues after
the last finished answer. `MODEL_THREADS=4 make answers` limits the processor use. The committed
answers were computed on a graphics card in Google Colab with the same code. The authors published
their own results for these contracts together with the model. With the archive in `models/`,
`make test` also checks that all 816 answers have the same text as theirs.

## The error rate

```bash
make score   # error rate per clause type, with the number of answers and the kinds of error
```

An answer is right if it shares enough words with a passage that the experts marked: at least half
of all words in the two texts. "No clause found" is right if the experts marked nothing. The rule
comes from the authors of [CUAD](https://github.com/TheAtticusProject/cuad).
[Decision 1](decisions/0001-scoring-rule.md) explains it and what it hides.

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
- **Nine of the 34 wrong passages overlap a passage of the experts,** but share less than half of the
  words with it. The other 25 are somewhere else in the contract.
- **For three clause types, the error rate is higher than the baseline:** Change Of Control, Notice
  Period To Terminate Renewal and Termination For Convenience. They are rare, so always saying "no
  clause found" is often right, but it would never find a single one.
- **Everybody can look at the errors.** The overview page links to the answers of each kind, and the
  review page shows the passage of the model and those of the experts in the same contract.
- **Nothing was tuned on these contracts.** A higher limit for showing a passage would probably
  lower the error rate, but choosing it here would make the numbers look better than they are.

## How far the confidence can be trusted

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

## How far checking some of the answers gets

The review planner on the overview page sorts the answers by confidence, the lowest first, and counts
the errors up to each of them. This is the first quarter of each clause type, 26 of 102 answers:

| Clause type | Errors | In the first quarter | In a random quarter, about |
|---|---:|---:|---:|
| Anti-Assignment | 9 | 3 | 2 |
| Cap On Liability | 31 | 6 | 8 |
| Change Of Control | 41 | 16 | 10 |
| Expiration Date | 23 | 17 | 6 |
| Governing Law | 4 | 2 | 1 |
| Notice Period To Terminate Renewal | 32 | 17 | 8 |
| Renewal Term | 19 | 11 | 5 |
| Termination For Convenience | 48 | 18 | 12 |
| **All, 204 of 816 answers** | **207** | **95** | **52** |

- **The order helps, because the answers with 99% or more are mostly right.** It does not mean that
  the confidence is the chance of being right, as the table above shows.
- **It helps most for the Expiration Date, and not for Cap On Liability.** Some clause types have few
  errors, so their numbers are weak evidence.
- **The planner assumes that a person notices every error in an answer they check.** Other contracts
  can turn out differently.

The page calls an answer **uncertain** if its confidence is below 50%. Then all other candidates in
the contract together weigh more than the chosen one. The limit follows from how the confidence is
calculated. It was not chosen by looking at which answers are right.

A low confidence can also mean that two similar passages share it, even if both are right.
