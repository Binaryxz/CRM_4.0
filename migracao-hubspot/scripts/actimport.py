# Imports HubSpot engagements (tasks, notes, calls, meetings, emails, communications)
# straight into Neon. IDs are uuid5 of the HubSpot id, so re-running is idempotent.
import json,sys,os,re,time,uuid,html,urllib.request,urllib.parse,unicodedata
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from neon import sql
S='workspace_3opw4hkf9s48qnyr2iw2ib9wa'
P=open(D+'/.export_path').read().strip()
FM=json.load(open(D+'/fieldmap.json')); MAPST=json.load(open(D+'/state.json'))
STF=D+'/act_state.json'; st=json.load(open(STF)) if os.path.exists(STF) else {'after':{},'count':{},'fail':[]}
NS=uuid.UUID('6f1c2a7e-0b9b-4c55-9a51-2f3c9d1e7a10')
def uid(*a): return str(uuid.uuid5(NS,':'.join(map(str,a))))
def save(): json.dump(st,open(STF+'.tmp','w')); os.replace(STF+'.tmp',STF)
def log(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def key(s): return re.sub(r'[^A-Z0-9]+','_',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().upper()).strip('_') or 'VAZIO'
def hs(obj,props,after):
    q={"object":obj,"props":",".join(props),"assoc":"contacts,companies,deals"}
    if after: q["after"]=after
    for i in range(6):
        try: return json.loads(urllib.request.urlopen(f"https://workflow.binaryxz.com/webhook/{P}?"+urllib.parse.urlencode(q),timeout=180).read())
        except Exception as e: log('hs retry',e); time.sleep(5*(i+1))
    raise SystemExit('hubspot export failing')
def props_of(o):
    r=json.load(open(f'{D}/hs/props_{o}.json'))['results']
    return {p['name']:p for p in r}
SKIP=('hs_all_','hs_user_ids','hs_unique','hs_read_only','hs_shared','hs_merged','hs_ai_','hs_gdpr','hs_body_preview','hs_queue')
def wanted(o):
    return [n for n,p in props_of(o).items() if not n.startswith(SKIP) and (not p['modificationMetadata'].get('readOnlyValue') or n in ('hs_createdate','hs_lastmodifieddate','hs_body_preview'))]
# enum labels from the CRM side, so we only write values the column accepts
ENUMS={}
for r in sql("select c.relname t, a.attname col, array_agg(e.enumlabel) v from pg_attribute a join pg_class c on c.oid=a.attrelid join pg_namespace n on n.oid=c.relnamespace join pg_type ty on ty.oid=a.atttypid join pg_enum e on e.enumtypid=ty.oid where n.nspname=$1 and ty.typtype='e' group by 1,2",[S])['rows']:
    ENUMS[(r['t'],r['col'])]=set(r['v'] if isinstance(r['v'],list) else r['v'].strip('{}').split(','))
def labelmap(o,prop):
    p=props_of(o).get(prop); return {op['value']:key(op['label']) for op in (p or {}).get('options',[])}
DISP={d['id']:key(d['label']) for d in json.loads(json.load(open(D+'/hs/dispositions.json'))['data'])}
def enum(table,col,v):
    return v if v and v in ENUMS.get((table,col),()) else None
def text(h):
    if not h: return ''
    s=re.sub(r'(?is)<(script|style).*?</\1>','',h)
    s=re.sub(r'(?i)<br\s*/?>|</p>|</div>|</li>|</h\d>','\n',s); s=re.sub(r'(?i)<li[^>]*>','• ',s)
    s=html.unescape(re.sub(r'<[^>]+>','',s)); s=re.sub(r'[ \t\xa0]+',' ',s)
    return re.sub(r'\n\s*\n+','\n\n',s).strip()
def blocknote(t):
    if not t: return None
    return json.dumps([{"id":str(uuid.uuid4()),"type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},
                        "content":[{"type":"text","text":line,"styles":{}}] if line else [],"children":[]} for line in t.split('\n')])
def owner(p): return FM['owners'].get(p.get('hubspot_owner_id') or '')
def assoc(r):
    a=r.get('associations') or {}
    g=lambda k:[x['id'] for x in (a.get(k) or {}).get('results',[])]
    ppl=[MAPST['people'][x] for x in dict.fromkeys(g('contacts')) if x in MAPST['people']]
    com=[MAPST['companies'][x] for x in dict.fromkeys(g('companies')) if x in MAPST['companies']]
    opp=[MAPST['opportunities'][x] for x in dict.fromkeys(g('deals')) if x in MAPST['opportunities']]
    return ppl,com,opp,{'contacts':g('contacts'),'companies':g('companies'),'deals':g('deals')}
def raw(p,ids,drop=()):
    d={k:v for k,v in p.items() if v not in (None,'') and k not in drop}; d['_associacoes']=ids; return d
NOW=lambda: time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
def base(kind,r,i):
    p=r['properties']; c=p.get('hs_createdate') or p.get('hs_timestamp') or r.get('createdAt') or NOW()
    return {"id":uid(kind,r['id']),"createdAt":c,"updatedAt":NOW(),"position":float(i),"createdBySource":"IMPORT","createdByName":"Importação HubSpot",
            "updatedBySource":"IMPORT","updatedByName":"Importação HubSpot","hubspotId":r['id']}
def t_body(row,prefix,t):
    row[prefix+'Markdown']=t or None; row[prefix+'Blocknote']=blocknote(t)
TASK_STATUS={'NOT_STARTED':'TODO','WAITING':'IN_PROGRESS','IN_PROGRESS':'IN_PROGRESS','DEFERRED':'TODO','COMPLETED':'DONE'}
def first_line(t,n=80):
    l=next((x for x in (t or '').split('\n') if x.strip()),'').strip(); return (l[:n]+'…') if len(l)>n else l
def date_label(v): return (v or '')[:10]
def rel3(row,ppl,com,opp): row['pessoaId']=ppl[0] if ppl else None; row['empresaId']=com[0] if com else None; row['negocioId']=opp[0] if opp else None
def b_task(r,i):
    p=r['properties']; ppl,com,opp,ids=assoc(r); row=base('task',r,i); t=text(p.get('hs_task_body'))
    row.update({"title":(p.get('hs_task_subject') or first_line(t) or 'Tarefa')[:500],"dueAt":p.get('hs_timestamp') or None,
                "status":TASK_STATUS.get(p.get('hs_task_status'),'TODO'),"responsavel":enum('task','responsavel',owner(p)),
                "prioridade":enum('task','prioridade',LM['tasks:hs_task_priority'].get(p.get('hs_task_priority'))),
                "tipoTarefa":enum('task','tipoTarefa',LM['tasks:hs_task_type'].get(p.get('hs_task_type'))),"dadosHubspot":raw(p,ids)})
    t_body(row,'bodyV2',t); return row,targets('task',row['id'],ppl,com,opp)
def b_note(r,i):
    p=r['properties']; ppl,com,opp,ids=assoc(r); row=base('note',r,i); t=text(p.get('hs_note_body'))
    if p.get('hs_timestamp'): row['createdAt']=p['hs_timestamp']
    row.update({"title":first_line(t) or 'Nota','responsavel':enum('note','responsavel',owner(p)),"dadosHubspot":raw(p,ids)})
    t_body(row,'bodyV2',t); return row,targets('note',row['id'],ppl,com,opp)
def targets(kind,rid,ppl,com,opp):
    out=[]
    for col,lst in (('targetPersonId',ppl),('targetCompanyId',com),('targetOpportunityId',opp)):
        for x in lst:
            out.append({"id":uid(kind+'T',rid,col,x),kind+"Id":rid,col:x,"createdAt":NOW(),"updatedAt":NOW(),"position":0.0,
                        "createdBySource":"IMPORT","createdByName":"Importação HubSpot","updatedBySource":"IMPORT","updatedByName":"Importação HubSpot"})
    return out
def links(url): return {"PrimaryLinkUrl":url,"PrimaryLinkLabel":"","SecondaryLinks":None} if url else {}
def setlink(row,f,url):
    for k,v in links(url).items(): row[f+k]=v
def b_call(r,i):
    p=r['properties']; ppl,com,opp,ids=assoc(r); row=base('ligacao',r,i); T='_ligacao'
    d=None
    try: d=float(p['hs_call_duration'])/1000 if p.get('hs_call_duration') else None
    except ValueError: pass
    row.update({"name":(p.get('hs_call_title') or f"Ligação {date_label(p.get('hs_timestamp'))}")[:500],"dataHora":p.get('hs_timestamp') or None,
                "responsavel":enum(T,'responsavel',owner(p)),"duracaoSegundos":d,
                "direcao":enum(T,'direcao',LM['calls:hs_call_direction'].get(p.get('hs_call_direction'))),
                "status":enum(T,'status',LM['calls:hs_call_status'].get(p.get('hs_call_status'))),
                "resultado":enum(T,'resultado',DISP.get(p.get('hs_call_disposition'))),"tipoAtividade":p.get('hs_activity_type') or None,
                "deNumero":p.get('hs_call_from_number') or None,"paraNumero":p.get('hs_call_to_number') or None,"dadosHubspot":raw(p,ids)})
    setlink(row,'gravacao',p.get('hs_call_recording_url') or p.get('hs_call_video_recording_url'))
    t_body(row,'descricao',text(p.get('hs_call_body'))); rel3(row,ppl,com,opp); return row,[]
def b_meeting(r,i):
    p=r['properties']; ppl,com,opp,ids=assoc(r); row=base('reuniao',r,i); T='_reuniao'
    row.update({"name":(p.get('hs_meeting_title') or f"Reunião {date_label(p.get('hs_meeting_start_time') or p.get('hs_timestamp'))}")[:500],
                "dataHora":p.get('hs_meeting_start_time') or p.get('hs_timestamp') or None,"fim":p.get('hs_meeting_end_time') or None,
                "responsavel":enum(T,'responsavel',owner(p)),"local":p.get('hs_meeting_location') or None,
                "tipoLocal":enum(T,'tipoLocal',LM['meetings:hs_meeting_location_type'].get(p.get('hs_meeting_location_type'))),
                "resultado":enum(T,'resultado',LM['meetings:hs_meeting_outcome'].get(p.get('hs_meeting_outcome'))),"tipoAtividade":p.get('hs_activity_type') or None,
                "notasInternas":text(p.get('hs_internal_meeting_notes')) or None,"dadosHubspot":raw(p,ids)})
    setlink(row,'linkReuniao',p.get('hs_meeting_external_url')); setlink(row,'gravacao',p.get('hs_meeting_recording_url'))
    t_body(row,'descricao',text(p.get('hs_meeting_body'))); rel3(row,ppl,com,opp); return row,[]
def addr(x):
    if not x: return ''
    if isinstance(x,dict): x=[x]
    return ', '.join(filter(None,[(f"{(a.get('firstName') or '')} {(a.get('lastName') or '')}".strip()+f" <{a.get('email')}>").strip() if a.get('email') else '' for a in x]))
def b_email(r,i):
    p=r['properties']; ppl,com,opp,ids=assoc(r); row=base('emailHubspot',r,i); T='_emailHubspot'
    try: h=json.loads(p.get('hs_email_headers') or '{}')
    except ValueError: h={}
    t=p.get('hs_email_text') or text(p.get('hs_email_html'))
    row.update({"name":(p.get('hs_email_subject') or '(sem assunto)')[:500],"dataHora":p.get('hs_timestamp') or None,"responsavel":enum(T,'responsavel',owner(p)),
                "direcao":enum(T,'direcao',LM['emails:hs_email_direction'].get(p.get('hs_email_direction'))),
                "status":enum(T,'status',LM['emails:hs_email_status'].get(p.get('hs_email_status'))),
                "de":addr(h.get('from')) or None,"para":addr(h.get('to')) or None,"cc":addr(h.get('cc')) or None,
                "dadosHubspot":raw(p,ids,drop=('hs_email_html',) if p.get('hs_email_text') else ())})
    t_body(row,'descricao',(t or '')[:100000]); rel3(row,ppl,com,opp); return row,[]
CH={op['value']:op['label'] for op in props_of('communications')['hs_communication_channel_type']['options']}
def b_comm(r,i):
    p=r['properties']; ppl,com,opp,ids=assoc(r); row=base('mensagem',r,i); T='_mensagem'
    canal=LM['communications:hs_communication_channel_type'].get(p.get('hs_communication_channel_type'))
    nome=CH.get(p.get('hs_communication_channel_type')) or (p.get('hs_communication_channel_type') or 'Mensagem').replace('_',' ').title()
    row.update({"name":f"{nome} {date_label(p.get('hs_timestamp'))}","dataHora":p.get('hs_timestamp') or None,"responsavel":enum(T,'responsavel',owner(p)),
                "canal":enum(T,'canal',canal),"dadosHubspot":raw(p,ids)})
    t_body(row,'descricao',text(p.get('hs_communication_body'))); rel3(row,ppl,com,opp); return row,[]
LM={f'{o}:{pr}':labelmap(o,pr) for o,pr in [('tasks','hs_task_priority'),('tasks','hs_task_type'),('calls','hs_call_direction'),('calls','hs_call_status'),
    ('meetings','hs_meeting_location_type'),('meetings','hs_meeting_outcome'),('emails','hs_email_direction'),('emails','hs_email_status'),
    ('communications','hs_communication_channel_type')]}
def upsert(table,rows):
    if not rows: return
    cols=sorted(set().union(*[r.keys() for r in rows]))
    for r in rows:
        for c in cols: r.setdefault(c,None)
    ql=','.join(f'"{c}"' for c in cols)
    upd=','.join(f'"{c}"=EXCLUDED."{c}"' for c in cols if c not in ('id','position','createdBySource','createdByName'))
    sql(f'INSERT INTO {S}."{table}" ({ql}) SELECT {ql} FROM jsonb_populate_recordset(NULL::{S}."{table}", $1::jsonb) ON CONFLICT (id) DO UPDATE SET {upd}',[json.dumps(rows)])
JOBS={'tasks':('task','taskTarget',b_task),'notes':('note','noteTarget',b_note),'calls':('_ligacao',None,b_call),
      'meetings':('_reuniao',None,b_meeting),'emails':('_emailHubspot',None,b_email),'communications':('_mensagem',None,b_comm)}
def put(table,ttable,built,hids):
    try: upsert(table,[b[0] for b in built]); upsert(ttable,[t for b in built for t in b[1]]) if ttable else None
    except RuntimeError as e:
        log('batch err',str(e)[:200])
        for h,b in zip(hids,built):
            try: upsert(table,[b[0]]); upsert(ttable,b[1]) if ttable else None
            except RuntimeError as e2: st['fail'].append([table,h,str(e2)[:300]])
def run(obj):
    table,ttable,builder=JOBS[obj]; after=st['after'].get(obj)
    if after=='DONE': return
    props=wanted(obj); n=st['count'].get(obj,0); pages=0
    while True:
        page=hs(obj,props,after); res=page.get('results',[])
        built=[builder(r,n+k) for k,r in enumerate(res)]
        if built: put(table,ttable,built,[r['id'] for r in res])
        n+=len(res); st['count'][obj]=n
        after=(page.get('paging') or {}).get('next',{}).get('after'); st['after'][obj]=after or 'DONE'; save(); pages+=1
        if pages%20==0: log(obj,'pages',pages,'total',n,'fails',len(st['fail']))
        if not after: break
    log(obj,'DONE',n)
for o in (sys.argv[1:] or list(JOBS)): run(o)
log('ALL DONE',st['count'],'fails',len(st['fail']))
