import * as React from "react";
import { useDecisions } from "./decisionStore";
import { DECISION_TEXT } from "./decisions";

/** The fields of a list row that are used here. `AnswerRow` in `ui/answer_list.py` has them all. */
export type AnswerRow = { answer_id: string; clause_type: string; contract: string };

/**
 * A cell of the answer list: the clause type, and the visitor's decision below it.
 *
 * It reads the decision from the store and not from the row, because Dash sends selected rows to
 * the server.
 */
export function ClauseCell({ data }: { data: AnswerRow }) {
  const decision = useDecisions().decisions.get(data.answer_id);
  return (
    <>
      <div>{data.clause_type}</div>
      {decision && <div className={`decision ${decision}`}>{DECISION_TEXT[decision]}</div>}
    </>
  );
}
