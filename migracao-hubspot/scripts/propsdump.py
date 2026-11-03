# Downloads every HubSpot property of companies/contacts/deals into hs/full_<obj>_<chunk>.jsonl
# (properties split into URL-sized chunks). Resumable through hs/full_state.json.
import json,sys,os,time,urllib.request,urllib.parse
D=os.path.dirname(os.path.abspath(__file__)); P=open(D+'/.export_path').read().strip()
STF=D+'/hs/full_state.json'; st=json.load(open(STF)) if os.path.exists(STF) else {}
def log(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def save(): json.dump(st,open(STF+'.tmp','w')); os.replace(STF+'.tmp',STF)
def hs(obj,props,after):
    q={"object":obj,"props":",".join(props)}
    if after: q["after"]=after
    for i in range(6):
        try: return json.loads(urllib.request.urlopen(f"https://workflow.binaryxz.com/webhook/{P}?"+urllib.parse.urlencode(q),timeout=180).read())
        except Exception as e: log('hs retry',e); time.sleep(5*(i+1))
    raise SystemExit('hubspot export failing')
def chunks(names,limit=5000):
    out=[[]]; size=0
    for n in names:
        if size+len(n)+3>limit: out.append([]); size=0
        out[-1].append(n); size+=len(n)+3
    return out
for obj in (sys.argv[1:] or ['companies','deals','contacts']):
    names=sorted(p['name'] for p in json.load(open(f'{D}/hs/props_{obj}.json'))['results'])
    for ci,ch in enumerate(chunks(names)):
        k=f'{obj}:{ci}'; after=st.get(k)
        if after=='DONE': continue
        f=open(f'{D}/hs/full_{obj}_{ci}.jsonl','a'); pages=0
        while True:
            page=hs(obj,ch,after)
            for r in page.get('results',[]):
                f.write(json.dumps({'id':r['id'],'p':{a:b for a,b in r['properties'].items() if b not in (None,'')}})+'\n')
            f.flush(); after=(page.get('paging') or {}).get('next',{}).get('after'); st[k]=after or 'DONE'; save(); pages+=1
            if pages%50==0: log(k,'pages',pages)
            if not after: break
        log(k,'DONE',len(ch),'props')
log('ALL DONE')
