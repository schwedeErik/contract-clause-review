# Working rules

This is a portfolio project. A stranger should understand it, run it and trust it within five minutes.

## Workflow

- Every piece of work starts as a GitHub issue with a goal and acceptance criteria. One issue is small enough to review in one sitting.
- One branch per issue, taken from an up-to-date `main`: `feat/12-short-name`, `fix/…`, `docs/…` or `chore/…`. Only the very first commit goes to `main` directly.
- One pull request per branch. It says what changed, why, and how it was tested, shows a screenshot if something visible changed, and closes its issue (`Closes #12`).
- Merge only when all checks are green and the whole diff has been read once more. Squash, so `main` has one clear commit per ticket. Delete the merged branch.
- Commit messages follow Conventional Commits: `feat: add confidence bar to detail panel`.
- The history stays true. Never backdate commits, rewrite published history, or invent reviews, contributors, users or numbers.

## Code

- Keep user interface, domain logic and data access apart. The domain logic knows nothing about frameworks and can be tested alone.
- Small modules and functions with one job each, and names that explain themselves. Apply SOLID and DRY where they make the code simpler. No abstraction without a second use.
- Full types, checked strictly. Formatter, linter and type checker run from the first ticket on. An ignored warning needs a reason next to it.
- Check input at the edges and handle errors openly. Never swallow an exception.
- Settings come from the environment, with an `.env.example`. No secrets, private data or large binaries in the repository.
- Dependencies are few and locked.
- A user interface works with the keyboard and on small screens, and has readable contrast.

## Tests

- Every ticket brings its tests. A bug fix starts with a test that fails.
- Many unit tests for the logic, some integration tests for data access and interfaces, a few end-to-end tests for the main path.
- Tests are fast, repeatable and need no network.
- Coverage is reported on every pull request. It is a hint, not a goal: no tests that only raise the number.
- GitHub Actions runs format, lint, types, tests and build on every pull request and on `main`. One local command runs the same checks.

## Documentation

- The README has: one sentence on the purpose, a screenshot or short recording, the live demo if there is one, a quick start that works from a fresh clone, an architecture diagram (Mermaid), the main decisions, how to run the tests, known limits, and the licence.
- `docs/decisions/` holds a short record for each decision that is hard to reverse: context, options, decision, consequences.
- Public functions document their contract. Comments explain why, not what.
- Every number and claim comes from this repository, with the command that reproduces it.
- Data and code by others are credited, and their licences allow this use.
- Milestones end with a tagged release and an entry in `CHANGELOG.md`.
- No template files without content. Leave out what has nothing to say.

## A ticket is done when

1. The acceptance criteria are met and shown by tests.
2. All checks are green.
3. README and docs match the new behaviour.
4. The pull request explains the change to someone who was not there.
