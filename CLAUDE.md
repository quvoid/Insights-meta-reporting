# CLAUDE.md: Schbang × Creator Ads

Competitor ad intelligence: a dashboard, its API and a public site. Everything lives in this folder.
Read this file, then look at the code before changing it. `dashboard/CLAUDE.md` holds the older AdTrack notes.

## Rules (the user cares about these)
- Never commit or push without asking. Commits carry only the user: no "Co-Authored-By: Claude" or
  "Generated with" lines.
- Never print or log secrets: Groq keys, .env values, Instagram session cookies.
- Never hand-edit generated data: dashboard/data.js, insights.js, ig.js, summary.js, regional.js,
  regional-data/*, lookups/*, media/*. Derived outputs go in new files (e.g. dashboard/transcripts/).
- Don't touch dashboard/legacy/ or anything on port 8000.
- Design rules:
  - No pills, and no coloured circles as markers. Brands use their logo; platforms use the Meta, Google,
    YouTube or Instagram logo (the .logo class with k="meta|google|yt|ig|fb|maps").
  - Plain language for a CMO: the takeaway, then the number, then "What to do". No jargon ("median", "ER",
    "tier", "DCO"). Write "X in every 100", "typical", "engagement".
  - Every number links to its evidence (the rows behind it, with source links).
  - Warm palette: Schbang orange #f2552c, pink #f0a6d8, yellow #f3e33a. The validated categorical order is
    #E8590C, #1971C2, #D6336C, #B35C00, #7048E8, #2F9E44; grey #ADB5BD is "Other".
  - Sora for headings, Inter for text. Must work at 375px with no sideways scroll, in light and dark mode.
  - Charts with more than 4 categories become share grids, not stacked bars.
- Before saying anything is done: build, run the e2e walk-through, and look at screenshots.

## Folder map
```
~/Desktop/rivalbrief/
  dashboard/  THE APP (React 18 + Vite). Its own git repo: remote quvoid/Schbang-Dashboard (ignored by this repo).
              ~/Downloads/AdTrack/client-dashboard is a symlink here, so AdTrack's scripts keep writing data.
    src/App.jsx               routes. Auth layout (/login, /signup) vs app layout behind sign-in.
    src/components/Shell.jsx  sidebar: client switcher, the client's pages and brands, Tools, ⌘K, crumbs.
                              Tooltips are in Tips.jsx.
    src/lib/clients.js        "clients" = workspaces from the API + research sets.
                              GRT (slug south-india-jewellers) pages: /insights, /transcripts, /intel,
                              /intel/moves, /regional/research, /regional/data, brands /regional/<slug>.
                              A second client, d2c-creator-brands, covers /ads/<brand>.
    src/lib/insights.js       ALL analysis. analyse(data, names, client, groq) builds:
                              hooks (YouTube + Meta openings), language, offers, formats, funnel,
                              search intents/cities/phrases, creators by size, channel mix,
                              "what the ads say" (MECHANICS / SPOKEN_CTA / TRUST / CELEBS from full
                              transcripts), quality notes, and out.learn (Key learnings: title, figs,
                              bars, why, todo, based, ev).
                              textStats(items, names) gives offers/CTA/trust/phrases/langs for any slice.
                              out.raw = { yt, meta, search, posts, say } are the rows behind every number.
    src/pages/Home.jsx        /app client picker.
    src/pages/insights/       Insights.jsx (main page: big Mantine carousel of learnings + sections),
                              LearningCarousel.jsx (@mantine/carousel, styles in a CSS layer),
                              Evidence.jsx (side panel: pick(raw, ev) filters rows; CSV; source links),
                              Transcripts.jsx (platform tabs + transcript library),
                              BrandInsights.jsx (each brand's Insights tab: compares with the AVERAGE of
                              the other brands, each counted once, plus a creators table),
                              useResearch.js (loads regional-data/*.json + transcripts/groq.json),
                              charts.jsx (the chart set: LeadTimeline, StripPlot, Dumbbell, Quadrant,
                              PayStrip, Waffle; also used by the brief's share-of-views chart),
                              Creators.jsx (/creators: who each brand hires, playbook rows, kinds, shared).
    src/lib/creators.js       creator analysis: creatorType() (Stars / Influencers / Everyday creators /
                              Pages and publications / Own pages, from the lookup's Instagram category,
                              followers and handle), STORIES (what a post shows), playbook line per brand.
    src/pages/regional/       brand pages (tabs: Strategy, Insights, Meta ads, Creators, Google & YouTube,
                              Boosted YouTube); viz.jsx (StackBars auto-grids above 4 categories,
                              HeatGrid with hueOf/onCell, etc.); RegionalCross.jsx (research + cross-brand).
    src/pages/intel/          Competitive brief (/intel) and Moves (/intel/moves) from regional-data/intel.json.
    src/rb/                   workspace pages from the API: Brief, BrandPage, Onboarding, Auth.
    regional-data/<brand>.json  per jeweller: meta, yt, search, display, maps, posts, creators,
                              creator_ads, ya (boosted YouTube), g_* tables. 9 brands: malabar, grt,
                              thangamayil, kalyan-jewellers, joy-alukkas, jos-alukkas, bhima, khazana, lalitha.
    transcripts/groq.json     Groq Whisper transcripts keyed by YouTube id
                              ({status: ok|no_speech|download_failed, language, original, english}).
    build/                    production build served by the gateway (NOT dist/).
  backend/   FastAPI + Postgres (pgserver at backend/.pgdata) + a job queue in Postgres.
    app/main.py               auth, workspaces, setup, brief, brand rows, CSV (rows.csv, brief.csv), slides (brief.pptx).
    app/gateway.py            production entry. Serves site/dist at /, /features, /legal; the app;
                              /api; /logos; dashboard data and media. Page CSP, gzip, caching.
    app/slides.py             .pptx export.   app/intel/build.py   workspace brief builder.
    app/auth.py               argon2 passwords; sessions = SHA-256 of an httpOnly cookie (rb_session, 30 days).
    tools/groq_transcribe.py  transcribes missing YouTube ads with Groq (keys from env, backend/.env or
                              ~/Downloads/AdTrack/_shared/.groq_key1-4, rotating). Resumable; --dry-run, --limit.
    tools/import_dashboard.py imports the GRT research into the south-india-jewellers workspace.
    tools/site_shots.py       real app screenshots for the public site (light + dark, 2x) into
                              site/src/assets/shots/. Re-run after app changes, then build the site.
    tests/                    pytest (27) and tests/e2e/run_e2e.py (Playwright, ~127 checks, against :5180).
  site/      public Astro site with Mantine (Header, Hero, Features, Faq, Cta, Footer), Bento.astro
             (animated feature grid), AppShot.astro. Build: cd site && npm run build.
  frontend/  old standalone app. Only public/logos/ is still used, served at /logos.
  prod.sh    ./prod.sh build | start | stop | restart | reload | share | unshare | status | logs | check
             reload = new code, keeps the tunnel and its link. restart/stop change the public link.
  run/       logs (server, worker, tunnel, groq), pid files, public-url.
```

## Running it
- One address: http://localhost:5180
  - public site at /, /features
  - sign-in at /login, /signup
  - app at /app (client picker), then /insights …
- After editing dashboard/src: `./prod.sh build`, then refresh the browser. The server reads the build directly.
- After editing backend code: `./prod.sh reload`.
- Public link: a Cloudflare quick tunnel. `./prod.sh share` prints it, and it's saved in run/public-url.
  It changes whenever the tunnel restarts.
- Tests: `cd backend && uv run pytest -q` and `uv run python tests/e2e/run_e2e.py`
  (clear the rate_limits table first if sign-ups get 429).

## Data facts (don't re-learn them the hard way)
- Ad Library, Ads Transparency and YouTube give no spend or impressions. Every number is a count of ads,
  creatives, views or posts. Never imply spend.
- Some Google search rows are Google's 429/500 error page ("That's an error"). They're filtered by
  ERROR_PAGE in insights.js and the import, and DataTable.clean() shows them as "–".
- Boosted-YouTube "translations" (ya) are templates (18 distinct texts for 950 rows). They're excluded
  from text analysis.
- Whisper invents filler over music. clear_speech() in groq_transcribe.py marks it no_speech.
  Some Telugu audio is mislabelled Russian or Urdu.
- Creator engagement above 100% is invalid (tiny accounts with boosted views). Creator sizes with fewer
  than 10 posts are hints, not findings.
- When comparing one brand with "the rest", use the average of the other brands. Bhima alone has 2,000+
  search ads and dominates pooled numbers.
- The Instagram collector for workspaces needs RB_IG_LEGACY_DIR set by the user; not connected yet.

## State as of 2026-11-15
- Uncommitted: rivalbrief (dashboard moved in, path updates, reload command, CSV/slides/security work,
  data gating, migration 005, housekeeping, the public-site redesign) and dashboard (Insights, Transcripts,
  brand Insights, carousel, logos, tables, the five new angles). Pushed earlier: rivalbrief →
  quvoid/Insights-meta-reporting (public repo).
- Insights has five new angles, all in insights.js and all with evidence rows: festival lead time (first ad
  naming each festival in the 120 days before it; FESTIVALS holds the 2026 dates), when the price is first
  spoken (offerAt(): seconds into a transcribed YouTube ad; OFFER_EARLY = 5 s), heart or wallet (HEART /
  WALLET word lists over readable ads), each brand's own words (doc-frequency ratio over spoken transcripts
  and captions only, OCR excluded, brand-name variants dropped), and who buys the Google media (g_agencies;
  share recomputed from ad counts so a sub-brand's tiny account can't read as an agency). Brand Insights
  tabs show the same four as "edges"; Transcripts shows script moves and tone per platform.
- Public site: Astro + GSAP 3.15 (free licence; ScrollTrigger). src/scripts/motion.js holds every animation
  (word-by-word hero, pinned three-beat story, statement that brightens on scroll, reveals, magnetic buttons,
  ticker); it keeps spaces between split words so headings keep their text, and does nothing under
  prefers-reduced-motion. Feature pages (the silo) each carry a Demo.astro example, "Questions it answers",
  points, limits, FAQ and sibling cards. No pricing page, on purpose.
- Serving: research data files (data.js, regional-data/, transcripts/, media/, lookups/) need a signed-in
  session; the gateway checks the cookie against the sessions table (cached a minute). Logos and the site
  stay public. prod.sh check expects 401 on /insights.js when signed out.
- Scale notes (reviewed 2026-11-13): membership is checked on every workspace route; data is per brand in
  observations (JSONB, 38K rows / 50 MB, indexed per source date since migration 005); worker housekeeping
  prunes sessions, rate limits, old jobs and surplus draft briefs. Still hard-coded: the research sets in
  src/lib/clients.js (GRT and D2C map to workspace slugs by hand); a third research client means adding
  it there and under a per-workspace data folder. Meta and Instagram collection runs one job at a time
  across all workers (per-session rate limits), so collection throughput, not Postgres, is the first limit.
- Dashboard design (2026-11-15): pick the chart from the question, after the FT visual vocabulary. Festival
  timing = timeline (ticks sized by ads per day, diamond = first ad); price timing = barcode strip per brand;
  heart or wallet = positioning map with brand logos; share of ads vs share of views, and "this brand vs the
  rest" = dumbbell (hollow diamond → filled); media buyers = 100% strip; "X in every 100" = waffle; own words
  = sized type. One highlight colour per chart, greys for the rest, values written on the marks. Marks are
  ticks, diamonds and squares, never coloured circles. Heatmaps use the warm #E8590C scale (shade() in
  intel/charts.jsx). Wide charts scroll inside their card on phones with brand names pinned; the festival
  timeline opens scrolled to the festival. Don't name a class `top` (it's the app's sticky header).
- 2026-11-15, later: "Their own words" was dropped (raw words taught nothing). It is now "Who owns which
  message": TERRITORIES in insights.js, ten named messages; a brand owns one when it says it 2× as often as
  any rival (brands with 40+ readable ads); each card quotes a real ad, captions before machine transcripts.
  New Creators page joins regional-data posts with lookups/<brand>.json (category, avatar) and Meta creator
  partnership ads. Category is missing for many stars (Samantha, Kajol), so type also uses followers and
  handle cues; say so when quoting it. Lifts above 100× are shown as "100×+" (tiny boosted accounts).
- Public site now shows the REAL dashboard (hero, story, gallery, feature pages) via Shot.astro, with real
  brand names and GRT visible as the client. Hero ticker lines are real findings, hand-copied: update them
  when the data changes. If the client relationship must stay private, blur or swap the shots first.
- Open ideas: usage tracking (sessions, page views) and cookie Secure over HTTPS; a permanent Cloudflare
  named tunnel; an Insights page for the D2C client using dashboard/raw-transcripts; move the research
  sets out of clients.js into workspace rows.

## On-demand collection (2026-11-16)
Any brand added on the website gets the full research dashboard; nothing is scraped by hand or merged.
- GRT stays its imported, hand-built study forever (user's decision). Only new workspaces use the live path.
- Sources per brand (jobs `collect:<source>`): meta, google, instagram, youtube, transcripts.
  - google.py also reads search/shopping/Maps ad text from Google's own preview (text_ad(): headline,
    description, adurl landing) and each video's channel_url. Text ads served only as a picture are read
    by the transcripts job (gimg:<creative id>, Groq vision, 40 per brand per build).
  - youtube.py: the brand's channel (brands.youtube, else homepage, else the channel behind its Google
    video ads), videos + Shorts via yt-dlp flat playlist. "Far above usual" = 3x the tab's typical
    (median, 10+ items), no absolute cap. Inference, never spend.
  - meta: GraphQL replay first; on Facebook's rate limit (1675004) it falls back to meta/browser.py
    (a real headless browser scrolling the Library page), which got through on 2026-11-16.
  - transcripts.py: Groq Whisper (yt:, meta:, ig:) and vision (img:, gimg:), stored as observations
    source='transcript'. Waits for the brand's other collectors, runs in 15-minute batches and requeues
    itself, one at a time across workers. Keys: RB_GROQ_KEYS in backend/.env (comma separated). These
    keys can use only whisper-large-v3(-turbo) and qwen/qwen3.8-27b (vision).
- app/research.py builds the dashboard's {cols, rows} tables (same column names as regional-data/*.json)
  from observations; GET /api/workspaces/{slug}/research serves them (cached until data changes).
- Dashboard: src/lib/research.jsx is the "source" (GRT's files or a workspace). Routes /w/:slug/insights,
  /transcripts, /creators and /w/:slug/brand/:brand/:view reuse the GRT pages; brandOf/logoFor read
  lib/active.js. The analysis vocabulary (hooks, themes, festivals) is still jewellery-flavoured.
- Worker: 3 job threads per process (RB_WORKER_THREADS); jobs record claimed_by (host:pid) so a reload
  requeues interrupted jobs at once. Meta, Instagram and transcripts stay one at a time (per-kind lock).
- Tests: tests/test_research.py (tables, YouTube rule, Google ad text). e2e unticks all five sources.

## GRT regional-language and DCO pages (2026-11-17)
- The GRT brief is regional languages only: no English text or ads. /languages (pages/insights/Languages.jsx,
  analysis in src/lib/languages.js) counts every Meta ad, YouTube ad, boosted YouTube video and creator post
  in an Indian language other than English, with every date and the original-script proof in the evidence panel.
  Google ads are counted from transcripts/google_image_langs.json (tools/google_image_langs.py, a merge of an EasyOCR
  scan of all 6,753 ad images + Groq vision checks + a hand check; rules and findings in its docstring). The local
  script read names Tamil/Telugu/Kannada (Groq misreads Kannada as Telugu); Groq only confirms regional text and finds
  Malayalam/Hindi; Maps ads need a vision check (Google's buttons are localised). 136 ads. Shopping (64) is English. Urdu is left out (Whisper mislabels Telugu/Hindi).
- Boosted-YouTube (ya) upload dates: transcripts/ya_dates.json (yt-dlp, 942 of 950; 8 removed). The ya
  "transcripts" are templates, never proof; a real transcript decides the language, else the audit's label.
- Festivals: SOUTH_FESTIVALS in lib/languages.js. Ganesh Chaturthi is excluded everywhere (client's call):
  dropped from tools/build_intel.py and hidden at display in RegionalCross.jsx (cross.json is generated).
  Varalakshmi Vratham 2026 = 21 Aug (the brands' own ads ran 11–21 Aug; Drik Panchang Chennai says 28 Aug).
- /dco (pages/insights/Dco.jsx): Meta "Dynamic Catalog (DCO)" and DPA ads by purpose, product, metal, offer,
  landing and month. Almost all DCO copy is English. Evidence folds ads identical but for dates into one row (×N).
- /google (pages/insights/GoogleAds.jsx): Google ads by when they went live, with an All time / 90 / 30 / 7-day
  switch (?window=30) against the same stretch before. Data: transcripts/google_ads.json, one row per creative,
  built by dashboard/tools/build_google_ads.py from All_Brands_Google_Ads.xlsx (data to 9 Nov 2026).
- /transcripts?lang=regional: the Transcripts page with English left out; regional items show their own script.
- Word rules audited 2026-11-17 (every rule run over the real text, firing words listed): whole-word matches only
  ("igi" not in DigiGold/eligibility, "916" not in phone numbers, "amma" not in Amman, "charm" not in Charminar,
  "kotak" not in Kottakal, "come to" not in "welcome to the video"); brand names and taglines removed before sorting
  (unbrand()/BRAND_TEXT: "Malabar Gold & Diamonds", "A Tradition of Fine Jewellery"); "traditional", "swarna",
  "100% natural", "gift voucher", "the perfect gift" no longer count as heritage/scheme/offer/occasion/gift offer;
  Whisper filler ("Thank you.") is not speech. Re-run a rule audit after changing any word list.
- Theme and festival tags in regional-data (the "Themes"/"Festival" columns, g_themes, cross Themes %, meta_matrix,
  regional.js themes) are re-decided by ~/Downloads/AdTrack/_shared/theme_rules.py, applied in build_regional_full.py and
  build_regional.py (2026-11-17). The source workbooks' own tags were wrong in bulk: brand names counted ("Malabar Gold
  & Diamonds" → Diamond: Malabar 852 → 656), words inside words ("him" in BHIMA made every Bhima ad Men's; "vijay" in
  Vijayawada), YouTube description boilerplate, "Alia" (a script character) as Alia Bhatt. Tags read the ad's own
  words only, in English and Tamil/Telugu/Kannada/Malayalam script. Audit: cd ~/Downloads/AdTrack/_shared && python3
  theme_rules.py audit. Rebuild order: build_regional_full.py, build_regional.py, then dashboard/tools/build_intel.py.
  Research text quoting tag counts lives in _shared/regional_research.py (updated to the new counts).
- GRT sidebar (2026-11-18, the user's call): Insights, Creators, Cross-brand data, then Brands and Creators lists.
  The other pages (Regional languages, DCO, Google ads, Transcripts, Competitive brief, Moves, Research write-up) sit
  under a "More pages" toggle (clients.js `more`, Shell MorePages) and in ⌘K. Links still work.
- GRT Insights is regional-only (research.jsx GRT.regional): analyse() runs on regionalData() (languages.js), which
  keeps only rows in an Indian language other than English (langOf) and rebuilds Google search/mix/agency tables from
  the regional Google ads. The Languages page's sections (who speaks what, festivals, August, months, proof) render on
  Insights through RegionalSections. Findings need a minimum sample (search intent 20+ ads, a city 10+ ads and 2+
  brands, agencies 30+ ads), and the Diwali-timing finding names the platform that carries the ads.
- Creators has a Regional / All languages switch (?lang=all), a regional-vs-English split per brand (always all
  languages, same posts as the rest of the page), when brands push creators (month grid, festival run-ups), and what
  Meta creator ads push (creatorAds() in creators.js; evidence src 'cads').
- DCO page, "What Meta kept running": versions (same everything but dates) by how long Meta has kept them live:
  Proven 60+ days, Settling 15-59, Fresh test under 15. The Ad Library mostly lists live ads, so this shows survivors,
  never losers; worded as a sign, not a result.
- Deep dive (/deep-dive, sidebar under Insights): tools/build_deepdive.py (+ tools/deepdive/: load.py, stats_tools.py,
  geo.py, export_js.mjs) writes transcripts/deepdive.json; spec in docs/deep-dive-spec.md. Methods from
  nimrodfisher/data-analytics-skills (03 analysis, 04 storytelling), adapted to competitor ads. Rules it relies on:
  Google/YouTube data lists only creatives shown in the last 12 months, so launches and lifetimes start 7 Nov 2025;
  YouTube views follow the buying format (length bands as a stand-in for bumper / non-skippable / skippable) and
  geo-targeting, so creative claims are tested within format and on skippable-length ads; festival weight = creatives
  live per day (not spend); brand footprints come from place names in Google Maps store ads (tools/deepdive/geo.py);
  Tamil months set the wedding calendar (Margazhi, Aadi, Purattasi = few weddings). Re-run after data changes.
- Boosted videos the channel audit labelled only "Regional South" are "Not confirmed" (languages.js): left out of
  every count until heard. tools/groq_transcribe.py --boosted transcribes them; the pages pick up groq.json live.
- Heart or wallet (insights.js HEART): heart = family, love and story words only, read from what an ad says aloud or in
  its caption. Heritage/trust/bridal words and on-screen taglines don't count (GRT's Icons LookBook, EyaHWscSpzA, was
  miscounted as emotional). The learning names a heart brand only when it clearly leads (15%+ and 1.5x the next).

## Meta Ad Library refresh (2026-11-18)
- dashboard/tools/meta_refresh.py: fresh scan (InstagramAnalyticsVersion2 pipelines/meta_adlib_messaging/adlib_brands_fetch.py,
  cache data/cache/adlib/) merged into a NEW workbook ~/Downloads/Jewellery_Brands_Meta_Ad_Library_<date>.xlsx. The old workbook is
  never edited. Every old ad is kept; ads the Library no longer lists become Inactive with Data Source "No longer in the Ad Library
  on <date> (last seen ...)". Old transcripts/image reads stay; only new ads are read by Groq (cache transcripts/meta_refresh_reads.json).
  build_regional_full.py reads the new workbook and exports Data Source. Backup of the pre-refresh files: backups/before_meta_refresh_20261118/.
- Meta drops ended Indian ads from the Library within days, so a fresh scan lists far fewer ads (822 on 18 Nov vs 2,623 kept).

## Fintech pitch set (2026-11-18)
- Brands: Navi Money, Jupiter, Jio Finance, True Balance, Jumpp, Shoonya (PhonePe and INDmoney left out for now, user's call).
  Pages in backend/tools/sets/fintech.json. Shoonya page 103493955808514 is a UK musician: excluded (creatives/fintech/_excluded/).
- backend/tools/meta_creatives.py: scrape each page (IGV scraper), keep every image/video in creatives/<set>/<brand>/media,
  Groq reads (videos first; the image model has a 200K tokens/day cap shared by all 4 keys; Whisper 20 req/min),
  EasyOCR fallback for images (ocr_*.json), ads.csv/ads.json. creatives/ is git-ignored.
- Creator partners sit in snapshot.branded_content.page_name (the export's "Creator page" column is wrong for these).
  Only True Balance runs them: 263 ads, 85 creators.
- Video type tags were made by looking at a middle frame of all 346 distinct videos: creatives/fintech/tags/video_style.json.
- Public page: fintech.html + fintech-data.js + media/fin/ in the Schbang-Dashboard repo, built by backend/tools/fintech_site.py
  on top of origin/main in a separate worktree (the dashboard folder's uncommitted React app must not go with it).
  Live at https://schbanganalytics.vercel.app/fintech.html; index.html's brand dropdown has "Fintech →".
- Workspace fintech-meta-ads-6066 (owner omkar rakshe) collects Meta only; its transcripts jobs were delayed to 17:31.

## Ad strategy report (/ad-report, 2026-11-27)
- Deepsolv-style page (prompt: ~/Desktop/meta_track/prompts/DEEPSOLV_STYLE_INSIGHTS_PROMPT.md), tabs: Who runs the most ads
  (leaderboard + KPI tiles, group filter), Brand strategy report (facts box, left menu, one table per dimension:
  "N of M ads have X · K unique values", #Ads, creative volume, live, avg / longest days, first seen, examples; Save as PDF),
  Collections (evergreen 8m/1y/2y, festival calendar, launch radar, AI-made note). Code: src/lib/adreport.js, pages/insights/AdReport.jsx.
- Judgement labels (hook type, trigger, archetype, content style, visual hook, persona, gender = inferred) by Claude Haiku,
  prompt v1, fixed lists, one label per distinct ad text (1,816 texts → 4,360 ads): transcripts/ad_labels.json via
  dashboard/tools/build_ad_labels.py (keeps *_raw; "other" hooks re-sorted by the labeller's own words). Visual hook is
  "unclear" for ~61%: labels read text and image reads, not pictures.
- Impression rank NOT built. Tested 27 Nov on GRT's page (anonymous GraphQL, 8 calls): sortData
  {mode: SORT_BY_RELEVANCY_MONTHLY_GROUPED} changes the order; {mode: SORT_BY_TOTAL_IMPRESSIONS} returns exactly the
  default order for both DESCENDING and ASCENDING, so it is either the default or ignored; unproven. TOTAL_IMPRESSIONS /
  DESC fails. impressions_with_index is filled on ~2% of raw nodes (38 of 2,093); contains_digital_created_media is false on all.

## /gaps rebuild after the client call (2026-11-28)
- Call transcript: ~/Downloads/2026-11-27 18-04-00 transcript.txt. Period everywhere = 1 Apr 2026 to the latest scan (FROM in
  pages/insights/Topics.jsx): Meta ads started since then or still live; YouTube first shown since then; Instagram posts since then.
- Same six topics on every tab (Topics.jsx): main message, CTA, faces (local star / national star / creator / model), brand ad vs
  store ad, language (made in it vs dubbed: same brand, same day, 2+ spoken languages = dubbed), brand vs creator. Meta labels are
  computed in the page; Instagram rows come from tools/build_ig_topics.py → transcripts/ig_topics.json (caption + Groq transcript +
  Haiku picture read; SEO keyword blocks "[...]" stripped before star matching; ambiguous names like Meenakshi are not stars).
- Men's platinum (isMoment: platinum + men, Sigma edit, Men's Day) is out of the gold tabs and shown under Festivals. An offer
  poster that lists "gold, platinum, silver" stays in.
- Wording rule from the client: never "GRT doesn't do X"; say what others do and what we found in GRT's ads since April.
- Tabs: 0 Overview (category totals, brand table: Meta vs YouTube, creator ads, Instagram posts and collabs, stars), 1 Major
  players (was Heavy jewellery), 2 Regional, 3 E-commerce and 4 Silver as category views (no GRT comparison until Oriana and
  Silvana are scanned), By market, Festivals (+ brand Instagram posts), New opportunities. Palmonas joins e-commerce and silver
  from transcripts/palmonas_ads.json. Ads Meta no longer serves use the matched Instagram post (transcripts/ig_ad_match.json);
  media paths are relative to media/ (src() in AdReport.jsx): jw/<id>, ig/<code>, palmonas/<id>.

## Sign-up closed (2026-11-29, the user's call)
- No new accounts: RB_SIGNUP_OPEN defaults to false (backend/app/config.py), /api/auth/signup returns 403, /signup redirects to /login,
  the sign-in page has no "Create an account" link, and the public site's buttons say "Sign in" and go to /login (site/src/data/site.js).
- Unit tests reopen it in conftest.py. The e2e walk-through (tests/e2e/run_e2e.py) still signs up a tester, so it needs
  RB_SIGNUP_OPEN=true on a test server or a seeded test account before it passes again. Don't reopen sign-up unless the user asks.

## Video build on /gaps (2026-11-29)
- tools/video_facts.py (free: length, shape, cuts, 5-frame strips in run/frames) → transcripts/video_facts.json, 3,579 unique videos
  (Meta jw + Palmonas one per creative group, Instagram reels since 1 Apr). tools/video_frames.py saves full-size frames to run/qc_frames.
- Meta videos (596 unique): Claude Haiku read 5 frames each (0.5 s, 1.5 s, 3 s, middle, end) → transcripts/video_reads.json;
  tools/build_video_creative.py → transcripts/video_creative.json (opener re-sorted from Haiku's "shows"; stars come from the ad's
  own words in the page, never from faces). Gaps.jsx: x.vc on video ads, measures vface/vjewel/vbrand/voffer/vend/vfast/vshort in M,
  VideoBuild table on every category tab (Meta mode), unique videos, each count opens the library.
- Instagram reels: EasyOCR only (tools/video_ocr.py, run/ocr-venv; Tamil char list patched in the script). Haiku check of 100 videos
  (tools/video_ocr_qc.py): 67% of words found, 72% of offer/price/CTA words per video, 0% Malayalam (no model). tools/video_ocr_fix.py
  adds text_fixed (spelling snap, noise drop, Telugu/Kannada misreads dropped: one script, 3+ chars, conf 0.6+; Indic vowel signs kept
  inside words). tools/build_reel_text.py → transcripts/reel_text.json (offer, brand in first frame, what-to-do end line, no text, cuts,
  length; English + Tamil/Telugu/Kannada words, audited; "store" not used because of "The Amethyst Store"). On /gaps in Instagram mode as
  "What the reels put on screen" (MR measures, counts are floors). Reel words also show as the post's printed text in the library.
- Creator List: transcripts/creator_list.json has acct = creator | brand | company (brand sub-accounts, other companies, fan pages); the
  page hides non-creators behind a toggle. ER above 100% is dropped. "Why the best one worked" = transcripts/creator_why.json (Claude Haiku,
  27 multi-brand creators, from frames + captions; worded as "likely").
- /gaps cohort playbooks (Gaps.jsx Playbook, class prefix cplay; .pb and .cohort are taken): E-commerce and Silver have no GRT
  comparison (client's call). By market compares GRT per cohort: its Meta ads in that market first, else its Instagram posts there
  (video measures map to the reel measures, voffer → roffer); none of either = "competitors do this; we didn’t find an example" (never "GRT doesn’t").
- Oriana (GRT's lightweight brand) is the comparison on the E-commerce tab: Meta page 465223420233930 ("Oriana - Lightweight
  Jewellery by GRT", only 4 ads, all from 4 Nov 2026) → `BRAND=oriana python3 tools/palmonas/build.py` → transcripts/oriana_ads.json,
  media/oriana/; Instagram @grtoriana (slug oriana) in tools/ig_brand_posts.py. orianajewellery.com is an unrelated UK maker.
  Oriana's online range lives at grtjewels.com/oriana.html (14 products on 29 Nov 2026).
- isMoment (Topics.jsx): an offer poster that names 2+ of gold/silver/diamond (brand names like "Gold & Diamonds" removed) and no
  men's words stays in the gold tabs; before this, Oriana's offers and GRT's Deepavali multi-metal offers were wrongly cut out.
- Regional tab opens with "Regional players vs major players" (RegVsMajor): each side = average of its brands; local vs national
  festivals (LOCAL_FEST / NAT_FEST), local vs national stars, made in the language vs dubbed are always shown.
- Overview has "Who is biggest in each market" (top 3 per state + GRT's rank), same market rule as By market.
- Permanent public link (30 Nov 2026): Tailscale Funnel, https://creative-intelligence.tail5b5004.ts.net:8443 → localhost:5180 (`tailscale funnel
  --bg --https=8443 http://127.0.0.1:5180`; off: `tailscale funnel --https=8443 off`). Port 443 of the same name serves another
  project on :3000; leave it. Funnel config survives reboots; the app itself must be running (`./prod.sh start`). The Cloudflare
  quick tunnel (`./prod.sh share`) is no longer needed. Sign-in is dropped (/login → /gaps; run/open-grt opens the data).

## Enamor context themes (2026-12-01)
- Themes ("th"), main message, product, stage, insight and angle for every Enamor-study creative come from a strategist read of
  ALL its words (headline, caption, transcript, picture words, what the picture shows), not word rules: dashboard/tools/enamor/themes_ctx.py
  (35 themes; SEO "[...]" blocks and hashtags stripped; Whisper music/noise flagged). When the CLI login is out of usage, run
  `themes_ctx.py --dump projects/enamor/ctx_batches 100`, have session agents write out_NNN.json per chunk, check with
  tools/enamor/ctx_qc.py, then `--merge`. Then build_gaps.py and export_raw.py. "Beyond lingerie" comes from the agents' own missing notes.
- Raw words + labels for all 3,239 creatives: dashboard/projects/enamor/raw/creatives.csv (+ .jsonl).
- Asset library: tab 8 of /p/enamor/gaps and its own page /p/enamor/library (sidebar under Top Creators). Every filter is a
  multi-select dropdown; a tapped number opens it with the matching boxes ticked (no hidden id lists, except "Only the tapped set").
- tests/e2e/run_e2e.py still walks the old "Start free" sign-up, which the site dropped on 30 Nov: it fails at step one until updated.
