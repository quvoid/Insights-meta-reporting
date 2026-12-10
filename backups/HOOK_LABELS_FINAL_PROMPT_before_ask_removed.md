# Final hook labels for the Enamor study: one run, checked, then frozen

You are working in `~/Desktop/rivalbrief/dashboard` (the Enamor "vs competitors" dashboard, `/p/enamor/gaps`, tabs 5–7:
Ads by hook, Hook by stage, Scripts by cohort). Read this whole file before touching anything.

## Why this exists (the problems so far)
The hook labels were made 9 times with Claude Haiku, and the numbers moved each time. The causes:
1. **Song lyrics read as scripts.** 213 music-only videos have Whisper transcripts that are only song lyrics ("you're hypnotizing
   me", "Queen, I run this"). They got hook labels, mostly "Other", "Relatable moment" and "Celebrity or brand film".
2. **"Celebrity or brand film" was a catch-all.** Only 6 of its 92 scripts name a film star; the rest are mood films, show vlogs,
   web series and creator videos.
3. **One tag per video was forced.** Many scripts do two things ("my straps keep slipping… comment SKIN for the link"). Each
   change of definitions flipped these borderline scripts between types, so 485 of 1,292 changed type in the last run.
4. **Too little context.** Haiku saw only the first 700 characters of speech and the caption. It never saw the picture read or
   the strategist read that already exist.
5. **No check before showing.** Every run went straight to the page.

## Decisions (already made by the user; don't revisit)
- **A script can have several hook tags.** One is `primary` (what the opening does); the others are `also` (0–2 more,
  only when the script clearly does them). Counts on the page use any tag, primary or also; the "Ads by hook" table shows the
  primary first.
- **Problem 1 is solved by a rule, not by AI.** A transcript that `themes_ctx.json` flags `noise: true` (music, lyrics, noise) has
  **no script**: no hook, no stage, no row in tabs 5–7. It still counts everywhere else (themes, product, faces).
- **Problem 2 is solved by a rule, not by AI.** `celebrity` is a yes/no fact: **yes** only when the ad's own words name a star
  on the STARS list in `tools/enamor/build_gaps.py` (field `T.star` in gaps.json). No face recognition, no guessing. "Celebrity"
  is no longer a hook type. The page shows it as its own yes/no column and filter.
- **Brand film** becomes its own hook type, "Brand film or mood piece", with a strict definition (below).
- **One AI run only.** After this run the labels are frozen: cached by a hash of the input text, so a rebuild never re-asks the
  model unless a script's words change. No more full re-scans.

## Inputs (read-only; never edit or delete)
| File | What you use |
|---|---|
| `projects/enamor/gaps.json` → `items` | `id`, `s` (brand), `src` (meta / bp = brand Instagram / ig = creator post), `said` (transcript), `cap`, `head`, `printed` (on-screen words), `shows` (what the picture shows), `T.star` (named star or ""), `media` (only items with `media.img` are shown) |
| `projects/enamor/themes_ctx.json` | per id: `noise` (true = music or lyrics only), `main`, `insight`, `angle`, `product`, `funnel` (the strategist read) |
| `projects/enamor/dupes.json` | id → creative group. Label **one item per group** and copy its labels to the rest (saves tokens). |
| `projects/enamor/tx_labels.json` | the labels now on the page, for comparison only. Don't copy them. |

Backups: copy `tx_labels.json` to `~/Desktop/rivalbrief/backups/enamor_tx_labels_<date>_<time>.json` before writing anything.

## Who gets labelled
Items with `media.img`, `said` of 8 or more words, and `noise` not true. Only one per `dupes.json` group, about 1,500 scripts.

## The model call (one per batch of 15 scripts)
Use `claude -p … --model sonnet` (stdin from /dev/null). Sonnet, not Haiku: it reads Hindi and Hinglish better and follows
definitions more strictly. Send each script with:
`id`, the full `said` (up to 2,000 characters), `cap`, `printed`, `shows`, and from themes_ctx `main`, `insight`, `angle`.

Ask for this JSON per script:
```
{"id": "...",
 "hook_line": "the first spoken sentence, word for word, max 20 words, in its own language",
 "primary": "<one hook type>", "also": ["<0-2 more hook types, only if clearly present>"],
 "evidence": {"<each tag given>": "the exact words in the script that show it, max 12 words"},
 "ask": ["<0-2 of: Shop or link, Discount code, Comment for link, Visit store, Follow or save, None>"],
 "stage": "Awareness | Consideration | Conversion", "why": "max 4 words",
 "build": "...", "tone": "...", "themes": ["1-3 ..."], "for": "max 6 words", "promise": "max 8 words",
 "confidence": "high | medium | low"}
```

### Hook types (fixed list, with definitions; send them word for word)
- **Relatable moment or humour:** a joke, skit or everyday moment the viewer recognises ("POV: you forgot your bra"), no pitch up front.
- **Named frustration:** names a specific problem with bras or innerwear (straps slipping, lines showing, wires digging, sweat, rash).
- **Product test or demo:** the product is tried on, shown working or put to a test (dance, gym, wash, a long day, a try-on haul).
- **Occasion and outfit mapping:** which piece for which outfit or occasion (backless dress, saree, wedding, party, office).
- **Size and body talk:** sizes, cup and band, fit for body types, bust talk.
- **Offer first:** a price, sale, code, bundle or first-order deal is the hook.
- **Brand film or mood piece:** made by the brand as a film: a voiceover or story with no creator talking to camera, or a
  campaign film. NOT a creator video, a show vlog, a web series episode or behind-the-scenes (pick by what their opening does).
- **Other:** none of these is clearly present. Use it rarely; say why in `evidence`.

Rules for the model:
- `primary` is what the first 3 seconds of speech do. `also` is only for a second move that is clearly in the script, with its own `evidence`.
- **Comment-for-link is not a hook type;** it goes in `ask`. That is what made Comment-for-link collapse from 58 to 11.
- Every tag must have `evidence` quoted from the script. A tag without evidence is dropped.
- Stage:
  - **Awareness:** entertains or names a feeling, no pitch.
  - **Consideration:** proof, fit, use cases.
  - **Conversion:** a price, code, bundle, link or "buy now".
- Brand names and taglines are never themes or evidence.

`build`, `tone` and `themes` use the lists in `tools/enamor/tx_labels.py` (LISTS). Any value outside a list → drop it (keep `*_raw`).

## Check before anything reaches the page (the gate)
1. **Agreement check:** take 100 random labelled scripts (stratified: ~12 per primary type, all 3 stages). Read each script
   yourself and mark each tag right / wrong / missing. Write `projects/enamor/hook_audit.csv` (id, brand, hook_line, primary, also,
   your verdict, note). Report agreement in every 100.
2. **Pass mark:** 90 or more in every 100 primary tags right, and no type below 80.
   - If it fails, change only the definition that failed.
   - Re-run only that type's scripts and the 100 audit scripts.
   - Never re-run everything.
3. **Stability check:** re-ask the model on 50 of the audit scripts. 90+ in every 100 must get the same primary. If not, the
   definition is still ambiguous: fix it and check again.
4. **Report:** counts per primary type, per type including `also`, per stage, "Other" count, low-confidence count, and the 2 or 3
   biggest disagreements you found.

## Write the result
- Write `projects/enamor/tx_labels.json`, one entry per item id; group copies get the same labels. Keep the old keys the page
  reads: `hook_line`, `stage`, `why`, `build`, `tone`, `themes`, `for`, `promise`. `arch` = `primary`. Add the new keys: `arch_also`,
  `evidence`, `ask`, `confidence`, `prompt: "final-v1"`, `model: "claude-sonnet"`, and `hash` = sha1 of the input text.
- Freeze: change `tools/enamor/tx_labels.py` so it skips any id whose stored `hash` matches its current input. It then asks the
  model only for new or changed scripts.

## Page changes (`src/pages/project/ProjectGaps.jsx`; Enamor only, GRT untouched)
- `ARCH` list: drop "Comment-for-link" and "Celebrity or brand film". Add "Product test or demo" (renamed), "Offer first" and
  "Brand film or mood piece". A script counts under a type if `tx.arch === t || tx.arch_also?.includes(t)`.
  - The footnote must say: "a script can count under two hooks, so the rows add up to more than the scripts".
  - Each tapped number still opens exactly those creatives.
- New column on "Hook by stage" and "Scripts by cohort": **Celebrity: yes / no**, from `T.star` (count of scripts with a named star).
  New filter "Celebrity" (Yes / No) in the asset library.
- "Ads by hook" table: hook cell = "“hook line”" + primary type, then "also: …" if any. New column "Asks for" (from `ask`).
  The "Copy table for Sheets" / CSV buttons add columns: Also, Asks for, Celebrity (yes/no), Evidence.
- Music-only videos: nothing to change on the page. They have no `tx`, so they leave tabs 5–7 by themselves.

## Then
`python3 tools/enamor/build_gaps.py`, `python3 tools/enamor/tx_cohorts.py`, `python3 tools/enamor/dupes.py`, `./prod.sh build`
(from ~/Desktop/rivalbrief).

Verify headless (Playwright from `backend/`, `uv run python`):
- Every tapped number on tabs 5–7 opens exactly that many creatives, with no repeats.
- No page errors.
- No sideways scroll at 375px.

Then look at the screenshots yourself.

## Hard rules
- Never commit or push.
- Never print secrets.
- Never hand-edit generated data: change the builder and re-run it.
- Don't touch GRT's pages or `dashboard/legacy/`.
- Back up before overwriting; nothing is deleted permanently.
- Plain words on screen: no "ER", "median" or "cohort" labels for the client.
