import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import * as React from "react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { ClauseCell } from "../src/ClauseCell";
import { DecisionBar } from "../src/DecisionBar";
import { decisionStore } from "../src/decisionStore";

const rows = ["a", "b", "c"].map((answer_id) => ({
  answer_id,
  clause_type: `Clause ${answer_id}`,
  contract: "Contract 1",
}));

let selected: string | null;
let focused: number;

/** Stands in for AG Grid, which needs a real browser. `tests/test_browser.py` uses the real one. */
function fakeGrid(order = rows) {
  const nodes = order.map((data, rowIndex) => ({
    data,
    rowIndex,
    setSelected: () => {
      selected = data.answer_id;
    },
  }));
  window.dash_ag_grid = {
    getApi: (id) =>
      id === "list"
        ? {
            forEachNodeAfterFilterAndSort: (use) => nodes.forEach(use),
            getSelectedNodes: () => nodes.filter((node) => node.data.answer_id === selected),
            getFocusedCell: () => ({ rowIndex: focused, column: "clause" }),
            getDisplayedRowAtIndex: (index) => nodes[index],
            getRowNode: (id) => nodes.find((node) => node.data.answer_id === id),
            ensureIndexVisible: () => {},
            setFocusedCell: (rowIndex) => {
              focused = rowIndex;
            },
          }
        : undefined,
  };
}

const page = (answerId: string | null) => (
  <>
    <div id="list">
      <div className="ag-row" tabIndex={-1} data-testid="row" />
    </div>
    <section id="panel">
      <DecisionBar answerId={answerId} listId="list" panelId="panel" />
    </section>
  </>
);

const status = () => screen.getByRole("status").textContent?.trim();
const click = (name: RegExp) => fireEvent.click(screen.getByRole("button", { name }));
const press = (key: string) => fireEvent.keyDown(screen.getByTestId("row"), { key });

beforeEach(() => {
  selected = "a";
  focused = 0;
  fakeGrid();
});

afterEach(() => {
  cleanup();
  act(() => decisionStore.reset());
});

describe("a decision", () => {
  it("is shown in words, announced once and taken back by the same button", () => {
    render(page("a"));
    expect(screen.getByText("none yet", { exact: false })).toBeTruthy();

    click(/Accept/);
    expect(screen.getByText("Accepted").tagName).toBe("STRONG");
    expect(screen.getAllByRole("status")).toHaveLength(1);
    expect(status()).toBe("Accepted.");

    click(/Accept/);
    expect(status()).toBe("Decision removed.");
    expect(decisionStore.getState().decisions.size).toBe(0);
  });

  it("is shown on its button, and only there", () => {
    render(page("a"));
    const pressed = () =>
      screen.getAllByRole("button").map((button) => button.getAttribute("aria-pressed"));
    expect(pressed()).toEqual(["false", "false", null]);

    click(/Reject/);

    expect(pressed()).toEqual(["false", "true", null]);
  });

  it("is no longer announced as made after a reset", () => {
    render(page("a"));
    click(/Accept/);

    act(() => decisionStore.reset());

    expect(screen.getByText("none yet", { exact: false })).toBeTruthy();
    expect(status()).toBe("");
  });

  it("is shown in the list", () => {
    render(
      <>
        <ClauseCell data={{ answer_id: "a", clause_type: "Cap", contract: "C" }} />
        {page("a")}
      </>,
    );

    press("r");

    expect(screen.getByText("Cap").nextSibling?.textContent).toBe("Rejected");
  });

  it("is announced again in the same words", () => {
    render(page("a"));
    click(/Accept/);
    click(/Reject/);
    const first = screen.getByRole("status").firstChild;
    click(/Reject/);
    click(/Reject/);

    expect(status()).toBe("Rejected.");
    expect(screen.getByRole("status").firstChild).not.toBe(first);
  });
});

describe("a decision has to wait", () => {
  it("until the passage of the selected answer is shown", () => {
    render(page("a"));
    press("n");
    press("a");

    expect(status()).toBe("Wait until the passage is shown.");
    expect(decisionStore.getState().decisions.size).toBe(0);
  });

  it("until an answer is selected", () => {
    selected = null;
    render(page(null));
    click(/Reject/);

    expect(status()).toBe("Select an answer first.");
  });

  it("until the row with the focus is opened", () => {
    render(page("a"));
    screen.getByTestId("row").focus();
    focused = 1;
    press("a");

    expect(status()).toBe("Press Space to open this answer first.");
    expect(decisionStore.getState().decisions.size).toBe(0);
  });

  it("until the list is ready", () => {
    delete window.dash_ag_grid;
    render(page("a"));
    click(/Accept/);

    expect(status()).toBe("The list is still loading.");
  });
});

describe("next", () => {
  it("names the answer when it is shown, and the message leaves with it", () => {
    const { rerender } = render(page("a"));
    click(/Next/);
    expect(selected).toBe("b");
    expect(status()).toBe("");

    rerender(page("b"));
    expect(status()).toBe("Clause b, Contract 1");

    rerender(page("c"));
    rerender(page("b"));
    expect(status()).toBe("");
  });

  it("takes the focus along in the list and then only says that it started again", () => {
    const { rerender } = render(page("a"));
    screen.getByTestId("row").focus();
    press("n");
    rerender(page("b"));
    expect(focused).toBe(1);
    expect(status()).toBe("");

    press("n");
    rerender(page("c"));
    press("n");
    rerender(page("a"));
    expect(focused).toBe(0);
    expect(status()).toBe("Continued from the top of the list.");
  });

  it("says why it leads nowhere", () => {
    fakeGrid(rows.slice(0, 1));
    render(page("a"));
    click(/Next/);
    expect(status()).toBe("This is the last answer in this list without a decision.");

    click(/Accept/);
    click(/Next/);
    expect(status()).toBe("All answers in this list are decided.");

    fakeGrid([]);
    click(/Next/);
    expect(status()).toBe("No answer passes the filters.");
  });
});

it("stops listening to keys when it leaves the page", () => {
  const { rerender } = render(page("a"));
  rerender(<div id="list" data-testid="row" />);
  press("a");

  expect(decisionStore.getState().decisions.size).toBe(0);
});
