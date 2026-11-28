# Links every Chatwoot conversation of the sales inboxes to its CRM contact (Chatwoot contact id, else
# last 9 phone digits) and to the deal opened for it (same contact, created closest to the conversation,
# within 30 days), then records on the deal: campaign code, inbox, product and Meta ad id.
# Writes campanhas/cruzamento.json for the reports. usage: campanha_cruzamento.py [--apply]
import json,sys,os,re,datetime,collections
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from neon import sql
from campanha import extrair
W='workspace_3opw4hkf9s48qnyr2iw2ib9wa'; S='/tmp/claude-0/-home-user/7f254408-2553-5e0f-ad78-af4275bee129/scratchpad'
dig=lambda x: re.sub(r'\D','',x or '')[-9:]
rows=[json.loads(l) for l in open(S+'/campanhas/primeiras.jsonl')]
people=sql(f'''select id,"chatwootContatoId" cid,right(regexp_replace(coalesce("phonesPrimaryPhoneNumber",''),'[^0-9]','','g'),9) ph from {W}.person where "deletedAt" is null''')['rows']
by_cid={p['cid']:p['id'] for p in people if p['cid']}; by_ph=collections.defaultdict(list)
for p in people:
    if p['ph'] and len(p['ph'])==9: by_ph[p['ph']].append(p['id'])
deals=sql(f'''select id,"pointOfContactId" p,extract(epoch from coalesce("dataCriacaoHubspot","createdAt"))::bigint t,stage::text st,pipeline::text pl,campanha,"caixaChatwoot" cx,
              coalesce("amountAmountMicros",0)/1e6 v from {W}.opportunity where "deletedAt" is null and "pointOfContactId" is not null''')['rows']
by_person=collections.defaultdict(list)
for d in deals: by_person[d['p']].append(d)
out=[]
for r in rows:
    code,prod,ad=extrair(r['primeira_msg'])
    pids=([by_cid[str(r['contact_id'])]] if str(r['contact_id']) in by_cid else [])+by_ph.get(dig(r['telefone']),[])
    cand=[d for pid in dict.fromkeys(pids) for d in by_person.get(pid,[])]
    t=int(r['criada']); best=min(cand,key=lambda d:abs(int(d['t'])-t)) if cand else None
    if best and abs(int(best['t'])-t)>30*86400: best=None
    out.append({**{k:r[k] for k in ('conv_id','display_id','caixa','contact_id','telefone','contato','criada','anuncio_id','quem_comecou')},'primeira_msg':(r['primeira_msg'] or '')[:300],
                'codigo':code,'produto':prod,'texto_anuncio':ad,'pessoa':pids[0] if pids else None,'negocio':best['id'] if best else None,
                'etapa':best['st'] if best else None,'pipeline':best['pl'] if best else None,'valor':float(best['v']) if best else 0})
json.dump(out,open(S+'/campanhas/cruzamento.json','w'),ensure_ascii=False)
n=len(out); print(f"conversas {n} | com contato no CRM {sum(1 for o in out if o['pessoa'])} | com negocio {sum(1 for o in out if o['negocio'])} | com codigo {sum(1 for o in out if o['codigo'])} | codigo+negocio {sum(1 for o in out if o['codigo'] and o['negocio'])}")
if '--apply' in sys.argv:
    # one campaign per deal: the earliest conversation linked to it that carries a code (else product of the ad text)
    per=collections.defaultdict(list)
    for o in out:
        if o['negocio']: per[o['negocio']].append(o)
    upd=[]
    for did,os_ in per.items():
        os_.sort(key=lambda o:o['criada'])
        withc=[o for o in os_ if o['codigo']]; o=withc[0] if withc else os_[0]
        camp=o['codigo'] or (f"sem código · {o['produto']}" if o['produto'] else ('sem código · anúncio' if o['texto_anuncio'] else None))
        upd.append((did,camp,o['caixa'],o['anuncio_id'],bool(o['codigo'])))
    q=lambda v:"null" if v is None else "'"+str(v).replace("'","''")+"'"
    for i in range(0,len(upd),300):
        vals=",".join(f"({q(d)},{q(c)},{q(x)},{q(a)},{str(h).lower()})" for d,c,x,a,h in upd[i:i+300])
        sql(f'''update {W}.opportunity o set
                  campanha = case when v.h then v.c else coalesce(o.campanha, v.c) end,
                  "caixaChatwoot" = v.x,
                  "anuncioId" = coalesce(o."anuncioId", v.a)
                from (values {vals}) v(id,c,x,a,h) where o.id=v.id::uuid''')
    print('negocios atualizados:',len(upd),'| com codigo:',sum(1 for u in upd if u[4]))
