# Reads the Chatwoot conversations downloaded by cwinbox.py, finds each one's deal in the CRM
# (Pipeline de vendas only, existing deals only) and asks DeepSeek (through a temporary n8n
# webhook) for the deal's current stage, using the conversation and its labels.
#   classify -> writes the AI answers (resumable)
#   preview  -> summary of the stage changes it would make
#   apply    -> writes the stages straight to the database (no CRM workflows fire, so no
#               tasks are created and nothing is mirrored to HubSpot); keeps a backup
import json,sys,os,glob,time,datetime,collections,urllib.request
from concurrent.futures import ThreadPoolExecutor
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from neon import sql
SP='/tmp/claude-0/-home-user/7f254408-2553-5e0f-ad78-af4275bee129/scratchpad'
W='workspace_3opw4hkf9s48qnyr2iw2ib9wa'
URL,KEY=open(SP+'/vs/.ia_webhook').read().split()
OUT=SP+'/etapa_ia.jsonl'
STAGES={'MQL_INATIVO':'o lead parou de responder ou nunca respondeu de verdade; sem conversa ativa recente',
 'LEAD':'primeiro contato recente, ainda sem troca real de mensagens com o vendedor',
 'CONEXAO':'o lead respondeu e esta conversando: entendendo a necessidade, qualificando',
 'AGENDAR_REUNIAO':'ha interesse claro e estao tentando marcar uma reuniao/call',
 'APRESENTACAO':'reuniao ou apresentacao marcada ou ja realizada',
 'DEFININDO_ESCOPO':'depois da apresentacao, discutindo requisitos/escopo do projeto',
 'PRE_PROPOSTA_ENVIADA':'proposta ou orcamento ja enviado ao lead',
 'NEGOCIACAO':'negociando preco, prazo ou condicoes da proposta',
 'CONTRATO':'contrato enviado ou em assinatura',
 'ACCOUNT_MANAGEMENT':'ja e cliente: fechou, pagou ou esta em atendimento pos-venda',
 'NEGOCIO_PERDIDO':'desistiu, sem interesse, sem orcamento, escolheu outro fornecedor, ou numero errado/spam'}
SYSTEM=('Voce classifica o estagio atual de um lead no funil de vendas da Binary XZ (software sob medida, IA, fintech) '
 'lendo a conversa de WhatsApp do Chatwoot e as etiquetas que os vendedores colocaram.\nEstagios possiveis:\n'+
 '\n'.join(f'- {k}: {v}' for k,v in STAGES.items())+
 '\nRegras: etiquetas sao sinais fortes: perdido* indica NEGOCIO_PERDIDO, cliente indica ACCOUNT_MANAGEMENT, '
 'qualificando indica pelo menos CONEXAO, sem_resposta/mql indicam MQL_INATIVO, salvo se a conversa mostrar claramente '
 'um avanco posterior. Considere as datas: se o lead nao responde ha mais de 30 dias e nao passou de CONEXAO, use MQL_INATIVO. '
 'Mensagens automaticas de follow-up sem resposta do lead nao contam como conversa. '
 'Responda SOMENTE um JSON: {"etapa":"<ESTAGIO>","confianca":<0 a 1>,"motivo":"<ate 20 palavras em portugues>"}')
def ts(x): return datetime.datetime.fromtimestamp(x).strftime('%d/%m/%Y') if x else '?'
def transcript(c,limit=7000):
    lines=[]
    for m in c['messages']:
        if m.get('private'): who='[nota interna]'
        else: who='Lead' if m['type']==0 else ('Vendedor' if m['type']==1 else 'Sistema')
        lines.append(f"{ts(m['at'])} {who}: {(m['text'] or '').strip()[:600]}")
    text='\n'.join(lines)
    return text[-limit:]
def load():
    convs=[json.loads(l) for f in glob.glob(SP+'/cwinbox/2_*.jsonl') for l in open(f)]
    ids=",".join(f"'{c['id']}'" for c in convs) or "'0'"
    link={int(r['c']):r['n'] for r in sql(f'''select "chatwootId" c,"negocioId" n from {W}."_conversaChatwoot" where "deletedAt" is null and "negocioId" is not null and conta='BINARY_XZ' and "chatwootId" in ({ids})''')['rows']}
    cids=",".join(f"'{c['contact_id']}'" for c in convs if c.get('contact_id')) or "'0'"
    bycontact={}
    for r in sql(f'''select p."chatwootContatoId" cid,o.id n from {W}.person p join {W}.opportunity o on o."pointOfContactId"=p.id and o."deletedAt" is null
                     where p."deletedAt" is null and o.pipeline='PIPELINE_DE_VENDAS' and p."chatwootContatoId" in ({cids}) order by o."updatedAt"''')['rows']:
        bycontact[int(float(r['cid']))]=r['n']
    deals={r['id']:r for r in sql(f'''select id,name,stage::text stage from {W}.opportunity where "deletedAt" is null and pipeline='PIPELINE_DE_VENDAS' ''')['rows']}
    groups=collections.defaultdict(list); nodeal=[]
    for c in convs:
        d=link.get(c['id']) or bycontact.get(c.get('contact_id'))
        if d in deals: groups[d].append(c)
        else: nodeal.append(c)
    return groups,deals,nodeal,len(convs)
def ask(deal,convs):
    convs=sorted(convs,key=lambda c:c.get('last') or 0)
    labels=sorted({l for c in convs for l in c['labels']})
    body='\n\n'.join(f"--- conversa {c['id']} (caixa {c['inbox']}, status {c['status']}, agente {c.get('assignee') or '-'})\n{transcript(c,7000//len(convs[-3:]))}" for c in convs[-3:])
    user=f"Hoje: {datetime.date.today():%d/%m/%Y}\nEstagio atual no CRM: {deal['stage']}\nEtiquetas: {', '.join(labels) or 'nenhuma'}\n\n{body}"
    req=urllib.request.Request(URL,method='POST',headers={'x-vs-key':KEY,'Content-Type':'application/json'},
        data=json.dumps({'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':user}]}).encode())
    for attempt in range(4):
        try:
            r=json.loads(urllib.request.urlopen(req,timeout=150).read())
            a=json.loads(r['content']); assert a.get('etapa') in STAGES
            return {'deal':deal['id'],'atual':deal['stage'],'etiquetas':labels,'conversas':[c['id'] for c in convs],**a}
        except Exception as e: err=str(e); time.sleep(5*(attempt+1))
    return {'deal':deal['id'],'atual':deal['stage'],'erro':err}
def results(): return {json.loads(l)['deal']:json.loads(l) for l in open(OUT)} if os.path.exists(OUT) else {}
PROTECTED={'ACCOUNT_MANAGEMENT','NEGOCIO_FECHADO','CONTRATO'}
def changes():
    out=[]
    for r in results().values():
        if 'etapa' not in r or r['etapa']==r['atual']: continue
        if r['atual'] in PROTECTED and r['etapa']!='ACCOUNT_MANAGEMENT': continue  # never pull a client/contract back by AI
        if r.get('confianca',0)<0.6: continue
        if r['atual']=='NEGOCIO_PERDIDO' and r['etapa'] in ('MQL_INATIVO','LEAD'): continue  # lost is a seller decision; only real new engagement reopens it
        out.append(r)
    return out
if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd=='classify':
        groups,deals,nodeal,total=load(); done=results()
        todo=[(deals[d],cs) for d,cs in groups.items() if d not in done]
        print(f'{total} conversas | {len(groups)} negocios no Pipeline de vendas | {len(nodeal)} conversas sem negocio | {len(todo)} a classificar',flush=True)
        json.dump([{'id':c['id'],'contato':c.get('contact_name'),'telefone':c.get('phone'),'caixa':c['inbox']} for c in nodeal],open(SP+'/etapa_sem_negocio.json','w'),ensure_ascii=False)
        with open(OUT,'a') as f, ThreadPoolExecutor(6) as pool:
            for n,r in enumerate(pool.map(lambda t:ask(*t),todo),1):
                f.write(json.dumps(r,ensure_ascii=False)+'\n'); f.flush()
                if n%200==0: print(time.strftime('%H:%M:%S'),n,'/',len(todo),flush=True)
        print('classificacao pronta',flush=True)
    elif cmd=='preview':
        res=results(); ch=changes()
        print(f"classificados {len(res)} | erros {sum('erro' in r for r in res.values())} | iguais {sum(r.get('etapa')==r['atual'] for r in res.values())} | mudariam {len(ch)}")
        for (a,b),n in collections.Counter((r['atual'],r['etapa']) for r in ch).most_common(25): print(f'  {a} -> {b}: {n}')
        print('destino:',dict(collections.Counter(r['etapa'] for r in ch)))
    elif cmd=='apply':
        ch=changes(); bk=f'{D}/../dados/etapas_ia_{time.strftime("%Y%m%d_%H%M")}.json'
        json.dump([{'id':r['deal'],'de':r['atual'],'para':r['etapa'],'motivo':r.get('motivo')} for r in ch],open(bk,'w'),ensure_ascii=False)
        for i in range(0,len(ch),200):
            vals=",".join(f"('{r['deal']}','{r['etapa']}')" for r in ch[i:i+200])
            sql(f'''update {W}.opportunity o set stage=v.s::{W}.opportunity_stage_enum, "updatedAt"=now() from (values {vals}) v(id,s) where o.id=v.id::uuid''')
        print('aplicado',len(ch),'backup',bk)
