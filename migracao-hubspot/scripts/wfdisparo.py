# HubSpot WhatsApp campaign workflows rebuilt as MANUAL (selected deals) CRM workflow drafts.
# The send step posts to an n8n webhook that is still switched off, so nothing is sent.
# usage: wfdisparo.py build | doc <out.md>
import json,sys,os,re
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
_argv=sys.argv; sys.argv=['wfgen.py','none']
import wfgen as W
sys.argv=_argv
from wfgen import U,step,G,ERR,STAGE,PIPE,FLOWS,st,save,sql,S,prop_value
SEND='https://workflow.binaryxz.com/webhook/'+open(D+'/.send_path').read().strip()
IDS=['1718264368','1720279931','1720279935','1720279936','1788182394','1818579303','1822348377','1825645401','1827333417','1865193307',
     '1865193393','1757370277','1664923490','1668917632','1655301981','1657287345','1657658551','1668637994','1662198850']
p=[e['node'] for e in W.meta['objects']['edges'] if e['node']['nameSingular']=='person'][0]
PERSON_ID=[x['node']['id'] for x in p['fields']['edges'] if x['node']['name']=='id'][0]
def describe(x):
    o=x['operation']; prop=x['property']; op=o.get('operator')
    if 'values' in o:
        vals=[STAGE.get(v,PIPE.get(v,v)) for v in o['values']]; return f"{prop} {op} {vals}"
    tp=o.get('timePoint') or {}
    if tp: return f"{prop} {op} hoje{tp.get('offset',{}).get('days',0):+d} dias"
    lo=(o.get('lowerBoundTimePoint') or {}); hi=(o.get('upperBoundTimePoint') or {})
    if lo or hi:
        f=lambda t: t.get('date') or (f"hoje{t.get('offset',{}).get('days',0):+d}d" if t.get('indexReference') else str({k:t.get(k) for k in ('year','month','day')}))
        return f"{prop} {op} {f(lo)} → {f(hi)}"
    return f"{prop} {op} {o.get('value','')}"
def criteria(f):
    out=[]
    for b in (f['enrollmentCriteria'].get('listFilterBranch') or {}).get('filterBranches',[]):
        out.append(' E '.join(describe(x) for x in b['filters']) or '(sem filtros diretos)')
    return out
def chain(f):
    # follows the main path; list branches take their first branch (documented)
    acts={a['actionId']:a for a in f['actions']}; cur=f['startActionId']; seen=set(); out=[]
    while cur and cur not in seen:
        seen.add(cur); a=acts[cur]; out.append(a)
        if a.get('type')=='LIST_BRANCH':
            cur=(a['listBranches'][0]['connection'] if a.get('listBranches') else a.get('defaultBranch',{})).get('nextActionId')
        else: cur=(a.get('connection') or {}).get('nextActionId')
    return out
def build(fid):
    f=FLOWS[fid]; fp=None; steps=[]; pending={}
    def flush():
        if pending: steps.append(step('UPDATE_RECORD','Atualizar negócio',{'objectName':'opportunity','objectRecordId':'{{trigger.id}}','objectRecord':dict(pending),'fieldsToUpdate':list(pending)})); pending.clear()
    for a in chain(f):
        t=a.get('actionTypeId') or a.get('type'); fl=a.get('fields',{})
        if t=='0-5' and fl.get('association') and fl.get('property_name')=='lifecyclestage':
            flush(); steps.append(step('UPDATE_RECORD','Atualizar etapa do ciclo do contato',{'objectName':'person','objectRecordId':'{{trigger.pointOfContactId}}','objectRecord':{'lifecycleStage':fl['value']['staticValue']},'fieldsToUpdate':['lifecycleStage']}))
        elif t=='0-5':
            k,v=prop_value(fl)
            if k: pending[k]=v
        elif t=='0-1':
            flush(); d=int(fl.get('delta') or 0); u=fl.get('time_unit')
            if d: steps.append(step('DELAY','Esperar %d %s'%(d,'min' if u=='MINUTES' else 'dias'),{'delayType':'DURATION','duration':{'minutes':d} if u=='MINUTES' else {'days':d}}))
        elif t=='1-3387953':
            flush()
            if not fp:
                fp=step('FIND_RECORDS','Ler contato principal',{'objectName':'person','limit':1,'filter':{'recordFilters':[{'id':U(),'type':'UUID','label':'Id','value':'{{trigger.pointOfContactId}}','operand':'IS','displayValue':'','fieldMetadataId':PERSON_ID,'recordFilterGroupId':'g1'}],'recordFilterGroups':[{'id':'g1','logicalOperator':'AND'}]}})
                steps.append(fp)
            steps.append(step('HTTP_REQUEST','Enviar WhatsApp: '+fl.get('templateName','?'),{'url':SEND,'method':'POST','headers':{'Content-Type':'application/json'},
                'body':{'campanha':f['name'],'template':fl.get('templateName'),'telefone':'{{%s.first.phones.primaryPhoneNumber}}'%fp['id'],
                        'codigoPais':'{{%s.first.phones.primaryPhoneCallingCode}}'%fp['id'],'contatoId':'{{trigger.pointOfContactId}}','negocioId':'{{trigger.id}}'}},ERR))
    flush()
    name=f"[HubSpot] {f['name'].strip()} (manual)"[:120]
    trig={'name':'Executar nos negócios selecionados','type':'MANUAL','position':{'x':0,'y':0},'nextStepIds':[],
          'settings':{'objectType':'opportunity','availability':{'type':'SINGLE_RECORD','objectNameSingular':'opportunity'},'outputSchema':{},'icon':'IconBrandWhatsapp','isPinned':False}}
    import wfcustom_pub as P
    P.publish(fid,name,steps,trig)
if __name__=='__main__':
    if sys.argv[1]=='build':
        for fid in (sys.argv[2].split(',') if len(sys.argv)>2 else IDS): build(fid)
    elif sys.argv[1]=='doc':
        L=['# Campanhas de WhatsApp do HubSpot (recriadas como rascunho)','',
           'Recriadas no CRM como workflows **manuais**: filtre os negócios numa visão com os critérios abaixo, selecione e use o comando do workflow. '
           'O envio vai para o webhook n8n *[Vendas Soberana] Envio WhatsApp das campanhas (CRM) — DESLIGADO*; enquanto ele estiver desligado nada é enviado '
           'e o workflow para antes de alterar campos. Nenhum destes workflows está ativo.','']
        for fid in IDS:
            f=FLOWS[fid]; L.append(f"## {'🟢' if f['isEnabled'] else '⚪'} {f['name'].strip()}  (HubSpot {fid})")
            L.append('- **Quem entrava (lista do HubSpot):**')
            for c in criteria(f): L.append(f'  - {c}')
            for a in chain(f):
                t=a.get('actionTypeId') or a.get('type'); fl=a.get('fields',{})
                if t=='1-3387953': L.append(f"- Enviar WhatsApp com template `{fl.get('templateName')}`")
                elif t=='0-5' and fl.get('association'): L.append(f"- Alterar no contato associado `{fl.get('property_name')}` = {fl['value'].get('staticValue')}")
                elif t=='0-5':
                    k,v=prop_value(fl); L.append(f"- Alterar `{k or fl.get('property_name')}` = {json.dumps(v,ensure_ascii=False)}")
                elif t=='0-1': L.append(f"- Esperar {fl.get('delta')} {fl.get('time_unit')}")
                elif t=='LIST_BRANCH': L.append(f"- Ramificação ({', '.join(b.get('branchName','?') for b in a.get('listBranches',[]))}) — no CRM segue o 1º ramo")
            L.append('')
        open(sys.argv[2],'w').write('\n'.join(L)); print('doc ok')
