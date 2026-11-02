import json,sys,time,re,urllib.request,urllib.parse,os
D=os.path.dirname(os.path.abspath(__file__))
T=open(D+'/.twenty_key').read().strip(); P=open(D+'/.export_path').read().strip()
MAP=json.load(open(D+'/mapping.json'))
TW="https://sales.app.runonflux.io/rest"
STATE=D+'/state.json'
st=json.load(open(STATE)) if os.path.exists(STATE) else {"companies":{},"people":{},"opportunities":{},"after":{},"fail":[]}
def save(): json.dump(st,open(STATE+'.tmp','w')); os.replace(STATE+'.tmp',STATE)
def log(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def hs(obj,props,assoc,after):
    q={"object":obj,"props":",".join(props)}
    if assoc: q["assoc"]=assoc
    if after: q["after"]=after
    for i in range(5):
        try: return json.loads(urllib.request.urlopen(f"https://workflow.binaryxz.com/webhook/{P}?"+urllib.parse.urlencode(q),timeout=180).read())
        except Exception as e: log('hs retry',e); time.sleep(5*(i+1))
    raise SystemExit('hubspot export failing')
def tw(method,path,body):
    for i in range(10):
        r=urllib.request.Request(TW+path,method=method,headers={"Authorization":"Bearer "+T,"Content-Type":"application/json"},data=json.dumps(body).encode())
        try: return 200,json.loads(urllib.request.urlopen(r,timeout=180).read())
        except urllib.error.HTTPError as e:
            txt=e.read().decode(errors='replace')
            if e.code in (429,502,503,504): log('tw',e.code,'retry'); time.sleep(10*(i+1)); continue
            if 'OOM command not allowed' in txt:  # OOM_BACKOFF: let the worker drain Redis
                log('redis full, waiting',60*(i+1),'s'); time.sleep(60*(i+1)); continue
            return e.code,txt
        except Exception as e: log('tw err',e); time.sleep(10*(i+1))
    return 0,'gave up'
def phone(raw):
    d=re.sub(r'\D','',raw or '')
    if not d: return None
    if d.startswith('55') and len(d)>=12: return {"primaryPhoneNumber":d[2:],"primaryPhoneCallingCode":"+55","primaryPhoneCountryCode":"BR"}
    if len(d) in (10,11): return {"primaryPhoneNumber":d,"primaryPhoneCallingCode":"+55","primaryPhoneCountryCode":"BR"}
    if d.startswith('353') and len(d)>=11: return {"primaryPhoneNumber":d[3:],"primaryPhoneCallingCode":"+353","primaryPhoneCountryCode":"IE"}
    return None
def clean(s,n=255): return (s or '').strip()[:n] or None
def _batch(plural,pend):
    code,res=tw("POST",f"/batch/{plural}?upsert=true",[r for _,r in pend])
    if code in (200,201) and isinstance(res,dict) and res.get('data'):
        recs=list(res['data'].values())[0]
        if len(recs)==len(pend):
            for (h,_),rec in zip(pend,recs): st[plural][h]=rec['id']
            return True
    open(D+'/batch_errors.log','a').write(f"{plural} n={len(pend)} {str(res)[:400]}\n")
    return False
def _insert(plural,pend):
    if not pend or _batch(plural,pend): return
    if len(pend)>1:
        m=len(pend)//2; _insert(plural,pend[:m]); _insert(plural,pend[m:]); return
    h,r=pend[0]
    for drop in (['phones'],['phones','emails','domainName']):
        rr={k:v for k,v in r.items() if k not in drop}
        if 'id' in rr: code,res=tw("PATCH",f"/{plural}/{rr['id']}",{k:v for k,v in rr.items() if k!='id'})
        else: code,res=tw("POST",f"/{plural}",rr)
        if code in (200,201): st[plural][h]=list(res['data'].values())[0]['id']; return
    st['fail'].append([plural,h,str(res)[:300]])
RINFO=open(D+'/.redisinfo_path').read().strip()
LIMIT_MB=float(os.environ.get('REDIS_LIMIT_MB','120'))
def redis_ok():
    while True:
        try:
            i=json.loads(urllib.request.urlopen('https://workflow.binaryxz.com/webhook/'+RINFO,timeout=60).read())
            mb=i['used']/1048576
            if mb<LIMIT_MB: return
            log(f'redis {mb:.0f}MB >= {LIMIT_MB}MB, pausing 60s')
        except Exception as e: log('redis info err',e)
        time.sleep(60)
THROTTLE=float(os.environ.get('THROTTLE','2'))
def insert(plural,items,idkey):
    pend=[]
    for h,r in items:
        if h in st[plural]: r=dict(r,id=st[plural][h])
        pend.append((h,r))
    for i in range(0,len(pend),50):
        if (i//50)%4==0: redis_ok()
        _insert(plural,pend[i:i+50]); time.sleep(THROTTLE)
def run(obj,plural,props,assoc,build,limit_pages=None):
    after=st['after'].get(obj); pages=0
    while True:
        page=hs(obj,props,assoc,after)
        items=[x for x in (build(r) for r in page.get('results',[])) if x]
        insert(plural,items,None)
        after=(page.get('paging') or {}).get('next',{}).get('after')
        st['after'][obj]=after; save(); pages+=1
        if pages%10==0: log(obj,'pages',pages,'imported',len(st[plural]),'fails',len(st['fail']))
        if not after or (limit_pages and pages>=limit_pages): break
        time.sleep(0.5)
    log(obj,'DONE' if not after else 'paused','total',len(st[plural]))
    return not after
FM=json.load(open(D+'/fieldmap.json'))
def enrich(tobj,r,rec):
    p=r['properties']
    if p.get('hubspot_owner_id') in FM['owners']: rec['responsavel']=FM['owners'][p['hubspot_owner_id']]
    if p.get('createdate'): rec['dataCriacaoHubspot']=p['createdate']
    for hp,tf,typ,om in FM['fields'][tobj]:
        v=p.get(hp)
        if v in (None,''): continue
        try:
            if typ=='SELECT':
                if v in om: rec[tf]=om[v]
            elif typ=='MULTI_SELECT':
                vals=[om[x] for x in str(v).split(';') if x in om]
                if vals: rec[tf]=vals
            elif typ=='NUMBER': rec[tf]=float(v)
            elif typ=='BOOLEAN': rec[tf]=str(v).lower()=='true'
            elif typ=='DATE_TIME': rec[tf]=v if 'T' in v else v+'T00:00:00Z'
            else: rec[tf]=str(v)[:10000]
        except (ValueError,TypeError): pass
    return rec
def props_for(tobj,base): return base+['createdate']+[f[0] for f in FM['fields'][tobj]]
def a1(r,k):
    a=(r.get('associations') or {}).get(k,{}).get('results') or []
    return a[0]['id'] if a else None
def b_company(r):
    p=r['properties']; rec={"name":clean(p.get('name')) or clean(p.get('domain')) or 'Sem nome',"hubspotCompanyId":r['id']}
    if p.get('domain'): rec["domainName"]={"primaryLinkUrl":'https://'+p['domain'].strip().removeprefix('https://').removeprefix('http://')}
    if p.get('city'): rec["address"]={"addressCity":clean(p['city'],100)}
    if (p.get('numberofemployees') or '').isdigit(): rec["employees"]=int(p['numberofemployees'])
    return (r['id'],enrich('company',r,rec))
def b_person(r):
    p=r['properties']
    rec={"name":{"firstName":clean(p.get('firstname'),100) or '',"lastName":clean(p.get('lastname'),100) or ''},"hubspotContactId":r['id']}
    if not rec['name']['firstName'] and not rec['name']['lastName']: rec['name']['firstName']=clean(p.get('email'),100) or clean(p.get('phone'),100) or 'Sem nome'
    if p.get('email'): rec["emails"]={"primaryEmail":p['email'].strip().lower()}
    raw=p.get('mobilephone') or p.get('phone')
    ph=phone(raw)
    if ph: rec["phones"]=ph
    if raw: rec["telefoneOriginal"]=str(raw)[:100]
    for src,dst in (('city','city'),('jobtitle','jobTitle'),('lifecyclestage','lifecycleStage'),('origem_do_lead','origemDoLead'),('hubspot_owner_id','hubspotOwnerId')):
        if p.get(src): rec[dst]=clean(p[src])
    c=a1(r,'companies')
    if c and c in st['companies']: rec["companyId"]=st['companies'][c]
    return (r['id'],enrich('person',r,rec))
stagekey={}; 
for pl in MAP['pipelines']:
    for s in pl['stages']:
        stagekey[s['id']]=re.sub(r'[^A-Z0-9]+','_',__import__('unicodedata').normalize('NFKD',s['label']).encode('ascii','ignore').decode().upper()).strip('_')
pipekey={pl['id']:o['value'] for pl,o in zip(MAP['pipelines'],MAP['pipeline'])}
def b_deal(r):
    p=r['properties']; rec={"name":clean(p.get('dealname')) or 'Negócio sem nome',"hubspotDealId":r['id']}
    if p.get('dealstage') in stagekey: rec["stage"]=stagekey[p['dealstage']]
    if p.get('pipeline') in pipekey: rec["pipeline"]=pipekey[p['pipeline']]
    try:
        if p.get('amount'): rec["amount"]={"amountMicros":int(float(p['amount'])*1e6),"currencyCode":"BRL"}
    except ValueError: pass
    if p.get('closedate'): rec["closeDate"]=p['closedate']
    for src,dst in (('hubspot_owner_id','hubspotOwnerId'),('origem_do_lead','origemDoLead')):
        if p.get(src): rec[dst]=clean(p[src])
    c=a1(r,'companies'); ct=a1(r,'contacts')
    if c and c in st['companies']: rec["companyId"]=st['companies'][c]
    if ct and ct in st['people']: rec["pointOfContactId"]=st['people'][ct]
    return (r['id'],enrich('opportunity',r,rec))
LIM=int(sys.argv[1]) if len(sys.argv)>1 else None
run('companies','companies',props_for('company',['name','domain','city','numberofemployees','hubspot_owner_id']),None,b_company,LIM)
run('contacts','people',props_for('person',['firstname','lastname','email','phone','mobilephone','city','jobtitle','lifecyclestage','origem_do_lead','hubspot_owner_id']),'companies',b_person,LIM)
run('deals','opportunities',props_for('opportunity',['dealname','dealstage','pipeline','amount','closedate','hubspot_owner_id','origem_do_lead']),'companies,contacts',b_deal,LIM)
save(); log('ALL DONE' if not LIM else 'test done','companies',len(st['companies']),'people',len(st['people']),'opps',len(st['opportunities']),'fails',len(st['fail']))
