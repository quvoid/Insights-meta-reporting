# CONTEXT.md: recovering the GRT competitor dashboard

Written 30 Nov 2026 as a disaster-recovery handover. If you are a person or an agent rebuilding this on a new machine,
read this file, then AGENT.md (how to work), then CLAUDE.md (the user's rules and the full project history).

## 1. What this is

Schbang (a media agency) builds competitor ad intelligence for its client **GRT Jewellers** (South India). The product is a
React dashboard that compares GRT with 18 competitor jewellers across Meta ads, YouTube, Google and Instagram, plus a
FastAPI backend, a public Astro site, and a set of Python data builders. Everything is counts of ads, posts and views:
the sources give no spend, so never imply spend.

The pages the client sees most (all behind sign-in, under the GRT client):
- `/gaps` "GRT vs competitors": tabs Overview, Major players, Regional players, E-commerce (compared with **Oriana**, GRT's
  lightweight brand), Silver (category only, no GRT comparison), By market (Tamil Nadu, AP & Telangana, Karnataka, with GRT
  per habit), Festivals, New opportunities, Asset library. Code: `dashboard/src/pages/insights/Gaps.jsx` and `Topics.jsx`.
- `/creator-list` Creator List: every creator who posted with a tracked brand since 1 Apr 2026. Code: `CreatorList.jsx`,
  data `dashboard/transcripts/creator_list.json` from `dashboard/tools/creator_list.py`.
- Older pages: `/insights`, `/creators`, `/strategy`, `/ad-report`, `/markets`, `/deep-dive`, and "More pages".

Brands: Major players Tanishq, Malabar, Khazana, Joy Alukkas, Bhima · Regional Thangamayil, Vaibhav, Abharan · E-commerce
BlueStone, CaratLane, GIVA, Melorra, The Amethyst Store, Palmonas (+ Oriana) · Silver Emmadi, Goyaz, Amrapali, Amethyst,
GIVA, Shaya, Palmonas. Period everywhere: 1 Apr 2026 to the latest scan.

## 2. Where everything lives (and what is NOT on GitHub)

| Piece | Path on the old laptop | Backed up? |
|---|---|---|
| Backend, gateway, public site, prod.sh, CLAUDE.md, these docs | `~/Desktop/rivalbrief/` | GitHub `quvoid/Insights-meta-reporting`, branch **`grt-work`** |
| The dashboard app + builders + analysis JSON | `~/Desktop/rivalbrief/dashboard/` (own git repo) | GitHub `quvoid/Schbang-Dashboard`, branch **`grt-dashboard`** |
| Ad videos and images (8.6 GB) | `dashboard/media/` (jw/, ig/, palmonas/, oriana/) | **NOT backed up**: too big for GitHub |
| Preview frames, logs, OCR virtualenv | `~/Desktop/rivalbrief/run/` (incl. `run/ocr-venv`) | No (rebuildable) |
| Postgres data (workspaces, users, sessions) | `backend/.pgdata/` (245 MB, pgserver) | **No** |
| Secrets | `backend/.env`: `RB_DATABASE_URL`, `RB_IG_SESSIONID`, `RB_IG_DS_USER_ID`, `RB_GROQ_KEYS` | **No, never commit them** |
| Instagram + Meta Ad Library scrapers | `~/Desktop/InstagramAnalyticsVersion2` | GitHub `quvoid/InstagramAnalyticsVersion2`, but 88 files uncommitted on 30 Nov |
| Theme rules + regional builders + Groq key files | `~/Downloads/AdTrack/_shared/` | **Not in git at all** |
| Source workbooks | `~/Downloads/*.xlsx` (e.g. All_Brands_Google_Ads.xlsx, Jewellers_Brands_Meta_Ad_Library_<date>.xlsx) | **No** |

`dashboard` is ignored by the rivalbrief repo; it is its own repo. `~/Downloads/AdTrack/client-dashboard` was a symlink to it.

**Warning:** `quvoid/Schbang-Dashboard` `main` auto-deploys to Vercel (schbanganalytics.vercel.app, the fintech page).
Never merge `grt-dashboard` into `main` without the user's say-so. `quvoid/Insights-meta-reporting` may be public; check
before pushing anything client-identifying.

## 3. Restore steps

1. Clone both repos:
   `git clone -b grt-work git@github.com:quvoid/Insights-meta-reporting.git ~/Desktop/rivalbrief`
   `git clone -b grt-dashboard git@github.com:quvoid/Schbang-Dashboard.git ~/Desktop/rivalbrief/dashboard`
2. Copy `dashboard/media/` back from wherever the user kept a copy. Without it the app works but creatives show as missing.
   Most media can be re-downloaded by the collectors (`tools/ig_brand_posts.py download`, `tools/palmonas/build.py`);
   Meta ads that have since ended cannot.
3. Recreate `backend/.env` with the four `RB_*` variables (ask the user; never guess or print them).
4. Install: `cd backend && uv sync`; `cd dashboard && npm ci`; `cd site && npm ci`; Playwright browsers for checks
   (`cd backend && uv run playwright install chromium`).
5. Build and run: `./prod.sh build` then `./prod.sh start`. Open http://localhost:5180. `./prod.sh check` verifies.
6. Database: if `.pgdata` is lost, the backend creates a fresh one; the user must re-create their account (sign-up is closed
   by default: `RB_SIGNUP_OPEN`, see CLAUDE.md). `/run/open-grt` opens the GRT study for local headless checks.
7. Re-clone `quvoid/InstagramAnalyticsVersion2` to `~/Desktop/InstagramAnalyticsVersion2` (the scrapers import from it) and
   restore `~/Downloads/AdTrack/_shared` if the user has a copy.

## 4. The data pipeline (rebuild order)

Everything in `dashboard/transcripts/` is generated. Builders (in `dashboard/tools/`) and what they write:
- `ig_brand_posts.py scan|download|transcribe` → `ig_brand_posts.json` + `media/ig/` (brand Instagram posts since 1 Apr;
  handle → slug map in BRANDS; `grtoriana` → `oriana`).
- `build_ig_topics.py` → `ig_topics.json` (the six topics per Instagram post).
- `palmonas/build.py` (`BRAND=oriana` for Oriana, page 465223420233930) → `<brand>_ads.json` + `media/<brand>/`.
- `video_facts.py` → `video_facts.json`; `video_ocr.py` (run/ocr-venv) → `--merge` → `video_ocr_fix.py` → `build_reel_text.py`
  → `reel_text.json` (on-screen text of reels).
- `build_video_creative.py` → `video_creative.json` (Haiku frame reads of Meta videos).
- `creator_list.py scan [--fill]` then `build` → `creator_list.json` (`--fill` re-reads creators missing usual views).
- `creator_avatars.py` → `transcripts/avatars/`. `tools/_atomic.py` makes builders write JSON atomically.
Every builder is resumable. Re-run `./prod.sh build` after data changes.

## 5. Decisions the client and user made (don't undo them)

- Never say "GRT doesn't do X". Say what competitors do and "we didn't find an example in GRT's ads since April".
- Men's platinum black-and-white films are moment marketing: out of the gold tabs, shown under Festivals. An offer poster
  naming several metals (gold, silver, diamond) stays in (`isMoment` in Topics.jsx).
- E-commerce compares with Oriana, not GRT. Silver has no GRT comparison. By market compares GRT per habit (Meta ads first,
  then its Instagram posts).
- Every number opens its evidence: scorecard counts open the asset library with the exact same filter (`co` = cohort key,
  `not` = the rest, `bs` = brands counted, `mk` = market), so 34 + "the other 873" = 907.
- Engagement above 100% is dropped. When an account hides likes, Instagram sends like_count 3 on every endpoint (checked:
  Android API, web API, post page); engagement then uses comments only, compared with the creator's usual comments.
- No paid/organic split exists in Instagram's data; don't estimate one.
- Plain CMO language, no pills or coloured circles, works at 375px in light and dark mode.

## 6. State on 30 Nov 2026

Done and pushed: everything above. Open items: YouTube point from the 27 Nov call (GRT's YouTube ads get millions of views
but almost no comments and no call to action) is not on the page yet; dark mode of the new scorecard is unchecked;
Oriana's one Meta video has no Haiku frame read; media/ needs an off-laptop copy.
