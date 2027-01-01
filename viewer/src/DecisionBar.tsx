import * as React from "react";
import { useEffect, useState } from "react";
import { type AnswerList, readAnswerList } from "./answerList";
import "./decisions.css";
import { decisionStore, useDecisions } from "./decisionStore";
import { DECISION_TEXT, type Decision, type Decisions } from "./decisions";
import { type Next, nextAnswer } from "./nextAnswer";
import { type Message, newMessage, StatusMessage } from "./StatusMessage";
import { type Action, actionFor, KEYS } from "./shortcuts";

type Props = {
  /** The ID of this component, used to identify it in callbacks. */
  id?: string;
  /** The answer whose passage is shown. Leave it out if none is shown. */
  answerId?: string | null;
  /** The ID of the AG Grid with the answers. "Next" follows its order and its filters. */
  listId: string;
  /** The ID of the element around the passage. The keys work in there and in the list. */
  panelId: string;
};

/** A message about one answer. It is out of date once another one is shown or a decision changes. */
type AnswerMessage = Message & { answerId: string | null; decisions: Decisions };

const BUTTONS: { action: Action; name: string; decision?: Decision }[] = [
  { action: "accept", name: "Accept", decision: "accepted" },
  { action: "reject", name: "Reject", decision: "rejected" },
  { action: "next", name: "Next" },
];

const NOWHERE_TO_GO: Record<Exclude<Next["kind"], "answer">, string> = {
  empty: "No answer passes the filters.",
  "all-decided": "All answers in this list are decided.",
  "only-current": "This is the last answer in this list without a decision.",
};

/**
 * Lets the visitor accept or reject the shown answer and go on to the next one, by button or key.
 * The decisions stay in the browser. No property of this component contains them, so a callback
 * cannot send them to the server.
 */
export function DecisionBar({ id, answerId = null, listId, panelId }: Props) {
  const { decisions } = useDecisions();
  const [message, setMessage] = useState<AnswerMessage | null>(null);
  const decision = answerId === null ? undefined : decisions.get(answerId);
  const isCurrent = message?.answerId === answerId && message.decisions === decisions;

  function say(text: string, about: string | null, spoken = "") {
    const { decisions } = decisionStore.getState();
    setMessage({ ...newMessage(text, spoken), answerId: about, decisions });
  }

  function run(action: Action) {
    const list = readAnswerList(listId);
    if (!list) {
      say("The list is still loading.", answerId);
    } else if (action === "next") {
      goToNext(list);
    } else {
      decideShown(list, action === "accept" ? "accepted" : "rejected");
    }
  }

  function goToNext(list: AnswerList) {
    const next = nextAnswer(list.order, list.selectedId, decisions);
    if (next.kind !== "answer") {
      say(NOWHERE_TO_GO[next.kind], answerId);
      return;
    }
    list.select(next.answerId);
    say(
      next.wrapped ? "Continued from the top of the list." : "",
      next.answerId,
      // With the focus in the list, screen readers already read the row it moves to.
      list.focusedId === null ? list.nameOf(next.answerId) : "",
    );
  }

  function decideShown(list: AnswerList, wanted: Decision) {
    const reason = reasonToWait(list, answerId);
    if (answerId === null || reason !== null) {
      say(reason ?? "", answerId);
      return;
    }
    const now = decisionStore.decide(answerId, wanted);
    say("", answerId, now ? `${DECISION_TEXT[now]}.` : "Decision removed.");
  }

  // Otherwise an old message would come back together with its answer.
  useEffect(() => {
    setMessage((last) => (last?.answerId === answerId ? last : null));
  }, [answerId]);

  // Without a dependency list, so a key always meets the answer that is shown.
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      const action = actionFor(event, [listId, panelId]);
      if (action) {
        event.preventDefault();
        run(action);
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  });

  return (
    <div id={id} className="decision-bar">
      <div className="decision-actions">
        <p>
          Your decision:{" "}
          {decision ? (
            <strong className={`decision ${decision}`}>{DECISION_TEXT[decision]}</strong>
          ) : (
            "none yet"
          )}
        </p>
        <div className="decision-buttons">
          {BUTTONS.map(({ action, name, decision: taken }) => (
            <button
              key={action}
              type="button"
              className={taken}
              aria-pressed={taken && taken === decision}
              onClick={() => run(action)}
            >
              {name} <kbd>{KEYS[action].toUpperCase()}</kbd>
            </button>
          ))}
        </div>
      </div>
      <StatusMessage message={isCurrent ? message : null} />
      <p className="decision-help">
        The keys work in the list and in this panel. The same decision again removes it, and Next
        skips decided answers. In the list, the arrow keys move and <kbd>Space</kbd> opens an
        answer.
      </p>
    </div>
  );
}

/**
 * Says why the visitor cannot decide right now, or returns `null`. A decision is only taken about
 * the answer whose passage is shown, so a quick key cannot hit another one.
 */
function reasonToWait(list: AnswerList, shownId: string | null): string | null {
  if (list.focusedId !== null && list.focusedId !== list.selectedId) {
    return "Press Space to open this answer first.";
  }
  if (list.selectedId === null) {
    return "Select an answer first.";
  }
  return list.selectedId === shownId ? null : "Wait until the passage is shown.";
}
