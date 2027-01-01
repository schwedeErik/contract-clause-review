/** What a visitor thinks of an answer. It is their own opinion and changes no answer. */
export type Decision = "accepted" | "rejected";

/** The decided answers, by answer id. An answer without a decision is not in it. */
export type Decisions = ReadonlyMap<string, Decision>;

/** What the page calls each decision. */
export const DECISION_TEXT: Record<Decision, string> = {
  accepted: "Accepted",
  rejected: "Rejected",
};

const VERSION = 1;

/** Decides an answer. The same decision a second time takes it back, another one replaces it. */
export function decide(decisions: Decisions, answerId: string, decision: Decision): Decisions {
  const changed = new Map(decisions);
  if (decisions.get(answerId) === decision) {
    changed.delete(answerId);
  } else {
    changed.set(answerId, decision);
  }
  return changed;
}

/** Counts the decisions about these answers. Others can be left from an older set of answers. */
export function countDecisions(decisions: Decisions, answerIds: readonly string[]) {
  const found = answerIds.map((answerId) => decisions.get(answerId));
  const accepted = found.filter((decision) => decision === "accepted").length;
  const rejected = found.filter((decision) => decision === "rejected").length;
  return { accepted, rejected, decided: accepted + rejected };
}

/** Writes decisions as text. It holds a version, the answer ids and the decisions. */
export function writeDecisions(decisions: Decisions): string {
  return JSON.stringify({ version: VERSION, decisions: Object.fromEntries(decisions) });
}

/**
 * Reads the text of `writeDecisions`. Returns `null` if it is damaged or has another version.
 * A single entry that is no decision is left out, so it does not cost the others.
 */
export function readDecisions(text: string): Decisions | null {
  let stored: unknown;
  try {
    stored = JSON.parse(text);
  } catch {
    return null;
  }
  if (!isRecord(stored) || stored.version !== VERSION || !isRecord(stored.decisions)) {
    return null;
  }
  return new Map(
    Object.entries(stored.decisions).filter((entry): entry is [string, Decision] =>
      isDecision(entry[1]),
    ),
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isDecision(value: unknown): value is Decision {
  return value === "accepted" || value === "rejected";
}
