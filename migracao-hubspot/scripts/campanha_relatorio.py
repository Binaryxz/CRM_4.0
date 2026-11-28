# Campaign report by code x inbox, crossing the same phone: leads, real meetings, deals won and value.
# Real meeting = a Reunião in the CRM for that contact/deal on or after the first message (HubSpot
# meetings, Cal.com), or a meeting the lead confirmed in the conversation (v3 facts, evidence-checked).
# Output (scratchpad, has personal data -> never in git): campanhas.xlsx (all conversations + summary).
import json,sys,os,collections,datetime
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from neon import sql
W='workspace_3opw4hkf9s48qnyr2iw2ib9wa'; S='/tmp/claude-0/-home-user/7f254408-2553-5e0f-ad78-af4275bee129/scratchpad'; C=S+'/campanhas'
X=json.load(open(C+'/cruzamento.json'))
F={}
if os.path.exists(C+'/fatos_v3.jsonl'):
    for l in open(C+'/fatos_v3.jsonl'):
        r=json.loads(l); F[r['deal']]=r
meet=collections.defaultdict(list)
for r in sql(f'''select "pessoaId" p,"negocioId" n,extract(epoch from "dataHora")::bigint t,resultado::text s from {W}."_reuniao" where "deletedAt" is null and "dataHora" is not null''')['rows']:
    if r['s']=='CANCELED': continue
    for k in (r['p'],r['n']):
        if k: meet[k].append(int(r['t']))
deal={r['id']:r for r in sql(f'''select id,stage::text st,coalesce("amountAmountMicros",0)/1e6 v,"closeDate"::date::text cd from {W}.opportunity where "deletedAt" is null''')['rows']}
WON={'ACCOUNT_MANAGEMENT','NEGOCIO_FECHADO'}
rows=[]
for o in X:
    t=int(o['criada']); d=deal.get(o['negocio']) if o['negocio'] else None
    crm_meet=any(x>=t-86400 for x in meet.get(o['pessoa'],[])+meet.get(o['negocio'],[]))
    f=F.get(o['negocio']) or {}; conv_meet=(f.get('reuniao') or {}).get('valor') in ('agendada','realizada')
    camp=o['codigo'] or (f"sem código · {o['produto']}" if o['produto'] else ('sem código · anúncio' if o['texto_anuncio'] else 'sem anúncio (orgânico/outbound)'))
    rows.append({'caixa':o['caixa'],'campanha':camp,'codigo':o['codigo'] or '','produto':o['produto'] or '','data':datetime.datetime.fromtimestamp(t).strftime('%d/%m/%Y'),
                 'mes':datetime.datetime.fromtimestamp(t).strftime('%Y-%m'),'contato':o['contato'] or '','telefone':o['telefone'] or '','primeira_msg':o['primeira_msg'],
                 'negocio':bool(d),'etapa':d['st'] if d else '','reuniao_crm':crm_meet,'reuniao_conversa':conv_meet,'reuniao_real':crm_meet or conv_meet,
                 'fechou':bool(d and d['st'] in WON),'valor_fechado':float(d['v']) if d and d['st'] in WON else 0.0,'data_fechamento':(d['cd'] or '') if d else '',
                 'conversa':f"https://chat.binaryxz.com/app/accounts/2/conversations/{o['display_id']}"})
def summary(keyf):
    g=collections.defaultdict(lambda:{'conversas':0,'tel':set(),'tel_reuniao':set(),'tel_fechou':set(),'valor':0.0,'negocios':0})
    seenval=set()
    for r in rows:
        k=keyf(r); a=g[k]; a['conversas']+=1; tel=r['telefone'][-9:] or r['contato']; a['tel'].add(tel)
        if r['negocio']: a['negocios']+=1
        if r['reuniao_real']: a['tel_reuniao'].add(tel)
        if r['fechou']:
            a['tel_fechou'].add(tel)
            if (k,tel) not in seenval: a['valor']+=r['valor_fechado']; seenval.add((k,tel))
    out=[]
    for k,a in g.items():
        if str(k[0] if isinstance(k,tuple) else k).startswith('sem '): continue  # only real campaign codes
        n=len(a['tel'])
        out.append({**(dict(zip(('campanha','caixa'),k)) if isinstance(k,tuple) else {'campanha':k}),'conversas':a['conversas'],'leads (telefones)':n,'com negocio':a['negocios'],
                    'agendamentos reais':len(a['tel_reuniao']),'% agendou':round(100*len(a['tel_reuniao'])/n,1) if n else 0,
                    'fechados':len(a['tel_fechou']),'% fechou':round(100*len(a['tel_fechou'])/n,1) if n else 0,'valor fechado (R$)':round(a['valor'],2)})
    return sorted(out,key=lambda r:(-r['fechados'],-r['agendamentos reais'],-r['leads (telefones)']))
if __name__=='__main__':
    import openpyxl
    from openpyxl.styles import Font,PatternFill
    wb=openpyxl.Workbook(); first=True
    for title,data in [('Campanhas',summary(lambda r:r['campanha'])),('Campanha x caixa',summary(lambda r:(r['campanha'],r['caixa']))),
                       ('Campanha x mês',summary(lambda r:(r['campanha'],r['mes']))),('Conversas',[r for r in rows if r['codigo']])]:
        ws=wb.active if first else wb.create_sheet(); ws.title=title; first=False
        if title=='Campanha x mês':
            for r in data: r['mês']=r.pop('caixa')
        cols=list(data[0].keys()) if data else []
        ws.append(cols)
        for c in ws[1]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='1D2433')
        for r in data: ws.append([r[k] for k in cols])
        ws.freeze_panes='A2'
        for i,cn in enumerate(cols,1): ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width=min(60,max(12,len(str(cn))+2))
    p=S+'/campanhas_'+datetime.date.today().strftime('%Y-%m-%d')+'.xlsx'; wb.save(p); print(p)
    for r in summary(lambda r:r['campanha'])[:15]: print(r)
