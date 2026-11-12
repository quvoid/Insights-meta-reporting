# CLAUDE.md: Schbang × Creator Ads dashboard

Start with **CONTEXT.md** (architecture, routes, data, history), then `PRODUCT.md` and `DESIGN.md`.
This file holds only the rules that are easy to get wrong.

## Hard rules
- **Never print, log or commit secrets.** Groq keys live in `~/Downloads/AdTrack/_shared/.groq_key1-4`.
  Don't read them into output.
- **Commits carry only the user.** No `Co-Authored-By: Claude`, no "Generated with" lines.
- **Ask before** `git commit`, `git push`, deploys or publishing. `main` auto-deploys to Vercel.
- The working tree has the user's own uncommitted edits (`data.js`, `insights.js`, some `media/` files).
  Don't stage, revert or reformat them. Stage only files you changed.
- Don't touch port **8000** (another project). Dev server is 5180, lookup service 8790, AdTrack API 8010.
- `legacy/` is reference only. It isn't routed, so don't edit it.

## Data is read-only for UI work
- `data.js`, `ig.js`, `insights.js`, `summary.js`, `regional.js`, `regional-data/*.json`, `lookups/*`
  are **generated**. Never hand-edit them. If the UI needs a new field, change the builder
  (see the table in CONTEXT.md §4) and re-run it.
- Brief copy (titles, findings, "So what", "What we'd do", rival profiles, opportunities) lives in
  `tools/build_intel.py`. Edit it there and run `python3 tools/build_intel.py`.
- Keep the data shapes stable. Pages index tables as `{cols, rows}` by column **name**.
- Don't relabel metrics into claims the data can't support (CONTEXT.md §5): "boosted" is inferred,
  creative counts aren't spend, Meta history before the last 30 days is incomplete.

## Design rules (the user has strong opinions)
- Keep the chosen direction: monochrome grey canvas, white cards, Sora numbers and Inter text, real
  logos. **No cream or beige, no gradients as decoration, no coloured-circle avatars, no emoji icons.**
- Colour carries meaning only (live, boosted, viral, ink for the key takeaway). Charts stay ink-scale.
- Less text on screen. Lead with the takeaway, then the evidence. Every number should be traceable
  to its source (ad, reel, the posts behind an ER).
- The search or ⌘K must always be reachable. Tables must be readable (contrast, row height, sticky headers).
- All tokens live in `:root` of `src/styles.css` with a dark-mode override. Use tokens, not hex.
- Must work at **362px** wide (the user's browser pane and phones) with no horizontal page scroll.
  Wide charts sit inside `.scroll-x`.

## Verify before saying done
1. `npm run build` passes.
2. Open every route (`/`, `/intel`, `/intel/moves`, `/ads/giva/insights|meta|reels`, `/regional`,
   `/regional/research`, `/regional/data`, `/regional/grt/strategy|summary|meta|creators|google|boosted`,
   `/lookup`, `/lookup/grt`) in the browser at desktop and 362px, light and dark.
3. There are no console errors, and `document.documentElement.scrollWidth <= innerWidth` holds.
4. Prefer DOM assertions over screenshots on image-heavy pages, because screenshots can time out.
