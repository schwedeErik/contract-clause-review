import { afterEach, describe, expect, it, vi } from "vitest";
import { DecisionStore, STORAGE_KEY } from "../src/decisionStore";

const stored = () => localStorage.getItem(STORAGE_KEY);

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
});

describe("decisions", () => {
  it("are there again after a reload", () => {
    expect(new DecisionStore().decide("a", "accepted")).toBe("accepted");

    const { decisions, storage } = new DecisionStore().getState();

    expect([...decisions]).toEqual([["a", "accepted"]]);
    expect(storage).toBe("saved");
  });

  it("are gone for good after a reset", () => {
    const store = new DecisionStore();
    store.decide("a", "accepted");

    store.reset();

    expect(store.getState().decisions.size).toBe(0);
    expect(stored()).toBeNull();
  });

  it("tell each listener until it leaves", () => {
    const store = new DecisionStore();
    const listener = vi.fn();
    const leave = store.subscribe(listener);

    store.decide("a", "accepted");
    leave();
    expect(store.decide("a", "accepted")).toBeNull();

    expect(listener).toHaveBeenCalledTimes(1);
  });

  it("follow a change in another tab", () => {
    const store = new DecisionStore();
    localStorage.setItem(STORAGE_KEY, '{"version":1,"decisions":{"b":"rejected"}}');
    window.dispatchEvent(new StorageEvent("storage", { key: "something else" }));
    expect(store.getState().decisions.size).toBe(0);

    window.dispatchEvent(new StorageEvent("storage", { key: STORAGE_KEY }));
    store.decide("a", "accepted");

    expect([...store.getState().decisions.keys()]).toEqual(["b", "a"]);
  });
});

describe("damaged content", () => {
  it("is reported, and the next decision replaces it", () => {
    localStorage.setItem(STORAGE_KEY, "{damaged");
    const store = new DecisionStore();
    expect(store.getState()).toEqual({ decisions: new Map(), storage: "unreadable" });
    expect(stored()).toBe("{damaged");

    store.decide("a", "accepted");

    expect(store.getState().storage).toBe("saved");
    expect(stored()).toBe('{"version":1,"decisions":{"a":"accepted"}}');
  });
});

describe("blocked storage", () => {
  it("is reported, and the decisions last in memory", () => {
    vi.spyOn(window, "localStorage", "get").mockImplementation(() => {
      throw new DOMException("Blocked", "SecurityError");
    });
    const store = new DecisionStore();
    expect(store.getState().storage).toBe("blocked");

    store.decide("a", "accepted");
    expect(store.getState().decisions.get("a")).toBe("accepted");

    store.reset();
    expect(store.getState().decisions.size).toBe(0);
  });

  it("is also noticed when there is no space left", () => {
    const store = new DecisionStore();
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("Full", "QuotaExceededError");
    });

    store.decide("a", "accepted");

    expect(store.getState().storage).toBe("blocked");
    expect(store.getState().decisions.get("a")).toBe("accepted");
  });
});
