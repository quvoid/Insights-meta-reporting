import { ADS_BRANDS, REGIONAL_BRANDS, logoFor } from './nav';

// A client is what you pick after signing in. Each one owns its pages, so the sidebar shows one
// client at a time instead of every brand Schbang tracks.
//
// Two kinds sit side by side for now:
//   - workspaces: live in Postgres, collected weekly (from /api/me)
//   - research sets: Schbang's hand-built studies (data files in this repo)
// The South India jewellers research belongs to the GRT workspace, so the two appear as ONE client.

export const GRT_SLUG = 'south-india-jewellers';

const RESEARCH = {
  [GRT_SLUG]: {
    name: 'GRT · South India jewellers',
    logo: logoFor('grt'),
    pages: [
      ['/insights', 'Insights', 'spark'],
      ['/intel', 'Competitive brief', 'pulse'],
      ['/intel/moves', 'Moves and timeline', 'clock'],
      ['/regional/research', 'Research write-up', 'text'],
      ['/regional/data', 'Cross-brand data', 'grid'],
    ],
    brands: REGIONAL_BRANDS.map((b) => ({ ...b, logo: logoFor(b.slug), to: `/regional/${b.slug}` })),
    blurb: 'Tamil Nadu and AP/Telangana: 9 jewellers across Meta, Google, YouTube and Instagram creators.',
  },
  'd2c-creator-brands': {
    name: 'D2C creator brands',
    logo: null,
    pages: [],
    brands: ADS_BRANDS.map((b) => ({ ...b, logo: logoFor(b.slug), to: `/ads/${b.slug}` })),
    blurb: 'Meta partnership ads and Instagram creator reels, with hooks, transcripts and landing pages.',
  },
};

export const wsHref = (w) => (w.status === 'draft' ? `/w/${w.slug}/setup/brand`
  : w.status === 'building' ? `/w/${w.slug}/building` : `/w/${w.slug}`);

// Every client the signed-in user can open: their workspaces (merged with research where it exists),
// then the research sets that have no workspace of their own.
export function clientsFor(user) {
  const wss = user?.workspaces || [];
  const out = wss.map((w) => {
    const r = RESEARCH[w.slug];
    return {
      key: w.slug, name: w.name, logo: w.logo_url || r?.logo || null, status: w.status, ws: w,
      home: w.status === 'ready' && r ? `/w/${w.slug}` : wsHref(w),
      pages: [...(w.status === 'ready' ? [[`/w/${w.slug}`, 'Weekly brief', 'spark']] : [[wsHref(w), w.status === 'draft' ? 'Finish setup' : 'Collecting data', 'spark']]), ...(r?.pages || [])],
      brands: r?.brands || null, // null: load from the workspace
      blurb: r?.blurb,
    };
  });
  for (const [key, r] of Object.entries(RESEARCH)) {
    if (out.some((c) => c.key === key)) continue;
    out.push({ key, name: r.name, logo: r.logo, status: 'research', ws: null, home: r.pages[0]?.[0] || r.brands[0].to,
      pages: r.pages, brands: r.brands, blurb: r.blurb });
  }
  return out;
}

// Which client a page belongs to. Tools (Creator lookup, New client) belong to none.
export function clientKeyFor(path) {
  const [, s, b] = path.split('/');
  if (s === 'w') return b;
  if (s === 'intel' || s === 'regional' || s === 'insights') return GRT_SLUG;
  if (s === 'ads') return 'd2c-creator-brands';
  return null;
}
