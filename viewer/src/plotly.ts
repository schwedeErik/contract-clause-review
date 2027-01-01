/** A figure as Python sends it. Only what this package reads has a type of its own. */
export type Figure = {
  data: { name?: string; [setting: string]: unknown }[];
  layout: {
    margin: { l: number; r: number; [side: string]: number };
    xaxis?: object;
    yaxis?: object;
    [setting: string]: unknown;
  };
};

/** The part of Plotly.js that this package uses. */
export type Plotly = {
  /** Draws a figure, or changes the one that is there. */
  react(element: HTMLElement, data: object[], layout: object, config: object): Promise<unknown>;
  purge(element: HTMLElement): void;
};

declare global {
  interface Window {
    Plotly?: Plotly;
  }
}

/**
 * Returns Plotly.js as soon as Dash has loaded it, which it does for the first graph of its own on
 * the page. A second copy in this package would add more than a megabyte to each visit.
 */
export async function plotlyOfDash(): Promise<Plotly> {
  while (!window.Plotly) await new Promise((resolve) => setTimeout(resolve, 50));
  return window.Plotly;
}
