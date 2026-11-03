# Loads the Chatwoot dump into the CRM (direct SQL, idempotent):
#   match   -> report how Chatwoot contacts match CRM people (no writes)
#   apply   -> create missing people, fill Chatwoot fields on people, write Conversa records
#   stages  -> preview (or --apply) deal stage changes from conversation labels
import json,sys,os,re,uuid,time,collections,unicodedata
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from neon import sql
S='workspace_3opw4hkf9s48qnyr2iw2ib9wa'; C=D+'/cw'
NS=uuid.UUID('1b7a4f0e-3c2d-4e8a-9f61-0c5d2e7b9a33')
def uid(*a): return str(uuid.uuid5(NS,':'.join(map(str,a))))
def log(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def key(s):
    k=re.sub(r'[^A-Z0-9]+','_',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().upper()).strip('_') or 'VAZIO'
    return (('V_'+k) if k[0].isdigit() else k)[:63]
CONTA={2:'BINARY_XZ',8:'BINARY_XZ_IRELAND'}
STATUS={'open':'OPEN','resolved':'RESOLVED','pending':'PENDING','snoozed':'SNOOZED'}
def digits(p): return re.sub(r'\D','',p or '')
def phone_keys(p):
    d=digits(p)
    if len(d)<8: return []
    ks={d}
    if d.startswith('55') and len(d)>=12: d=d[2:]; ks.add(d)
    if len(d)==11 and d[2]=='9': ks.add(d[:2]+d[3:])  # BR mobile with/without the extra 9
    if len(d)==10: ks.add(d[:2]+'9'+d[2:])
    return ks
def load_dump():
    contacts={}; convs=[]; msgs={}
    for acc in (8,2):
        for f,dest in ((f'{C}/{acc}_contacts.jsonl','c'),(f'{C}/{acc}_conversations.jsonl','v'),(f'{C}/{acc}_messages.jsonl','m')):
            if not os.path.exists(f): continue
            for l in open(f):
                try: x=json.loads(l)
                except ValueError: continue
                if dest=='c': x['_acc']=acc; contacts[x['id']]=x
                elif dest=='v': x['_acc']=acc; convs.append(x)
                else: msgs[x['conversation_id']]=x['messages']
    for v in convs:  # contacts that only appear inside conversations
        s=(v.get('meta') or {}).get('sender') or {}
        if s.get('id') and s['id'] not in contacts: s['_acc']=v['_acc']; contacts[s['id']]=s
    return contacts,convs,msgs
def crm_people():
    rows=sql(f'select id,"emailsPrimaryEmail" e,"phonesPrimaryPhoneCallingCode" cc,"phonesPrimaryPhoneNumber" n,"chatwootContatoId" cw from {S}.person where "deletedAt" is null')['rows']
    by_cw={}; by_mail={}; by_phone=collections.defaultdict(set)
    for r in rows:
        if r['cw']: by_cw[r['cw']]=r['id']
        e=(r['e'] or '').lower()
        m=re.match(r'sem\.registro@(\d+)\.com$',e)
        if m: by_cw.setdefault(m.group(1),r['id'])
        elif e: by_mail[e]=r['id']
        for k in phone_keys((r['cc'] or '')+(r['n'] or '')): by_phone[k].add(r['id'])
    return rows,by_cw,by_mail,by_phone
def match_all(contacts):
    rows,by_cw,by_mail,by_phone=crm_people(); res={}; how=collections.Counter()
    for cid,c in contacts.items():
        pid=by_cw.get(str(cid)); h='id'
        if not pid:
            cand=set().union(*[by_phone.get(k,set()) for k in phone_keys(c.get('phone_number'))]) if c.get('phone_number') else set()
            if len(cand)>=1: pid=sorted(cand)[0]; h='telefone' if len(cand)==1 else 'telefone (vários)'
        if not pid and (c.get('email') or '').lower() in by_mail: pid=by_mail[c['email'].lower()]; h='email'
        res[cid]=pid; how[h if pid else 'sem par']+=1
    return res,how
def ts(t):
    if t is None: return None
    if isinstance(t,(int,float)): return time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(t))
    return t
def transcript(ms):
    out=[]
    for m in ms:
        if m['type'] not in (0,1) and not m.get('private'): continue
        who='📝 Nota interna' if m.get('private') else ('Lead' if m['type']==0 else (m.get('sender') or 'Equipe'))
        dt=time.strftime('%d/%m/%y %H:%M',time.gmtime((m['t'] or 0)-3*3600)) if isinstance(m['t'],(int,float)) else ''
        txt=(m.get('content') or '').strip() or ('['+', '.join(m['att'] or [])+']' if m.get('att') else '')
        if txt: out.append(f"**{dt} · {who}:** {txt}")
    return '\n\n'.join(out)
def blocknote(t):
    if not t: return None
    return json.dumps([{"id":str(uuid.uuid4()),"type":"paragraph","props":{"textColor":"default","backgroundColor":"default","textAlignment":"left"},
                        "content":[{"type":"text","text":line,"styles":{}}] if line else [],"children":[]} for line in t.split('\n')])
def upsert(table,rows,update_cols=None):
    if not rows: return
    cols=sorted(set().union(*[r.keys() for r in rows]))
    for r in rows:
        for c in cols: r.setdefault(c,None)
    ql=','.join(f'"{c}"' for c in cols)
    upd=','.join(f'"{c}"=EXCLUDED."{c}"' for c in (update_cols or cols) if c not in ('id','createdAt','position','createdBySource','createdByName'))
    sql(f'INSERT INTO {S}."{table}" ({ql}) SELECT {ql} FROM jsonb_populate_recordset(NULL::{S}."{table}", $1::jsonb) ON CONFLICT (id) DO UPDATE SET {upd}',[json.dumps(rows)])
def update(table,rows):
    if not rows: return
    cols=[c for c in rows[0] if c!='id']
    sets=','.join(f'"{c}"=s."{c}"' for c in cols)
    sql(f'UPDATE {S}."{table}" t SET {sets} FROM jsonb_populate_recordset(NULL::{S}."{table}", $1::jsonb) s WHERE t.id=s.id',[json.dumps(rows)])
NOW=lambda: time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
BASE={"createdBySource":"IMPORT","createdByName":"Importação Chatwoot","updatedBySource":"IMPORT","updatedByName":"Importação Chatwoot"}
def labels_of(v): return [l for l in (v.get('labels') or []) if l]
def apply():
    contacts,convs,msgs=load_dump(); m,how=match_all(contacts); log('pares',dict(how))
    # 1) create people that exist only in Chatwoot (with a phone or e-mail or a conversation)
    has_conv={((v.get('meta') or {}).get('sender') or {}).get('id') for v in convs}
    new=[]
    for cid,c in contacts.items():
        if m[cid]: continue
        if not (c.get('phone_number') or c.get('email') or cid in has_conv): continue
        name=(c.get('name') or '').strip() or (c.get('phone_number') or 'Sem nome'); parts=name.split(' ',1)
        d=digits(c.get('phone_number')); cc=num=cty=None
        if d.startswith('55') and len(d)>=12: cc,num,cty='+55',d[2:],'BR'
        elif d.startswith('353'): cc,num,cty='+353',d[3:],'IE'
        elif d: cc,num='+'+d[:2],d[2:]
        pid=uid('person',cid); m[cid]=pid
        new.append({**BASE,'id':pid,'createdAt':ts(c.get('created_at')) or NOW(),'updatedAt':NOW(),'position':0.0,'nameFirstName':parts[0][:100],'nameLastName':(parts[1] if len(parts)>1 else '')[:100],
                    'emailsPrimaryEmail':None,'phonesPrimaryPhoneNumber':num,'phonesPrimaryPhoneCallingCode':cc,'phonesPrimaryPhoneCountryCode':cty,'telefoneOriginal':c.get('phone_number')})
    used=set(r['e'] for r in sql(f'select lower("emailsPrimaryEmail") e from {S}.person where coalesce("emailsPrimaryEmail",\'\')<>\'\'')['rows'])
    for p,(cid,c) in zip(new,[(k,contacts[k]) for k in contacts if m[k] in {x['id'] for x in new}]): pass
    for p in new:
        cid=[k for k,v in m.items() if v==p['id']][0]; e=(contacts[cid].get('email') or '').lower()
        if e and e not in used: p['emailsPrimaryEmail']=e; used.add(e)
    for i in range(0,len(new),300): upsert('person',new[i:i+300])
    log('contatos criados',len(new))
    # 2) conversations -> Conversa records, linked to person and latest deal of that person
    deal_of={r['p']:r['id'] for r in sql(f'select distinct on ("pointOfContactId") "pointOfContactId" p, id from {S}.opportunity where "deletedAt" is null and "pointOfContactId" is not null order by "pointOfContactId", "createdAt" desc')['rows']}
    agg=collections.defaultdict(lambda:{'n':0,'labels':set(),'last':None})
    rows=[]; deal_labels=collections.defaultdict(set)
    for v in convs:
        s=(v.get('meta') or {}).get('sender') or {}; pid=m.get(s.get('id')); acc=v['_acc']
        ms=msgs.get(v['id'],[]); last=v.get('last_activity_at') or v.get('timestamp')
        a=agg[pid] if pid else None
        if a is not None:
            a['n']+=1; a['labels']|=set(labels_of(v))
            if not a['last'] or (last or 0)>(a['last'][0] or 0): a['last']=(last,v)
        did=deal_of.get(pid)
        if did: deal_labels[did]|=set(labels_of(v))
        t=transcript(ms)
        rows.append({**BASE,'id':uid('conv',acc,v['id']),'createdAt':ts(v.get('created_at')) or NOW(),'updatedAt':NOW(),'position':0.0,
            'name':f"{(s.get('name') or 'Contato')[:80]} · {(v.get('meta') or {}).get('channel','').split('::')[-1] or 'Chatwoot'} #{v.get('id')}",
            'chatwootId':str(v['id']),'conta':CONTA[acc],'caixa':str(v.get('inbox_id')),'agente':((v.get('meta') or {}).get('assignee') or {}).get('name'),
            'status':STATUS.get(v.get('status')),'etiquetas':[key(l) for l in labels_of(v)] or None,'inicio':ts(v.get('created_at')),'ultimaMensagem':ts(last),
            'mensagens':float(len([x for x in ms if x['type'] in (0,1)])),'linkChatwootPrimaryLinkUrl':f"https://chat.binaryxz.com/app/accounts/{acc}/conversations/{v['id']}",
            'linkChatwootPrimaryLinkLabel':'Abrir conversa','transcricaoMarkdown':t or None,'transcricaoBlocknote':blocknote(t),'pessoaId':pid,'negocioId':did})
    for i in range(0,len(rows),150): upsert('_conversaChatwoot',rows[i:i+150],update_cols=[c for c in rows[0] if c!='resumoIa'])
    log('conversas gravadas',len(rows))
    # 3) summary fields on people
    INB={}
    for acc in (2,8):
        for l in open(f'{C}/{acc}_conversations.jsonl'):
            pass
    up=[]
    for cid,c in contacts.items():
        pid=m.get(cid)
        if not pid: continue
        a=agg.get(pid); acc=c['_acc']
        r={'id':pid,'chatwootContatoId':str(cid),'chatwootConta':CONTA[acc]}
        if a and a['last']:
            last,v=a['last']
            r.update({'chatwootLinkPrimaryLinkUrl':f"https://chat.binaryxz.com/app/accounts/{acc}/conversations/{v['id']}",'chatwootLinkPrimaryLinkLabel':'Abrir no Chatwoot',
                      'chatwootCaixa':str(v.get('inbox_id')),'chatwootAgente':((v.get('meta') or {}).get('assignee') or {}).get('name'),'chatwootEtiquetas':[key(l) for l in sorted(a['labels'])] or None,
                      'chatwootStatus':STATUS.get(v.get('status')),'chatwootUltimaMensagem':ts(last),'chatwootConversas':float(a['n'])})
        up.append(r)
    full=[r for r in up if 'chatwootConversas' in r]; short=[r for r in up if 'chatwootConversas' not in r]
    for grp in (full,short):
        for i in range(0,len(grp),400): update('person',grp[i:i+400])
    dl=[{'id':d,'chatwootEtiquetas':[key(l) for l in sorted(ls)] or None} for d,ls in deal_labels.items()]
    for i in range(0,len(dl),400): update('opportunity',dl[i:i+400])
    log('contatos atualizados',len(up),'| negócios com etiquetas',len(dl))
RULES=[('perdido','NEGOCIO_PERDIDO'),('cliente','ACCOUNT_MANAGEMENT'),('qualificando','CONEXAO'),('mql','MQL_INATIVO')]
def stages(do_apply):
    rows=sql(f'select id,name,stage,pipeline,"chatwootEtiquetas" l from {S}.opportunity where "deletedAt" is null and "chatwootEtiquetas" is not null')['rows']
    chg=[]; c=collections.Counter()
    for r in rows:
        labels=r['l'] if isinstance(r['l'],list) else str(r['l']).strip('{}').split(',')
        labels=[x.lower() for x in labels]
        target=next((st for lab,st in RULES if any(x==lab.upper().lower() or x.startswith(lab) for x in labels)),None)
        if target and target!=r['stage'] and not (r['stage'] in ('NEGOCIO_FECHADO','ACCOUNT_MANAGEMENT') and target!='ACCOUNT_MANAGEMENT'):
            chg.append((r['id'],r['stage'],target,r['name'])); c[(r['stage'],target)]+=1
    print('mudanças propostas:',len(chg))
    for (a,b),n in c.most_common(30): print(f'  {n:6}  {a} → {b}')
    json.dump(chg,open(C+'/stage_preview.json','w'),ensure_ascii=False)
    if do_apply:
        for i in range(0,len(chg),300):
            update('opportunity',[{'id':x[0],'stage':x[2]} for x in chg[i:i+300]])
        log('etapas atualizadas',len(chg))
if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd=='match':
        contacts,convs,msgs=load_dump(); m,how=match_all(contacts)
        print('contatos Chatwoot',len(contacts),'| conversas',len(convs),'| com mensagens',len(msgs)); print('pareamento:',dict(how))
    elif cmd=='apply': apply()
    elif cmd=='stages': stages('--apply' in sys.argv)
