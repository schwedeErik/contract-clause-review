// The light and the dark mode. This file is loaded in the head, before anything is drawn, so the
// page never appears in the wrong mode first.

const MODE_KEY = "clause-review.mode";
const systemIsDark = window.matchMedia("(prefers-color-scheme: dark)");
// What the visitor has chosen. Without a choice, the page follows the system.
let chosenMode = readMode();

applyMode();

systemIsDark.addEventListener("change", () => {
  // Missing until Dash has started. Then `choose` reads the mode anyway.
  window.dash_clientside.set_props?.("mode", { data: applyMode() });
});

window.dash_clientside = Object.assign({}, window.dash_clientside, {
  mode: {
    // Runs once when the page opens, without a click, and then for each click on the switch.
    choose(clicks) {
      if (clicks) {
        chosenMode = applyMode() === "dark" ? "light" : "dark";
        saveMode(chosenMode);
      }
      return applyMode();
    },

    isDark(mode) {
      return String(mode === "dark");
    },

    // Python draws each chart in the light colours. `inDarkMode` has the dark one for each of them.
    async colour(mode, figure, inDarkMode) {
      // Plotly measures its labels, so the font has to be there first.
      await document.fonts.load('1rem "Instrument Sans"').catch(() => []);
      return recolour(figure, mode === "dark" ? inDarkMode : {});
    },
  },
});

function applyMode() {
  const mode = chosenMode ?? (systemIsDark.matches ? "dark" : "light");
  document.documentElement.dataset.mode = mode;
  return mode;
}

// Returns a copy, because Plotly changes the figure that it gets.
function recolour(value, colours) {
  if (Array.isArray(value)) return value.map((item) => recolour(item, colours));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value).map(([name, item]) => [name, recolour(item, colours)]),
    );
  }
  return colours[value] ?? value;
}

// A browser can forbid the page to save anything. Then the choice lasts until the page is closed.
function readMode() {
  try {
    const mode = window.localStorage.getItem(MODE_KEY);
    return mode === "light" || mode === "dark" ? mode : null;
  } catch {
    return null;
  }
}

function saveMode(mode) {
  try {
    window.localStorage.setItem(MODE_KEY, mode);
  } catch {
    console.warn("This browser does not let the page save the mode.");
  }
}
