import { describe, expect, it } from "vitest";
import { cutAtMarks, type Mark } from "../src/marks";

const TEXT = "Term: ends on 1 May. Law: Ireland.";

const model = (from: number, to: number): Mark => ({ by: "model", label: "Model", from, to });
const experts = (from: number, to: number): Mark => ({ by: "experts", label: "Experts", from, to });

/** Each piece as its text, who marked it, and who starts there. */
function pieces(marks: Mark[], text = TEXT) {
  return cutAtMarks(text, marks).map(({ text, marks, starting }) => [
    text,
    marks.map((mark) => mark.by).join("+"),
    starting.map((mark) => mark.by).join("+"),
  ]);
}

describe("cutAtMarks", () => {
  it("leaves a text without marks in one piece", () => {
    expect(pieces([])).toEqual([[TEXT, "", ""]]);
  });

  it("has no piece for an empty text", () => {
    expect(pieces([], "")).toEqual([]);
  });

  it("cuts out passages that are apart, in the order of the text", () => {
    expect(pieces([model(26, 33), experts(14, 19)])).toEqual([
      ["Term: ends on ", "", ""],
      ["1 May", "experts", "experts"],
      [". Law: ", "", ""],
      ["Ireland", "model", "model"],
      [".", "", ""],
    ]);
  });

  it("marks the same passage for both", () => {
    expect(pieces([model(26, 34), experts(26, 34)])).toEqual([
      ["Term: ends on 1 May. Law: ", "", ""],
      ["Ireland.", "model+experts", "model+experts"],
    ]);
  });

  it("cuts a passage where another one starts or ends", () => {
    expect(pieces([model(0, 13), experts(6, 19)])).toEqual([
      ["Term: ", "model", "model"],
      ["ends on", "model+experts", "experts"],
      [" 1 May", "experts", ""],
      [". Law: Ireland.", "", ""],
    ]);
    expect(pieces([model(0, 19), experts(6, 10)]).slice(0, 3)).toEqual([
      ["Term: ", "model", "model"],
      ["ends", "model+experts", "experts"],
      [" on 1 May", "model", ""],
    ]);
  });

  it("joins passages that touch without an empty piece between them", () => {
    expect(pieces([model(0, 5), experts(5, 34)])).toEqual([
      ["Term:", "model", "model"],
      [" ends on 1 May. Law: Ireland.", "experts", "experts"],
    ]);
  });
});
