import * as React from "react";
import { useEffect, useMemo, useRef, useState } from "react";
import "./ReviewPlanner.css";
import { type Figure, plotlyOfDash } from "./plotly";
import {
  answersFor,
  type Clause,
  count,
  detailText,
  foundAtRandom,
  planReview,
  type ReviewPlan,
  resultText,
} from "./reviewPlan";
import { useSize } from "./useSize";

type Props = {
  /** The ID of this component, used to identify it in callbacks. */
  id?: string;
  /** Each clause type with the confidences of its right and of its wrong answers. */
  clauses: Clause[];
  /**
   * The look of the chart: a Plotly figure with the traces `random`, `checked`, `random-checked`,
   * `curve`, `stem` and `point`, which this component fills with data. Nothing is drawn without it.
   */
  figure?: object;
  /** The address of the page that lists the answers. */
  reviewPath: string;
  /** The address that the visitor has just asked for. Set it to `null` after going there. */
  opened?: string | null;
  /** Tells Dash about a change. Dash sets it. */
  setProps?: (props: { opened: string }) => void;
};

// A quarter of the work is where the question gets interesting.
const FIRST_SHARE = 0.25;
const SHARES_IN_TABLE = [0.1, 0.25, 0.5, 0.75, 1];
const ROOM_ABOVE_CURVE = 1.06;
// As in ReviewPlanner.css.
const THUMB_WIDTH = 24;

/**
 * Shows how many errors a person finds who checks only some answers, the lowest confidence first.
 * The visitor moves a point on the curve, or the slider below it, and opens these answers.
 */
export function ReviewPlanner({ id, clauses, reviewPath, setProps, ...props }: Props) {
  const figure = props.figure as Figure | undefined;
  const [clauseType, setClauseType] = useState("");
  const [share, setShare] = useState(FIRST_SHARE);
  // The share before the point was taken, to put it back if the finger scrolls the page instead.
  const [shareBefore, setShareBefore] = useState<number | null>(null);
  const plan = useMemo(() => {
    const chosen = clauses.filter((clause) => clause.name === clauseType);
    return planReview(chosen.length > 0 ? chosen : clauses);
  }, [clauses, clauseType]);
  const checked = answersFor(plan, share);
  const result = resultText(plan, checked);
  const margin = figure?.layout.margin ?? { l: 0, r: 0 };

  function moveTo(event: React.PointerEvent<HTMLElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const width = box.width - margin.l - margin.r;
    setShare(Math.min(Math.max((event.clientX - box.left - margin.l) / width, 0), 1));
  }

  function take(event: React.PointerEvent<HTMLElement>) {
    if (event.button !== 0 || !event.isPrimary) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    setShareBefore(share);
  }

  function release(event: React.PointerEvent<HTMLElement>) {
    if (shareBefore === null) return;
    moveTo(event);
    setShareBefore(null);
  }

  function putBack() {
    if (shareBefore !== null) setShare(shareBefore);
    setShareBefore(null);
  }

  const link = `${reviewPath}?${linkQuery(clauseType, plan.limits[checked] ?? 0)}`;

  function open(event: React.MouseEvent) {
    // With a key, the visitor wants a new tab, which the browser opens by itself.
    if (!setProps || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    setProps({ opened: link });
  }

  return (
    <div id={id} className="review-planner">
      <div className="planner-head">
        <h2>How many answers should a person check?</h2>
        <div className="planner-choice">
          <select
            aria-label="Clause type"
            value={clauseType}
            onChange={(event) => setClauseType(event.target.value)}
          >
            <option value="">All clause types</option>
            {clauses.map(({ name }) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </div>
      </div>
      <div className="planner-text">
        <p className="planner-result">{result}</p>
        <p>{detailText(plan, checked)}</p>
      </div>
      {/* The sentence, the slider and the table say the same to a screen reader. */}
      <div
        aria-hidden="true"
        className={shareBefore === null ? "planner-chart" : "planner-chart moving"}
        onPointerDown={take}
        onPointerMove={(event) => shareBefore !== null && moveTo(event)}
        onPointerUp={release}
        onPointerCancel={putBack}
      >
        <PlannerChart plan={plan} checked={checked} figure={figure} moving={shareBefore !== null} />
        {/* Beside the line, the point and the area below the curve would get in its way. */}
        <p>Checked at random</p>
      </div>
      <div className="planner-slider">
        <label>
          <span>Answers to check</span>
          {/* As wide as the chart, so that the thumb is always below the point. */}
          <input
            type="range"
            min={0}
            max={plan.answers}
            value={checked}
            aria-valuetext={result}
            style={
              {
                marginLeft: margin.l - THUMB_WIDTH / 2,
                marginRight: margin.r - THUMB_WIDTH / 2,
                "--checked": checked / plan.answers,
              } as React.CSSProperties
            }
            onChange={(event) => setShare(Number(event.target.value) / plan.answers)}
          />
        </label>
      </div>
      <div className="planner-end">
        <a href={link} onClick={open}>
          Open {checked === 1 ? "this answer" : `these ${checked} answers`}
        </a>
        <p>
          This assumes that the person notices every error in an answer they check. The numbers are
          for these {count(plan.answers, "answer")}, and other contracts can turn out differently.
        </p>
      </div>
      <details>
        <summary>Show as a table</summary>
        <PlanTable plan={plan} />
      </details>
    </div>
  );
}

type ChartProps = {
  plan: ReviewPlan;
  checked: number;
  figure: Figure | undefined;
  moving: boolean;
};

function PlannerChart({ plan, checked, figure, moving }: ChartProps) {
  const ref = useRef<HTMLDivElement>(null);
  const size = useSize(ref);

  useEffect(() => {
    const element = ref.current;
    if (!element || !figure || !size) return;
    const { data, layout } = filled(figure, plan, checked);
    let isCurrent = true;
    plotlyOfDash().then((plotly) => {
      if (!isCurrent) return;
      const hovermode = moving ? false : layout.hovermode;
      plotly.react(element, data, { ...layout, ...size, hovermode }, { displayModeBar: false });
    });
    return () => {
      isCurrent = false;
    };
  }, [figure, plan, checked, size, moving]);

  useEffect(() => {
    const element = ref.current;
    return () => {
      if (element) window.Plotly?.purge(element);
    };
  }, []);

  return <div ref={ref} />;
}

/** Returns the figure with the data of a plan. The look stays as it is. */
function filled(figure: Figure, plan: ReviewPlan, checked: number): Figure {
  const numbers = plan.found.map((_, number) => number);
  const found = plan.found[checked] ?? 0;
  const points: Record<string, { x: number[]; y: number[] }> = {
    checked: { x: numbers.slice(0, checked + 1), y: plan.found.slice(0, checked + 1) },
    random: { x: [0, plan.answers], y: [0, plan.errors] },
    "random-checked": { x: [0, checked], y: [0, (plan.errors * checked) / plan.answers] },
    curve: { x: numbers, y: plan.found },
    stem: { x: [checked, checked], y: [0, found] },
    point: { x: [checked], y: [found] },
  };
  return {
    data: figure.data.map((trace) => ({ ...trace, ...points[trace.name ?? ""] })),
    layout: {
      ...figure.layout,
      xaxis: { ...figure.layout.xaxis, range: [0, plan.answers] },
      yaxis: { ...figure.layout.yaxis, range: [0, plan.errors * ROOM_ABOVE_CURVE] },
    },
  };
}

function PlanTable({ plan }: { plan: ReviewPlan }) {
  return (
    <table>
      <thead>
        <tr>
          <th scope="col">Answers checked</th>
          <th scope="col">Errors found</th>
          <th scope="col">At random, about</th>
        </tr>
      </thead>
      <tbody>
        {SHARES_IN_TABLE.map((share) => {
          const checked = answersFor(plan, share);
          return (
            <tr key={share}>
              <th scope="row">
                {checked} ({share * 100}%)
              </th>
              <td>{plan.found[checked]}</td>
              <td>{foundAtRandom(plan, checked)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

// `read_link` in Python reads these names.
function linkQuery(clauseType: string, limit: number): URLSearchParams {
  return new URLSearchParams({
    ...(clauseType && { clause: clauseType }),
    "up-to": String(limit),
  });
}
