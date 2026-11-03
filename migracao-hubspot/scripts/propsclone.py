# Clone every populated HubSpot property of companies/contacts/deals into CRM fields
# (prefixed "hs"), plus the full raw property set in the RAW_JSON field dadosHubspot.
# usage: propsclone.py <companies|contacts|deals> [plan|fields|fill|all]
import json,sys,os,re,glob,time,collections,unicodedata
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from neon import sql
from gql import gql
S='workspace_3opw4hkf9s48qnyr2iw2ib9wa'
OBJ=sys.argv[1]; STEP=sys.argv[2] if len(sys.argv)>2 else 'all'
TW={'companies':'company','contacts':'person','deals':'opportunity'}[OBJ]
SP={'companies':'companies','contacts':'people','deals':'opportunities'}[OBJ]
BASEP={'companies':{'name','domain','city','numberofemployees','hubspot_owner_id','createdate'},
       'contacts':{'firstname','lastname','email','phone','mobilephone','city','jobtitle','lifecyclestage','origem_do_lead','hubspot_owner_id','createdate'},
       'deals':{'dealname','dealstage','pipeline','amount','closedate','hubspot_owner_id','origem_do_lead','createdate'}}[OBJ]
# pure plumbing: kept only inside dadosHubspot
NOISE=re.compile(r'^(hs_object_id|hs_lastmodifieddate|hs_object_source.*|hs_user_ids_.*|hs_all_.*|hubspot_team_id|hs_created_by_user_id|hs_updated_by_user_id|hs_was_imported|hs_searchable_.*|hs_calculated_phone_number.*|hs_task_label|hs_merged_object_ids|hs_unique_.*|hs_read_only|hs_pinned_engagement_id|hs_is_enriched|hs_last_metered_enrichment_timestamp)$')
COLORS=['gray','sky','blue','green','turquoise','yellow','orange','red','pink','purple']
def log(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def key(s): return re.sub(r'[^A-Z0-9]+','_',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().upper()).strip('_') or 'VAZIO'
def camel(n):
    parts=[x for x in re.split(r'[^a-zA-Z0-9]+',unicodedata.normalize('NFKD',n).encode('ascii','ignore').decode()) if x]
    s='hs'+''.join(p[:1].upper()+p[1:] for p in parts if p.lower()!='hs')
    return s[:63]
P={p['name']:p for p in json.load(open(f'{D}/hs/props_{OBJ}.json'))['results']}
FM=json.load(open(D+'/fieldmap.json')); mapped={x[0] for x in FM['fields'][TW]}|BASEP
PLAN=f'{D}/hs/plan_{OBJ}.json'
def records():
    recs=collections.defaultdict(dict)
    for f in sorted(glob.glob(f'{D}/hs/full_{OBJ}_*.jsonl')):
        for l in open(f):
            x=json.loads(l); recs[x['id']].update(x['p'])
    return recs
def ftype(p):
    t=p['type']
    if t=='datetime': return 'DATE_TIME'
    if t=='date': return 'DATE'
    if t=='number': return 'NUMBER'
    if t=='bool': return 'BOOLEAN'
    if t=='enumeration':
        if not p.get('options'): return 'TEXT'
        return 'MULTI_SELECT' if p.get('fieldType')=='checkbox' else 'SELECT'
    if t in ('string','phone_number'): return 'TEXT'
    return None
def plan():
    recs=records(); c=collections.Counter()
    for r in recs.values(): c.update(r.keys())
    meta=gql('{objects(paging:{first:200}){edges{node{nameSingular fields(paging:{first:1000}){edges{node{name label}}}}}}}')
    obj=[e['node'] for e in meta['data']['objects']['edges'] if e['node']['nameSingular']==TW][0]
    names={f['node']['name'] for f in obj['fields']['edges']}; labels={f['node']['label'].lower() for f in obj['fields']['edges']}
    out=[]
    for n,k in c.most_common():
        if n in mapped or NOISE.match(n) or n not in P: continue
        p=P[n]; t=ftype(p)
        if not t: continue
        fname=camel(n); label=p['label'].replace(',',' -')[:60]
        if label.lower() in labels: label=(label[:54]+' (HS)')
        labels.add(label.lower())
        opts=None; vmap=None
        if t in ('SELECT','MULTI_SELECT'):
            opts=[]; vmap={}
            for op in p['options']:
                kk=key(op['label']); kk=(('V_'+kk) if kk[0].isdigit() else kk)[:63].rstrip('_')
                lb=(op['label'] or kk).replace(',',' -')[:60]
                if kk not in [o['value'] for o in opts] and lb.lower() not in [o['label'].lower() for o in opts]: opts.append({'label':lb,'value':kk,'color':COLORS[len(opts)%10],'position':len(opts)})
                vmap[op['value']]=kk
            if not opts: t='TEXT'; opts=None; vmap=None
        out.append({'hs':n,'name':fname,'type':t,'label':label,'options':opts,'vmap':vmap,'count':k,'exists':fname in names})
    json.dump(out,open(PLAN,'w'),ensure_ascii=False,indent=0); log('plan',len(out),'campos', collections.Counter(x['type'] for x in out))
def fields():
    pl=json.load(open(PLAN))
    meta=gql('{objects(paging:{first:200}){edges{node{id nameSingular fields(paging:{first:1000}){edges{node{name}}}}}}}')
    obj=[e['node'] for e in meta['data']['objects']['edges'] if e['node']['nameSingular']==TW][0]
    have={f['node']['name'] for f in obj['fields']['edges']}
    todo=[x for x in pl if x['name'] not in have]
    if 'dadosHubspot' not in have: todo.insert(0,{'name':'dadosHubspot','type':'RAW_JSON','label':'Dados HubSpot','options':None,'hs':None})
    for i,x in enumerate(todo):
        f={'objectMetadataId':obj['id'],'name':x['name'],'label':x['label'],'type':x['type'],'icon':'IconBrandHubspot','isNullable':True,
           'description':f"HubSpot: {x['hs']}" if x['hs'] else 'Todas as propriedades do HubSpot'}
        if x['options']: f['options']=x['options']
        r=gql('mutation($i:CreateOneFieldMetadataInput!){createOneField(input:$i){id}}',{'i':{'field':f}})
        if 'errors' in r: log('ERRO',x['name'],json.dumps(r['errors'][0].get('extensions',r['errors'][0]))[:300])
        elif i%10==0: log('campo',i+1,'/',len(todo),x['name'])
    log('fields done')
def conv(x,v):
    t=x['type']
    try:
        if t=='NUMBER': return float(v)
        if t=='BOOLEAN': return str(v).lower()=='true'
        if t=='DATE_TIME': return v if 'T' in v else v+'T00:00:00Z'
        if t=='DATE': return v[:10]
        if t=='SELECT': return x['vmap'].get(v)
        if t=='MULTI_SELECT': return [x['vmap'][a] for a in str(v).split(';') if a in x['vmap']] or None
        return str(v)[:10000]
    except (ValueError,TypeError): return None
def fill():
    pl=json.load(open(PLAN)); ids=json.load(open(D+'/state.json'))[SP]
    cols=sql("select column_name from information_schema.columns where table_schema=$1 and table_name=$2",[S,TW])['rows']; cols={c['column_name'] for c in cols}
    pl=[x for x in pl if x['name'] in cols]; log('preenchendo',len(pl),'campos')
    recs=records(); batch=[]; n=0; miss=0
    def flush():
        if not batch: return
        cl=['dadosHubspot']+[x['name'] for x in pl]
        sets=','.join(f'"{c}"=s."{c}"' for c in cl)
        for i in range(3):
            try: sql(f'UPDATE {S}."{TW}" t SET {sets} FROM jsonb_populate_recordset(NULL::{S}."{TW}", $1::jsonb) s WHERE t.id=s.id',[json.dumps(batch)]); break
            except RuntimeError as e: log('err',str(e)[:300]); time.sleep(3)
        batch.clear()
    for hid,p in recs.items():
        rid=ids.get(hid)
        if not rid: miss+=1; continue
        row={'id':rid,'dadosHubspot':p}
        for x in pl:
            v=p.get(x['hs']); row[x['name']]=conv(x,v) if v not in (None,'') else None
        batch.append(row); n+=1
        if len(batch)>=200: flush()
        if n%5000==0: log('atualizados',n)
    flush(); log('fill done',n,'sem id no CRM',miss)
if STEP in ('plan','all'): plan()
if STEP in ('fields','all'): fields()
if STEP in ('fill','all'): fill()
