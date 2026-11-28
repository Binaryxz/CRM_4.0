# Stage review v3: the v2 criterion (docs/migracao-hubspot/criterio-estagios.md) over the five sales inboxes
# (new, newsales, NewSales-desativada, NewSales3, NovoSales), deals linked by inbox + phone
# (campanha_cruzamento.py), plus money: proposal value, closed value and closing date, each with a literal
# evidence that must contain the number. Applies stage, amount and close date (with backup).
#   facts [caixa...] | preview | apply
import json,sys,os,re,time,datetime,collections,urllib.request
from concurrent.futures import ThreadPoolExecutor
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
import etapa_v2 as E
from neon import sql
S=E.SP; W=E.W; C=S+'/campanhas'; OUT=C+'/fatos_v3.jsonl'
SYSTEM=E.SYSTEM.replace(' "retorno_futuro":"dd/mm/aaaa"|null,',''' "valor_proposta":{"valor":numero em reais|null,"evidencia":str|null},
 "valor_fechado":{"valor":numero em reais|null,"evidencia":str|null},
 "data_fechamento":"dd/mm/aaaa"|null,
 "retorno_futuro":"dd/mm/aaaa"|null,''').replace('- retorno_futuro:','''- valor_proposta: valor total do projeto proposto a ESTE lead (ex.: "R$ 37 mil" = 37000). Faixa generica de tabela NAO conta.
- valor_fechado: valor efetivamente fechado/pago/assinado, se houver.
- data_fechamento: data em que fechou/pagou/assinou, se houver.
- retorno_futuro:''')
X=json.load(open(C+'/cruzamento.json'))
MSG={}
for l in open(C+'/mensagens.jsonl'):
    r=json.loads(l); MSG[r['conv']]=r['msgs']
def convs_by_deal(caixas=None):
    y26=datetime.datetime(2026,1,1).timestamp(); g=collections.defaultdict(list)
    for o in X:
        if not o['negocio'] or o['conv_id'] not in MSG: continue
        if not (int(o['criada'])>=y26 or o['caixa']=='new'): continue
        if caixas and o['caixa'] not in caixas: continue
        ms=sorted(MSG[o['conv_id']],key=lambda m:m['at'])
        g[o['negocio']].append({'id':o['display_id'],'inbox':o['caixa'],'labels':[],'messages':ms,'created':int(o['criada']),'last':ms[-1]['at'] if ms else int(o['criada'])})
    return {d:sorted(cs,key=lambda c:c['created']) for d,cs in g.items()}
# mass messages over this data set (seller text in 10+ conversations)
seen=collections.defaultdict(set)
for cid,ms in MSG.items():
    for m in ms:
        if m['type']==1 and m.get('text'): seen[E.norm(m['text'])[:160]].add(cid)
E._TEMPLATES={k for k,v in seen.items() if len(v)>=10}
def ask(deal,convs):
    req=urllib.request.Request(E.URL,method='POST',headers={'x-vs-key':E.KEY,'Content-Type':'application/json'},
        data=json.dumps({'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':f'Hoje: {datetime.date.today():%d/%m/%Y}\n\n'+E.transcript(convs)}]}).encode())
    err=None
    for a in range(4):
        try:
            r=json.loads(urllib.request.urlopen(req,timeout=150).read()); f=json.loads(r['content'])
            assert all(k in f for k in E.FACTS); return {'deal':deal,**f}
        except Exception as e: err=str(e); time.sleep(5*(a+1))
    return {'deal':deal,'erro':err}
def facts(): return {json.loads(l)['deal']:json.loads(l) for l in open(OUT)} if os.path.exists(OUT) else {}
def money(raw,key,convs):
    v=raw.get(key) or {}; ev=E.norm(v.get('evidencia')); val=v.get('valor')
    try: val=float(val)
    except Exception: return None
    texts=[E.norm(m.get('text')) for c in convs for m in c['messages'] if not E.is_template(m)]
    if val<=0 or len(ev)<4 or not re.search(r'\d',ev) or not any(ev[:60] in t for t in texts): return None
    return val
def evdate(raw,convs):
    d=E.parse(raw.get('data_fechamento') or '')
    if d: return d
    ev=E.norm(((raw.get('fechou') or {}).get('evidencia')))
    for c in convs:
        for m in c['messages']:
            if ev and ev[:60] in E.norm(m.get('text')): return m['at']
    return None
def plan(caixas=None):
    sc=convs_by_deal(caixas); fs=facts()
    ids=",".join(f"'{d}'" for d in sc) or "'00000000-0000-0000-0000-000000000000'"
    cur={r['id']:r for r in sql(f'''select id,name,stage::text stage,coalesce("amountAmountMicros",0)/1e6 v,"closeDate" cd from {W}.opportunity where id in ({ids}) and "deletedAt" is null''')['rows']}
    out=[]
    for d,convs in sc.items():
        raw=fs.get(d)
        if d not in cur or not raw or 'erro' in raw: continue
        st,why,idle,f,dropped=E.decide(raw,convs,cur[d]['stage'])
        vp=money(raw,'valor_proposta',convs); vf=money(raw,'valor_fechado',convs)
        amount=None
        if st=='ACCOUNT_MANAGEMENT' and (vf or vp): amount=vf or vp
        elif st in ('PRE_PROPOSTA_ENVIADA','NEGOCIACAO','CONTRATO') and vp and float(cur[d]['v'])==0: amount=vp
        close=evdate(raw,convs) if st=='ACCOUNT_MANAGEMENT' and cur[d]['stage']!='ACCOUNT_MANAGEMENT' else None
        out.append({'deal':d,'nome':cur[d]['name'],'caixa':convs[0]['inbox'],'atual':cur[d]['stage'],'novo':st,'motivo':why,'valor_atual':float(cur[d]['v']),
                    'valor_novo':amount,'fechamento':close,'evidencia':next((f['ev_'+k] for k in ['fechou','recusa','contrato_enviado','negociando_condicoes','proposta_enviada','escopo_discutido','reuniao','lead_respondeu'] if f.get('ev_'+k)),None),
                    'ev_valor':((raw.get('valor_fechado') or {}).get('evidencia') if vf else (raw.get('valor_proposta') or {}).get('evidencia')) if amount else None,'fatos':f})
    return out
if __name__=='__main__':
    cmd=sys.argv[1]; caixas=sys.argv[2:] or None
    if cmd=='facts':
        sc=convs_by_deal(caixas); done=facts(); order={'new':0,'NewSales3':1,'newsales':2,'NovoSales':3}
        todo=sorted([(d,cs) for d,cs in sc.items() if d not in done or 'erro' in done[d]],key=lambda t:order.get(t[1][0]['inbox'],9))
        print(f'{len(sc)} negocios | {len(todo)} a extrair',flush=True)
        with open(OUT,'a') as f, ThreadPoolExecutor(4) as pool:
            for n,r in enumerate(pool.map(lambda t:ask(*t),todo),1):
                f.write(json.dumps(r,ensure_ascii=False)+'\n'); f.flush()
                if n%200==0: print(time.strftime('%H:%M:%S'),n,'/',len(todo),flush=True)
        print('fatos prontos',flush=True)
    elif cmd=='preview':
        p=plan(caixas); ch=[x for x in p if x['novo']!=x['atual'] or x['valor_novo'] or x['fechamento']]
        print(f"analisados {len(p)} | mudam etapa {sum(x['novo']!=x['atual'] for x in p)} | ganham valor {sum(1 for x in p if x['valor_novo'])} | fechados novos {sum(1 for x in p if x['novo']=='ACCOUNT_MANAGEMENT' and x['atual']!='ACCOUNT_MANAGEMENT')}")
        for (a,b),n in collections.Counter((x['atual'],x['novo']) for x in p if x['novo']!=x['atual']).most_common(20): print(f'  {a} -> {b}: {n}')
        print('por caixa:',dict(collections.Counter(x['caixa'] for x in ch)))
    elif cmd=='apply':
        p=plan(caixas); ch=[x for x in p if x['novo']!=x['atual'] or x['valor_novo'] or x['fechamento']]
        bk=f'{S}/etapas_v3_{time.strftime("%Y%m%d_%H%M")}.json'
        json.dump([{k:x[k] for k in ('deal','nome','caixa','atual','novo','motivo','valor_atual','valor_novo','fechamento','evidencia','ev_valor')} for x in ch],open(bk,'w'),ensure_ascii=False)
        for x in ch:
            sets=[f"stage='{x['novo']}'::{W}.opportunity_stage_enum"]
            if x['valor_novo']: sets+= [f'"amountAmountMicros"={int(x["valor_novo"]*1e6)}','"amountCurrencyCode"=coalesce("amountCurrencyCode",\'BRL\')']
            if x['fechamento']: sets.append(f'''"closeDate"=to_timestamp({int(x['fechamento'])})''')
            sql(f'''update {W}.opportunity set {",".join(sets)},"updatedAt"=now() where id='{x['deal']}' ''')
        print('aplicado',len(ch),'| backup',bk)
