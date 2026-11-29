# AGENT.md: how to work on this project (read before touching anything)

For any coding agent (Claude Code or other) picking this up, especially after a laptop loss. Read CONTEXT.md first for
what exists and where; CLAUDE.md holds the user's full rules and history and wins over this file if they disagree.

## Hard rules
- Never commit or push without asking. Commits carry only the user: no "Co-Authored-By" or "Generated with" lines.
- Never print, log or commit secrets: `backend/.env` (`RB_*`), Groq keys, Instagram session cookies. When checking files for
  keys, report "found / not found" and redact; never echo a value.
- Never push to `main` of `quvoid/Schbang-Dashboard`: it auto-deploys the public Vercel site. Work on `grt-dashboard`.
- Never hand-edit generated data (`dashboard/transcripts/*`, `regional-data/*`, `lookups/*`, `media/*`, `data.js`,
  `insights.js`...). Change the builder in `dashboard/tools/` and re-run it.
- Don't touch `dashboard/legacy/` or anything on port 8000. Don't reopen sign-up unless the user asks.
- Never imply spend: every number is a count of ads, posts or views.

## Before saying something is done
1. `./prod.sh build` passes.
2. Load the page headless (Playwright via `cd backend && uv run python <script>`; open `http://localhost:5180/run/open-grt`
   first to get the GRT data without signing in), check there are no page errors, and that
   `document.documentElement.scrollWidth <= innerWidth` at 1400px and 375px.
3. Look at the screenshot yourself. Report what you checked and what you didn't (e.g. dark mode).

## Traps that already bit us
- CSS class names collide: `.pb`, `.cohort`, `.sc`, `.sc-n`, `.sc-bar`, `.top` are taken by older rules (one gave a black
  background, one stopped text wrapping). Grep `src/styles.css` for a class before using it; new blocks use unique
  prefixes (`cplay`, `hsc`, `rvm`, `ov-mk`).
- Global `th` has `white-space: nowrap`; new tables must set `white-space: normal`.
- `creator_list.json` is `{built, creators: [...]}`, not a list.
- Word rules must be audited against real text: brand names ("Malabar Gold & Diamonds") and taglines must not trigger labels.
- The Ad Library drops ended ads within days; the Instagram post is the evidence for ads Meta no longer shows.
- Long jobs (OCR, scans, uploads) run in the background with a log in `run/`; wait on the log, don't poll.

## How the user works
- Direct and fast; wants it done, then a short report: what changed, the numbers, what was checked, what is left.
- The audience is GRT's CMO: lead with the takeaway, then the number, then what to do. Plain words ("in every 100",
  "typical"), no "ER", "median", "cohort" on screen.
- Every number must open the rows behind it, and those rows must add up to the number shown.
- When a request touches something public or irreversible (push, deploy, delete), say the risk and ask first.

## Where to start reading code
`dashboard/src/pages/insights/Gaps.jsx` (the main page: measures M/MI/MR, THEMES, cohorts(), Playbook scorecard, RegVsMajor,
MarketPlaybooks, Overview, Library), `Topics.jsx` (the six topics, isMoment), `CreatorList.jsx`, `dashboard/tools/*.py`
(builders), `backend/app/gateway.py` (serving), `prod.sh` (build/run).
