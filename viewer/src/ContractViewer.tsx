import * as React from "react";
import { useLayoutEffect, useMemo, useRef } from "react";
import "./ContractViewer.css";
import { cutAtMarks, type Mark } from "./marks";
import { findPassage } from "./passage";
import "./switch.css";

type Props = {
  /** The ID of this component, used to identify it in callbacks. */
  id?: string;
  /** The full text of the contract. Leave it out as long as there is no contract to show. */
  text?: string | null;
  /** The answer that the passage belongs to. The viewer scrolls to the passage of each new one. */
  answerId?: string | null;
  /**
   * Index of the first character of the passage, counted as Python counts. Leave out `start` and
   * `end` if there is no passage.
   */
  start?: number | null;
  /** Index after the last character of the passage, counted as Python counts. */
  end?: number | null;
  /**
   * The text of the passage. If given, the viewer marks the position only if the contract has
   * exactly this text there, and shows an error otherwise.
   */
  quote?: string | null;
  /**
   * Says whether the answer is right, and why. Without it, there is no comparison with the experts.
   */
  verdict?: string | null;
  /** The passages that the experts marked, in any order. They follow the same rules as the other. */
  experts?: { start: number; end: number; quote: string }[];
  /** Whether the visitor sees the comparison with the experts. A switch changes it. */
  compare?: boolean;
  /** Name of the text region for screen readers. */
  label?: string;
  /** Tells Dash about a change. Dash sets it. */
  setProps?: (props: { compare: boolean }) => void;
};

/**
 * Shows a contract, marks a passage in it and scrolls to it. Without a passage it says that no
 * clause was found. With a passage that is not in the contract it shows an error. Without a text it
 * shows nothing. On request, it also marks what the experts marked, and says if the answer is right.
 */
export function ContractViewer({
  id,
  text,
  answerId,
  start,
  end,
  quote,
  verdict,
  experts,
  compare = false,
  label = "Contract text",
  setProps,
}: Props) {
  const regionRef = useRef<HTMLElement>(null);
  const nextExpert = useRef(0);
  const isCompared = compare && verdict != null;
  const passage = useMemo(
    () => (text == null ? null : findPassage(text, start, end, quote)),
    [text, start, end, quote],
  );
  const expert = useMemo(
    () => findExperts(text, isCompared ? experts : undefined),
    [text, isCompared, experts],
  );
  const model: Mark[] =
    passage?.kind === "found"
      ? [{ by: "model", label: "Model", from: passage.from, to: passage.to }]
      : [];
  const marks = [...model, ...expert.marks];
  const errors = passage?.kind === "error" ? [`the passage. ${passage.message}`] : [];
  errors.push(...expert.errors.map((message) => `a passage of the experts. ${message}`));
  // Where the reader starts. The other passages are only a button away.
  const first = marks[0];

  // biome-ignore lint/correctness/useExhaustiveDependencies: a new answer can have the same passage.
  useLayoutEffect(() => {
    nextExpert.current = first?.by === "experts" ? 1 : 0;
    if (regionRef.current) {
      scrollTo(regionRef.current, first);
    }
  }, [answerId, text, first?.from, first?.to]);

  function goTo(mark: Mark | undefined) {
    if (regionRef.current && mark) {
      scrollTo(regionRef.current, mark);
      // So the keyboard and screen readers go on from there too.
      piecesOf(regionRef.current, mark)[0]?.focus({ preventScroll: true });
    }
  }

  function goToNextExpert() {
    const number = nextExpert.current % expert.marks.length;
    nextExpert.current = number + 1;
    goTo(expert.marks[number]);
  }

  return (
    <div id={id} className="contract-viewer">
      {passage && verdict != null && (
        <div className="contract-viewer-comparison">
          <button
            type="button"
            role="switch"
            aria-checked={compare}
            className="switch"
            onClick={() => setProps?.({ compare: !compare })}
          >
            Compare with the experts
          </button>
          {compare && (
            <div className="contract-viewer-buttons">
              {model.length > 0 && (
                <button type="button" onClick={() => goTo(model[0])}>
                  Model's passage
                </button>
              )}
              {expert.marks.length > 0 && (
                <button type="button" onClick={goToNextExpert}>
                  {expert.marks.length > 1 ? "Experts' next passage" : "Experts' passage"}
                </button>
              )}
            </div>
          )}
        </div>
      )}
      {/* Always there, because screen readers only announce changes inside a known element. */}
      <div role="status">
        {passage && isCompared && <p className="contract-viewer-verdict">{verdict}</p>}
        {passage?.kind === "none" && !isCompared && (
          <p className="contract-viewer-message">
            No clause found. The model marked no passage in this contract.
          </p>
        )}
      </div>
      {errors.map((message) => (
        <p key={message} role="alert" className="contract-viewer-error">
          Cannot show {message}
        </p>
      ))}
      {text != null && (
        <section
          ref={regionRef}
          aria-label={label}
          className="contract-viewer-text"
          // biome-ignore lint/a11y/noNoninteractiveTabindex: scrolling by keyboard needs the focus.
          tabIndex={0}
        >
          <MarkedText text={text} marks={marks} isLabelled={isCompared} />
        </section>
      )}
    </div>
  );
}

type MarkedTextProps = { text: string; marks: Mark[]; isLabelled: boolean };

function MarkedText({ text, marks, isLabelled }: MarkedTextProps) {
  return cutAtMarks(text, marks).map((piece) =>
    piece.marks.length === 0 ? (
      piece.text
    ) : (
      <React.Fragment key={piece.from}>
        {isLabelled &&
          piece.starting.map((mark) => (
            // The space keeps the label on the same line as the first word of its passage.
            <span key={mark.label} className="contract-viewer-label">
              <span className={mark.by}>{mark.label}</span>
              {"\u00a0"}
            </span>
          ))}
        <mark
          className={[...new Set(piece.marks.map((mark) => mark.by))].join(" ")}
          data-passages={piece.marks.map(nameOf).join(" ")}
          // Only then, a button brings the focus here.
          tabIndex={isLabelled ? -1 : undefined}
        >
          {piece.text}
        </mark>
      </React.Fragment>
    ),
  );
}

/** Finds the passages of the experts, in the order of the text, and says which are not there. */
function findExperts(
  text: string | null | undefined,
  experts: Props["experts"],
): { marks: Mark[]; errors: string[] } {
  const passages = (text == null ? [] : (experts ?? [])).map(({ start, end, quote }) =>
    findPassage(text ?? "", start, end, quote),
  );
  const found = passages
    .filter((passage) => passage.kind === "found")
    .sort((one, other) => one.from - other.from);
  return {
    marks: found.map(({ from, to }, index) => ({
      by: "experts",
      label: found.length > 1 ? `Experts ${index + 1} of ${found.length}` : "Experts",
      from,
      to,
    })),
    errors: passages
      .filter((passage) => passage.kind === "error")
      .map((passage) => passage.message),
  };
}

function nameOf(mark: Mark): string {
  return `${mark.by}-${mark.from}-${mark.to}`;
}

/** Returns the elements that show a passage together. */
function piecesOf(region: HTMLElement, mark: Mark): HTMLElement[] {
  return [...region.querySelectorAll<HTMLElement>(`mark[data-passages~="${nameOf(mark)}"]`)];
}

/**
 * Jumps to a passage, or to the start of the text if there is none.
 *
 * Without an animation, because gliding through a long contract takes seconds and some readers
 * prefer less motion. Not with `scrollIntoView`, because that would also move the page.
 */
function scrollTo(region: HTMLElement, mark: Mark | undefined) {
  const boxes = mark ? piecesOf(region, mark).map((piece) => piece.getBoundingClientRect()) : [];
  const [top, bottom] = [boxes[0]?.top, boxes.at(-1)?.bottom];
  if (top === undefined || bottom === undefined) {
    region.scrollTop = 0;
    return;
  }
  // A passage that fits is shown in the middle, a longer one from its start.
  const space = Math.max(0, (region.clientHeight - (bottom - top)) / 2);
  region.scrollTop += top - region.getBoundingClientRect().top - space;
}
