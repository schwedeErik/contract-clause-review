/** A passage to mark, with its place in the text in UTF-16 units. `to` is after its last one. */
export type Mark = {
  by: "model" | "experts";
  /** What the reader sees in front of the passage. */
  label: string;
  from: number;
  to: number;
};

/** A part of the text in which the same passages are marked from its start to its end. */
export type Piece = {
  from: number;
  text: string;
  marks: Mark[];
  /** Those of the marks that start here. */
  starting: Mark[];
};

/**
 * Cuts a text at each start and end of a mark.
 *
 * Marks can overlap, and elements in a page cannot. So a passage becomes several pieces if another
 * one starts or ends inside it. Together, the pieces are the whole text.
 */
export function cutAtMarks(text: string, marks: Mark[]): Piece[] {
  const cuts = new Set([0, text.length, ...marks.flatMap(({ from, to }) => [from, to])]);
  const places = [...cuts].sort((one, other) => one - other);
  return places.slice(0, -1).map((from, index) => ({
    from,
    text: text.slice(from, places[index + 1]),
    marks: marks.filter((mark) => mark.from <= from && from < mark.to),
    starting: marks.filter((mark) => mark.from === from),
  }));
}
