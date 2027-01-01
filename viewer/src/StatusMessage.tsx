import * as React from "react";

/** Something to announce. The number makes the same words new, so they are announced again. */
export type Message = {
  text: string;
  /** Only for screen readers, because the rest of the page already shows it. */
  spoken: string;
  number: number;
};

let messages = 0;

export function newMessage(text: string, spoken = ""): Message {
  messages += 1;
  return { text, spoken, number: messages };
}

/** A line that screen readers announce when it changes. Always there, or they would miss it. */
export function StatusMessage({ message }: { message: Message | null }) {
  return (
    <p role="status" className="status-message">
      {message && (
        <span key={message.number}>
          {message.text}
          {message.spoken && <span className="only-spoken"> {message.spoken}</span>}
        </span>
      )}
    </p>
  );
}
