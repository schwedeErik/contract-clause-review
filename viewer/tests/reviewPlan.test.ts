import { expect, it } from "vitest";
import {
  answersFor,
  detailText,
  foundAtRandom,
  planReview,
  type ReviewPlan,
  resultText,
} from "../src/reviewPlan";

// Sorted: wrong, right, wrong, right, right, and the last one is wrong again.
const LAW = { name: "Law", right: [0.9, 0.3], wrong: [0.4, 0.1] };
const CAP = { name: "Cap", right: [0.5], wrong: [0.999] };

it("counts the errors up to each answer, the lowest confidence first", () => {
  expect(planReview([LAW, CAP])).toEqual({
    answers: 6,
    errors: 3,
    found: [0, 1, 1, 2, 2, 2, 3],
    limits: [0, 0.1, 0.3, 0.4, 0.5, 0.9, 0.999],
  } satisfies ReviewPlan);
});

it("sorts by number and not by text", () => {
  expect(planReview([{ name: "", right: [1e-7, 0.05], wrong: [0.2] }]).limits).toEqual([
    0, 1e-7, 0.05, 0.2,
  ]);
});

it("does not change the numbers that it gets", () => {
  planReview([LAW]);
  expect(LAW).toEqual({ name: "Law", right: [0.9, 0.3], wrong: [0.4, 0.1] });
});

it.each([
  [0, 1],
  [0.25, 2],
  [0.5, 3],
  [1, 6],
  [1.2, 6],
])("makes a whole number of answers from the share %d", (share, answers) => {
  expect(answersFor(planReview([LAW, CAP]), share)).toBe(answers);
});

it("gives the same number again for the share of each number", () => {
  const plan = planReview([
    { name: "", right: Array.from({ length: 816 }, (_, index) => index), wrong: [] },
  ]);
  for (let checked = 1; checked <= 816; checked += 1) {
    expect(answersFor(plan, checked / 816)).toBe(checked);
  }
});

it("expects at random the same share of the errors as of the answers", () => {
  const plan = planReview([LAW, CAP]);
  expect([0, 2, 4, 6].map((checked) => foundAtRandom(plan, checked))).toEqual([0, 1, 2, 3]);
});

it("says the result in one sentence", () => {
  const plan = planReview([LAW, CAP]);
  expect(resultText(plan, 3)).toBe("Check 3 answers and find 2 of 3 errors");
  expect(resultText(plan, 1)).toBe("Check 1 answer and find 1 of 3 errors");
  expect(resultText(planReview([CAP]), 2)).toBe("Check 2 answers and find 1 of 1 error");
});

it("compares with picking at random, and says what is left", () => {
  const plan = planReview([
    { name: "", right: [0.5, 0.6, 0.7, 0.8, 0.9], wrong: [0.1, 0.209, 0.95] },
  ]);
  expect(detailText(plan, 2)).toBe(
    "This covers every answer up to 20% confidence. Picking 2 at random would find about 1 error. " +
      "The other 6 answers still hold 1.",
  );
  expect(detailText(plan, 7)).toMatch(/The other 1 answer still holds 1\.$/);
  expect(detailText(plan, 8)).toBe("That is every answer, so no error is left.");
});

it("says if the confidence does not help", () => {
  const plan = planReview([{ name: "", right: [0.1, 0.2], wrong: [0.998, 0.999] }]);
  expect(detailText(plan, 2)).toContain("about 1 error, so the confidence does not help here.");
  expect(detailText(plan, 3)).toContain("about 2 errors, so");
});

it("never calls a confidence 100%", () => {
  const plan = planReview([{ name: "", right: [0.9999, 1], wrong: [] }]);
  expect(detailText(plan, 1)).toContain("up to 99% confidence");
});
