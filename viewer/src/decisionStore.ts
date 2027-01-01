import { useSyncExternalStore } from "react";
import { type Decision, type Decisions, decide, readDecisions, writeDecisions } from "./decisions";

/** Where the decisions are in the visitor's local storage. */
export const STORAGE_KEY = "clause-review.decisions";

/** The decisions, and how well the browser keeps them. */
export type DecisionState = {
  decisions: Decisions;
  /**
   * `saved`: they survive a reload. `blocked`: the browser refuses to store them, so they last
   * until the page closes. `unreadable`: what was stored is damaged or from another version.
   */
  storage: "saved" | "blocked" | "unreadable";
};

const NONE: Decisions = new Map();

/**
 * Keeps the decisions in this browser.
 *
 * The state is deliberately not in Dash: Dash sends the inputs and states of a callback to the
 * server, and here there is nothing that a callback could name.
 */
export class DecisionStore {
  private state = load();
  private readonly listeners = new Set<() => void>();

  constructor() {
    // Comes only from other tabs. Without it, this tab would overwrite what was decided there.
    window.addEventListener("storage", (event) => {
      // The key is null if the other tab cleared everything.
      if (event.key === STORAGE_KEY || event.key === null) {
        this.update(load());
      }
    });
  }

  readonly getState = (): DecisionState => this.state;

  readonly subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  /** Decides an answer and returns its decision now, `null` if it was taken back. */
  decide(answerId: string, decision: Decision): Decision | null {
    const decisions = decide(this.state.decisions, answerId, decision);
    const stored = tryStorage((storage) => storage.setItem(STORAGE_KEY, writeDecisions(decisions)));
    this.update({ decisions, storage: stored ? "saved" : "blocked" });
    return decisions.get(answerId) ?? null;
  }

  /** Removes all decisions, also from local storage. */
  reset(): void {
    const removed = tryStorage((storage) => storage.removeItem(STORAGE_KEY));
    this.update({ decisions: NONE, storage: removed ? "saved" : "blocked" });
  }

  private update(state: DecisionState): void {
    this.state = state;
    for (const listener of this.listeners) {
      listener();
    }
  }
}

/** One for the whole page, so the decisions do not depend on which components are mounted. */
export const decisionStore = new DecisionStore();

/** Returns the state and renders the component again when it changes. */
export function useDecisions(): DecisionState {
  return useSyncExternalStore(decisionStore.subscribe, decisionStore.getState);
}

function load(): DecisionState {
  let text: string | null = null;
  const readable = tryStorage((storage) => {
    text = storage.getItem(STORAGE_KEY);
  });
  if (!readable) {
    return { decisions: NONE, storage: "blocked" };
  }
  if (text === null) {
    return { decisions: NONE, storage: "saved" };
  }
  const decisions = readDecisions(text);
  return decisions ? { decisions, storage: "saved" } : { decisions: NONE, storage: "unreadable" };
}

/** Returns whether the browser allowed it. */
function tryStorage(use: (storage: Storage) => void): boolean {
  try {
    // Even reading this property throws if the visitor blocks site data.
    use(window.localStorage);
    return true;
  } catch {
    // No error for the visitor to act on. The page says that the decisions are not saved.
    return false;
  }
}
