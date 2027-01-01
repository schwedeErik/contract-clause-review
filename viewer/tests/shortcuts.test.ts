import { afterEach, beforeEach, expect, it } from "vitest";
import { type Action, actionFor } from "../src/shortcuts";

beforeEach(() => {
  document.body.innerHTML = `
    <div id="list"><div id="cell" tabindex="0"></div><input id="search" /></div>
    <div id="panel"><button id="button"></button><div id="note" contenteditable></div></div>
    <input id="filter" /><button id="elsewhere"></button>`;
});

afterEach(() => {
  document.body.innerHTML = "";
});

/** Presses a key on an element and returns what it means. */
function press(targetId: string, init: KeyboardEventInit): Action | null {
  let action: Action | null = null;
  const listen = (event: KeyboardEvent) => {
    action = actionFor(event, ["list", "panel", "missing"]);
  };
  document.addEventListener("keydown", listen, { once: true });
  document
    .getElementById(targetId)
    ?.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, ...init }));
  return action;
}

it.each([
  ["a", "accept"],
  ["r", "reject"],
  ["n", "next"],
  // With caps lock.
  ["A", "accept"],
])("%s means %s in the list and in the panel", (key, action) => {
  expect(press("cell", { key })).toBe(action);
  expect(press("button", { key })).toBe(action);
});

it.each(["ArrowDown", " ", "Tab", "Enter", "b"])("leaves the key '%s' alone", (key) => {
  expect(press("cell", { key })).toBeNull();
});

it.each(["ctrlKey", "altKey", "metaKey"])("does nothing together with %s", (modifier) => {
  expect(press("cell", { key: "a", [modifier]: true })).toBeNull();
});

it("does nothing where text is typed", () => {
  expect(press("search", { key: "a" })).toBeNull();
  expect(press("note", { key: "a" })).toBeNull();
});

it("does nothing while the focus is elsewhere on the page", () => {
  expect(press("filter", { key: "a" })).toBeNull();
  expect(press("elsewhere", { key: "a" })).toBeNull();
});

it("counts a key that is held down once", () => {
  expect(press("cell", { key: "a", repeat: true })).toBeNull();
});
