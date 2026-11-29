# RivalBrief

Competitor ad and creator intelligence for any client: sign up, add your brand and competitors,
choose market and sources, and get a brief built from public ad libraries and Instagram.

Stack: React + Vite (`frontend/`), FastAPI + Postgres (`backend/`), a Postgres-backed job queue
(`FOR UPDATE SKIP LOCKED`, no Redis), Caddy for HTTPS on EC2 (`deploy/`).

## Run locally
```bash
cd backend && uv sync && uv run python devdb.py            # local Postgres, prints RB_DATABASE_URL
echo 'RB_DATABASE_URL=<printed url>' > .env
uv run uvicorn app.main:app --port 8020 --reload           # API (runs migrations on start)
uv run python -m app.worker                                # worker
cd ../frontend && npm install && npm run dev               # http://localhost:5190
```

## First workspace: GRT · South India jewellers
`uv run python tools/import_dashboard.py <owner email>` (from `backend/`) imports the Schbang dashboard's
jewellery research (read-only) as workspace `/w/south-india-jewellers`: 9 brands, Meta ads, Google and
YouTube creatives, creator posts, plus the hand-written brand profiles and summary. Safe to re-run;
edits made in RivalBrief are kept. Add yourself as owner by re-running it with your own email.

## Tests
- `uv run pytest` (from `backend/`): API access rules, rate limits, CSRF guard, the job queue, the
  brief builder, parsers. Uses a throwaway `rivalbrief_test` database on the dev Postgres.
- `uv run python tests/e2e/run_e2e.py`: a headless-Chromium walk through the whole app as a new user
  (sign-up, setup, build, brief, brand pages, tabs by keyboard, viewer limits, 362px in both themes,
  console errors). Needs the API, worker and web server running.

## Deploy (Ubuntu 24.04 EC2)
`sudo bash deploy/setup-ec2.sh brief.yourdomain.com`: installs Postgres, Caddy and Node, creates
the DB and `/etc/rivalbrief.env`, builds, and starts the API plus 2 workers. Open ports 80/443 only.

## How it works
- **Collectors** (`backend/app/collectors/`), one job per brand per source:
  - `meta/`: Meta Ad Library GraphQL (copied from AdTrack). Finds the brand's advertiser page by name,
    walks up to `RB_META_MAX_ADS` ads. Re-discovers the rotating `doc_id` automatically. Facebook's
    rate limit (1675004) pauses the job for 3 hours instead of failing.
  - `google.py`: Google Ads Transparency by website domain (catches agency-run ads), plus views,
    title and script-detected language for up to 200 YouTube ad videos.
  - `instagram.py`: collab posts on the brand's own feed, creator ER and organic baseline, boosted
    inference. Needs `RB_IG_SESSIONID` + `RB_IG_DS_USER_ID` (a logged-in session); skipped otherwise.
- Only one Meta and one Instagram job run at a time across all workers (both limit per session).
- **Brief** (`backend/app/intel/build.py`): share of live Meta ads, 30-day launch pace, creator
  partnership share, format and CTA mix, longest-running ads, weekly Google heatmap against the
  client's calendar, Google format mix, YouTube share of views by language, creator programme,
  boosted vs organic, shared creators, and a dated moves feed. Each finding carries the client's
  position, sample size, confidence and source. Comparisons need data for 2+ brands.
- Strategists write "What we'd do" and can rewrite the summary; edits survive rebuilds. The owner
  approves; viewers only see approved briefs and findings that have a recommendation.
- Finished workspaces re-collect every `RB_REFRESH_DAYS` (7).

## Security notes
Sessions are server-side (httpOnly cookie, SHA-256 stored). Every workspace route checks membership on
the server; viewers can't write. Login, sign-up and site detection are rate-limited in Postgres.
Writes from another site's origin are refused (`RB_ALLOWED_ORIGINS`). Sign-up can be closed with
`RB_SIGNUP_OPEN=false` or limited to company domains with `RB_SIGNUP_DOMAINS`. Secrets live only in
`/etc/rivalbrief.env` / `backend/.env`, both untracked. There is no email verification yet (no mail
service), so with open sign-up anyone can register an unverified address.

## Known limits
- No spend, impressions or audience data exists publicly for Indian commercial ads; none is shown.
- Meta keeps running ads only, so history before the last 30 days is incomplete.
- Competitor suggestions aren't automatic yet; competitors are added by website.
- No email when a build finishes.

## Public site (`site/`)

Static Astro site for the public, indexable pages (home, features silo, pricing, legal). The app itself is the
Schbang dashboard (`dashboard/`), which is private and `noindex`.

    cd site && npm install && npm run build && npm run preview   # http://localhost:5200

`SITE_URL` sets the real domain (canonicals, sitemap); `APP_URL` sets where "Sign in" and "Start free" go.

## Dashboard (`dashboard/`)

The Schbang × Creator Ads app (React + Vite): client picker, Insights, Transcripts, competitive brief, research,
Creator Ads, Creator lookup and workspaces. It is its own git repository (remote: quvoid/Schbang-Dashboard), so this
repository ignores the folder. Its data (`data.js`, `insights.js`, `regional-data/`, `lookups/`, `media/`,
`transcripts/`) is generated by the AdTrack scripts; `~/Downloads/AdTrack/client-dashboard` is a symlink to this
folder so those scripts keep writing to the right place.
