# CRM structure for the Chatwoot sweep: link/summary fields on person, AI fields on
# opportunity and the "Conversa (Chatwoot)" object. Idempotent.
import json,sys,os,re,unicodedata
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from gql import gql
COLORS=['gray','sky','blue','green','turquoise','yellow','orange','red','pink','purple']
def key(s):
    k=re.sub(r'[^A-Z0-9]+','_',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().upper()).strip('_') or 'VAZIO'
    return ('V_'+k) if k[0].isdigit() else k
def load():
    r=gql('{objects(paging:{first:200}){edges{node{id nameSingular fields(paging:{first:1000}){edges{node{id name}}}}}}}')
    return {e['node']['nameSingular']:e['node'] for e in r['data']['objects']['edges']}
M=load()
def ensure_object(ns,np,ls,lp,icon):
    if ns in M: return
    r=gql('mutation($i:CreateOneObjectInput!){createOneObject(input:$i){id}}',{'i':{'object':{'nameSingular':ns,'namePlural':np,'labelSingular':ls,'labelPlural':lp,'icon':icon,'isLabelSyncedWithName':False}}})
    if 'errors' in r: raise SystemExit(r['errors'])
    print('objeto criado',ns)
def ensure_field(obj,name,typ,label,icon,options=None,rel=None):
    if any(f['node']['name']==name for f in M[obj]['fields']['edges']): return
    f={'objectMetadataId':M[obj]['id'],'name':name,'label':label,'type':typ,'icon':icon,'isNullable':True}
    if options: f['options']=options
    if rel: f['relationCreationPayload']=rel
    r=gql('mutation($i:CreateOneFieldMetadataInput!){createOneField(input:$i){id}}',{'i':{'field':f}})
    print(('ERRO '+json.dumps(r['errors'][0].get('extensions',r['errors'][0]))[:300]) if 'errors' in r else 'campo', obj, name)
def opts(labels):
    out=[]; seen=set()
    for l in labels:
        k=key(l)[:63]
        if k in seen: continue
        seen.add(k); out.append({'label':l.replace(',',' -')[:60],'value':k,'color':COLORS[len(out)%10],'position':len(out)})
    return out
LABELS=json.load(open(D+'/cw/labels.json'))
CONTA=opts(['Binary XZ','Binary XZ - Ireland'])
STATUS=opts(['open','resolved','pending','snoozed'])
person=[('chatwootContatoId','TEXT','ID contato Chatwoot','IconHash',None),('chatwootConta','SELECT','Conta Chatwoot','IconBuildingStore',CONTA),
        ('chatwootLink','LINKS','Conversa no Chatwoot','IconMessages',None),('chatwootCaixa','TEXT','Caixa de entrada (Chatwoot)','IconInbox',None),
        ('chatwootAgente','TEXT','Agente (Chatwoot)','IconUserCircle',None),('chatwootEtiquetas','MULTI_SELECT','Etiquetas Chatwoot','IconTags',opts(LABELS)),
        ('chatwootStatus','SELECT','Status da conversa','IconProgress',STATUS),('chatwootUltimaMensagem','DATE_TIME','Última mensagem (Chatwoot)','IconClock',None),
        ('chatwootConversas','NUMBER','Nº de conversas (Chatwoot)','IconMessages',None)]
for f in person: ensure_field('person',*f)
for f in [('resumoConversaIa','TEXT','Resumo da conversa (IA)','IconSparkles',None),('proximoPassoIa','TEXT','Próximo passo (IA)','IconArrowRight',None),
          ('chatwootEtiquetas','MULTI_SELECT','Etiquetas Chatwoot','IconTags',opts(LABELS))]: ensure_field('opportunity',*f)
ensure_object('conversaChatwoot','conversasChatwoot','Conversa (Chatwoot)','Conversas (Chatwoot)','IconMessages')
M=load()
for f in [('chatwootId','TEXT','ID conversa Chatwoot','IconHash',None),('conta','SELECT','Conta','IconBuildingStore',CONTA),('caixa','TEXT','Caixa de entrada','IconInbox',None),
          ('agente','TEXT','Agente','IconUserCircle',None),('status','SELECT','Status','IconProgress',STATUS),('etiquetas','MULTI_SELECT','Etiquetas','IconTags',opts(LABELS)),
          ('inicio','DATE_TIME','Início','IconCalendar',None),('ultimaMensagem','DATE_TIME','Última mensagem','IconClock',None),('mensagens','NUMBER','Nº de mensagens','IconMessage',None),
          ('linkChatwoot','LINKS','Abrir no Chatwoot','IconExternalLink',None),('transcricao','RICH_TEXT','Transcrição','IconFileText',None),('resumoIa','TEXT','Resumo (IA)','IconSparkles',None)]:
    ensure_field('conversaChatwoot',*f)
for nm,lb,t in (('pessoa','Pessoa','person'),('negocio','Negócio','opportunity')):
    ensure_field('conversaChatwoot',nm,'RELATION',lb,'IconLink',rel={'type':'MANY_TO_ONE','targetObjectMetadataId':M[t]['id'],'targetFieldLabel':'Conversas (Chatwoot)','targetFieldIcon':'IconMessages'})
print('OK')
