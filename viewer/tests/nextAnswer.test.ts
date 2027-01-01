import { expect, it } from "vitest";
import type { Decision } from "../src/decisions";
import { nextAnswer } from "../src/nextAnswer";

const ORDER = ["a", "b", "c", "d"];

const decided = (...ids: string[]) =>
  new Map<string, Decision>(ids.map((id) => [id, "accepted"]));

it.each([
  ["the following answer", "a", decided(), "b", false],
  ["the following answer without a decision", "a", decided("b", "c"), "d", false],
  ["the first answer if none is selected", null, decided(), "a", false],
  ["the first answer if the filters hide the selected one", "hidden", decided("a"), "b", false],
  ["the start of the list after its end", "d", decided(), "a", true],
  ["an answer that was passed over", "c", decided("a", "c", "d"), "b", true],
])("leads to %s", (_, current, decisions, answerId, wrapped) => {
  expect(nextAnswer(ORDER, current, decisions)).toEqual({ kind: "answer", answerId, wrapped });
});

it.each([
  ["the list is empty", [], "a", decided(), "empty"],
  ["all answers in the list are decided", ORDER, "b", decided(...ORDER), "all-decided"],
  ["all are decided and none is selected", ORDER, null, decided(...ORDER), "all-decided"],
  ["all are decided except a hidden one", ORDER, "hidden", decided(...ORDER), "all-decided"],
  ["only the selected answer is open", ORDER, "b", decided("a", "c", "d"), "only-current"],
])("leads nowhere if %s", (_, order, current, decisions, kind) => {
  expect(nextAnswer(order, current, decisions)).toEqual({ kind });
});
