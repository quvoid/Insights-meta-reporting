# DESIGN.md: Schbang × Creator Ads

The dashboard is one React + Vite app (`src/`) with tools-first navigation. This file records the
built system; `src/styles.css` is the source of truth for values.

## World
Monochrome grey canvas, white cards, light-weight large numbers, real photos and logos. Colour is
reserved for meaning: live (green), boosted (orange), viral organic (amber), confirmed boosted
(solid ink). The Schbang gradient appears only as the thin mark in the sidebar. No cream or beige.

## Type
- **Sora**: page titles (600, 28px, -0.04em), section titles (600, 19px), and every big number
  (300, 22–30px, tabular). **Inter**: everything else, 12–14px body, 500 for controls.
- Headings sit closer to their content than to what comes before; labels are sentence case.

## Tokens (light / dark)
canvas `#f2f2f3`/`#0c0c0e` · panel `#fff`/`#151518` · sunk `#f6f6f7`/`#111114` · line `#e6e6e9`/`#24242a`
· ink `#111113`/`#f3f3f5` · muted `#6e6e76`/`#9a9aa3` · live `#16a34a` · boost `#e5482a` · viral `#a16207`.
Radius: cards 20, KPI 18, controls 10, chips and pills 999. Shadow: a 1–2px soft lift at rest, a deeper one only on hover and overlays.

## Layout and navigation
- Sidebar (248px): Overview, then **Creator Ads**, **Regional research**, **Creator lookup**, each
  listing its brands with their logo; the current brand has a 2px ink rule. Collapses to a drawer under 860px.
- Top bar: breadcrumbs (Overview › Section › Brand › View) and a ⌘K / "/" brand switcher.
- A brand page is: header (logo, name, one-line context, actions) → underline tabs → KPIs → sections.

## Components
KPI tile, card, callout (ink block for "the one thing to know"), bars, data table (search, sort,
filters, 50/page, expandable row), media card (ad or reel with inline video and carousel), detail modal
(prev/next, zoom, tabs), creator drawer (profile header, stat grid, post rows with icon stats, ER proof table),
chips, segmented control, tags, skeleton loading, empty state. Platform logos are Simple Icons masks
in brand colours (Instagram, Meta, Facebook, Google, YouTube, Shopify).
