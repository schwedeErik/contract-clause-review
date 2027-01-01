import * as React from "react";
import { useState } from "react";
import "./decisions.css";
import { type DecisionState, decisionStore, useDecisions } from "./decisionStore";
import { countDecisions, type Decisions } from "./decisions";
import { type Message, newMessage, StatusMessage } from "./StatusMessage";

type Props = {
  /** The ID of this component, used to identify it in callbacks. */
  id?: string;
  /** The ids of all answers that can be decided. */
  answerIds: string[];
};

const STORAGE_TEXT: Record<DecisionState["storage"], string> = {
  saved: "They are saved in this browser only.",
  blocked:
    "This browser does not let the page save them. They last until you close or reload the page.",
  unreadable:
    "The decisions saved in this browser cannot be read. Your next decision replaces them.",
};

/**
 * Shows how many answers the visitor has decided and where the decisions are kept, and resets them
 * after a confirmation.
 */
export function DecisionProgress({ id, answerIds }: Props) {
  const { decisions, storage } = useDecisions();
  const [message, setMessage] = useState<(Message & { decisions: Decisions }) | null>(null);
  const { accepted, rejected, decided } = countDecisions(decisions, answerIds);

  function say(text: string) {
    setMessage({ ...newMessage(text), decisions: decisionStore.getState().decisions });
  }

  function reset() {
    if (decisions.size === 0 && storage !== "unreadable") {
      say("There are no decisions to reset.");
    } else if (window.confirm("Reset all your decisions? This cannot be undone.")) {
      decisionStore.reset();
      say("All decisions are reset.");
    }
  }

  return (
    <div id={id} className="decision-progress">
      <div className="decision-count">
        <p>
          <strong>
            {decided} of {answerIds.length} decided
          </strong>
          : {accepted} accepted, {rejected} rejected
        </p>
        <button type="button" onClick={reset}>
          Reset decisions
        </button>
      </div>
      <p>
        Your decisions are your own opinion. They change neither the model's answers nor its
        confidence. {STORAGE_TEXT[storage]}
      </p>
      {/* Out of date after the next decision. */}
      <StatusMessage message={message?.decisions === decisions ? message : null} />
    </div>
  );
}
