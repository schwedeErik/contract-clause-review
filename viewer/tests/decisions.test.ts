import { describe, expect, it } from "vitest";
import {
  countDecisions,
  type Decision,
  decide,
  readDecisions,
  writeDecisions,
} from "../src/decisions";

const some = new Map<string, Decision>([
  ["a", "accepted"],
  ["b", "rejected"],
]);

describe("decide", () => {
  it("records a decision and leaves the old state as it was", () => {
    const changed = decide(some, "c", "accepted");

    expect(changed.get("c")).toBe("accepted");
    expect(some.has("c")).toBe(false);
  });

  it("takes the same decision back", () => {
    expect([...decide(some, "a", "accepted").keys()]).toEqual(["b"]);
  });

  it("replaces another decision", () => {
    expect(decide(some, "a", "rejected").get("a")).toBe("rejected");
  });
});

describe("countDecisions", () => {
  it("counts only answers that the page has", () => {
    expect(countDecisions(some, ["a", "c"])).toEqual({ accepted: 1, rejected: 0, decided: 1 });
  });
});

describe("stored decisions", () => {
  it("are the same after writing and reading", () => {
    expect(readDecisions(writeDecisions(some))).toEqual(some);
  });

  it("hold a version, ids and decisions, and nothing else", () => {
    expect(JSON.parse(writeDecisions(some))).toEqual({
      version: 1,
      decisions: { a: "accepted", b: "rejected" },
    });
  });

  it.each([
    ["cut off", '{"version":1,"decisions":{"a":"acc'],
    ["empty", ""],
    ["no object", "null"],
    ["a list", "[]"],
    ["without decisions", '{"version":1}'],
    ["with a list of decisions", '{"version":1,"decisions":["accepted"]}'],
    ["without a version", '{"decisions":{"a":"accepted"}}'],
    ["of another version", '{"version":2,"decisions":{"a":"accepted"}}'],
  ])("are not read if the text is %s", (_, text) => {
    expect(readDecisions(text)).toBeNull();
  });

  it("lose only the entries that are no decision", () => {
    const text = '{"version":1,"decisions":{"a":"accepted","b":"maybe","c":null,"d":"rejected"}}';

    expect([...(readDecisions(text) ?? [])]).toEqual([
      ["a", "accepted"],
      ["d", "rejected"],
    ]);
  });

  it("can have an id that means something in JavaScript", () => {
    const text = '{"version":1,"decisions":{"__proto__":"accepted"}}';

    expect(readDecisions(text)?.get("__proto__")).toBe("accepted");
    expect(readDecisions('{"version":1,"decisions":{}}')?.get("constructor")).toBeUndefined();
  });
});
