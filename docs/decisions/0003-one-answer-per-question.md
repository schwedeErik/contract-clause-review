# 3. All windows compete for one answer

Status: accepted

## Context

The model reads 512 tokens at once, and most contracts are longer. So each contract is cut into
windows that overlap, and the model is asked the same question about each window. For every token of
a window it returns two scores: how well an answer starts there, and how well it ends there. The
first token of the input stands for "there is no answer here".

A reviewer needs one answer per clause type and a number that says how sure the model is. The model
does not give either. They depend on how the scores of all windows are combined.

## Options

1. **The method of the CUAD authors.** The best passages of all windows compete by their raw score.
   "No clause found" competes with the lowest score it got in any window. The confidence is the
   winner's share among the best 20 candidates.
2. **Shares per window.** Turn the scores of each window into shares first and take the highest
   share. It is simpler, but a window in which everything scores low still has a clear winner, and
   the shares of two windows do not say which of them is better.
3. **Only "clause" against "no clause" as confidence.** Compare the best passage with "no clause
   found" and leave the other passages out. The number is easier to explain, but it hides that the
   model hesitates between two passages, and it would be our own invention.
4. **A limit for "no clause found", chosen by results.** Give a passage only if it is ahead by some
   margin. A good margin can only be found with labelled contracts. The only ones this project has
   are the 102 test contracts, and a margin chosen on them would make the error rate on the same
   contracts look better than it is.

## Decision

Option 1, with the authors' settings and without a margin. It was chosen before any error rate was
known.

1. A window takes what the question leaves of the 512 tokens. The next one starts 256 tokens later.
2. In each window, the 20 best starts and the 20 best ends are combined. The score of a passage is
   the score of its start plus the score of its end.
3. Windows overlap, so most starts are seen twice. Only the window that shows the most text around
   a start may propose it.
4. "No clause found" has the lowest score it got in any window: one window with a clause is enough.
5. The 20 best candidates stay, and "no clause found" always stays with them. The highest score is
   the answer.
6. The confidence is the share of the answer when the scores of these candidates are turned into
   shares of 1 (softmax).

The method comes from
[`utils.py`](https://github.com/TheAtticusProject/cuad/blob/67faa0e6023b04fcaae6cc09497ab00e5d63a2a2/utils.py),
[`run.sh`](https://github.com/TheAtticusProject/cuad/blob/67faa0e6023b04fcaae6cc09497ab00e5d63a2a2/run.sh)
and the defaults in `train.py` by the CUAD authors. That repository has no licence file, so the code
here is written from scratch. `tests/data/original_method.json` holds results of the authors' code
for invented scores, and a test compares them with the results here. The archive of the model also
contains the authors' results for the test contracts. All 816 committed answers have the same text,
and no confidence differs by more than 0.01 (`tests/test_committed_data.py`, with the archive in
`models/`).

Two things differ on purpose:

- **Whole words.** An answer here always consists of whole words, with the punctuation that touches
  them. The original does the same if the answer contains punctuation. Otherwise it can cut a word,
  and "Irish" and "I" become two candidates that take shares from each other. In the committed
  answers, this changed no text.
- **The text of the contract.** The original joins the words of an answer with single spaces. Here
  the answer is the exact text at its position, with its line breaks. The app needs the position to
  mark the passage.

Questions longer than 64 tokens lose their end. That is the authors' default, so the model was
trained with the same shortened questions. It affects Change Of Control, whose question stops in
the middle, and Cap On Liability, which loses its last token.

## Consequences

What the confidence says: how clearly the answer beat the other candidates in the same contract.
What it does not say:

- **It is not the chance that the answer is right.** Nothing connects "0.9" with "right nine times
  out of ten". That has to be measured with the expert labels, and
  [the result](../results.md#how-far-the-confidence-can-be-trusted) is that it is not.
- **Similar passages split their share.** If "ends on 1 May" and "ends on 1 May 2027" score the
  same, each gets half. A low confidence can mean "where exactly?" instead of "is it there at all?".
- **"No clause found" never splits.** It is a single candidate, so its confidence and that of a
  passage do not compare well.
- **"No clause found" can win with less than one half.** Many passages can have a larger share
  together while each of them is behind.

What the method does to the answers:

- **Only one passage is shown.** A contract can have several clauses of a type. The others are lost.
- **It finds too much rather than too little.** A single window in which "no clause found" scores
  low is enough to weaken it for the whole contract, and long contracts have many windows. The
  authors also trained with about as many windows with a clause as without, while most windows of a
  real contract have none. `make score` shows the result: 170 false finds and 3 missed clauses.
- **The result depends on the settings.** So the command saves finished answers together with an id
  made of the settings, the model, the questions and the contracts, and continues only with answers
  that have the same id.
