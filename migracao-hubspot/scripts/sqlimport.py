import json,sys,time,re,os,uuid,urllib.request,urllib.parse,unicodedata
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from neon import sql
S='workspace_3opw4hkf9s48qnyr2iw2ib9wa'
P=open(D+'/.export_path').read().strip()
MAP=json.load(open(D+'/mapping.json')); FM=json.load(open(D+'/fieldmap.json'))
STATE=D+'/state.json'; st=json.load(open(STATE))
st.setdefault('after2',{})
def save(): json.dump(st,open(STATE+'.tmp','w')); os.replace(STATE+'.tmp',STATE)
def log(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def hs(obj,props,assoc,after):
    q={"object":obj,"props":",".join(props)}
    if assoc: q["assoc"]=assoc
    if after: q["after"]=after
    for i in range(6):
        try: return json.loads(urllib.request.urlopen(f"https://workflow.binaryxz.com/webhook/{P}?"+urllib.parse.urlencode(q),timeout=180).read())
        except Exception as e: log('hs retry',e); time.sleep(5*(i+1))
    raise SystemExit('hubspot export failing')
def clean(s,n=255): return (s or '').strip()[:n] or None
def key(s): return re.sub(r'[^A-Z0-9]+','_',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().upper()).strip('_')
stagekey={s['id']:key(s['label']) for p in MAP['pipelines'] for s in p['stages']}
pipekey={p['id']:o['value'] for p,o in zip(MAP['pipelines'],MAP['pipeline'])}
def custom(tobj,p,row):
    if p.get('hubspot_owner_id') in FM['owners']: row['responsavel']=FM['owners'][p['hubspot_owner_id']]
    if p.get('createdate'): row['dataCriacaoHubspot']=p['createdate']
    for hp,tf,typ,om in FM['fields'][tobj]:
        v=p.get(hp); row.setdefault(tf,None)
        if v in (None,''): continue
        try:
            if typ=='SELECT': row[tf]=om.get(v)
            elif typ=='MULTI_SELECT': row[tf]=[om[x] for x in str(v).split(';') if x in om] or None
            elif typ=='NUMBER': row[tf]=float(v)
            elif typ=='BOOLEAN': row[tf]=str(v).lower()=='true'
            elif typ=='DATE_TIME': row[tf]=v if 'T' in v else v+'T00:00:00Z'
            else: row[tf]=str(v)[:10000]
        except (ValueError,TypeError): pass
    return row
def a1(r,k):
    a=(r.get('associations') or {}).get(k,{}).get('results') or []
    return a[0]['id'] if a else None
def base(r,hid,plural,i):
    p=r['properties']; c=p.get('createdate') or r.get('createdAt')
    return {"id":st[plural].get(hid) or str(uuid.uuid4()),"createdAt":c,"updatedAt":time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),"position":float(i),
            "createdBySource":"IMPORT","createdByName":"Importação HubSpot","updatedBySource":"IMPORT","updatedByName":"Importação HubSpot"}
used_domains={}; used_emails={}
def load_uniques():
    for x in sql(f'select id,"domainNamePrimaryLinkUrl" d from {S}.company where "deletedAt" is null and coalesce("domainNamePrimaryLinkUrl",\'\')<>\'\'')['rows']: used_domains[x['d']]=x['id']
    for x in sql(f'select id,"emailsPrimaryEmail" e from {S}.person where "deletedAt" is null and coalesce("emailsPrimaryEmail",\'\')<>\'\'')['rows']: used_emails[x['e']]=x['id']
def r_company(r,i):
    p=r['properties']; row=base(r,r['id'],'companies',i)
    row.update({"name":clean(p.get('name')) or clean(p.get('domain')) or 'Sem nome',"hubspotCompanyId":r['id'],"addressAddressCity":clean(p.get('city'),100),
                "employees":float(p['numberofemployees']) if (p.get('numberofemployees') or '').isdigit() else None,"domainNamePrimaryLinkUrl":None,"domainNamePrimaryLinkLabel":''})
    if p.get('domain'):
        d='https://'+p['domain'].strip().removeprefix('https://').removeprefix('http://').rstrip('/')
        if used_domains.get(d) in (None,row['id']): row["domainNamePrimaryLinkUrl"]=d; used_domains[d]=row['id']
    return custom('company',p,row)
def phone(raw):
    d=re.sub(r'\D','',raw or '')
    if d.startswith('55') and len(d)>=12: return (d[2:],'+55','BR')
    if len(d) in (10,11): return (d,'+55','BR')
    if d.startswith('353') and len(d)>=11: return (d[3:],'+353','IE')
    return None
def r_person(r,i):
    p=r['properties']; row=base(r,r['id'],'people',i)
    fn=clean(p.get('firstname'),100) or ''; ln=clean(p.get('lastname'),100) or ''
    if not fn and not ln: fn=clean(p.get('email'),100) or clean(p.get('phone'),100) or 'Sem nome'
    row.update({"nameFirstName":fn,"nameLastName":ln,"emailsPrimaryEmail":None,"phonesPrimaryPhoneNumber":None,"phonesPrimaryPhoneCallingCode":None,"phonesPrimaryPhoneCountryCode":None,
                "city":clean(p.get('city')),"jobTitle":clean(p.get('jobtitle')),"lifecycleStage":clean(p.get('lifecyclestage')),"origemDoLead":clean(p.get('origem_do_lead')),
                "hubspotOwnerId":clean(p.get('hubspot_owner_id')),"hubspotContactId":r['id'],"companyId":None,"telefoneOriginal":None})
    e=(p.get('email') or '').strip().lower()
    if e and used_emails.get(e) in (None,row['id']): row["emailsPrimaryEmail"]=e; used_emails[e]=row['id']
    raw=p.get('mobilephone') or p.get('phone')
    if raw:
        row["telefoneOriginal"]=str(raw)[:100]; ph=phone(raw)
        if ph: row["phonesPrimaryPhoneNumber"],row["phonesPrimaryPhoneCallingCode"],row["phonesPrimaryPhoneCountryCode"]=ph
    c=a1(r,'companies'); row["companyId"]=st['companies'].get(c) if c else None
    return custom('person',p,row)
def r_deal(r,i):
    p=r['properties']; row=base(r,r['id'],'opportunities',i)
    amt=None
    try: amt=int(float(p['amount'])*1e6) if p.get('amount') else None
    except ValueError: pass
    row.update({"name":clean(p.get('dealname')) or 'Negócio sem nome',"hubspotDealId":r['id'],"stage":stagekey.get(p.get('dealstage'),'LEAD'),"pipeline":pipekey.get(p.get('pipeline')),
                "amountAmountMicros":amt,"amountCurrencyCode":'BRL' if amt is not None else None,"closeDate":p.get('closedate') or None,"hubspotOwnerId":clean(p.get('hubspot_owner_id')),
                "origemDoLead":clean(p.get('origem_do_lead'))})
    c=a1(r,'companies'); ct=a1(r,'contacts')
    row["companyId"]=st['companies'].get(c) if c else None
    row["pointOfContactId"]=st['people'].get(ct) if ct else None
    return custom('opportunity',p,row)
def upsert(table,rows):
    cols=sorted(set().union(*[r.keys() for r in rows]))
    for r in rows:
        for c in cols: r.setdefault(c,None)
    ql=','.join(f'"{c}"' for c in cols)
    upd=','.join(f'"{c}"=EXCLUDED."{c}"' for c in cols if c not in ('id','createdAt','position','createdBySource','createdByName'))
    q=f'INSERT INTO {S}."{table}" ({ql}) SELECT {ql} FROM jsonb_populate_recordset(NULL::{S}."{table}", $1::jsonb) ON CONFLICT (id) DO UPDATE SET {upd}'
    sql(q,[json.dumps(rows)])
def run(obj,plural,table,props,assoc,builder):
    after=st['after2'].get(obj); pages=0; n0=len(st[plural])
    while True:
        page=hs(obj,props,assoc,after); res=page.get('results',[])
        rows=[];hids=[]
        for k,r in enumerate(res):
            row=builder(r,len(st[plural])+k); rows.append(row); hids.append(r['id'])
        if rows:
            try: upsert(table,rows)
            except RuntimeError as e:
                log('batch err',str(e)[:200]); ok=[]
                for h,row in zip(hids,rows):
                    try: upsert(table,[row]); ok.append(h)
                    except RuntimeError as e2: st['fail'].append([plural,h,str(e2)[:200]])
            for h,row in zip(hids,rows): st[plural][h]=row['id']
        after=(page.get('paging') or {}).get('next',{}).get('after')
        st['after2'][obj]=after or 'DONE'; save(); pages+=1
        if pages%20==0: log(obj,'pages',pages,'total',len(st[plural]),'new',len(st[plural])-n0)
        if not after: break
    log(obj,'DONE total',len(st[plural]))
PR=lambda t,b: b+['createdate']+[f[0] for f in FM['fields'][t]]
load_uniques(); log('uniques loaded',len(used_domains),len(used_emails))
only=sys.argv[1:] or ['companies','contacts','deals']
if 'companies' in only and st['after2'].get('companies')!='DONE': run('companies','companies','company',PR('company',['name','domain','city','numberofemployees','hubspot_owner_id']),None,r_company)
if 'contacts' in only and st['after2'].get('contacts')!='DONE': run('contacts','people','person',PR('person',['firstname','lastname','email','phone','mobilephone','city','jobtitle','lifecyclestage','origem_do_lead','hubspot_owner_id']),'companies',r_person)
if 'deals' in only and st['after2'].get('deals')!='DONE': run('deals','opportunities','opportunity',PR('opportunity',['dealname','dealstage','pipeline','amount','closedate','hubspot_owner_id','origem_do_lead']),'companies,contacts',r_deal)
log('ALL DONE', {k:len(st[k]) for k in ('companies','people','opportunities')}, 'fails', len(st['fail']))
