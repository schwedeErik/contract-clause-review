import * as React from "react";

/** Something to announce. The number makes the same words new, so they are announced again. */
export type Message = { text: string; number: number };

let messages = 0;

export function newMessage(text: string): Message {
  messages += 1;
  return { text, number: messages };
}

/** A line that screen readers announce when it changes. Always there, or they would miss it. */
export function StatusMessage({ message }: { message: Message | null }) {
  return (
    <p role="status" className="status-message">
      {message && <span key={message.number}>{message.text}</span>}
    </p>
  );
}
