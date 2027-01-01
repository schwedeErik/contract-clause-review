// Switches between the two pages in the browser. Both are already there, so nothing has to come
// from the server, and the review page keeps its selected answer.

const TITLES = { "/": "Overview", "/review": "Review" };
let shownPath = null;

window.dash_clientside = Object.assign({}, window.dash_clientside, {
  pages: {
    // Returns whether the overview and the review page are hidden.
    show(pathname) {
      const path = pathname in TITLES ? pathname : "/";
      document.title = `${TITLES[path]} - Contract clause review`;
      for (const link of document.querySelectorAll("nav a")) {
        if (link.getAttribute("href") === path) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
      }
      if (shownPath !== null && shownPath !== path) setTimeout(startAtTop, 0, path);
      shownPath = path;
      return [path !== "/", path !== "/review"];
    },

    // Follows the link of a bar or a dot, or the one from the review planner, which is only text.
    // Forgets the click, so the same link works again later.
    follow(...clicks) {
      const { no_update } = window.dash_clientside;
      const click = clicks.find(Boolean);
      const link = typeof click === "string" ? click : click?.points[0].customdata;
      return [link ?? no_update, ...clicks.map(() => null)];
    },
  },
});

// The link that was used may be on the hidden page now. Without this, the keyboard and screen
// readers would start at the top of the document again.
function startAtTop(path) {
  window.scrollTo(0, 0);
  if (!document.activeElement?.closest("nav")) {
    document.getElementById(path === "/" ? "overview" : "review").focus({ preventScroll: true });
  }
}
