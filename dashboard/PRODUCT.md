# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

React + Vite (single-page app with client-side routing), deployed on Vercel from GitHub
quvoid/Schbang-Dashboard (`main` auto-deploys). Data stays as static files built by the scripts in
`~/Downloads/AdTrack/_shared/` (data.js, ig.js, insights.js, summary.js, regional*.js,
regional-data/, media/) and by the local lookup service (lookups/). Live creator lookups need the
local service (`lookup/server.py`, port 8790) on the user's machine; Vercel serves published snapshots.

## Users

Schbang strategists (internal) researching brands' creator partnerships and paid ads, and using
the dashboard live in client pitches and reviews. Desktop/laptop first, often screen-shared;
pages must also read on a phone when a link is forwarded.

## Product Purpose

One place to see what creators and ads a brand is running and how they perform, so a strategist
can walk a client through competitors' creator strategy with evidence. Success: a strategist finds
a brand, its creators and their numbers in seconds, and every number can be traced to its source
(the ad, the reel, the 12 posts behind an ER).

## Positioning

It combines sources a single tool doesn't: Meta Ad Library partnership ads, the brand's own
Instagram feed collabs, the Branded Content Library, Google Ads Transparency, plus creator ER with
the posts behind it, boosted-vs-organic inference, transcripts in Indian languages, and Shopify
store data.

## Sections (tools-first navigation)

1. **Creator Ads**: per brand (GIVA, Palmonas, The Amethyst Store, Indriya, Grüns): Insights,
   Meta partnership ads, Instagram creator reels.
2. **Regional research**: South India jewellery (Malabar, GRT, Kalyan, Joy Alukkas, Jos Alukkas,
   Bhima, Khazana, Lalithaa, Thangamayil): Meta, Google/YouTube, IG creators, transcripts.
3. **Creator lookup**: any brand + date range: creators from IG feed, Ad Library, Branded Content,
   with ER proof, boosted/organic, downloads and transcripts.

## Constraints and truths

- Google/Meta publish no spend, impressions or targeting for Indian commercial ads; never imply them.
- "Boosted" is an inference; "Confirmed boosted" is evidence (creator also ran as a Meta partnership ad).
- "Live" = shown within 7 days of the crawl, not a platform flag.
- Brand identity: Schbang. Sora for headings, the Schbang gradient as a thin accent, light + dark.
- User-chosen direction (binding): Dribbble "Brenz"-style monochrome light-grey canvas, white cards,
  light-weight large numbers, real logos and profile photos, readable tables, no cream backgrounds.
