import { cleanup, fireEvent, render, screen } from "@testing-library/react";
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
    const { rerender } = render(<ContractViewer text={TEXT} answerId="1" start={14} end={19} />);
    place(400, 1200, 100);
    region().scrollTop = 0;
    rerender(<ContractViewer text={TEXT} answerId="1" start={14} end={19} />);
    expect(region().scrollTop).toBe(0);

    rerender(<ContractViewer text={TEXT} answerId="2" start={14} end={19} />);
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

describe("the comparison with the experts", () => {
  const MAY = { start: 14, end: 19, quote: "1 May" };
  const LAW = { start: 21, end: 33, quote: "Law: Ireland" };
  const TERM = { start: 0, end: 4, quote: "Term" };
  const compared = { text: TEXT, verdict: "Wrong: another passage.", compare: true };

  const button = (name: string) => screen.getByRole("button", { name });
  /** The marked pieces of the contract, each with who marked it. */
  const marked = () =>
    [...region().querySelectorAll("mark")].map((piece) => [piece.textContent, piece.className]);
  const labels = () =>
    [...region().querySelectorAll(".contract-viewer-label > span")].map((one) => one.textContent);

  /** Puts each passage at its own height in a region of 400 pixels that starts at the top. */
  function placePassages(tops: Record<string, number>) {
    vi.spyOn(Element.prototype, "clientHeight", "get").mockReturnValue(400);
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (
      this: Element,
    ) {
      const top = tops[this.textContent ?? ""];
      const scrolled = this.closest("section")?.scrollTop ?? 0;
      return new DOMRect(0, top === undefined ? 0 : top - scrolled, 100, 20);
    });
  }

  it("is not there without a verdict or a contract", () => {
    const { rerender } = render(<ContractViewer text={TEXT} {...MAY} experts={[LAW]} compare />);
    expect(screen.queryByRole("switch")).toBeNull();
    expect(marked()).toEqual([["1 May", "model"]]);

    rerender(<ContractViewer {...compared} text={null} experts={[LAW]} />);
    expect(screen.queryByRole("switch")).toBeNull();
    expect(screen.getByRole("status").textContent).toBe("");
  });

  it("shows nothing about the experts until the visitor asks for it", () => {
    const setProps = vi.fn();
    render(
      <ContractViewer {...compared} {...MAY} experts={[LAW]} compare={false} setProps={setProps} />,
    );

    expect(marked()).toEqual([["1 May", "model"]]);
    expect(region().textContent).toBe(TEXT);
    expect(screen.queryByText(compared.verdict)).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();

    const control = screen.getByRole("switch", { name: "Compare with the experts" });
    expect(control.getAttribute("aria-checked")).toBe("false");
    fireEvent.click(control);
    expect(setProps).toHaveBeenCalledWith({ compare: true });
  });

  it("marks and names both passages and announces the verdict", () => {
    render(<ContractViewer {...compared} {...MAY} experts={[LAW]} />);

    expect(marked()).toEqual([
      ["1 May", "model"],
      ["Law: Ireland", "experts"],
    ]);
    expect(labels()).toEqual(["Model", "Experts"]);
    expect(screen.getByRole("status").textContent).toBe(compared.verdict);
    expect(screen.getByRole("switch").getAttribute("aria-checked")).toBe("true");
  });

  it("shows both marks on the words that both have marked", () => {
    const sentence = { start: 6, end: 20, quote: "ends on 1 May." };
    render(<ContractViewer {...compared} {...MAY} experts={[sentence]} />);

    expect(marked()).toEqual([
      ["ends on ", "experts"],
      ["1 May", "model experts"],
      [".", "experts"],
    ]);
    // Each name once, where its passage starts.
    expect(labels()).toEqual(["Experts", "Model"]);
  });

  it("goes from one passage of the experts to the next, in the order of the text", () => {
    placePassages({ Term: 300, "1 May": 2000, "Law: Ireland": 5000 });
    render(<ContractViewer {...compared} {...MAY} experts={[LAW, TERM]} />);

    expect(labels()).toEqual(["Experts 1 of 2", "Model", "Experts 2 of 2"]);
    expect(region().scrollTop).toBe(1810);

    fireEvent.click(button("Experts' next passage"));
    expect(region().scrollTop).toBe(110);
    expect(document.activeElement?.textContent).toBe("Term");
    fireEvent.click(button("Experts' next passage"));
    expect(region().scrollTop).toBe(4810);
    expect(document.activeElement?.textContent).toBe("Law: Ireland");
    fireEvent.click(button("Experts' next passage"));
    expect(region().scrollTop).toBe(110);

    fireEvent.click(button("Model's passage"));
    expect(region().scrollTop).toBe(1810);
    expect(document.activeElement?.textContent).toBe("1 May");
  });

  it("opens at the first passage of the experts if the model missed the clause", () => {
    placePassages({ Term: 300, "Law: Ireland": 5000 });
    const { rerender } = render(
      <ContractViewer {...compared} compare={false} experts={[TERM, LAW]} />,
    );
    expect(region().scrollTop).toBe(0);
    expect(screen.getByRole("status").textContent).toContain("No clause found");

    rerender(<ContractViewer {...compared} experts={[TERM, LAW]} />);
    expect(region().scrollTop).toBe(110);
    expect(screen.getByRole("status").textContent).toBe(compared.verdict);
    expect(screen.queryByRole("button", { name: "Model's passage" })).toBeNull();

    // The first one is in view already.
    fireEvent.click(button("Experts' next passage"));
    expect(region().scrollTop).toBe(4810);
  });

  it("leaves the text where it is when the visitor switches it on or off", () => {
    placePassages({ "1 May": 2000, "Law: Ireland": 5000 });
    const { rerender } = render(
      <ContractViewer {...compared} {...MAY} compare={false} experts={[LAW]} />,
    );
    region().scrollTop = 1500;

    rerender(<ContractViewer {...compared} {...MAY} experts={[LAW]} />);
    expect(region().scrollTop).toBe(1500);
    rerender(<ContractViewer {...compared} {...MAY} compare={false} experts={[LAW]} />);
    expect(region().scrollTop).toBe(1500);
  });

  it("shows an error for a passage of the experts that is not there, and marks the others", () => {
    const wrong = { start: 15, end: 20, quote: "1 May" };
    render(<ContractViewer {...compared} {...MAY} experts={[wrong, LAW]} />);

    expect(screen.getByRole("alert").textContent).toBe(
      "Cannot show a passage of the experts. The contract has other text at position 15 to 20.",
    );
    expect(marked()).toEqual([
      ["1 May", "model"],
      ["Law: Ireland", "experts"],
    ]);
  });

  it("has no buttons if nobody marked anything", () => {
    render(<ContractViewer {...compared} verdict="Right: nothing either." experts={[]} />);

    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByRole("status").textContent).toBe("Right: nothing either.");
  });
});
