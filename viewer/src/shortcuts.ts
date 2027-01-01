export type Action = "accept" | "reject" | "next";

/** The key of each action, as `KeyboardEvent.key` gives it without Shift. */
export const KEYS: Record<Action, string> = { accept: "a", reject: "r", next: "n" };

/**
 * Returns the action for a pressed key, or `null` if the key belongs to something else.
 *
 * The keys only work while the focus is inside one of the `areas`, as WCAG 2.1.4 asks for shortcuts
 * of a single letter: speech input and mistyped keys elsewhere do nothing. A key that is held down
 * counts once, because a second press takes a decision back.
 */
export function actionFor(event: KeyboardEvent, areas: readonly string[]): Action | null {
  const target = event.target;
  if (
    event.defaultPrevented ||
    event.repeat ||
    event.ctrlKey ||
    event.altKey ||
    event.metaKey ||
    !(target instanceof Element) ||
    takesText(target) ||
    !areas.some((id) => document.getElementById(id)?.contains(target))
  ) {
    return null;
  }
  const key = event.key.toLowerCase();
  const actions: Action[] = ["accept", "reject", "next"];
  return actions.find((action) => KEYS[action] === key) ?? null;
}

function takesText(target: Element): boolean {
  return target.closest("input, textarea, select, [contenteditable], [role=combobox]") !== null;
}
