"""Build regional-data/intel.json: the strategy layer over the South India jewellery research.

Reads the per-brand regional-data/*.json (Meta, creators, YouTube) and the combined Google Ads
Transparency workbook, and turns them into findings a CMO can act on: what each brand is doing,
when it moved, what changed in the last 30 days, and where a paid-media + influencer agency can win.

Every number in the narrative is computed here, so re-running after a fresh scrape updates the story.
Usage: python3 tools/build_intel.py [path/to/All_Brands_Google_Ads.xlsx]
"""
import collections, glob, json, os, re, statistics, sys
from datetime import date, timedelta

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XLSX = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/Downloads/All_Brands_Google_Ads.xlsx')
OUT = os.path.join(ROOT, 'regional-data', 'intel.json')

SLUGS = {'malabar': 'Malabar', 'grt': 'GRT', 'kalyan-jewellers': 'Kalyan Jewellers', 'joy-alukkas': 'Joy Alukkas',
         'jos-alukkas': 'Jos Alukkas', 'bhima': 'Bhima', 'khazana': 'Khazana', 'lalitha': 'Lalitha', 'thangamayil': 'Thangamayil'}
GNAME = {'Bhima Gold': 'Bhima', 'Bhima Jewellers': 'Bhima', 'Joy Alukkas India': 'Joy Alukkas', 'Khazana Jewellery': 'Khazana', 'Lalithaa': 'Lalitha'}
NAME2SLUG = {v: k for k, v in SLUGS.items()}

# 2026 calendar (approximate dates; regional festivals that move jewellery demand).
FESTIVALS = [('2026-01-14', 'Pongal / Sankranti'), ('2026-03-19', 'Ugadi'), ('2026-04-14', 'Tamil New Year'),
             ('2026-04-19', 'Akshaya Tritiya'), ('2026-07-17', 'Aadi begins'), ('2026-08-03', 'Aadi Perukku'),
             ('2026-08-21', 'Varalakshmi'), ('2026-08-26', 'Onam'), ('2026-09-14', 'Ganesh Chaturthi'),
             ('2026-10-11', 'Navratri'), ('2026-11-06', 'Dhanteras'), ('2026-11-08', 'Diwali')]
DIWALI = date(2026, 11, 8)
META_SNAPSHOT = '2026-11-07'
RECENT_FROM = '2026-10-08'  # last 30 days of the Meta snapshot


def split(v):
    return [x.strip() for x in str(v or '').split(',') if x.strip() and x.strip() != "Men's"]  # "Men's" is a known false tag


def mname(p):
    return pd.Period(p).strftime('%B %Y')


def pct(a, b):
    return round(100 * a / b) if b else 0


# ---------------------------------------------------------------- load
B = {}
for f in sorted(glob.glob(os.path.join(ROOT, 'regional-data', '*.json'))):
    k = os.path.basename(f)[:-5]
    if k in SLUGS:
        B[k] = json.load(open(f))

g = pd.read_excel(XLSX, sheet_name='All ads')
g['Brand'] = g['Brand'].replace(GNAME)
for c in ('First shown', 'Last shown'):
    g[c] = pd.to_datetime(g[c], errors='coerce')
g = g.dropna(subset=['First shown'])
g['Last shown'] = g['Last shown'].fillna(g['First shown'])
CRAWL = g['Last shown'].max().date()

# ---------------------------------------------------------------- Google time series
WEEKS = list(pd.date_range('2025-11-03', '2026-11-02', freq='W-MON'))
MONTHS = list(pd.period_range('2025-11', '2026-10', freq='M'))
weekly, monthly, gstats = {}, {}, {}
for name, gg in g.groupby('Brand'):
    s = NAME2SLUG[name]
    act = [int(((gg['First shown'] <= w + pd.Timedelta(days=6)) & (gg['Last shown'] >= w)).sum()) for w in WEEKS]
    new = [int(((gg['First shown'] >= w) & (gg['First shown'] < w + pd.Timedelta(days=7))).sum()) for w in WEEKS]
    mon = [int(((gg['First shown'] <= m.end_time) & (gg['Last shown'] >= m.start_time)).sum()) for m in MONTHS]
    weekly[s] = {'active': act, 'new': new}
    monthly[s] = mon
    mix = gg['Ad type'].value_counts()
    tot = int(mix.sum())
    # Diwali ramp: first week from 1 Aug where new creatives >= 2x the Jun-Jul weekly median (and >= 8).
    base_ix = [i for i, w in enumerate(WEEKS) if pd.Timestamp('2026-06-01') <= w < pd.Timestamp('2026-08-01')]
    base = statistics.median([new[i] for i in base_ix]) if base_ix else 0
    ramp = None
    for i, w in enumerate(WEEKS):
        if w >= pd.Timestamp('2026-09-07') and new[i] >= max(8, 2 * base):
            ramp = w.date(); break
    yt = gg[gg['YouTube URL'].notna()].drop_duplicates('YouTube URL')
    gstats[s] = {
        'total': tot,
        'search': pct(int(mix.get('Search / text ad', 0)) + int(mix.get('Shopping (product listing)', 0)), tot),
        'video': pct(int(mix.get('YouTube video', 0)) + int(mix.get('Video (no YouTube link)', 0)), tot),
        'display': pct(int(mix.get('Display / image ad', 0)), tot),
        'maps': pct(int(mix.get('Google Maps / Local store ad', 0)), tot),
        'peak_month': str(MONTHS[max(range(len(mon)), key=lambda i: mon[i])]),
        'peak_val': max(mon), 'trough_month': str(MONTHS[min(range(len(mon)), key=lambda i: mon[i])]),
        'may_wk': round(statistics.mean(act[26:30])) if len(act) > 30 else 0,   # May 2026 weeks
        'oct_wk': round(statistics.mean(act[-5:-1])),                          # Oct 2026 weeks
        'ramp_week': ramp.isoformat() if ramp else None,
        'ramp_weeks_before_diwali': round((DIWALI - ramp).days / 7) if ramp else None,
        'dark_weeks': sum(1 for a in act[:-1] if a <= 3),
        'videos': int(len(yt)),
        'video_views': int(yt['Views'].fillna(0).sum()),
    }

# Regional-language share of voice on YouTube (unique videos and their views).
yt_all = g[g['YouTube URL'].notna()].drop_duplicates(['Brand', 'YouTube URL'])
SOV = {}
for lang in ('Tamil', 'Telugu'):
    t = yt_all[yt_all['Spoken language'] == lang].groupby('Brand').agg(videos=('YouTube URL', 'count'), views=('Views', 'sum'))
    tv, tn = float(t['views'].sum()), int(t['videos'].sum())
    rows = [{'slug': NAME2SLUG[b], 'name': b, 'videos': int(r.videos), 'views': int(r.views),
             'view_share': round(100 * r.views / tv, 1), 'video_share': round(100 * r.videos / tn, 1),
             'views_per_video': int(r.views / r.videos)} for b, r in t.iterrows()]
    rows.sort(key=lambda r: -r['views'])
    SOV[lang] = {'videos': tn, 'views': int(tv), 'brands': rows}

# ---------------------------------------------------------------- Meta: live snapshot, last 30 days vs earlier
DIMS = [('Themes', 'Message'), ('Format', 'Format'), ('CTA Button', 'CTA'), ('Landing Page Type', 'Destination'), ('Festival', 'Occasion')]
meta = {}
for s, d in B.items():
    m = d['meta']; ix = {c: i for i, c in enumerate(m['cols'])}; R = m['rows']
    col = lambda r, c: r[ix[c]]
    rec = [r for r in R if (col(r, 'Started') or '') >= RECENT_FROM]
    old = [r for r in R if (col(r, 'Started') or '') < RECENT_FROM]

    def mix(rs, c):
        cnt = collections.Counter(x for r in rs for x in split(col(r, c)))
        return {k: pct(v, len(rs)) for k, v in cnt.items()} if rs else {}

    shifts = []
    if len(rec) >= 8 and len(old) >= 8:
        for c, label in DIMS:
            a, b = mix(old, c), mix(rec, c)
            for k in set(a) | set(b):
                dlt = b.get(k, 0) - a.get(k, 0)
                if abs(dlt) >= 20:
                    shifts.append({'dim': label, 'what': k, 'before': a.get(k, 0), 'after': b.get(k, 0), 'delta': dlt})
        shifts.sort(key=lambda x: -abs(x['delta']))
    spoken = collections.Counter(col(r, 'Spoken Language (video)') for r in R)
    cap = collections.Counter(col(r, 'Caption Language') for r in R)
    cta = collections.Counter(col(r, 'CTA Button') for r in R)
    land = collections.Counter(col(r, 'Landing Page Type') for r in R)
    n = len(R)
    utm = collections.defaultdict(list)
    for r in R:
        if col(r, 'UTM Campaign') and '{{' not in col(r, 'UTM Campaign'):
            utm[col(r, 'UTM Campaign')].append(col(r, 'Started') or '')
    camps = sorted(({'name': k, 'ads': len(v), 'first': min(v)} for k, v in utm.items()), key=lambda x: -x['ads'])
    longest = sorted(R, key=lambda r: -(col(r, 'Days Running') or 0))[:3]
    offers = [col(r, 'Offer %') for r in R if col(r, 'Offer %')]
    meta[s] = {
        'live': n, 'recent': len(rec), 'recent_pct': pct(len(rec), n),
        'shifts': shifts[:6],
        'tamil': sum(1 for r in R if 'Tamil' in (col(r, 'Spoken Language (video)') or '', col(r, 'Caption Language') or '')),
        'telugu': sum(1 for r in R if 'Telugu' in (col(r, 'Spoken Language (video)') or '', col(r, 'Caption Language') or '')),
        'creator_ads': sum(1 for r in R if 'Creator Partnership' in str(col(r, 'Format'))),
        'creator_ads_recent': sum(1 for r in rec if 'Creator Partnership' in str(col(r, 'Format'))),
        'soft_cta': pct(cta.get('Learn More', 0) + cta.get('See Details', 0), n),
        'messenger': pct(land.get('Facebook / Messenger', 0), n),
        'store': pct(land.get('Store Locator', 0), n),
        'ecom': pct(land.get('Product Page (PDP)', 0) + land.get('Category / Collection Page', 0), n),
        'instagram': pct(land.get('Instagram', 0), n),
        'landing': pct(land.get('Landing Page', 0) + land.get('Homepage', 0), n),
        'call': cta.get('Call Now', 0),
        'dco': pct(sum(1 for r in R if 'Dynamic' in str(col(r, 'Format'))), n),
        'video': pct(sum(1 for r in R if 'Video' in str(col(r, 'Format'))), n),
        'median_offer': statistics.median(offers) if offers else None,
        'campaigns': camps[:8],
        'evergreen': [{'days': col(r, 'Days Running') or 0, 'hook': (col(r, 'Hook (first line)') or col(r, 'Headline') or '')[:110],
                       'format': col(r, 'Format'), 'link': col(r, 'Ad Library Link')} for r in longest],
        'recent_hooks': list(dict.fromkeys((col(r, 'Hook (first line)') or '').strip()[:110] for r in rec if col(r, 'Hook (first line)')))[:5],
    }

# ---------------------------------------------------------------- creators
TIER_ORDER = ['Nano', 'Micro', 'Mid', 'Macro', 'Mega']
who = collections.defaultdict(set)
creators, posts_all = {}, []
for s, d in B.items():
    cs = d['creators']
    p = d['posts']; ix = {c: i for i, c in enumerate(p['cols'])}
    rows = p['rows']
    for c in cs:
        if c['creator'].lower() not in ('@not found', ''):
            who[c['creator'].lower()].add(s)
    verd = collections.Counter(r[ix['Boost Verdict']] for r in rows)
    boosted = verd.get('Likely boosted', 0) + verd.get('Possibly boosted', 0)
    regional = sum(1 for c in cs if set(c['langs']) & {'Tamil', 'Telugu'})
    telugu_c = sum(1 for c in cs if 'Telugu' in c['langs'])
    tamil_c = sum(1 for c in cs if 'Tamil' in c['langs'])
    tiers = collections.Counter(c['tier'] for c in cs)
    last30 = [r for r in rows if (r[ix['Post Date']] or '') >= RECENT_FROM]
    for r in rows:
        posts_all.append({'v': r[ix['Boost Verdict']], 'views': r[ix['Views']] or 0, 'lr': r[ix['Like-to-View %']]})
    creators[s] = {
        'creators': len(cs), 'posts': len(rows), 'boosted': boosted, 'boosted_pct': pct(boosted, len(rows)),
        'regional': regional, 'regional_pct': pct(regional, len(cs)), 'telugu': telugu_c, 'tamil': tamil_c,
        'tiers': {t: tiers.get(t, 0) for t in TIER_ORDER},
        'mega_pct': pct(tiers.get('Mega', 0), len(cs)),
        'views': sum(c['views'] for c in cs),
        'top': [{'handle': c['creator'], 'tier': c['tier'], 'followers': c['followers'], 'views': c['views'],
                 'verdict': next(iter(c['verdicts']), '')} for c in sorted(cs, key=lambda c: -c['views'])[:3]],
        'last30': len(last30),
        'meta_partners': len([m for m in d['meta_creators'] if SLUGS[s].split()[0].lower() not in m['page'].lower()]),
    }
shared = sorted(([h, sorted(SLUGS[x] for x in b)] for h, b in who.items() if len(b) > 1), key=lambda x: -len(x[1]))


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else 0


boost_econ = {}
for label, keys in (('Boosted', ('Likely boosted', 'Possibly boosted')), ('Organic', ('Organic',)), ('Organic outperformance', ('Organic outperformance',))):
    ps = [p for p in posts_all if p['v'] in keys]
    boost_econ[label] = {'posts': len(ps), 'median_views': int(med([p['views'] for p in ps])), 'median_like_rate': round(med([p['lr'] for p in ps]), 2)}

# ---------------------------------------------------------------- moves feed (dated events)
moves = []
for s in SLUGS:
    w = weekly.get(s)
    if w:
        base = statistics.median([x for x in w['new'][:-1]] or [0])
        for i, wk in enumerate(WEEKS[:-1]):
            if wk < pd.Timestamp('2026-06-01'):
                continue
            n = w['new'][i]
            if n >= max(25, 3 * base):
                moves.append({'date': wk.date().isoformat(), 'brand': s, 'ch': 'google', 'size': n,
                              'text': f"Launched {n:,} new Google creatives in one week ({round(n / base) if base else n}× its usual weekly pace)"})
    for c in meta[s]['campaigns']:
        if c['first'] >= '2026-09-15' and c['ads'] >= 4:
            moves.append({'date': c['first'], 'brand': s, 'ch': 'meta', 'size': c['ads'], 'text': f"New Meta campaign “{c['name']}” ({c['ads']} live ads)"})
    for sh in meta[s]['shifts'][:2]:
        moves.append({'date': RECENT_FROM, 'brand': s, 'ch': 'meta', 'size': abs(sh['delta']), 'shift': True,
                      'text': f"{sh['dim']} shift: “{sh['what']}” went from {sh['before']}% to {sh['after']}% of Meta ads launched in the last 30 days"})
yt_new = yt_all[yt_all['First shown'] >= pd.Timestamp(CRAWL - timedelta(days=45))].sort_values('Views', ascending=False)
for b, gb in yt_new.groupby('Brand'):
    r = gb.iloc[0]
    if (r['Views'] or 0) >= 1e6:
        title = str(r['YouTube title'])
        what = f"a {r['Spoken language']} film" if re.search(r'\.(mp4|mov)|_\d{4}-\d\d', title) else f"“{title[:80]}”"
        moves.append({'date': r['First shown'].date().isoformat(), 'brand': NAME2SLUG[b], 'ch': 'youtube', 'size': int(r['Views']),
                      'text': f"YouTube ad {what} went live ({int(r['Views']) / 1e6:.1f}M views, {r['Spoken language']})", 'url': r['YouTube URL']})
for s, d in B.items():
    p = d['posts']; ix = {c: i for i, c in enumerate(p['cols'])}
    seen = {}
    for r in p['rows']:  # a co-authored post appears once per co-author; merge them
        if (r[ix['Post Date']] or '') >= '2026-10-01' and (r[ix['Views']] or 0) >= 1e6:
            seen.setdefault(r[ix['Post Link']] or id(r), []).append(r)
    for link, rs in seen.items():
        r = max(rs, key=lambda x: x[ix['Followers']] or 0)
        names = ', '.join(dict.fromkeys(x[ix['Creator']] for x in rs))
        moves.append({'date': r[ix['Post Date']], 'brand': s, 'ch': 'creator', 'size': r[ix['Views']],
                      'text': f"Creator collab with {names} ({(r[ix['Followers']] or 0):,} followers): {(r[ix['Views']] or 0) / 1e6:.1f}M views, {r[ix['Boost Verdict']].lower()}",
                      'url': link if isinstance(link, str) else None})
moves.sort(key=lambda m: (m['date'], m['size']), reverse=True)

# ---------------------------------------------------------------- narrative
G, M, C = gstats, meta, creators
ta, te = SOV['Tamil'], SOV['Telugu']
ta_top, te_top = ta['brands'][0], te['brands'][0]
thv = next(r for r in ta['brands'] if r['slug'] == 'thangamayil')
lal = next(r for r in ta['brands'] if r['slug'] == 'lalitha')
be = boost_econ
shared_n = len(shared)
aadi = {s: monthly[s][MONTHS.index(pd.Period('2026-07'))] + monthly[s][MONTHS.index(pd.Period('2026-08'))] for s in monthly}
oct_ = {s: monthly[s][MONTHS.index(pd.Period('2026-10'))] for s in monthly}
mal_x = round(G['malabar']['oct_wk'] / max(1, G['malabar']['may_wk']), 1)
telugu_meta = sum(M[s]['telugu'] for s in M)
n_creators = sum(C[s]['creators'] for s in C)
n_telugu_c = sum(C[s]['telugu'] for s in C)
n_tamil_c = sum(C[s]['tamil'] for s in C)
live_meta = sum(M[s]['live'] for s in M)
calls = sum(M[s]['call'] for s in M)
nat_regional = {s: M[s]['tamil'] + M[s]['telugu'] for s in M}

BLUF = (f"South India jewellery is a two-speed market. Malabar and Kalyan buy national scale and translate it; "
        f"GRT, Thangamayil and Khazana win the regional-language conversation. GRT alone holds {ta_top['view_share']:.0f}% of Tamil "
        f"and {te_top['view_share']:.0f}% of Telugu YouTube ad views, but almost every Telugu ad in the market is a dub. "
        f"The openings for a challenger are native Telugu creative and creators, the regional festival calendar the national brands skip, "
        f"and a creator programme picked on organic performance rather than paid reach.")

INSIGHTS = [
    {
        'id': 'regional-reach', 'kicker': 'Share of voice', 'title': f"GRT owns regional-language reach in both states, not the brand with the most Tamil ads",
        'finding': f"On YouTube, GRT's {ta_top['videos']} Tamil films earned {ta_top['views'] / 1e6:.0f}M views ({ta_top['view_share']:.0f}% of all Tamil ad views) and its {te_top['videos']} Telugu films {te_top['views'] / 1e6:.0f}M ({te_top['view_share']:.0f}% of Telugu). "
                   f"Thangamayil makes {thv['video_share']:.0f}% of the Tamil videos ({thv['videos']}) but gets {thv['view_share']:.0f}% of the views, about {thv['views_per_video'] / 1e3:.0f}K per video against GRT's {ta_top['views_per_video'] / 1e6:.1f}M.",
        'so_what': "Two different ways to play: GRT puts heavy media behind a few hero films, while Thangamayil runs hundreds of town- and offer-specific cutdowns at low weight. Counting ads makes Thangamayil look dominant; counting reach shows GRT is the brand to beat.",
        'now_what': "Benchmark the client against GRT on reach and against Thangamayil on relevance. Plan 3–4 hero regional films a year with real weight behind them, and use cheap localised cutdowns only for store and offer messages.",
        'confidence': 'High', 'basis': f"{ta['videos'] + te['videos']} unique Tamil and Telugu YouTube ad videos; YouTube view counts (mostly paid).",
        'chart': 'sov',
    },
    {
        'id': 'telugu-gap', 'kicker': 'White space · AP/TS', 'title': "Telugu is reached with dubs; nobody speaks to AP/TS natively at scale",
        'finding': f"The market ran {te['videos']} Telugu ad videos against {ta['videos']} Tamil ones. Only Khazana is Telugu-first ({next(r for r in te['brands'] if r['slug'] == 'khazana')['videos']} videos, {next(r for r in te['brands'] if r['slug'] == 'khazana')['views'] / 1e6:.0f}M views); the rest dub a Tamil or pan-India master. "
                   f"Across {n_creators} brand–creator partnerships, {n_telugu_c} speak Telugu on camera (against {n_tamil_c} Tamil), and only {telugu_meta} of {live_meta:,} live Meta ads carry Telugu speech or captions.",
        'so_what': "AP/Telangana has no Thangamayil equivalent, a brand that writes for the region in its own voice. Dubbed films earn reach but not affinity, and a native brand can take the affinity position while spending less.",
        'now_what': "Pitch a Telugu-first programme: scripts written in Telugu, Telugu creators (couples, family and finance voices), timed to Sankranti, Ugadi, Ashadam and Sravana Masam, with the rupee offer inside the first 3 seconds.",
        'confidence': 'High', 'basis': 'Spoken-language detection on every downloadable video (Groq Whisper) plus Meta caption language.',
        'chart': 'lang',
    },
    {
        'id': 'calendar', 'kicker': 'Media calendar', 'title': "Regional brands peak in Aadi, while national brands save everything for Diwali",
        'finding': f"Thangamayil's biggest Google month of the year was {mname(G['thangamayil']['peak_month'])} ({G['thangamayil']['peak_val']} live creatives), during Aadi, not Diwali. GRT peaked in {mname(G['grt']['peak_month'])} ({G['grt']['peak_val']}). "
                   f"Malabar went from about {G['malabar']['may_wk']} live creatives a week in May to {G['malabar']['oct_wk']:,} in October ({mal_x}×), and Kalyan is nearly absent from Google outside Diwali ({G['kalyan-jewellers']['dark_weeks']} weeks at or near zero in the last year). "
                   f"Lead times into Diwali: Malabar started building {G['malabar']['ramp_weeks_before_diwali']} weeks out, Kalyan {G['kalyan-jewellers']['ramp_weeks_before_diwali']} and Joy {G['joy-alukkas']['ramp_weeks_before_diwali']}.",
        'so_what': "Diwali is the most expensive auction of the year, because every brand ramps at once. In Aadi, Varalakshmi, Ugadi and Sankranti, only the regional specialists are bidding, so a challenger buys share of voice more cheaply then.",
        'now_what': "Build an always-on base plus regional-festival flights, which GRT and Thangamayil already do. Go in ahead of the national brands, and don't try to outspend Malabar in the two weeks before Diwali.",
        'confidence': 'Medium', 'basis': 'Google Ads Transparency first/last-shown dates per creative, Nov 2025 to Nov 2026. Active creatives measure activity, not spend.',
        'chart': 'calendar',
    },
    {
        'id': 'creators', 'kicker': 'Influencer', 'title': "Boosting buys views, not engagement, and rivals share the same creators",
        'finding': f"Across {sum(C[s]['posts'] for s in C)} creator collab posts, the likely-boosted ones had a median {be['Boosted']['median_views'] / 1e6:.1f}M views at a {be['Boosted']['median_like_rate']}% like rate. "
                   f"Organic posts had {be['Organic']['median_views'] / 1e3:.0f}K at {be['Organic']['median_like_rate']}%, and organic standouts {be['Organic outperformance']['median_views'] / 1e3:.0f}K at {be['Organic outperformance']['median_like_rate']}%. "
                   f"{C['thangamayil']['boosted_pct']}% of Thangamayil's collabs and {C['bhima']['boosted_pct']}% of Bhima's look boosted. {shared_n} creators posted for two or more competing jewellers this year.",
        'so_what': "Many brands pay twice, once for the creator and again to push a post the creator's own audience didn't respond to. Creators shared between jewellers also blur which brand people remember.",
        'now_what': "Sell a creator programme picked on each creator's own baseline. Boost only the posts whose like rate holds up, and agree category exclusivity with the top regional creators before the festive season.",
        'confidence': 'Medium', 'basis': "Each post benchmarked against that creator's last 10 non-collab reels. \"Boosted\" is inferred, not confirmed by Meta.",
        'chart': 'boost',
    },
    {
        'id': 'funnel', 'kicker': 'Conversion', 'title': "Everyone sends traffic to the store; nobody runs a phone or WhatsApp funnel",
        'finding': f"Kalyan sends {M['kalyan-jewellers']['messenger']}% of its Meta ads to Messenger and Joy {M['joy-alukkas']['messenger']}%. Khazana sends {M['khazana']['store']}% to a store locator, while GRT and Jos push 'Shop Now' to product pages. "
                   f"Only {calls} of {live_meta:,} live Meta ads use Call Now. On Google, Bhima is the only brand buying city-level gold-rate search at scale ({G['bhima']['search']}% of its {G['bhima']['total']:,} ads are search).",
        'so_what': "Gold is bought in person after a phone call or a visit, especially in Tier 2/3 towns. Soft CTAs into Messenger and product pages don't fit how this customer actually buys.",
        'now_what': "Propose click-to-WhatsApp and call ads with a store-level gold-rate message, paired with city-level search and Google Maps store ads. Measure footfall and calls, not clicks.",
        'confidence': 'High', 'basis': 'CTA and destination of every live Meta ad; Google ad-type mix.',
        'chart': 'funnel',
    },
    {
        'id': 'diwali-moves', 'kicker': 'Last 30 days', 'title': "What changed going into Diwali: everyone moved to offers, and two brands moved to creators",
        'finding': f"{M['malabar']['recent']} of Malabar's {M['malabar']['live']:,} live Meta ads were launched in the last 30 days. Khazana launched {M['khazana']['recent']} of its {M['khazana']['live']} in the same window, as state-split reach campaigns for TN, TS, AP and KA. "
                   f"Kalyan made creator partnerships {pct(M['kalyan-jewellers']['creator_ads_recent'], M['kalyan-jewellers']['recent'])}% of its new ads, up from almost none. Thangamayil put {M['thangamayil']['creator_ads_recent']} creator-partnership ads live, and Joy now stacks 50% off making charges with savings-scheme and gold-exchange offers in one ad.",
        'so_what': "The festive playbook has converged: a deep making-charge discount, old-gold exchange and creator proof. Once everyone runs the same offer, the offer stops setting anyone apart.",
        'now_what': "Put the client's festive message on something competitors can't copy overnight: native-language storytelling, a named regional festival property like GRT's 'Swarna Deepavali', or a trust promise like Lalitha's price comparison.",
        'confidence': 'High', 'basis': f"Meta Ad Library live snapshot ({META_SNAPSHOT}); the launch date of every live ad.",
        'chart': 'shifts',
    },
]

OPPS = [
    {'title': 'Telugu-native creator programme', 'market': 'AP/TS', 'lane': 'Influencer',
     'why': f"{n_telugu_c} of {n_creators} creators in the market speak Telugu, and almost all of the {te['videos']} Telugu ad videos are dubs.",
     'play': '15–20 Telugu micro and mid creators (family, couples, money talk), each with a short offer-led reel; boost only the top 20% by like rate.'},
    {'title': 'Own a regional festival property', 'market': 'TN + AP/TS', 'lane': 'Paid + Influencer',
     'why': f"Aadi is Thangamayil's peak month and GRT's peak is August; Malabar and Kalyan are quiet then.",
     'play': 'A named property each for Aadi, Varalakshmi, Sankranti and Ugadi, with creators seeded 2 weeks ahead, YouTube hero films and Maps ads near stores.'},
    {'title': 'Organic-first creator selection', 'market': 'Both', 'lane': 'Influencer',
     'why': f"Boosted collabs: {be['Boosted']['median_like_rate']}% like rate. Organic standouts: {be['Organic outperformance']['median_like_rate']}%.",
     'play': "Score every creator against their own baseline before paying them, and put boost budget only on proven posts. The lookup tool already computes this."},
    {'title': 'Phone and WhatsApp funnel for Tier 2/3', 'market': 'Both', 'lane': 'Paid',
     'why': f"Only {calls} live Meta ads in the market use Call Now, so the channel is uncontested.",
     'play': 'Click-to-WhatsApp and call ads with the gold rate in the creative, plus city gold-rate search and Maps store ads. Report calls and footfall.'},
    {'title': 'Trust and liquidity messaging', 'market': 'Both', 'lane': 'Paid',
     'why': "Joy is the only brand saying 'sell, don't pledge', and Lalitha the only one saying 'compare our estimate'. Both are long-running and high-reach.",
     'play': 'Take one of the two open territories and say it in the regional language, away from the crowded discount messages.'},
]

ARCH = {
    'malabar': ('The volume machine', 'Always-on catalogue at global scale, diamond-led, dubbed into regional languages', 3,
                [f"Only {nat_regional['malabar']} of {M['malabar']['live']:,} live Meta ads are in Tamil or Telugu", f"Median Meta ad lives a few days, so it rotates products rather than telling a story", "Its creators are mostly English, Hindi and Bengali, not South Indian"],
                ["Compete on relevance, not volume: native-language creative and local creators", "Avoid the last 2 weeks before Diwali, when Malabar's weight is highest"]),
    'grt': ('The regional reach leader', 'Tamil-first, festival-named campaigns, split by state, run by several agencies', 3,
            [f"Media is split across at least 4 agencies (MbF, WPP, Schbang, Diginfluenz)", f"{C['grt']['mega_pct']}% of its creators are Mega accounts, which is expensive reach", f"Heavy catalogue automation ({M['grt']['dco']}% of live Meta ads are dynamic)"],
            ["Match its festival naming with a stronger native story", "Win on creator efficiency: mid-tier regional creators with organic proof"]),
    'thangamayil': ('The native Tamil specialist', '100% Tamil, Aadi-led calendar, creator partnership ads as a core format', 2,
                    ["Tamil Nadu only, with nothing in Telugu", f"Low weight per video (about {thv['views_per_video'] / 1e3:.0f}K views each)", f"{C['thangamayil']['boosted_pct']}% of its collabs look boosted, and boosted posts engage poorly"],
                    ["In TN, beat it on reach per film; in AP/TS it isn't present", "Copy what works (town names, colloquial scripts) at higher craft"]),
    'kalyan-jewellers': ('The national celebrity brand', 'Celebrity films and Messenger lead-gen; switches Google on only for Diwali', 2,
                         [f"Almost no Tamil or Telugu video ({SOV['Tamil']['brands'] and next((r['videos'] for r in ta['brands'] if r['slug'] == 'kalyan-jewellers'), 0)} Tamil, {next((r['videos'] for r in te['brands'] if r['slug'] == 'kalyan-jewellers'), 0)} Telugu)", f"Dark or near-dark on Google for {G['kalyan-jewellers']['dark_weeks']} weeks of the year", "New creators are national lifestyle accounts, not regional voices"],
                         ["Take Google search and YouTube in the months Kalyan is off", "Answer its 'trust certificate' message with local proof"]),
    'joy-alukkas': ('The offer stacker', 'Deep making-charge offers, savings schemes and gold liquidity, dubbed into 8 languages', 2,
                    ["Turns off and on: dark months on Google between flights", "One master film dubbed everywhere, with nothing native", "Lead-gen with a quote form is slow for walk-in buyers"],
                    ["Show up in Joy's dark weeks", "Its 'sell, don't pledge' message works; a regional-language version is open"]),
    'jos-alukkas': ('The catalogue retailer', 'Agency-run (Dentsu) product feeds, store Maps ads, lucky-draw promotions', 1,
                    ["No Tamil or Telugu video at all", "Mostly product feeds with very little brand story", "Lucky draws and gifts rather than a reason to choose Jos"],
                    ["Win on storytelling and creators; Jos has little of either", "Contest its Maps presence in TN and AP towns"]),
    'khazana': ('The Diwali sprinter', 'Telugu-first, state-split reach campaigns, Great Diamond Sale', 2,
                [f"{M['khazana']['recent']} of {M['khazana']['live']} live Meta ads launched in the last 30 days, so it is silent off-season", f"Only {C['khazana']['creators']} creators found", "Store-locator funnel with no lead capture"],
                ["Own Telugu in the months Khazana is silent", "Build the always-on Telugu creator presence Khazana lacks"]),
    'bhima': ('The search harvester', 'City-level gold-rate search at scale, heritage ("101 years") brand films', 2,
              ["Kerala and Karnataka lead its creative; Tamil and Telugu are secondary", f"{C['bhima']['boosted_pct']}% of its creator posts look boosted", "Heritage message with little offer clarity on video"],
              ["Contest its city gold-rate searches in Vijayawada, Chennai, Hosur and Rajahmundry", "Use regional creators where Bhima uses English ones"]),
    'lalitha': ('The founder-led disruptor', 'A founder monologue, price-comparison promise and tiny media weight', 1,
                [f"Very low volume ({G['lalitha']['total']} Google ads, {M['lalitha']['live']} live Meta ads)", "Depends on one personality", "Has just started savings-scheme ads in Telugu and Kannada, which looks like expansion"],
                ["Its reach per film is the highest in the market, so trust-led native storytelling works", "Watch its move into AP and Karnataka"]),
}

brands = []
for s, name in SLUGS.items():
    a = ARCH[s]
    brands.append({
        'slug': s, 'name': name, 'archetype': a[0], 'strategy': a[1], 'threat': a[2], 'weak': a[3], 'beat': a[4],
        'google': G.get(s), 'meta': M[s], 'creators': C[s],
        'tamil': next((r for r in ta['brands'] if r['slug'] == s), None), 'telugu': next((r for r in te['brands'] if r['slug'] == s), None),
        'moves': [m for m in moves if m['brand'] == s][:8],
    })

out = {
    'generated': date.today().isoformat(), 'crawl': CRAWL.isoformat(), 'meta_snapshot': META_SNAPSHOT, 'recent_from': RECENT_FROM,
    'bluf': BLUF, 'insights': INSIGHTS, 'opportunities': OPPS, 'brands': brands,
    'sov': SOV, 'boost_econ': boost_econ, 'shared_creators': shared,
    'weeks': [w.date().isoformat() for w in WEEKS], 'weekly': weekly,
    'months': [str(m) for m in MONTHS], 'monthly': monthly,
    'festivals': [{'date': d, 'label': l} for d, l in FESTIVALS],
    'moves': moves[:80],
    'method': [
        ['Google Ads Transparency', f"{len(g):,} creatives with first- and last-shown dates (crawl to {CRAWL}). 'Live creatives in a week' counts creatives shown that week. It measures activity, not spend."],
        ['Meta Ad Library', f"{live_meta:,} ads live on {META_SNAPSHOT}. India keeps only running ads, so 'launched in the last 30 days' is complete, but older history is not."],
        ['YouTube', f"{len(yt_all):,} unique ad videos. Language comes from the audio; views are lifetime YouTube views and mostly paid."],
        ['Instagram creators', f"{sum(C[s]['posts'] for s in C)} collab posts, each benchmarked against that creator's own last 10 reels. 'Boosted' is inferred from views far above normal with a like rate far below."],
        ['Calendar', '2026 festival dates are approximate and shown as markers only.'],
    ],
}
json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'), default=str)
print(f"wrote {OUT} ({os.path.getsize(OUT) / 1024:.0f} KB): {len(INSIGHTS)} insights, {len(moves)} moves, crawl {CRAWL}")
