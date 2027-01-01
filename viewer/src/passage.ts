/** What there is to show for a passage. A found one cuts the contract text into three parts. */
export type Passage =
  | { kind: "none" }
  | { kind: "error"; message: string }
  | { kind: "found"; before: string; marked: string; after: string };

/**
 * Finds the passage at a position in a contract text.
 *
 * `start` and `end` count Unicode code points, as Python does. Without both there is no passage.
 * If `quote` is given, it has to be the text at this position. A position that does not fit is an
 * error, because marking other text would mislead the reader.
 */
export function findPassage(
  text: string,
  start?: number | null,
  end?: number | null,
  quote?: string | null,
): Passage {
  if (start == null && end == null) {
    return { kind: "none" };
  }
  const from = toUtf16Index(text, start);
  const to = toUtf16Index(text, end);
  if (from === null || to === null || from >= to) {
    return { kind: "error", message: `Position ${start} to ${end} is not in this contract.` };
  }
  const marked = text.slice(from, to);
  if (quote != null && quote !== marked) {
    return {
      kind: "error",
      message: `The contract has other text at position ${start} to ${end}.`,
    };
  }
  return { kind: "found", before: text.slice(0, from), marked, after: text.slice(to) };
}

/**
 * Turns a position that counts code points into one that counts UTF-16 units, as strings in
 * JavaScript do. A character outside the basic plane, such as an emoji, is one code point but two
 * units. Returns `null` for a position outside the text.
 */
function toUtf16Index(text: string, position?: number | null): number | null {
  if (position == null || !Number.isInteger(position) || position < 0) {
    return null;
  }
  let index = 0;
  for (let passed = 0; passed < position; passed++) {
    const codePoint = text.codePointAt(index);
    if (codePoint === undefined) {
      return null;
    }
    index += codePoint > 0xffff ? 2 : 1;
  }
  return index;
}
