import * as React from "react";
import { useLayoutEffect, useRef } from "react";
import "./ContractViewer.css";
import { findPassage } from "./passage";

type Props = {
  /** The ID of this component, used to identify it in callbacks. */
  id?: string;
  /** The full text of the contract. Leave it out as long as there is no contract to show. */
  text?: string | null;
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
  /** Name of the text region for screen readers. */
  label?: string;
};

/**
 * Shows a contract, marks a passage in it and scrolls to it. Without a passage it says that no
 * clause was found. With a passage that is not in the contract it shows an error. Without a text it
 * shows nothing.
 */
export function ContractViewer({ id, text, start, end, quote, label = "Contract text" }: Props) {
  const regionRef = useRef<HTMLElement>(null);
  const markRef = useRef<HTMLElement>(null);
  const passage = text == null ? null : findPassage(text, start, end, quote);

  // Without a dependency list on purpose: this runs after each update from Python, so the viewer
  // also returns to the passage when the next answer has the same one.
  useLayoutEffect(() => {
    if (regionRef.current) {
      scrollToPassage(regionRef.current, markRef.current);
    }
  });

  return (
    <div id={id} className="contract-viewer">
      {/* Always there, because screen readers only announce changes inside a known element. */}
      <div role="status">
        {passage?.kind === "none" && (
          <p className="contract-viewer-message">
            No clause found. The model marked no passage in this contract.
          </p>
        )}
      </div>
      {passage?.kind === "error" && (
        <p role="alert" className="contract-viewer-error">
          Cannot show the passage. {passage.message}
        </p>
      )}
      {passage && (
        <section
          ref={regionRef}
          aria-label={label}
          className="contract-viewer-text"
          // biome-ignore lint/a11y/noNoninteractiveTabindex: scrolling by keyboard needs the focus.
          tabIndex={0}
        >
          {passage.kind === "found" ? (
            <>
              {passage.before}
              <mark ref={markRef}>{passage.marked}</mark>
              {passage.after}
            </>
          ) : (
            text
          )}
        </section>
      )}
    </div>
  );
}

/**
 * Jumps to the passage, or to the start of the text if there is none.
 *
 * Without an animation, because gliding through a long contract takes seconds and some readers
 * prefer less motion. Not with `scrollIntoView`, because that would also move the page.
 */
function scrollToPassage(region: HTMLElement, mark: HTMLElement | null) {
  if (!mark) {
    region.scrollTop = 0;
    return;
  }
  const passage = mark.getBoundingClientRect();
  const distance = passage.top - region.getBoundingClientRect().top;
  // A passage that fits is shown in the middle, a longer one from its start.
  const space = Math.max(0, (region.clientHeight - passage.height) / 2);
  region.scrollTop += distance - space;
}
