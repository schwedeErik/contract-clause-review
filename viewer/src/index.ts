import { ClauseCell } from "./ClauseCell";

export { ContractViewer } from "./ContractViewer";
export { DecisionBar } from "./DecisionBar";
export { DecisionProgress } from "./DecisionProgress";

declare global {
  interface Window {
    /** Where dash-ag-grid looks for the cell renderers that a column names. */
    dashAgGridComponentFunctions?: Record<string, unknown>;
  }
}

window.dashAgGridComponentFunctions = {
  ...window.dashAgGridComponentFunctions,
  ClauseCell,
};
