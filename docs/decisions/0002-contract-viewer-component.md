# 2. The contract viewer is a Dash component of its own

Status: accepted

## Context

The page shows a contract of up to several hundred thousand characters, marks the passage an answer
comes from and has to bring it into view. Dash can show and mark the text with its HTML components,
but it cannot scroll to a place inside an element. That needs code in the browser.

Someone who only wants to run the app should need nothing but uv.

## Options

1. **HTML components and a clientside callback.** No build step. But the scrolling code finds its
   element through an ID, is a string or a loose file without types, and runs apart from the
   rendering it depends on.
2. **A Dash component in React and TypeScript.** Text, mark and scrolling are one unit with typed
   props and tests of its own. It needs Node and a build.

For the built files of option 2:

- **Build on the user's computer or while packaging.** Nothing generated in the repository, but the
  quick start then needs Node.
- **Commit the built files.** The quick start stays as it is, but they can differ from their source.

## Decision

A Dash component in `viewer/`, with the built files committed to `src/contract_viewer/`.

- **The Python class comes from Dash's own `dash-generate-components`**, which reads the props and
  their comments from the TypeScript source. It uses the compiler interface that TypeScript 7 no
  longer has, so TypeScript stays at 6.
- **React is not in the bundle.** Dash already loads React 18.3.1 on every page. Tests use the same
  version.
- **`src/contract_viewer` is a package next to `clause_review`, not inside it.** Dash finds the
  files of a component through the first part of its module name. Both are in the same wheel.
- **Vite builds and Vitest tests**, so both share one configuration. Biome formats and lints with a
  single dependency.
- **Positions count Unicode code points**, as Python does, and the viewer converts them. JavaScript
  counts an emoji as two, which would shift each mark after it.
- **The viewer also gets the text of the passage** and marks only if the contract has this text at
  the position. Otherwise it shows an error, because a wrong mark would mislead the reviewer.
- **It jumps to the passage without an animation.** Gliding through a long contract takes seconds,
  and readers who prefer less motion need no special case.

## Consequences

- After a change in `viewer/`, `make viewer` has to run. `make check` and GitHub Actions build again
  and fail if the committed files differ. `make build` fails if the wheel lacks one of them.
- Developers need Node 24. Updates of React have to follow the version that Dash loads, and
  TypeScript 7 has to wait for Dash.
- The app sends the whole text again for each selected answer. Text and position are separate props,
  so a page can later send the text only when the contract changes.
