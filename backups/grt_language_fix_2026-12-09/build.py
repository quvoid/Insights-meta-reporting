import json,os,re,collections as c
m=json.load(open('meta_pool_corrected.json'));P=json.load(open('ig_own_corrected.json'))['P'];I=json.load(open('ig_influencer_corrected.json'))
B='/home/omkar/Desktop/rivalbrief/dashboard/'
AP={'kukatpally','hyderabad','guntur','visakhapatnam','dilsukhnagar','telangana','rajahmundry','nellore','andhra','himayatnagar'}
meta={}
for f in os.listdir(B+'regional-data'):
  try:t=json.load(open(B+'regional-data/'+f))['meta']
  except Exception:continue
  for q in t['rows']:
    r=q if isinstance(q,dict) else dict(zip(t['cols'],q))
    for i in re.findall(r'id=(\d+)',str(r.get('Ad Library Link'))):meta[i]=r
pal={}
def walk(o):
  if isinstance(o,dict):
    i=str(o.get('id') or o.get('ad_id') or '')
    if i:pal[i]=o
    for v in o.values():walk(v)
  elif isinstance(o,list):
    for v in o:walk(v)
walk(json.load(open(B+'transcripts/palmonas_ads.json')))
igp={}
for v in json.load(open(B+'transcripts/ig_brand_posts.json')).values():igp.update(v.get('posts',{}))
NAMES={'grt':'GRT','emmadi':'EMMADI','khazana':'Khazana','palmonas':'Palmonas','the-amethyst-store':'The Amethyst Store','bhima':'Bhima','lalitha':'Lalithaa','malabar':'Malabar','vaibhav-jewellers':'Vaibhav','jos-alukkas':'Jos Alukkas','joy-alukkas':'Joy Alukkas','giva':'GIVA','kalyan-jewellers':'Kalyan','goyaz':'Goyaz','tanishq':'Tanishq','caratlane':'CaratLane','thangamayil':'Thangamayil'}
def why(tel,pl):return ' + '.join((['In Telugu'] if tel else [])+(['Names '+', '.join(pl)] if pl else []))
H=['No.','Counted as','Date','Format','Language','Why it counts for AP & Telangana','Creator / partner','Link','Ad text or caption','Spoken words (original)','Spoken words (English)','Status (at last scan)','Ad purpose','Main message','What it asks people to do','Views','Likes','Comments']
rows=c.defaultdict(list);warn=[];stat=c.Counter()
cut=lambda s:re.sub(r'\s*\n\s*','\n',str(s or '')).strip()[:4000]
for x in m['pool']+m['me']:
  s=x['slug'];pl=[p.title() for p in x['places']];ap=[p for p in pl if p.lower() in AP];pl=list(dict.fromkeys(ap))
  tel=x['lang']=='Telugu'
  if not tel and not ap:warn.append((s,x['id'],x['places'],x['lang'],x['words'][:300]))
  r=meta.get(str(x['id']));stat[s,bool(r) or str(x['id']) in pal]+=1;r=r or {}
  rows[s].append((0,x['date'],['Meta ad',x['date'],x['format'],x['lang'],why(tel,pl),r.get('Creator Page')or'',x['url'],cut(x['words']),cut(r.get('Video Transcript (original)')),cut(r.get('Video Transcript (English)')),'Live' if x['live'] else 'Ended',x['objective'],x['T']['msg'],x['T']['cta'],'','','']))
for x in P:
  q=igp.get(x['id'][3:],{});stat['own',bool(q)]+=1;t=q.get('tx') or {}
  t=t if isinstance(t,dict) else {}
  rows[x['slug']].append((1,x['date'],['Own Instagram',x['date'],x['format'],x['lang'],why(x['lang']=='Telugu',[x['place'].title()] if x['place'] else []),', '.join(map(str,x['with'])) if x['with'] else '',x['url'],cut(q.get('caption_full') or x['line']),cut(t.get('transcript')),cut(t.get('transcript_en')),'','',x['T']['msg'],x['T']['cta'],x['views'] or '',x['likes'] if x['likes'] is not None else '',q.get('comments','')]))
  stat['tx',tuple(sorted(t))]+=1
seen={}
for x in I:
  k=(x['slug'],x['Post Link'].rstrip('/').split('/')[-1])
  if k in seen:
    seen[k][5]=', '.join(dict.fromkeys((seen[k][5]+', '+x['Creator']).split(', ')));continue
  tel=x['Lang']=='Telugu'
  r=['Influencer post',x['date'],x['Format'],x['Lang'] or 'No words',why(tel,[x['place'].title()] if x['place'] else []),x['Creator'],x['Post Link'],cut(x['Caption']),cut(x['Transcript (original language)']),cut(x['English Translation']),'','','','',x['Views'] or '',x['Likes'] if x['Likes'] is not None else '',x['Comments'] if x['Comments'] is not None else '']
  seen[k]=r;rows[x['slug']].append((2,x['date'],r))
K=['Meta ad','Own Instagram','Influencer post'];tabs=[];summ=[]
for s,l in rows.items():
  l.sort(key=lambda z:z[1],reverse=True);l.sort(key=lambda z:z[0]);summ.append((s,[sum(z[2][0]==k for z in l) for k in K]))
summ.sort(key=lambda z:(z[0]!='grt',-z[1][0],-sum(z[1])))
out={'H':H,'tabs':[[NAMES[s],[[i+1]+z[2] for i,z in enumerate(rows[s])]] for s,_ in summ]}
json.dump(out,open('verification_sheet.json','w'),ensure_ascii=False)
for s,n in summ:print(s,n)
print(stat);print('WARN',len(warn));[print(w) for w in warn]
print(os.path.getsize('verification_sheet.json'))
print('nowhy',[(t,r[7]) for t,l in out['tabs'] for r in l if not r[5]], 'nolink',sum(not r[7] for t,l in out['tabs'] for r in l))
print('own/inf both',[(t,k) for t,l in out['tabs'] for k,v in c.Counter(r[7].rstrip('/').split('/')[-1] for r in l).items() if v>1])
print('boost label',sum('boost' in str(r).lower() for t,l in out['tabs'] for r in l))
