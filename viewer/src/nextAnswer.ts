import type { Decisions } from "./decisions";

/** Where "next" leads. */
export type Next =
  /** `wrapped` says that the search went past the end of the list and on from its start. */
  | { kind: "answer"; answerId: string; wrapped: boolean }
  /** The list has no answers. */
  | { kind: "empty" }
  /** Every answer in the list is decided. */
  | { kind: "all-decided" }
  /** Only the current answer is left without a decision. */
  | { kind: "only-current" };

/**
 * Finds the next answer without a decision.
 *
 * `order` holds the answers as the list shows them now, filtered and sorted. The search starts
 * after the current answer and goes on from the top after the last one. Without a current answer,
 * or if the filters hide it, the search starts at the top.
 */
export function nextAnswer(
  order: readonly string[],
  currentId: string | null,
  decisions: Decisions,
): Next {
  if (order.length === 0) {
    return { kind: "empty" };
  }
  const start = currentId === null ? 0 : order.indexOf(currentId) + 1;
  const isOpen = (answerId: string) => answerId !== currentId && !decisions.has(answerId);
  const after = order.slice(start).find(isOpen);
  if (after !== undefined) {
    return { kind: "answer", answerId: after, wrapped: false };
  }
  const before = order.slice(0, start).find(isOpen);
  if (before !== undefined) {
    return { kind: "answer", answerId: before, wrapped: true };
  }
  const currentIsOpen = currentId !== null && start > 0 && !decisions.has(currentId);
  return { kind: currentIsOpen ? "only-current" : "all-decided" };
}
