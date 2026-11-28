# Wati prospecting indicators for the CRM object "Indicadores Prospecção Wati" (indicadorProspeccaoWati), which the
# dashboard "Prospecção · Europa e Wati" reads. One row per send day x message (template variant): sent, delivered,
# read, failed, replies, opt-outs and meetings of the contacts who got that message (replies/opt-outs counted up to
# 7 days after the send; meetings = a CRM Reunião with the contact's phone after the send). Rows are rewritten
# every run, so numbers settle as replies come in.
# Source: the routine's monitor database (agent_monitor sync of Wati), plus CRM Reuniões for meetings.
# usage: wati_prospeccao.py <agent_monitor.db>   (TWENTY_API_KEY in the environment)
import collections,json,os,re,sqlite3,sys,time,urllib.parse,urllib.request
from datetime import datetime,timedelta

BASE='https://sales.app.runonflux.io/rest'
KEY=os.environ['TWENTY_API_KEY']
OBJ='indicadoresProspeccaoWati'
OPTOUT=re.compile(r'\b(sair|parar|pare|remover|remova|descadastr\w*|stop|n[aã]o (quero|tenho interesse)|sem interesse|n[aã]o me (chame|mande))\b',re.I)
WINDOW=timedelta(days=7)

def api(method,path,body=None):
    for i in range(5):
        req=urllib.request.Request(BASE+path,method=method,data=json.dumps(body).encode() if body is not None else None,
                                   headers={'Authorization':'Bearer '+KEY,'Content-Type':'application/json'})
        try:
            time.sleep(0.7); return json.loads(urllib.request.urlopen(req,timeout=120).read() or b'{}')
        except urllib.error.HTTPError as e:
            if e.code in (429,502,503,504) and i<4: time.sleep(5*(i+1)); continue
            raise RuntimeError(f'{method} {path} -> {e.code} {e.read()[:300]}')

def variant(text):
    # personalized greetings ("Olá, <empresa>. Aqui é a Aline…") become one message
    t=re.sub(r'\s+',' ',text or '').strip()
    t=re.sub(r'^Ol[áa],? [^.!?]{1,60}?[.!] Aqui é','Olá, {empresa}. Aqui é',t)
    rules=[('interesse em Fintechs','Fintechs (09/11)'),('interesse em Fintech OS','Fintech OS'),('dando sequência','Sequência da conversa'),
           ('nossa conversa por aqui','Reativação da conversa'),('Ainda há interesse','Ainda há interesse?')]
    for k,label in rules:
        if k.lower() in t.lower(): return label
    return t[:40]+'…'

def digits(p): return re.sub(r'\D','',p or '')

def meetings_by_phone():
    since=(datetime.utcnow()-timedelta(days=120)).strftime('%Y-%m-%dT00:00:00Z')
    f=urllib.parse.quote(f'dataHora[gte]:"{since}"')
    rows,cursor=[],None
    while True:
        r=api('GET',f'/reunioes?limit=200&filter={f}'+(f'&starting_after={cursor}' if cursor else ''))
        rows+=r['data']['reunioes']
        if not r['pageInfo']['hasNextPage']: break
        cursor=r['pageInfo']['endCursor']
    ids=sorted({x['pessoaId'] for x in rows if x.get('pessoaId') and x.get('resultado')!='CANCELED'})
    phone={}
    for i in range(0,len(ids),50):
        f=urllib.parse.quote('id[in]:['+','.join(ids[i:i+50])+']')
        for p in api('GET',f'/people?limit=60&filter={f}')['data']['people']:
            ph=p.get('phones') or {}
            nums=[digits((ph.get('primaryPhoneCallingCode') or '')+(ph.get('primaryPhoneNumber') or ''))]
            nums+=[digits((a.get('callingCode') or '')+(a.get('number') or '')) for a in (ph.get('additionalPhones') or [])]
            phone[p['id']]=[n for n in nums if len(n)>=8]
    out=collections.defaultdict(list)
    for x in rows:
        for n in phone.get(x.get('pessoaId'),[]): out[n[-8:]].append(x['dataHora'] or x['createdAt'])
    return out

def main(db):
    c=sqlite3.connect(db)
    phone={cid:digits(p) for cid,p in c.execute("select id,phone from contacts where platform='wati'")}
    replies=collections.defaultdict(list)
    for cid,at,text in c.execute("select contact_id,created_at,text from messages where platform='wati' and role='customer'"):
        replies[cid].append((at,text or ''))
    meet=meetings_by_phone()
    agg=collections.defaultdict(lambda:collections.Counter())
    seen=set()
    for cid,at,raw in c.execute("select contact_id,created_at,raw from messages where platform='wati' and role='broadcast' order by created_at"):
        r=json.loads(raw); day=at[:10]; v=variant(r.get('final_text'))
        if (cid,day,v) in seen: continue  # one send per contact, day and message
        seen.add((cid,day,v)); a=agg[(day,v)]; st=r.get('status_string') or ''
        a['enviados']+=1
        if st in ('DELIVERED','READ'): a['entregues']+=1
        if st=='READ': a['lidos']+=1
        if st=='FAILED': a['falhas']+=1; continue
        t0=datetime.fromisoformat(at[:19]); t1=t0+WINDOW
        rs=[x for x in replies.get(cid,[]) if t0<=datetime.fromisoformat(x[0][:19])<=t1]
        if rs: a['respostas']+=1
        if any(OPTOUT.search(x[1]) for x in rs): a['optouts']+=1
        if any(m and m[:19]>=at[:19] for m in meet.get(phone.get(cid,'')[-8:],[])): a['reunioes']+=1
    existing={}
    cursor=None
    while True:
        r=api('GET',f'/{OBJ}?limit=200'+(f'&starting_after={cursor}' if cursor else ''))
        for x in r['data'][OBJ]: existing[x['name']]=x['id']
        if not r['pageInfo']['hasNextPage']: break
        cursor=r['pageInfo']['endCursor']
    pct=lambda a,b:round(100*a/b,1) if b else 0
    for (day,v),a in sorted(agg.items()):
        ok=a['enviados']-a['falhas']
        body={'name':f'{day} | {v}','data':day,'recorte':'Mensagem','valorRecorte':v,
              **{k:a[k] for k in ('enviados','entregues','lidos','falhas','respostas','optouts','reunioes')},
              'taxaEntrega':pct(a['entregues'],a['enviados']),'taxaLeitura':pct(a['lidos'],ok),
              'taxaResposta':pct(a['respostas'],ok),'taxaReuniao':pct(a['reunioes'],ok)}
        if body['name'] in existing: api('PATCH',f'/{OBJ}/{existing[body["name"]]}',body)
        else: api('POST',f'/{OBJ}',body)
    tot=sum(agg.values(),collections.Counter())
    print(json.dumps({'linhas':len(agg),**tot},ensure_ascii=False))

if __name__=='__main__':
    main(sys.argv[1])
