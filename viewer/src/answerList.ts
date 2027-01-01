import type { AnswerRow } from "./ClauseCell";

/** The parts of AG Grid's interface that are used here. AG Grid itself is not a dependency. */
type Row = { rowIndex: number | null; data?: AnswerRow; setSelected(selected: boolean): void };
type GridApi = {
  forEachNodeAfterFilterAndSort(use: (row: Row) => void): void;
  getSelectedNodes(): Row[];
  getFocusedCell(): { rowIndex: number; column: unknown } | null;
  getDisplayedRowAtIndex(index: number): Row | undefined;
  getRowNode(answerId: string): Row | undefined;
  ensureIndexVisible(index: number): void;
  setFocusedCell(rowIndex: number, column: unknown): void;
};

declare global {
  interface Window {
    /** Set by dash-ag-grid. Returns nothing as long as the list is not on the page. */
    dash_ag_grid?: { getApi(id: string): GridApi | undefined };
  }
}

/** The answer list as it is now: its order, and which answer is selected or has the focus. */
export type AnswerList = {
  /** The ids of all answers that pass the filters, in the order shown. */
  order: string[];
  selectedId: string | null;
  /** The answer whose row has the keyboard focus. `null` if the focus is outside the rows. */
  focusedId: string | null;
  /** Selects an answer and brings it into view. The focus follows if it was on a row. */
  select(answerId: string): void;
  /** What the page calls an answer. */
  nameOf(answerId: string): string;
};

/** Reads the answer list with this component id. Returns `null` before it is ready. */
export function readAnswerList(listId: string): AnswerList | null {
  const api = window.dash_ag_grid?.getApi(listId);
  if (!api) {
    return null;
  }
  const order: string[] = [];
  api.forEachNodeAfterFilterAndSort((row) => {
    if (row.data) {
      order.push(row.data.answer_id);
    }
  });
  // AG Grid remembers the last cell, also after the focus has left the list.
  const focusIsOnRow = document.activeElement?.closest(".ag-row") != null;
  const inList = document.getElementById(listId)?.contains(document.activeElement) ?? false;
  const focusedCell = focusIsOnRow && inList ? api.getFocusedCell() : null;
  const focusedRow = focusedCell && api.getDisplayedRowAtIndex(focusedCell.rowIndex);
  return {
    order,
    selectedId: api.getSelectedNodes()[0]?.data?.answer_id ?? null,
    focusedId: focusedRow?.data?.answer_id ?? null,
    select(answerId) {
      const row = api.getRowNode(answerId);
      if (row?.rowIndex == null) {
        return;
      }
      row.setSelected(true);
      api.ensureIndexVisible(row.rowIndex);
      if (focusedCell) {
        api.setFocusedCell(row.rowIndex, focusedCell.column);
      }
    },
    nameOf(answerId) {
      const data = api.getRowNode(answerId)?.data;
      return data ? `${data.clause_type}, ${data.contract}` : "";
    },
  };
}
