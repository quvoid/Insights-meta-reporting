import json,os,subprocess,re,collections as c
from concurrent.futures import ThreadPoolExecutor
B='/home/omkar/Desktop/rivalbrief/dashboard/media/'
D=dict(json.load(open('verification_sheet.json'))['tabs']);pool=json.load(open('meta_pool_corrected.json'));md={x['id']:x for x in pool['pool']+pool['me']}
items=[]
for b,l in D.items():
  for r in l:
    cid=re.search(r'id=(\d+)',r[7]).group(1) if r[1]=='Meta ad' else r[7].rstrip('/').split('/')[-1]
    p=None;matched=None
    if r[1]=='Meta ad':
      m=md[cid]['media'] or {};matched=m.get('ig')
      for q in (f'jw/{cid}.mp4',f'palmonas/{cid}.mp4'):
        if os.path.exists(B+q):p=B+q
    else:
      q=f'ig/{cid}.mp4'
      if os.path.exists(B+q):p=B+q
    items.append(dict(b=b,k=r[1],id=cid,date=r[3-1],p=p,ig=matched,tx=r[9],cap=r[8]))
def fp(p):
  try:
    d=float(subprocess.run(['ffprobe','-v','0','-show_entries','format=duration','-of','csv=p=0',p],capture_output=True,text=True).stdout)
    # 1 fps tiny gray centre frames
    o=subprocess.run(['ffmpeg','-v','0','-threads','1','-i',p,'-vf','fps=1,scale=9:8,format=gray','-t','60','-f','rawvideo','-'],capture_output=True).stdout
    return d,[sum((o[f+r*9+k]>o[f+r*9+k+1])<<(r*8+k) for r in range(8) for k in range(8)) for f in range(0,len(o)-71,72)]
  except Exception:return None
ps=list({x['p'] for x in items if x['p']})
with ThreadPoolExecutor(8) as ex:F=dict(zip(ps,ex.map(fp,ps)))
json.dump([items,F],open('overlap_fp.json','w'),ensure_ascii=False)
print(c.Counter((x['b'],x['k'],bool(x['p']),bool(x['tx'])) for x in items))
