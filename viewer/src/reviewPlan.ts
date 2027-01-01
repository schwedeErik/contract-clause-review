/** A clause type with the confidences of its right and of its wrong answers, in any order. */
export type Clause = { name: string; right: number[]; wrong: number[] };

/** What a person finds who checks the answers one by one, the lowest confidence first. */
export type ReviewPlan = {
  answers: number;
  errors: number;
  /** `found[n]` is the number of errors among the first `n` answers. */
  found: number[];
  /** `limits[n]` is the highest confidence among the first `n` answers, and 0 for none. */
  limits: number[];
};

/** Sorts the answers to some clause types, and counts the errors up to each of them. */
export function planReview(clauses: Clause[]): ReviewPlan {
  const sorted = clauses
    .flatMap(({ right, wrong }) => [
      ...right.map((confidence) => ({ confidence, errors: 0 })),
      ...wrong.map((confidence) => ({ confidence, errors: 1 })),
    ])
    .sort((one, other) => one.confidence - other.confidence);
  let errors = 0;
  const found = [0, ...sorted.map((answer) => (errors += answer.errors))];
  const limits = [0, ...sorted.map((answer) => answer.confidence)];
  return { answers: sorted.length, errors, found, limits };
}

/** Returns how many answers a share of them is: at least one, because nobody plans for none. */
export function answersFor(plan: ReviewPlan, share: number): number {
  return Math.min(Math.max(Math.round(share * plan.answers), 1), plan.answers);
}

/** Returns how many errors a person finds on average who checks that many answers at random. */
export function foundAtRandom(plan: ReviewPlan, checked: number): number {
  return Math.round((plan.errors * checked) / plan.answers);
}

/** Returns the result in one sentence. */
export function resultText(plan: ReviewPlan, checked: number): string {
  const found = plan.found[checked];
  return `Check ${count(checked, "answer")} and find ${found} of ${count(plan.errors, "error")}`;
}

/** Returns what the result is worth, and what stays undone. */
export function detailText(plan: ReviewPlan, checked: number): string {
  const unchecked = plan.answers - checked;
  if (unchecked === 0) return "That is every answer, so no error is left.";
  const found = plan.found[checked] ?? 0;
  const random = foundAtRandom(plan, checked);
  // Rounded down, so that it is true for every answer up to there.
  const limit = Math.floor((plan.limits[checked] ?? 0) * 100);
  const noHelp = random > 0 && found <= random ? ", so the confidence does not help here" : "";
  const left = plan.errors - found;
  return (
    `This covers every answer up to ${limit}% confidence. ` +
    `Picking ${checked} at random would find about ${count(random, "error")}${noHelp}. ` +
    `The other ${count(unchecked, "answer")} still ${unchecked === 1 ? "holds" : "hold"} ${left}.`
  );
}

export function count(number: number, name: string): string {
  return `${number} ${name}${number === 1 ? "" : "s"}`;
}
