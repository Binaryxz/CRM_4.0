# Stage review v2 (criterion in docs/migracao-hubspot/criterio-estagios.md):
# DeepSeek only extracts facts with evidence; dates come from Chatwoot; fixed rules pick the stage.
#   facts    -> extract facts for every in-scope deal (resumable)
#   preview  -> stage changes the rules would make
#   sample N -> N random deals with facts, transcript tail and decision, for manual validation
#   apply    -> write stages to the DB (no CRM workflows, nothing mirrored) with backup;
#               also restores deals changed by the first AI run that are now out of scope
import json,sys,os,time,datetime,collections,random,urllib.request,glob
from concurrent.futures import ThreadPoolExecutor
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from neon import sql
import etapa_ia as V1
W=V1.W; SP=V1.SP; URL,KEY=V1.URL,V1.KEY
OUT=SP+'/etapa_v2_fatos.jsonl'
START=datetime.datetime(2026,1,1).timestamp()
NOW=time.time()
ORDER=['MQL_INATIVO','LEAD','CONEXAO','AGENDAR_REUNIAO','APRESENTACAO','DEFININDO_ESCOPO','PRE_PROPOSTA_ENVIADA','NEGOCIACAO','CONTRATO','ACCOUNT_MANAGEMENT']
LOCKED={'ACCOUNT_MANAGEMENT','CONTRATO','CONTRATO_ENVIADO','NEGOCIO_FECHADO'}
SYSTEM="""Voce le conversas de WhatsApp entre vendedores da Binary XZ (software sob medida, IA, fintech) e um lead.
NAO decida estagio de funil. Extraia fatos com base SOMENTE no que esta escrito. Na duvida, o fato e falso.
Linhas marcadas [mensagem padrao] sao textos enviados em massa (tabelas de preco, apresentacoes, follow-ups): elas NUNCA provam proposta, reuniao ou escopo.
Cada fato verdadeiro exige "evidencia": copie LITERALMENTE um trecho curto (5 a 15 palavras) de UMA mensagem da conversa, sem a data e sem o nome. Sem trecho literal, o fato e falso.
Definicoes estritas:
- lead_respondeu: o Lead escreveu algo substantivo sobre o negocio (nao so "ok", "bom dia", emoji ou auto-resposta).
- reuniao: "agendada" so se o Lead confirmou dia/horario; "realizada" so se ha sinal claro de que a call aconteceu (ex.: "obrigado pela reuniao", resumo da call); "tentando_agendar" se ha convite e o Lead respondeu sobre horarios; "nao_compareceu" se faltou.
- escopo_discutido: o Lead descreveu requisitos/funcionalidades do projeto dele.
- proposta_enviada: o vendedor enviou proposta/orcamento PERSONALIZADO para este lead (documento, valor do projeto dele). Faixa de preco generica NAO conta.
- negociando_condicoes: depois da proposta, o Lead discute preco/prazo/pagamento.
- contrato_enviado: contrato ou minuta enviado para assinatura.
- fechou: pagamento feito, contrato assinado ou o lead ja e cliente.
- recusa: situacao ATUAL do Lead. "sem_interesse"/"sem_orcamento"/"escolheu_outro" so com frase explicita do Lead; "numero_errado"/"spam" se for o caso. "Agora nao, mais pra frente" NAO e recusa (use retorno_futuro).
- retorno_futuro: data em que o Lead pediu para voltar a falar, se houver.
- pergunta_pendente: se a ULTIMA mensagem relevante e do Lead e ainda nao foi respondida, resuma em ate 15 palavras o que ele pediu/perguntou; senao null.
Responda SOMENTE este JSON:
{"lead_respondeu":{"valor":bool,"evidencia":str|null},
 "reuniao":{"valor":"nenhuma"|"tentando_agendar"|"agendada"|"realizada"|"nao_compareceu","data":"dd/mm/aaaa"|null,"evidencia":str|null},
 "escopo_discutido":{"valor":bool,"evidencia":str|null},
 "proposta_enviada":{"valor":bool,"evidencia":str|null},
 "negociando_condicoes":{"valor":bool,"evidencia":str|null},
 "contrato_enviado":{"valor":bool,"evidencia":str|null},
 "fechou":{"valor":bool,"evidencia":str|null},
 "recusa":{"valor":"nenhuma"|"sem_interesse"|"sem_orcamento"|"escolheu_outro"|"numero_errado"|"spam","evidencia":str|null},
 "retorno_futuro":"dd/mm/aaaa"|null,
 "pergunta_pendente":str|null}"""
import re,unicodedata
def norm(t): return re.sub(r'\s+',' ',unicodedata.normalize('NFKD',(t or '').lower()).encode('ascii','ignore').decode()).strip()
_TEMPLATES=None
def templates():
    # seller texts sent in 10+ different conversations are mass messages, not evidence
    global _TEMPLATES
    if _TEMPLATES is None:
        seen=collections.defaultdict(set)
        for f in glob.glob(SP+'/cwinbox/2_*.jsonl'):
            for l in open(f):
                c=json.loads(l)
                for m in c['messages']:
                    if m['type']==1 and m.get('text'): seen[norm(m['text'])[:160]].add(c['id'])
        _TEMPLATES={k for k,v in seen.items() if len(v)>=10}
    return _TEMPLATES
def is_template(m): return m['type']==1 and norm(m.get('text'))[:160] in templates()
def lead_dates(convs):
    lead=[m['at'] for c in convs for m in c['messages'] if m['type']==0 and m.get('at')]
    first=min([m['at'] for c in convs for m in c['messages'] if m.get('at')] or [c.get('created') or NOW for c in convs])
    return (max(lead) if lead else None), first
def scope():
    groups,deals,nodeal,total=V1.load()
    return {d:sorted(cs,key=lambda c:c.get('created') or 0) for d,cs in groups.items() if max((c.get('last') or 0) for c in cs)>=START},deals
def transcript(convs):
    lines=[]
    for c in convs:
        lines.append(f"--- conversa {c['id']} (etiquetas: {', '.join(c['labels']) or 'nenhuma'})")
        for m in c['messages']:
            who='[nota interna]' if m.get('private') else ('Lead' if m['type']==0 else ('Vendedor' if m['type']==1 else 'Sistema'))
            if is_template(m): who+=' [mensagem padrao]'
            lines.append(f"{V1.ts(m['at'])} {who}: {(m['text'] or '').strip()[:500]}")
    t='\n'.join(lines)
    return t if len(t)<=10000 else t[:1500]+'\n[...]\n'+t[-8500:]
FACTS=['lead_respondeu','reuniao','escopo_discutido','proposta_enviada','negociando_condicoes','contrato_enviado','fechou','recusa']
def ask(deal_id,convs):
    req=urllib.request.Request(URL,method='POST',headers={'x-vs-key':KEY,'Content-Type':'application/json'},
        data=json.dumps({'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':f'Hoje: {datetime.date.today():%d/%m/%Y}\n\n'+transcript(convs)}]}).encode())
    err=None
    for attempt in range(4):
        try:
            r=json.loads(urllib.request.urlopen(req,timeout=150).read()); f=json.loads(r['content'])
            assert all(k in f for k in FACTS)
            return {'deal':deal_id,**f}
        except Exception as e: err=str(e); time.sleep(5*(attempt+1))
    return {'deal':deal_id,'erro':err}
SCHED=re.compile(r'(reuni|agend|horari|\bhora|\bcall\b|meet|videocham|chamada|amanha|segunda|terca|quarta|quinta|sexta|sabado|\b\d{1,2} ?h\b|\b\d{1,2}:\d{2}|as \d{1,2}\b|falamos|conversa(r|mos)|ligar|ligacao|apresenta)')
def verified(f,convs):
    # keep a fact only if its evidence is literally in a non-template message of the conversation
    texts=[norm(m.get('text')) for c in convs for m in c['messages'] if not is_template(m)]
    out={}; dropped=[]
    for k in FACTS:
        v=f.get(k) or {}; val=v.get('valor'); ev=norm(v.get('evidencia'))
        positive=val not in (False,None,'nenhuma')
        ok=positive and len(ev)>=8 and any(ev[:60] in t for t in texts)
        if ok and k=='reuniao' and not SCHED.search(ev): ok=False  # a meeting claim must quote scheduling words
        out[k]=val if (ok or not positive) else (False if isinstance(val,bool) else 'nenhuma')
        if positive and not ok: dropped.append(k)
        out['ev_'+k]=v.get('evidencia') if ok else None
    return out,dropped
def parse(d):
    try: return datetime.datetime.strptime(d,'%d/%m/%Y').timestamp()
    except Exception: return None
def needs_reply(convs):
    msgs=[m for c in convs for m in c['messages'] if not m.get('private') and m['type'] in (0,1)]
    return bool(msgs) and msgs[-1]['type']==0
def decide(raw,convs,current):
    f,dropped=verified(raw,convs)
    labels={l.lower() for c in convs for l in c['labels']}
    last_lead,first=lead_dates(convs)
    idle=(NOW-last_lead)/86400 if last_lead else (NOW-first)/86400
    lost_label=any(l.startswith('perdido') for l in labels)
    if f['fechou'] or 'cliente' in labels: s,why='ACCOUNT_MANAGEMENT','fechou'
    elif f['recusa']!='nenhuma': s,why='NEGOCIO_PERDIDO','recusa: '+f['recusa']
    elif f['contrato_enviado']: s,why='CONTRATO','contrato enviado'
    elif f['negociando_condicoes'] and f['proposta_enviada']: s,why='NEGOCIACAO','negociando condicoes'
    elif f['proposta_enviada']: s,why='PRE_PROPOSTA_ENVIADA','proposta enviada'
    elif f['escopo_discutido'] and f['reuniao']=='realizada': s,why='DEFININDO_ESCOPO','escopo discutido apos reuniao'
    elif f['reuniao'] in ('agendada','realizada'): s,why='APRESENTACAO','reuniao '+f['reuniao']
    elif f['reuniao']=='tentando_agendar' or (f['reuniao']=='nao_compareceu' and f['lead_respondeu']): s,why='AGENDAR_REUNIAO','agendando reuniao'
    elif f['lead_respondeu']: s,why='CONEXAO','lead respondeu'
    else: s,why=('LEAD','primeiro contato recente') if (NOW-first)/86400<=7 else ('MQL_INATIVO','lead nunca respondeu')
    future=parse(raw.get('retorno_futuro') or '')
    waiting=bool(future and future>NOW)
    if not waiting and s in ('LEAD','CONEXAO','AGENDAR_REUNIAO') and idle>30: s,why='MQL_INATIVO',f'{why}; sem resposta ha {int(idle)} dias'
    if not waiting and s in ('APRESENTACAO','DEFININDO_ESCOPO','PRE_PROPOSTA_ENVIADA','NEGOCIACAO') and idle>90: s,why='MQL_INATIVO',f'{why}; sem resposta ha {int(idle)} dias'
    # reopening a lost deal needs real progress (at least scheduling a meeting) in the last 30 days
    reengaged=idle<=30 and s in ORDER and ORDER.index(s)>=ORDER.index('AGENDAR_REUNIAO')
    if lost_label and s!='ACCOUNT_MANAGEMENT' and not reengaged: s,why='NEGOCIO_PERDIDO','etiqueta perdido'
    if current in LOCKED and s!=current and s!='ACCOUNT_MANAGEMENT': return current,'travado: '+current,idle,f,dropped
    if current=='NEGOCIO_PERDIDO' and s!='NEGOCIO_PERDIDO' and not reengaged and s!='ACCOUNT_MANAGEMENT': return current,'perdido sem reengajamento',idle,f,dropped
    return s,why,idle,f,dropped
def facts(): return {json.loads(l)['deal']:json.loads(l) for l in open(OUT)} if os.path.exists(OUT) else {}
def plan():
    sc,deals=scope(); fs=facts(); out=[]
    for d,convs in sc.items():
        raw=fs.get(d)
        if not raw or 'erro' in raw: continue
        s,why,idle,f,dropped=decide(raw,convs,deals[d]['stage'])
        ev=next((f['ev_'+k] for k in ['fechou','recusa','contrato_enviado','negociando_condicoes','proposta_enviada','escopo_discutido','reuniao','lead_respondeu'] if f.get('ev_'+k)),None)
        out.append({'deal':d,'nome':deals[d]['name'],'atual':deals[d]['stage'],'novo':s,'motivo':why,'dias_sem_resposta':int(idle),'evidencia':ev,
                    'descartados':dropped,'responder':needs_reply(convs),'pendente':raw.get('pergunta_pendente'),'fatos':f,
                    'ultima_lead':lead_dates(convs)[0],'conversa':convs[-1]['id']})
    return out,sc
if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd=='facts':
        sc,deals=scope(); done=facts(); todo=[(d,cs) for d,cs in sc.items() if d not in done or 'erro' in done[d]]
        print(f'{len(sc)} negocios no escopo (2026) | {len(todo)} a extrair',flush=True)
        with open(OUT,'a') as f, ThreadPoolExecutor(2) as pool:
            for n,r in enumerate(pool.map(lambda t:ask(*t),todo),1):
                f.write(json.dumps(r,ensure_ascii=False)+'\n'); f.flush()
                if n%100==0: print(time.strftime('%H:%M:%S'),n,'/',len(todo),flush=True)
        print('fatos prontos',flush=True)
    elif cmd=='preview':
        p,sc=plan(); ch=[x for x in p if x['novo']!=x['atual']]
        print(f'escopo {len(sc)} | com fatos {len(p)} | mudam {len(ch)} | ficam {len(p)-len(ch)}')
        for (a,b),n in collections.Counter((x['atual'],x['novo']) for x in ch).most_common(30): print(f'  {a} -> {b}: {n}')
        print('estagio final no escopo:',dict(collections.Counter(x['novo'] for x in p)))
    elif cmd=='sample':
        p,sc=plan(); random.seed(int(sys.argv[3]) if len(sys.argv)>3 else 7)
        for x in random.sample(p,int(sys.argv[2])):
            print(f"\n##### {x['nome']} | atual {x['atual']} -> regra {x['novo']} ({x['motivo']}) | {x['dias_sem_resposta']}d sem resposta")
            print('fatos:',{k:v for k,v in x['fatos'].items() if not k.startswith('ev_') and v not in (False,None,'nenhuma')},'| evidencia:',x['evidencia'],'| descartados:',x['descartados'])
            print(transcript(sc[x['deal']])[-1800:])
    elif cmd=='apply':
        p,sc=plan(); ch=[x for x in p if x['novo']!=x['atual']]
        restore=[]
        for bk in glob.glob(D+'/../dados/etapas_ia_2026*.json'):
            for r in json.load(open(bk)):
                if r['id'] not in sc: restore.append({'deal':r['id'],'atual':r['para'],'novo':r['de'],'motivo':'fora do escopo 2026: volta ao estagio anterior'})
        cur={r['id']:r['stage'] for r in sql(f"select id,stage::text stage from {W}.opportunity where id in ({','.join(repr(x['deal']) for x in restore) or repr('00000000-0000-0000-0000-000000000000')})")['rows']}
        restore=[x for x in restore if cur.get(x['deal'])==x['atual']]
        todo=ch+restore; bk=f'{D}/../dados/etapas_v2_{time.strftime("%Y%m%d_%H%M")}.json'
        json.dump([{k:x.get(k) for k in ('deal','nome','atual','novo','motivo','dias_sem_resposta','evidencia')} for x in todo],open(bk,'w'),ensure_ascii=False,indent=0)
        for i in range(0,len(todo),200):
            vals=",".join(f"('{x['deal']}','{x['novo']}')" for x in todo[i:i+200])
            sql(f'''update {W}.opportunity o set stage=v.s::{W}.opportunity_stage_enum,"updatedAt"=now() from (values {vals}) v(id,s) where o.id=v.id::uuid''')
        print(f'aplicado: {len(ch)} pelo criterio + {len(restore)} restaurados | backup {bk}')
