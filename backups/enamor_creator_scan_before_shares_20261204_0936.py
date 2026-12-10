"""Enamor Creator List, GRT's logic (tools/creator_list.py). `scan`: each creator's own latest ~24 posts + Reels tab plays and
followers (resumable, projects/enamor/creator_scan.json). `build`: branded (Enamor set) / other branded / organic, usual engagement,
comments, views -> projects/enamor/creator_list.json, read by src/pages/project/ProjectCreators.jsx."""
import json, os, re, sys, time, statistics, collections
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.dirname(os.path.dirname(HERE)); P = f'{D}/projects/enamor'
sys.path.insert(0, os.path.dirname(HERE))
import creator_list as CL
sys.path.insert(0, HERE)
from products import products as product_of
G = json.load(open(f'{P}/gaps.json'))
OWN = {b['ig'] for b in G['brands']}
CL.SCAN = f'{P}/creator_scan.json'
CL.BRANDY = re.compile(r'enamor|underneat|nykd|victoriassecret|amante|wacoal|zivame|jockey|clovia|triumph|marks.?spencer|hunkemoller|bummer', re.I)
CL.SHOPNAME = re.compile(r'lingerie (?:store|shop|brand)|innerwear (?:store|shop|brand)|fashion store', re.I)   # a creator named 'Lingerie · Wellness' is a person
ITEMS = [x for x in G['items'] if x.get('src') == 'ig' and x.get('creator')]


def brand_posts():
    cre = collections.defaultdict(list)
    for x in ITEMS:
        cre[x['creator']].append(x)
    return OWN, cre


CL.brand_posts = brand_posts
CL.lookups = lambda: {}


def er(r, f):
    if not f or r.get('likes') is None or r.get('likes_hidden') or (r['likes'] <= 3 and (r.get('views') or 0) > 1000):
        return None
    v = round(100 * ((r.get('likes') or 0) + (r.get('comments') or 0)) / f, 2)
    return v if v <= 100 else None   # above 100 is not a real rate: the page shows "100%+" from likes and followers


def build():
    sc = CL.load(); _, cre = brand_posts()
    WHY = json.load(open(f'{P}/creator_why.json')) if os.path.exists(f'{P}/creator_why.json') else {}
    # projects/enamor/followers_manual.csv: follower counts typed in by hand (column followers_correct) win over every other source
    import csv
    MAN = {}
    if os.path.exists(f'{P}/followers_manual.csv'):
        for r in csv.DictReader(open(f'{P}/followers_manual.csv')):
            v = re.sub(r'[^0-9]', '', r.get('followers_correct') or '')
            if v: MAN[r['handle'].strip().lstrip('@')] = int(v)
    who = {}
    for c in G['creators']:
        if c.get('h'):
            w = who.setdefault(c['h'], {}); w['n'] = w.get('n') or c.get('n'); w['fol'] = w.get('fol') or c.get('fol'); w['uv'] = w.get('uv') or c.get('uv'); w['av'] = w.get('av') or c.get('av')
    out = []
    for h, xs in cre.items():
        s, u = sc.get(h, {}), who.get(h, {})
        f = MAN.get(h) or s.get('followers') or next((x['fol'] for x in xs if x.get('fol')), None) or u.get('fol')
        bp = {}
        for x in xs:
            code = x['id'].replace('ig_', '')
            bp[code] = {'code': code, 'brand': x['s'], 'date': x['d'], 'kind': x.get('k'), 'views': x.get('views'), 'likes': x.get('likes'),
                        'comments': x.get('comments'), 'paid': bool(x.get('paid')), 'caption': (x.get('cap') or '')[:220],
                        'said': (x.get('said') or '')[:300], 'url': x.get('url'),
                        'products': product_of(' '.join([x.get('cap') or '', x.get('head') or '', x.get('said') or ''])),
                        'm': 'v' if (x.get('media') or {}).get('vid') else 'i' if (x.get('media') or {}).get('img') else None}
        org, other = [], []
        for x in (s.get('posts') or {}).values():
            if x['code'] in bp or x.get('pinned'):
                continue
            partners = [a for a in (x.get('sponsors') or []) + (x.get('coauthors') or []) if a != h]
            row = {'code': x['code'], 'date': time.strftime('%Y-%m-%d', time.gmtime(x.get('taken_at') or 0)), 'kind': x.get('kind'),
                   'views': x.get('views'), 'likes': x.get('likes'), 'comments': x.get('comments'), 'caption': (x.get('caption') or '')[:220],
                   'url': x.get('post_url'), 'with': partners, 'm': None, 'likes_hidden': x.get('likes_hidden')}
            brandish = any(a in OWN or CL.acct(a, '') != 'creator' or CL.BIZ.search(a) for a in partners)
            (other if x.get('is_paid_partnership') or x.get('sponsors') or brandish or CL.AD.search(x.get('caption') or '') else org).append(row)
        rows = list(bp.values()) + org + other
        for r in rows:
            r['er'] = er(r, f)
            if r['er'] is None and r.get('likes') is not None and r['likes'] <= 3: r['likes'] = None
            r.pop('likes_hidden', None)
            r['cr'] = round(100 * r['comments'] / f, 2) if f and r.get('comments') is not None else None
            if r['er'] is None and r.get('likes') is None and r['cr'] is not None and r['cr'] <= 100:
                r['er'], r['ec'] = r['cr'], 1
            r['vf'] = round(r['views'] / f, 2) if f and r.get('views') else None
        # typical values leave out readings above 100 (pushed posts); the posts still show their own number
        oe = [r['er'] for r in org if r['er'] is not None and not r.get('ec') and r['er'] <= 100]
        oc = [r['cr'] for r in org if r.get('cr') is not None and r['cr'] <= 100]
        ov = [r['views'] for r in org if r.get('views') and r.get('kind') == 'Reel'] or [r['views'] for r in org if r.get('views')]
        _oe, _oc = (statistics.median(oe) if oe else None), (statistics.median(oc) if oc else None)
        # never a blank usual (user's call): likes hidden on their own posts -> usual from comments only (labelled); no own posts
        # readable (private / renamed) -> the typical of their branded posts with our brands (labelled)
        org_how = None
        if _oe is None and _oc is not None:
            org_how = 'comments'
        elif _oe is None:
            be = [r['er'] for r in bp.values() if r.get('er') is not None and not r.get('ec')]
            bc = [r['cr'] for r in bp.values() if r.get('cr') is not None and r['cr'] <= 100]
            if be: _oe, org_how = statistics.median(be), 'branded'
            elif bc: _oc, org_how = statistics.median(bc), 'comments'
        for r in rows:
            b = _oc if r.get('ec') else _oe
            r['vs'] = round(r['er'] / b, 2) if r.get('er') and b else None
        w = WHY.get(h) or {}
        for r in bp.values():
            if (w.get('posts') or {}).get(r['code']): r['read'] = w['posts'][r['code']]
        name = s.get('name') or u.get('n') or ''
        if '\\u' in name:   # the profile read keeps JSON escapes (\u0928...): decode them
            try: name = json.loads('"' + name.replace('"', '') + '"')
            except Exception: pass
        out.append({'handle': h, 'name': name, 'followers': f, 'category': s.get('category') or '', 'verified': s.get('verified'),
                    'brands': sorted({r['brand'] for r in bp.values()}), 'branded': sorted(bp.values(), key=lambda r: r['date'], reverse=True),
                    'other_branded': sorted(other, key=lambda r: r['date'], reverse=True), 'organic': sorted(org, key=lambda r: r['date'], reverse=True),
                    'org_er': round(_oe, 2) if _oe else (round(_oc, 2) if org_how == 'comments' and _oc else None), 'org_how': org_how, 'org_cr': round(_oc, 2) if _oc else None,
                    'org_views': int(statistics.median(ov)) if ov else u.get('uv'), 'org_n': len(org), 'av': u.get('av'),
                    **({'why': w['why']} if w.get('why') else {}), 'acct': 'brand' if s.get('is_brand') else CL.acct(h, name), 'source': 'scan' if s.get('posts') else 'brand posts only'})
    json.dump({'built': time.strftime('%Y-%m-%d'), 'creators': out}, open(f'{P}/creator_list.json', 'w'), ensure_ascii=False)
    print(len(out), 'creators;', sum(1 for c in out if c['org_er'] is not None), 'with usual engagement;', collections.Counter(c['acct'] for c in out))


if __name__ == '__main__':
    {'scan': CL.scan, 'build': build}[sys.argv[1]]()
