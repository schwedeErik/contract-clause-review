import { cleanup, render, screen } from "@testing-library/react";
import * as React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ContractViewer } from "../src/ContractViewer";

const TEXT = "Term: ends on 1 May. Law: Ireland.";

const region = () => screen.getByRole("region");
const mark = () => region().querySelector("mark");

/** Gives the region and the passage a place, because jsdom does no layout. */
function place(regionHeight: number, passageTop: number, passageHeight: number) {
  vi.spyOn(Element.prototype, "clientHeight", "get").mockReturnValue(regionHeight);
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
    return this.tagName === "MARK"
      ? new DOMRect(0, passageTop, 100, passageHeight)
      : new DOMRect(0, 200, 100, regionHeight);
  });
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("without a contract", () => {
  it("shows nothing, and then the contract once it is there", () => {
    const { rerender } = render(<ContractViewer text={null} />);

    expect(screen.queryByRole("region")).toBeNull();
    expect(screen.getByRole("status").textContent).toBe("");

    rerender(<ContractViewer text={TEXT} start={14} end={19} />);
    expect(mark()?.textContent).toBe("1 May");
  });
});

describe("a passage", () => {
  it("is marked inside the full text", () => {
    render(<ContractViewer text={TEXT} start={14} end={19} />);

    expect(mark()?.textContent).toBe("1 May");
    expect(region().textContent).toBe(TEXT);
    expect(screen.getByRole("status").textContent).toBe("");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("moves when the selection changes", () => {
    const { rerender } = render(<ContractViewer text={TEXT} start={14} end={19} />);
    rerender(<ContractViewer text={TEXT} start={26} end={33} />);

    expect(region().querySelectorAll("mark")).toHaveLength(1);
    expect(mark()?.textContent).toBe("Ireland");
  });

  it("is scrolled to the middle of the region, and the page stays where it is", () => {
    place(400, 1200, 100);
    const { rerender } = render(<ContractViewer text={TEXT} />);
    region().scrollTop = 50;
    rerender(<ContractViewer text={TEXT} start={14} end={19} />);

    // 1000 below the top of the region, which is already scrolled by 50, with 150 above it.
    expect(region().scrollTop).toBe(900);
    expect(document.documentElement.scrollTop).toBe(0);
  });

  it("is shown from its start when it is higher than the region", () => {
    place(400, 1200, 900);
    render(<ContractViewer text={TEXT} start={14} end={19} />);

    expect(region().scrollTop).toBe(1000);
  });

  it("is scrolled to again when the next answer has the same one", () => {
    const { rerender } = render(<ContractViewer text={TEXT} start={14} end={19} />);
    place(400, 1200, 100);
    region().scrollTop = 0;
    rerender(<ContractViewer text={TEXT} start={14} end={19} />);

    expect(region().scrollTop).toBe(850);
  });
});

it("says that no clause was found and shows the contract from its start", () => {
  const { rerender } = render(<ContractViewer text={TEXT} start={14} end={19} />);
  region().scrollTop = 900;
  rerender(<ContractViewer text={TEXT} start={null} end={null} quote={null} />);

  expect(screen.getByRole("status").textContent).toContain("No clause found");
  expect(mark()).toBeNull();
  expect(region().textContent).toBe(TEXT);
  expect(region().scrollTop).toBe(0);
});

it.each([
  ["outside the text", { start: 30, end: 90 }, "Position 30 to 90 is not in this contract."],
  ["with other text", { start: 15, end: 20, quote: "1 May" }, "The contract has other text"],
])("shows an error and marks nothing for a position %s", (_, position, message) => {
  render(<ContractViewer text={TEXT} {...position} />);

  expect(screen.getByRole("alert").textContent).toContain(message);
  expect(mark()).toBeNull();
  expect(region().textContent).toBe(TEXT);
  expect(screen.getByRole("status").textContent).toBe("");
});

describe("for keyboard and screen reader", () => {
  it("the text can take the focus and has a name", () => {
    render(<ContractViewer text={TEXT} label="Text of Sample Agreement" />);

    const text = screen.getByRole("region", { name: "Text of Sample Agreement" });
    text.focus();

    expect(text.tabIndex).toBe(0);
    expect(document.activeElement).toBe(text);
  });

  it("the focus stays in the answer list when the passage changes", () => {
    const page = (start: number, end: number) => (
      <>
        <button type="button">Answer</button>
        <ContractViewer text={TEXT} start={start} end={end} />
      </>
    );
    const { rerender } = render(page(14, 19));
    screen.getByRole("button").focus();
    rerender(page(26, 33));

    expect(document.activeElement).toBe(screen.getByRole("button"));
  });

  it("only the short messages are announced, not the contract", () => {
    const { rerender } = render(<ContractViewer text={TEXT} start={14} end={19} />);
    const status = screen.getByRole("status");
    rerender(<ContractViewer text={TEXT} />);

    // The same element as before, otherwise a screen reader does not notice the message.
    expect(screen.getByRole("status")).toBe(status);
    expect(region().closest("[role=status], [role=alert], [aria-live]")).toBeNull();
  });
});
