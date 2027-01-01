import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import * as React from "react";
import { afterEach, expect, it, vi } from "vitest";
import { DecisionProgress } from "../src/DecisionProgress";
import { decisionStore, STORAGE_KEY } from "../src/decisionStore";

const status = () => screen.getByRole("status").textContent;
const reset = () => fireEvent.click(screen.getByRole("button", { name: "Reset decisions" }));

/** Changes the stored text as another tab would. */
function storeElsewhere(text: string) {
  localStorage.setItem(STORAGE_KEY, text);
  act(() => {
    window.dispatchEvent(new StorageEvent("storage", { key: STORAGE_KEY }));
  });
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  act(() => decisionStore.reset());
});

it("counts the decisions and follows each change", () => {
  render(<DecisionProgress answerIds={["a", "b", "c"]} />);
  expect(screen.getByText("0 of 3 decided")).toBeTruthy();

  act(() => {
    decisionStore.decide("a", "accepted");
    decisionStore.decide("b", "rejected");
    decisionStore.decide("from older data", "rejected");
  });

  expect(screen.getByText("2 of 3 decided").parentElement?.textContent).toBe(
    "2 of 3 decided: 1 accepted, 1 rejected",
  );
  expect(status()).toBe("");
});

it("resets only after a confirmation", () => {
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
  render(<DecisionProgress answerIds={["a"]} />);
  reset();
  expect(confirm).not.toHaveBeenCalled();
  expect(status()).toBe("There are no decisions to reset.");

  act(() => void decisionStore.decide("a", "accepted"));
  reset();
  expect(screen.getByText("1 of 1 decided")).toBeTruthy();

  confirm.mockReturnValue(true);
  reset();
  expect(screen.getByText("0 of 1 decided")).toBeTruthy();
  expect(status()).toBe("All decisions are reset.");

  act(() => void decisionStore.decide("a", "accepted"));
  expect(status()).toBe("");
});

it("says when the saved decisions cannot be read, and a reset clears them", () => {
  vi.spyOn(window, "confirm").mockReturnValue(true);
  render(<DecisionProgress answerIds={["a"]} />);
  expect(screen.getByText(/saved in this browser only/)).toBeTruthy();

  storeElsewhere("{damaged");
  expect(screen.getByText(/cannot be read/)).toBeTruthy();

  reset();
  expect(screen.getByText(/saved in this browser only/)).toBeTruthy();
  expect(localStorage.getItem(STORAGE_KEY)).toBeNull();
});

it("says when the browser does not save the decisions", () => {
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new DOMException("Full", "QuotaExceededError");
  });
  render(<DecisionProgress answerIds={["a"]} />);

  act(() => void decisionStore.decide("a", "accepted"));

  expect(screen.getByText(/until you close or reload the page/)).toBeTruthy();
});
