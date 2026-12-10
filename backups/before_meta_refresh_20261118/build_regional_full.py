"""Full regional data layer for client-dashboard/regional.html.
Reads the 3 source workbooks + playbook text from build_regional.py's REGIONAL json and
writes client-dashboard/regional-data.js (window.RD). Nothing is sampled except trimming long text."""
import pandas as pd, json, math, re, os
D='/home/omkar/Downloads/'; G='/home/omkar/Desktop/meta_track/data/google_jewellers/out/All_Brands_Google_Ads.xlsx'
OUT='/home/omkar/Downloads/AdTrack/client-dashboard/regional-data.js'
def key(s):
    s=str(s).lower()
    for k,v in [('malabar','Malabar'),('kalyan','Kalyan Jewellers'),('joy','Joy Alukkas'),('jos','Jos Alukkas'),('grt','GRT'),('lalitha','Lalitha'),('thanga','Thangamayil'),('khazana','Khazana'),('bhima','Bhima')]:
        if k in s: return v
def c(v,n=None):
    if v is None: return None
    if isinstance(v,float):
        if math.isnan(v): return None
        return int(v) if v.is_integer() else round(v,2)
    if hasattr(v,'item'): v=v.item(); return c(v,n)
    if isinstance(v,pd.Timestamp): return v.strftime('%Y-%m-%d')
    v=str(v).strip()
    if v in ('','-','nan','None'): return None
    if re.fullmatch(r'-?\d+(\.\d+)?',v) and not (len(v)>12): return int(v) if '.' not in v else float(v)
    return v[:n] if n else v
def recs(df,cols,trim={}):
    return [[c(r[k],trim.get(k)) for k in cols] for _,r in df.iterrows()]
M=pd.read_excel(D+'Jewellery_Brands_Meta_Ad_Library (1).xlsx',sheet_name=None)
Y=pd.read_excel(D+'South_India_Jewellery_YouTube_Competitive_Audit_Expanded.xlsx',sheet_name=None,header=3)
GG=pd.read_excel(G,sheet_name=None)
for d in list(M.values())+list(GG.values()):
    for bc in ('Brand',):
        if bc in d.columns: d['B']=d[bc].map(key)
for k in ('All_Boosted_Campaigns_Master','Benchmarks_Summary'):
    Y[k]['B']=Y[k]['Brand Name'].map(key)
BR=['Malabar','Kalyan Jewellers','Joy Alukkas','Jos Alukkas','GRT','Lalitha','Thangamayil','Khazana','Bhima']

A=M['All Ads'].copy(); R=M['Regional Messaging'].copy()
R['Library ID']=R['Library ID'].astype(str); A['Library ID']=A['Library ID'].astype(str)
rx=R.set_index('Library ID')[['Spoken Language (video)','Video Transcript (English)','Video Transcript (original)','Text on Image (English)','What the Creative Shows','Creative Read']]
A=A.join(rx,on='Library ID')
CAT=M['Creator Ads Transcripts'].copy(); CAT['Library ID']=CAT['Library ID'].astype(str)
cx=CAT.set_index('Library ID')
for dst,src in [('Spoken Language (video)','Spoken Language'),('Video Transcript (English)','Video Transcript (English)'),('Video Transcript (original)','Video Transcript (original)'),('Text on Image (English)','Text on Image (English)'),('What the Creative Shows','What the Creative Shows')]:
    A[dst]=A[dst].fillna(A['Library ID'].map(cx[src]))
# Themes and festival tags: re-decided from each ad's own words by one audited rule set (theme_rules.py), replacing the
# source workbooks' tags (brand names like "Malabar Gold & Diamonds" were counted as messages, words matched inside
# other words). Theme names are unchanged.
import collections
from theme_rules import retag_meta, retag_google
A=retag_meta(A)
for _k in ('All ads','YouTube videos','Search & Shopping','Display ads','Maps-Local ads'): GG[_k]=retag_google(GG[_k])
def _themes(col): return [t for v in col.dropna() for t in str(v).split(', ')]
def _theme_share(df):
    t=pd.DataFrame([{'Brand':b,**{k:round(n/max(len(g),1)*100,1) for k,n in collections.Counter(_themes(g['Themes'])).items()}} for b,g in df.groupby('Brand')]).fillna(0)
    return t
_GA=GG['All ads']; _live=_GA['Live (≤7 days)']=='Yes'
_TH=_theme_share(_GA); _TH=_TH[['Brand']+sorted([c for c in _TH.columns if c!='Brand'],key=lambda c:-_TH[c].mean())]
_THl=_theme_share(_GA[_live]); _THl=_THl[['Brand']+[c for c in _TH.columns if c!='Brand' and c in _THl.columns]]
for _name,_t in (('Themes % (all ads)',_TH),('Themes % (live ads)',_THl)): _t['B']=_t['Brand'].map(key); GG[_name]=_t
_top5={b:', '.join(f"{k} {round(n/len(g)*100)}%" for k,n in collections.Counter(_themes(g['Themes'])).most_common(5)) for b,g in _GA.groupby('Brand')}
GG['Brand overview']['Top 5 themes (% of ads)']=GG['Brand overview']['Brand'].map(_top5).fillna(GG['Brand overview']['Top 5 themes (% of ads)'])
META_COLS=['Status','Started','Ended','Days Running','Format','Creator Partnership','Creator Page','Page Name','Platforms','Ads Using This Creative','Caption Language','Spoken Language (video)','Hook (first line)','Headline','Caption / Body','Link Description','Card Titles','CTA Button','Landing URL','Landing Page Type','UTM Campaign','Offer %','Promo Code','Festival','Themes','Hashtags','Video Transcript (English)','Video Transcript (original)','Text on Image (English)','What the Creative Shows','Ad Library Link']
TR={'Caption / Body':600,'Video Transcript (English)':700,'Video Transcript (original)':500,'Text on Image (English)':400,'What the Creative Shows':300,'Card Titles':300,'Landing URL':200}

IGC=M['IG Creator Collabs'].copy()
for _c in ['Followers','Views','Likes','Comments','Like-to-View %','ER %','Creator Normal Views','Creator Normal Like-to-View %','Views vs Normal (x)','Like Rate vs Normal (x)','Creator Normal ER %','Creator Hit Rate %']: IGC[_c]=pd.to_numeric(IGC[_c],errors='coerce')
IGT=M['IG Creator Transcripts'].copy(); IGL=M['IG Creator Reel Languages'].copy()
IGT=IGT.set_index('Post Link')[['Language','English Translation','Transcript (original language)','Length (s)']]
IGC=IGC.join(IGT,on='Post Link')
lang_map=IGL.set_index('Post Link')['Language'].to_dict()
IGC['Lang']=IGC['Language'].fillna(IGC['Post Link'].map(lang_map))
TH=M['IG Thangamayil Creator ER']

YV=GG['YouTube videos']; ALL=GG['All ads']; SS=GG['Search & Shopping']; DI=GG['Display ads']; MP=GG['Maps-Local ads']
YA=Y['All_Boosted_Campaigns_Master']; YB=Y['Benchmarks_Summary']

out={'brands':{}}
for b in BR:
    o={}
    a=A[A.B==b]
    o['meta']=dict(cols=META_COLS,rows=recs(a.sort_values('Days Running',ascending=False),META_COLS,TR))
    # creators
    g=IGC[IGC.B==b].copy()
    o['ig_overview']=recs(M['IG Creator Overview'][M['IG Creator Overview'].B==b],list(M['IG Creator Overview'].columns[:10]))
    o['ig_overview_cols']=list(M['IG Creator Overview'].columns[:10])
    PC=['Brand','Post Date','Creator','Followers','Format','Boost Verdict','Why (boost reasoning)','Views','Likes','Comments','Like-to-View %','ER %','Creator Normal Views','Creator Normal Like-to-View %','Views vs Normal (x)','Like Rate vs Normal (x)','Creator Normal ER %','Creator Hit Rate %','Lang','Length (s)','Caption','English Translation','Transcript (original language)','Other Co-authors','Post Link']
    o['posts']=dict(cols=PC,rows=recs(g.sort_values('Views',ascending=False),PC,{'Caption':500,'English Translation':700,'Transcript (original language)':500,'Why (boost reasoning)':300}))
    cr=[]
    for name,d in g.groupby('Creator'):
        v=d['Boost Verdict'].value_counts().to_dict()
        cr.append(dict(creator=name,followers=c(d['Followers'].max()),posts=len(d),views=c(d['Views'].sum()),top_views=c(d['Views'].max()),
          likes=c(d['Likes'].sum(min_count=1)),comments=c(d['Comments'].sum(min_count=1)),er=c(round(d['ER %'].mean(),2)),ltv=c(round(d['Like-to-View %'].mean(),2)),
          normal_views=c(d['Creator Normal Views'].median()),lift=c(round(d['Views vs Normal (x)'].max(),2)),normal_er=c(d['Creator Normal ER %'].median()),
          hit=c(d['Creator Hit Rate %'].median()),verdicts=v,langs=sorted({str(x) for x in d['Lang'].dropna()}),
          first=c(d['Post Date'].min()),last=c(d['Post Date'].max()),handles=sorted(set(d['Brand'])),
          tier=('Mega' if d['Followers'].max()>=1e6 else 'Macro' if d['Followers'].max()>=1e5 else 'Mid' if d['Followers'].max()>=5e4 else 'Micro' if d['Followers'].max()>=1e4 else 'Nano')))
    o['creators']=sorted(cr,key=lambda x:-(x['views'] or 0))
    # meta creator-partnership pages too
    cp=a[a['Creator Partnership']=='Yes']
    o['meta_creators']=[dict(page=k,ads=int(len(d)),active=int((d.Status=='Active').sum()),first=c(d.Started.min()),longest=int(d['Days Running'].max())) for k,d in cp.groupby('Creator Page')]
    ca=CAT[CAT.B==b].sort_values('Days Running',ascending=False)
    CAC=['Creator Page','Status','Started','Days Running','Format','Spoken Language','Caption Language','Video Transcript (English)','Video Transcript (original)','Caption','Text on Image (English)','Offer Shown','What the Creative Shows','CTA','Landing URL','Creator Page URL','Ad Library Link']
    o['creator_ads']=dict(cols=CAC,rows=recs(ca,CAC,{'Video Transcript (English)':1500,'Video Transcript (original)':1200,'Caption':800,'Text on Image (English)':600}))
    if b=='Thangamayil':
        o['th_er']=dict(cols=[x for x in TH.columns if x!='Video File'],rows=recs(TH,[x for x in TH.columns if x!='Video File'],{'Transcript (original language)':500,'English Translation':700}))
    # google
    def sheet_rows(name):
        d=GG[name]; d=d[d.B==b]; return dict(cols=[x for x in d.columns if x!='B'],rows=recs(d,[x for x in d.columns if x!='B']))
    o['g_overview']=sheet_rows('Brand overview'); o['g_mix']=sheet_rows('Ad type mix'); o['g_mix_live']=sheet_rows('Ad type mix (live)')
    o['g_themes']=sheet_rows('Themes % (all ads)'); o['g_themes_live']=sheet_rows('Themes % (live ads)')
    o['g_agencies']=sheet_rows('Agencies'); o['g_lang']=sheet_rows('Video languages'); o['g_month']=sheet_rows('New ads by month'); o['g_qc']=sheet_rows('QC')
    YC=['Brand','YouTube title','Spoken language','Views','Length (sec)','Ad creatives using it','Published on YouTube','First shown','Last shown','Live (≤7 days)','Themes','Transcript (English)','Transcript (original)','On-screen text (video OCR)','YouTube URL']
    yv=YV[YV.B==b].sort_values('Views',ascending=False)
    o['yt']=dict(cols=YC,rows=recs(yv,YC,{'Transcript (English)':700,'Transcript (original)':500,'On-screen text (video OCR)':300,'YouTube description':200}))
    # search/shopping: dedupe by text, count creatives
    s=SS[SS.B==b].copy(); s['k']=s['Full ad text'].fillna(s['Headline / product'])
    agg=s.groupby('k').agg(n=('k','size'),type=('Ad type','first'),head=('Headline / product','first'),desc=('Description / body','first'),
        themes=('Themes','first'),lp=('Landing page','first'),first=('First shown','min'),last=('Last shown','max'),live=('Live (≤7 days)',lambda x:(x.astype(str).str.lower().isin(['yes','true','1'])).sum()),
        days=('Days running',lambda x:pd.to_numeric(x,errors='coerce').max()),by=('Paid by','first')).reset_index().sort_values('n',ascending=False)
    o['search']=dict(cols=['Ad text','Creatives','Type','Headline','Description','Themes','Landing page','First shown','Last shown','Live creatives','Max days','Paid by'],
        rows=[[c(r.k,400),int(r.n),c(r.type),c(r['head'],200),c(r.desc,300),c(r.themes),c(r.lp,200),c(r['first']),c(r['last']),int(r.live),c(r.days),c(r.by)] for _,r in agg.iterrows()])
    d=DI[DI.B==b].copy(); d['k']=d['Full ad text'].fillna(d['On-screen text (video OCR)']).fillna('(no text)')
    agg=d.groupby('k').agg(n=('k','size'),themes=('Themes','first'),lp=('Landing page','first'),first=('First shown','min'),last=('Last shown','max'),q=('Text quality','first'),img=('Image','first'),link=('Google Transparency link','first')).reset_index().sort_values('n',ascending=False)
    o['display']=dict(cols=['Ad text','Creatives','Themes','Landing page','First shown','Last shown','Text quality','Image','Transparency link'],
        rows=[[c(r.k,400),int(r.n),c(r.themes),c(r.lp,200),c(r['first']),c(r['last']),c(r.q),c(r.img),c(r.link)] for _,r in agg.iterrows()])
    m=MP[MP.B==b].copy(); m['loc']=m['Store / location'].fillna(m['Headline / product'])
    agg=m.groupby('loc').agg(n=('loc','size'),first=('First shown','min'),last=('Last shown','max'),text=('Full ad text','first')).reset_index().sort_values('n',ascending=False)
    o['maps']=dict(cols=['Store / location','Ads','First shown','Last shown','Ad text'],rows=[[c(r['loc']),int(r.n),c(r['first']),c(r['last']),c(r.text,300)] for _,r in agg.iterrows()])
    # youtube boosted audit
    ya=YA[YA.B==b]; YAC=['Rank','Language','Campaign Title','Format','View Count','Multiplier (vs Mean)','Multiplier (vs Median)','Campaign Focus','Spoken Audio Transcript (Tamil / Telugu)','English Translation & Retail Notes','YouTube URL']
    o['ya']=dict(cols=YAC,rows=recs(ya,YAC,{'Spoken Audio Transcript (Tamil / Telugu)':500,'English Translation & Retail Notes':600}))
    yb=YB[YB.B==b]; o['ya_bench']=recs(yb,list(YB.columns[:9])); o['ya_bench_cols']=list(YB.columns[:9])
    out['brands'][b]=o
# cross-brand
def cross(name):
    d=GG[name]; return dict(cols=[x for x in d.columns if x!='B'],rows=recs(d,[x for x in d.columns if x!='B']))
out['cross']={k:cross(k) for k in ['Brand overview','Ad type mix','Ad type mix (live)','Themes % (all ads)','Themes % (live ads)','Video languages','New ads by month','Agencies','QC']}
out['cross']['Meta summary']=dict(cols=list(M['Summary'].columns),rows=recs(M['Summary'].dropna(subset=['Total ads']),list(M['Summary'].columns)))
out['cross']['IG overview']=dict(cols=list(M['IG Creator Overview'].columns[:10]),rows=recs(M['IG Creator Overview'],list(M['IG Creator Overview'].columns[:10])))
out['cross']['YouTube benchmarks']=dict(cols=list(YB.columns[:9]),rows=recs(YB.dropna(subset=['Brand Name']),list(YB.columns[:9])))
# meta matrices
out['cross']['meta_matrix']={}
for col,split in [('CTA Button',None),('Landing Page Type',None),('Format',None),('Festival',', '),('Themes',', '),('Caption Language',None),('Spoken Language (video)',None)]:
    s=A[[col,'B']].dropna()
    if split: s=s.assign(**{col:s[col].str.split(split)}).explode(col).reset_index(drop=True)
    t=pd.crosstab(s[col],s.B); t=t.loc[t.sum(axis=1).sort_values(ascending=False).index][[x for x in BR if x in t.columns]]
    out['cross']['meta_matrix'][col]=dict(cols=list(t.columns),rows=[[k]+[int(v) for v in r] for k,r in t.iterrows()])
s=A.copy(); s['m']=pd.to_datetime(s.Started).dt.strftime('%Y-%m'); t=pd.crosstab(s.m,s.B)[[x for x in BR]]
out['cross']['meta_month']=dict(cols=list(t.columns),rows=[[k]+[int(v) for v in r] for k,r in t.iterrows()])
off=A.dropna(subset=['Offer %']).groupby('B')['Offer %'].agg(['count','median','max'])
out['cross']['offer_depth']={k:dict(n=int(r['count']),median=c(r['median']),max=c(r['max'])) for k,r in off.iterrows()}
from regional_research import RESEARCH, BRAND_NOTES
out['cross']['research']=RESEARCH
for b in BR: out['brands'][b]['notes']=BRAND_NOTES[b]
DIR='/home/omkar/Downloads/AdTrack/client-dashboard/regional-data'; os.makedirs(DIR,exist_ok=True)
slug=lambda b:re.sub(r'[^a-z]+','-',b.lower()).strip('-')
for b in BR:
    p=f'{DIR}/{slug(b)}.json'; json.dump(out['brands'][b],open(p,'w'),ensure_ascii=False,separators=(',',':')); print(p,os.path.getsize(p))
json.dump(out['cross'],open(f'{DIR}/cross.json','w'),ensure_ascii=False,separators=(',',':')); print('cross',os.path.getsize(f'{DIR}/cross.json'))
for b in BR: o=out['brands'][b]; print(b,{k:len(v['rows']) if isinstance(v,dict) and 'rows' in v else len(v) for k,v in o.items() if k in('meta','posts','creators','yt','search','display','maps','ya')})
