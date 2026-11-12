# CONTEXT.md: Schbang × Creator Ads dashboard

Written 2026-11-11 as a handover. Read this first, then `CLAUDE.md` (rules), `PRODUCT.md` (who it's
for) and `DESIGN.md` (the visual system). `src/styles.css` is the source of truth for design values.

## 1. What this is

An internal Schbang web app that shows what creators and ads a brand runs and how they perform.
Strategists use it **live in client pitches** (screen-shared on a laptop), and links get forwarded
to phones. Schbang is a media agency that sells **paid media (Meta, Google, YouTube) and
influencer/creator programmes**, so every screen should answer "what is the competitor doing, and
what should we do about it?". A screen that only shows numbers is not finished.

- Repo: GitHub `quvoid/Schbang-Dashboard`. Vercel auto-deploys `main`.
- Local path: `~/Downloads/AdTrack/client-dashboard`
- Stack: React 18, react-router-dom 6, Vite 5. Plain CSS in one file with no Tailwind and no
  component library. Charts are hand-built in CSS and SVG with no chart library.

## 2. Run it

```bash
cd ~/Downloads/AdTrack/client-dashboard
npm install
npm run dev          # http://localhost:5180 (PORT env overrides)
npm run build        # dist/ ; also copies the data files into dist (vite.config.js copyData)
```

Optional local services, needed only for **live** creator lookups (the published snapshots work without them):
- `python3 lookup/server.py` starts the lookup service on **8790** (Instagram mobile API, Groq transcription, publish).
- AdTrack API on **8010** (separate project at `~/Desktop/meta_track`) supplies the Meta Ad Library creator lists.
- **Port 8000 belongs to another project of the user's. Do not use or kill it.**

## 3. Routes and files

| Route | Page file | What it shows |
|---|---|---|
| `/` | `src/pages/Home.jsx` | Tool index: one card per tool |
| `/intel` | `src/pages/intel/Intel.jsx` → `IntelBrief` | **Competitive brief** (South India jewellers): a one-paragraph answer, 6 findings each with a chart plus "So what" and "What we'd do", plays for Schbang, and rival cards |
| `/intel/moves` | `Intel.jsx` → `IntelMoves` | Weekly on-air heatmap, Diwali lead time, monthly calendar, 30-day shifts, dated moves feed |
| `/ads/:brand/:view?` | `src/pages/ads/*` | D2C brands (GIVA, Palmonas, Amethyst, Indriya, Grüns). Views: `insights`, `meta`, `reels`. `MediaDialog.jsx` is the ad/reel detail modal |
| `/regional` | `regional/RegionalHome.jsx` | Regional research overview and scorecard for 9 jewellers |
| `/regional/research`, `/regional/data` | `regional/RegionalCross.jsx` | Long written research and cross-brand tables |
| `/regional/:brand/:view?` | `regional/RegionalBrand.jsx` | Views: **`strategy`** (default, `BrandStrategy` from `intel/Intel.jsx`), `summary`, `meta`, `creators`, `google`, `boosted` |
| `/lookup/:brand?` | `lookup/Lookup.jsx` | Creator lookup: search any brand and date range, creator table, a creator drawer with the ER proof (the 12 posts behind it), download and transcribe, publish |

Shared code:
- `src/components/Shell.jsx`: sidebar, breadcrumbs (`Crumbs`), ⌘K palette (`CommandK`), theme toggle, mobile drawer
- `src/components/ui.jsx`: `Icon`, `Avatar`, `Logo`, `Seg`, `Bars`, `Kpis`, `Empty`, `Loading`, `toast`, `useKey`
- `src/components/DataTable.jsx`: `DataTable` (search, sort, filters, 50/page, expandable rows) and `PlainTable` (heat mode)
- `src/pages/intel/charts.jsx`: `SovChart`, `LangChart`, `CalendarHeat`, `WeeklyHeat`, `BoostChart`, `FunnelChart`, `ShiftChart`, `Threat`
- `src/lib/nav.js`: brand lists, `LOGOS` map, tab definitions (`ADS_VIEWS`, `REG_VIEWS`)
- `src/lib/data.js`: `useScripts` (loads the `window.*` data scripts once), `useJSON`, plus the formatters `nf`, `dshort`, `dlong`, `slug` and others
- `legacy/`: the old static pages, kept for reference only. They are not routed. Don't edit them.

## 4. Data: where it comes from (the UI must not change these shapes)

All data is static files in the repo root, produced **outside** the app. The app only reads them.

| File | Global or shape | Built by |
|---|---|---|
| `data.js` | `window.ADS` (Meta partnership ads per D2C brand) | `../_shared/build_dashboard_data.py`, `build_gruns.py` |
| `ig.js` | `window.IG` (creator reels) | `../_shared/build_ig.py`, `ig_tag.py` |
| `insights.js`, `summary.js` | `window.INSIGHTS`, `window.SUMMARY`/`COHORTS` | `../_shared/build_insights.py`, `build.py` |
| `regional.js` | `window.REGIONAL` (9 jewellers: insights, brands, notes) | `../_shared/build_regional.py` |
| `regional-data/<slug>.json`, `cross.json` | per-brand `{meta, posts, creators, yt, search, display, maps, ya…}`; tables are `{cols, rows}` | `../_shared/build_regional_full.py` |
| `regional-data/intel.json` | the Competitive brief (insights, brands, sov, weekly/monthly, moves, opportunities) | **`tools/build_intel.py`** (reads the above plus `~/Downloads/All_Brands_Google_Ads.xlsx`) |
| `lookups/index.json`, `lookups/<brand>.json`, `lookups/avatars/` | saved creator lookups and brand logos | `lookup/server.py` (publish) |
| `media/` | ad videos and posters | AdTrack media download |

Re-running a builder overwrites its file. **Copy (narrative text) on the brief comes from
`tools/build_intel.py`**, not from JSX. To change wording there, edit the Python and re-run
`python3 tools/build_intel.py`.

## 5. Meaning of the numbers (don't mislabel them in UI copy)

- **ER** = (median likes + median comments) ÷ followers over the last 12 non-pinned posts.
- **Boosted** is *inferred*: views ≥ 3× the creator's own baseline and a like rate ≤ 0.5× baseline.
  "Viral organic" = high views with the like rate holding. Never word it as confirmed paid media.
  "Confirmed boosted" means the creator also appears in Meta Ad Library partnership ads.
- **Live creatives per week** (Google) counts creatives shown that week. It measures activity, not spend.
- **Meta India keeps only running ads**, so "launched in the last 30 days" is complete but older
  Meta history is not.
- YouTube **views** are lifetime views of the ad video and mostly paid. They show relative weight, not spend.
- Spend, impressions and audience size are **not available** for these ads. Never invent them.
- Festival dates for 2026 are approximate.
- Snapshots: Google to 9 Nov 2026, Meta to 7 Nov 2026, creator posts Apr–Nov 2026.

## 6. Current design system (summary; full version in DESIGN.md)

- Direction chosen by the user: **Dribbble "Brenz" style**. A monochrome light-grey canvas (`#f2f2f3`),
  white cards (radius 20), big numbers in light-weight **Sora**, body text in **Inter**, real logos and photos.
- Colour only where it carries meaning: live = green, boosted = orange (`--boost`), viral = amber,
  ink-black for the one thing to know (`.callout`, the "What we'd do" block).
- The Schbang gradient appears only as the small mark in the sidebar.
- Light and dark themes (`[data-theme]` on `<html>`, tokens in `:root` of `styles.css`).
- Sidebar 248px, which becomes a drawer under 860px. Sticky top bar with breadcrumbs and ⌘K.
- Brand page layout: header → underline tabs → KPI row → sections.

**Rejected by the user and must not come back:** cream or beige backgrounds, "vibe-coded" look,
weak typography, low-contrast tables, coloured-circle placeholders instead of real logos, walls of
text, a search box that disappears.

## 7. Known gaps (good UI/UX targets)

- GIVA, The Amethyst Store, Indriya and Grüns have no logo file and show initials.
- `/regional/research` and `/regional/data` are long text and tables. They overlap with the new brief and need a clearer job, or merging.
- Home page cards are stats-only. They could lead with the brief's headline finding.
- The Regional `summary` tab and the new `strategy` tab overlap in places.
- Charts are custom CSS with tooltips via `title` only, so there's no keyboard or touch tooltip.
- Big pages (`/regional/malabar/meta`, 1,000+ rows) render through `DataTable` pagination. Watch performance.
- No tests. Verification so far is a build plus a browser check on every route at desktop and 362px width.

## 8. History (most recent first)

- 2026-11-11: Competitive brief (`/intel`, `/intel/moves`, Strategy tab) plus `tools/build_intel.py`.
- 2026-11-10/11: Full redesign from static HTML pages into this React app (Brenz direction).
  Old pages moved to `legacy/`.
- Creator lookup service: saved lookups, ER proof, Groq transcription, brand-page and own-account detection.
- Earlier: Google Ads Transparency scrape for 10 jewellery brands (pipeline in
  `~/Desktop/meta_track/data/google_jewellers/`), merged into `~/Downloads/All_Brands_Google_Ads.xlsx`.
