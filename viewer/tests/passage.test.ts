import { describe, expect, it } from "vitest";
import { findPassage } from "../src/passage";

const TEXT = "Term: ends on 1 May. Law: Ireland.";

describe("findPassage", () => {
  it.each([
    [14, 19, "Term: ends on ", "1 May", ". Law: Ireland."],
    [0, 4, "", "Term", ": ends on 1 May. Law: Ireland."],
    [26, 34, "Term: ends on 1 May. Law: ", "Ireland.", ""],
  ])("cuts the text around %i to %i", (start, end, before, marked, after) => {
    expect(findPassage(TEXT, start, end, marked)).toEqual({ kind: "found", before, marked, after });
  });

  it("counts a character outside the basic plane once, as Python does", () => {
    // In Python: text.index("1 May") == 11 and len("1 May 🏁") == 7.
    const text = "📄 Ends on: 1 May 🏁. 🇮🇪";

    expect(findPassage(text, 11, 18)).toEqual({
      kind: "found",
      before: "📄 Ends on: ",
      marked: "1 May 🏁",
      after: ". 🇮🇪",
    });
  });

  it.each([
    [undefined, undefined],
    [null, null],
  ])("finds nothing without a position", (start, end) => {
    expect(findPassage(TEXT, start, end)).toEqual({ kind: "none" });
  });

  it.each([
    ["ends after the text", 26, 35],
    ["starts after the text", 1000, 1005],
    ["starts before the text", -1, 4],
    ["is empty", 4, 4],
    ["ends before it starts", 19, 14],
    ["is not a whole number", 14.5, 19],
    ["has no end", 14, null],
    ["has no start", null, 19],
  ])("reports a position that %s", (_, start, end) => {
    expect(findPassage(TEXT, start, end)).toEqual({
      kind: "error",
      message: `Position ${start} to ${end} is not in this contract.`,
    });
  });

  it("reports a position with other text than the quote", () => {
    expect(findPassage(TEXT, 15, 20, "1 May")).toEqual({
      kind: "error",
      message: "The contract has other text at position 15 to 20.",
    });
  });
});
