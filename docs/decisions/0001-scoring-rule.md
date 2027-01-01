# 1. An answer is right from half of the words

Status: accepted

## Context

For each contract and clause type, the model gives one answer: a passage or "no clause found".
Legal experts marked the right passages in the CUAD contracts, sometimes several for one clause
type. The model rarely marks exactly the same characters, so "right" needs a rule. Every error
rate in this project depends on it.

## Options

1. **Same text.** Easy to explain, but one more word at the edge makes an answer wrong.
2. **Overlap of the positions.** Strict about the place, but a clause that the contract repeats
   counts only where the experts marked it.
3. **Overlap of the words, with the limit of the CUAD authors.** Not our invention, and it accepts
   small differences at the edges. It knows nothing about place, order or meaning.

## Decision

Option 3. Both texts become sets of words. The answer is right if the shared words are at least
half of all words in both sets (Jaccard, at least 0.5) for at least one label. "No clause found" is
right only if the experts marked nothing.

The rule and the cleaning of the text come from `get_jaccard` and `IOU_THRESH` in
[`evaluate.py`](https://github.com/TheAtticusProject/cuad/blob/67faa0e6023b04fcaae6cc09497ab00e5d63a2a2/evaluate.py)
by the CUAD authors: remove `.,;:`, ignore case, turn `/` into a space, split at each space. That
repository has no licence file, so the code here is written from scratch.

Five outcomes are counted apart, because they mean different things to a reviewer:

| | Experts marked a passage | Experts marked nothing |
|---|---|---|
| **Model gives a passage** | right passage or wrong passage | false find |
| **Model says "no clause found"** | missed clause | right no clause |

Each contract and clause type needs exactly one answer. Otherwise the command stops, because an
error rate over an incomplete set looks like a complete one.

## Consequences

What the rule hides:

- **Several labels.** One matching label is enough. With one answer per question, the model cannot
  cover several labels, and the error rate does not show the ones it left out. The comparison on the
  review page does.
- **Order.** The same words in another order count as the same text.
- **Meaning.** "May not assign" and "may assign" differ by one word. In a longer clause, an answer
  without the "not" is still right.
- **Place.** The same words at another position in the contract count as right.
- **Length.** A long answer that contains a short label is wrong if it adds too many words. A short
  answer that leaves out up to half of a long label is right.
- **Line breaks.** Only spaces separate words, so two words around a line break are one word. This
  is kept from the original.

What to keep in mind when reading the numbers:

- An error rate says little without the number of answers behind it, so the command prints both.
- For a clause type that is rare, always saying "no clause found" gives a low error rate. The
  command therefore also prints the kinds of error.
- The numbers cannot be compared with those in the CUAD paper. The authors accept several answers
  per question, count each label, and report precision and recall. For the clause type "Parties"
  they also accept an answer that contains the label. That exception is not used here.
- The command knows only the contracts in its two files. It cannot notice a contract that has
  neither answers nor labels.
