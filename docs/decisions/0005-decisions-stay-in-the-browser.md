# 5. Decisions stay in the browser, outside Dash

Status: accepted

## Context

A visitor accepts or rejects answers. The app has no accounts, so the decisions belong in the
visitor's browser and must never reach the server. Dash makes that easy to break: it sends every
input and state of a normal callback to the server. The list already sends the whole row of the
selected answer, so a decision in the row would go along.

## Options

1. **`dcc.Store` with local storage, and clientside callbacks.** No new component. But each decision
   is a property that any later callback can name, and then it is sent. The logic would be untyped
   JavaScript, and Dash does not say when the browser refuses to store something.
2. **A store in TypeScript in `viewer/`, and components that read it.** Typed and tested like the
   contract viewer. It needs the same build step.

## Decision

Option 2.

- **Dash never knows a decision.** `DecisionBar`, `DecisionProgress` and the cell of the list read
  them from `decisionStore.ts`. No component has a property that holds one, and the row of the list
  does not either, so a callback has nothing to send. A browser test watches all requests.
- **One store for the whole page.** It does not depend on which components are shown.
- **The logic is in functions without a page:** `decisions.ts` and `nextAnswer.ts`.
- **The stored text is `{"version": 1, "decisions": {"<answer id>": "accepted"}}`**, under the key
  `clause-review.decisions`. Damaged text or another version counts as no decisions. The page says
  so and only replaces it with the next decision. Ids that the page does not know are not counted.
- **The same decision a second time takes it back.** A wrong key is then corrected by the same key.
- **The keys work only while the focus is in the list or the panel with the contract.** WCAG 2.1.4
  allows that for shortcuts of one letter. A switch to turn them off would be one more setting to
  find and to store.
- **Only the shown answer can be decided.** While its contract loads, or while the focus is on
  another row, the page says what to do instead of deciding.

## Consequences

- Decisions are lost when the visitor deletes the data of the site, and they are not on other
  devices.
- A later version of the format needs code that reads version 1, or the decisions are lost.
- The list cannot be sorted or filtered by decision, because AG Grid does not know it.
- The package is still called `contract_viewer`, although it now holds more than the viewer.
