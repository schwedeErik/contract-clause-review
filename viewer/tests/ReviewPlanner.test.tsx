import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import * as React from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Figure } from "../src/plotly";
import { ReviewPlanner } from "../src/ReviewPlanner";

// 20 answers with the confidences 0.05, 0.10 and so on. The errors are the first ones of "Law", and
// the last ones of "Cap".
const CLAUSES = [
  { name: "Cap & more", right: [0.1, 0.2, 0.3, 0.4], wrong: [0.5, 0.6, 0.7, 0.8] },
  {
    name: "Law",
    right: [0.45, 0.55, 0.65, 0.75, 0.85, 0.9, 0.95, 1],
    wrong: [0.05, 0.15, 0.25, 0.35],
  },
];
const NAMES = ["random", "checked", "random-checked", "curve", "stem", "point"];
const FIGURE: Figure = {
  data: NAMES.map((name) => ({ name, look: `look of ${name}` })),
  layout: { margin: { l: 40, r: 10 }, hovermode: "x", xaxis: { title: "Answers" }, yaxis: {} },
};

const react = vi.fn();
const purge = vi.fn();
let resize: (width: number, height: number) => void;

beforeEach(() => {
  window.Plotly = { react, purge };
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(callback: (entries: object[]) => void) {
        resize = (width, height) => act(() => callback([{ contentRect: { width, height } }]));
      }
      observe() {}
      disconnect() {}
    },
  );
  // Not in jsdom.
  Element.prototype.setPointerCapture = vi.fn();
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockReturnValue({
    left: 100,
    width: 250,
  } as DOMRect);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  react.mockReset();
  purge.mockReset();
  delete window.Plotly;
});

const setProps = vi.fn();
const show = (figure: Figure | undefined = FIGURE) =>
  render(
    <ReviewPlanner
      clauses={CLAUSES}
      figure={figure as object}
      reviewPath="/review"
      setProps={setProps}
    />,
  );
const result = () => document.querySelector(".planner-result")?.textContent;
const slider = () => screen.getByRole("slider", { name: "Answers to check" }) as HTMLInputElement;
const link = () => screen.getByRole("link") as HTMLAnchorElement;
const chart = () => document.querySelector(".planner-chart") as HTMLElement;
const choose = (name: string) =>
  fireEvent.change(screen.getByRole("combobox", { name: "Clause type" }), {
    target: { value: name },
  });
/** Returns a mouse event above the place for this number of the 20 answers. */
const at = (answers: number, button = 0) => ({
  clientX: 100 + 40 + answers * 10,
  button,
  pointerId: 1,
  isPrimary: true,
});
/** jsdom has no pointer events, so their coordinates and buttons would get lost. */
function pointer(type: string, answers: number, button = 0) {
  const event = new MouseEvent(type, { bubbles: true, clientX: at(answers).clientX, button });
  Object.assign(event, { pointerId: 1, isPrimary: true });
  fireEvent(chart(), event);
}
async function drawn(): Promise<{ traces: Record<string, unknown>[]; layout: Figure["layout"] }> {
  await vi.waitFor(() => expect(react).toHaveBeenCalled());
  const [, traces, layout] = react.mock.lastCall ?? [];
  return { traces, layout };
}

it("starts with a quarter of the answers, and says the same number everywhere", () => {
  show();
  expect(result()).toBe("Check 5 answers and find 3 of 8 errors");
  expect(slider().value).toBe("5");
  expect(slider().getAttribute("aria-valuetext")).toBe(result());
  expect(link().textContent).toBe("Open these 5 answers");
  expect(link().getAttribute("href")).toBe("/review?up-to=0.25");
});

it("follows the slider, but not below one answer", () => {
  show();
  fireEvent.change(slider(), { target: { value: "8" } });
  expect(result()).toBe("Check 8 answers and find 4 of 8 errors");

  fireEvent.change(slider(), { target: { value: "0" } });
  expect(slider().value).toBe("1");
  expect(link().textContent).toBe("Open this answer");
});

it("keeps the share of the answers for another clause type, and names it in the link", () => {
  show();
  choose("Cap & more");
  expect(result()).toBe("Check 2 answers and find 0 of 4 errors");
  expect(screen.getByText(/so the confidence does not help here/)).toBeTruthy();
  expect(new URLSearchParams(link().search)).toEqual(
    new URLSearchParams({ clause: "Cap & more", "up-to": "0.2" }),
  );

  choose("");
  expect(result()).toBe("Check 5 answers and find 3 of 8 errors");
});

it("moves the point while it is dragged, also past the ends of the chart", () => {
  show();
  pointer("pointermove", 9);
  expect(slider().value).toBe("5");

  pointer("pointerdown", 9);
  pointer("pointermove", 12);
  expect(slider().value).toBe("12");
  pointer("pointermove", 99);
  expect(slider().value).toBe("20");
  pointer("pointerup", -99);
  expect(slider().value).toBe("1");
  pointer("pointermove", 9);
  expect(slider().value).toBe("1");
});

it("moves the point to a click, but not with another button of the mouse", () => {
  show();
  pointer("pointerdown", 9, 2);
  pointer("pointerup", 9, 2);
  expect(slider().value).toBe("5");

  pointer("pointerdown", 9);
  pointer("pointerup", 9);
  expect(slider().value).toBe("9");
});

it("puts the point back if the finger scrolls the page instead", () => {
  show();
  pointer("pointerdown", 9);
  pointer("pointermove", 10);
  pointer("pointercancel", 10);
  expect(slider().value).toBe("5");
  pointer("pointermove", 12);
  expect(slider().value).toBe("5");
});

it("fills the figure with data and leaves its look as it is", async () => {
  show();
  resize(600, 300);
  const { traces, layout } = await drawn();

  const byName = Object.fromEntries(traces.map((trace) => [trace.name, trace]));
  expect(traces.map((trace) => trace.look)).toEqual(NAMES.map((name) => `look of ${name}`));
  expect(byName.checked).toMatchObject({ x: [0, 1, 2, 3, 4, 5], y: [0, 1, 1, 2, 2, 3] });
  expect(byName.random).toMatchObject({ x: [0, 20], y: [0, 8] });
  expect(byName["random-checked"]).toMatchObject({ x: [0, 5], y: [0, 2] });
  expect(byName.curve?.x).toHaveLength(21);
  expect(byName.stem).toMatchObject({ x: [5, 5], y: [0, 3] });
  expect(byName.point).toMatchObject({ x: [5], y: [3] });
  expect(layout).toMatchObject({
    width: 600,
    height: 300,
    hovermode: "x",
    xaxis: { title: "Answers", range: [0, 20] },
  });
});

it("hides the label of the cursor while the point moves", async () => {
  show();
  resize(600, 300);
  await drawn();
  pointer("pointerdown", 9);
  await vi.waitFor(() => expect(react.mock.lastCall?.[2]).toMatchObject({ hovermode: false }));
  pointer("pointerup", 9);
  await vi.waitFor(() => expect(react.mock.lastCall?.[2]).toMatchObject({ hovermode: "x" }));
});

it("draws nothing on a hidden page or before the mode is known, and waits for Plotly.js", async () => {
  const plotly = window.Plotly;
  delete window.Plotly;
  const { rerender, unmount } = show();
  resize(0, 0);
  rerender(<ReviewPlanner clauses={CLAUSES} reviewPath="/review" />);
  resize(600, 300);
  rerender(<ReviewPlanner clauses={CLAUSES} figure={FIGURE} reviewPath="/review" />);
  await new Promise((resolve) => setTimeout(resolve, 120));
  expect(react).not.toHaveBeenCalled();

  if (plotly) window.Plotly = plotly;
  await drawn();
  expect(react).toHaveBeenCalledOnce();
  unmount();
  expect(purge).toHaveBeenCalledOnce();
});

it("asks Dash to open the link, and leaves a new tab to the browser", () => {
  setProps.mockReset();
  const isTaken: boolean[] = [];
  const browser = (event: Event) => {
    isTaken.push(event.defaultPrevented);
    event.preventDefault();
  };
  window.addEventListener("click", browser);
  show();
  fireEvent.click(link(), { ctrlKey: true });
  expect(setProps).not.toHaveBeenCalled();

  fireEvent.click(link());
  window.removeEventListener("click", browser);
  expect(isTaken).toEqual([false, true]);
  expect(setProps).toHaveBeenCalledExactlyOnceWith({ opened: "/review?up-to=0.25" });
});

it("has the numbers in a table", () => {
  show();
  const rows = within(screen.getByRole("table", { hidden: true }))
    .getAllByRole("row", { hidden: true })
    .map((row) => [...row.children].map((cell) => cell.textContent));
  expect(rows).toEqual([
    ["Answers checked", "Errors found", "At random, about"],
    ["2 (10%)", "1", "1"],
    ["5 (25%)", "3", "2"],
    ["10 (50%)", "5", "4"],
    ["15 (75%)", "7", "6"],
    ["20 (100%)", "8", "8"],
  ]);
});
