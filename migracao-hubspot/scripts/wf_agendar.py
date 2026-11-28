# CRM workflow "Agendar reunião": a button pinned on the deal (manual trigger on one opportunity).
# 1. form: Agenda de (seller, defaults to the deal owner), Data, Horário (30-min list), Título (starts
#    with "Binary XZ | "), Observações; 2. posts it to the n8n flow built by n8n_agendar.py (Cal.com
#    booking with Google Meet, Reunião on the deal); 3. a last form shows the ready-to-send message for
#    the client (or the free times when the chosen one is busy) to copy into the chat.
# Field ids: SELECT options come from CRM fields (opportunity.responsavel, reuniao.horarioAgendamento).
# Needs the user login token files (.user_token/.user_refresh) used by ugql.py: workflow mutations
# are not allowed with the API key.
# usage: wf_agendar.py <n8n webhook url> <x-vs-key> [--activate]
import json,sys,os,uuid
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from ugql import ugql
U=lambda:str(uuid.uuid4())
url,key=sys.argv[1],sys.argv[2]; activate='--activate' in sys.argv
RESP_FIELD,HORA_FIELD=sys.argv[3],sys.argv[4]
NAME='Agendar reunião'
def G(q,v=None):
    r=ugql(q,v)
    if r.get('errors'): raise SystemExit(json.dumps(r['errors'],ensure_ascii=False)[:1500])
    return r['data']
ERR={'retryOnFailure':{'value':False},'continueOnFailure':{'value':False}}
form_id,http_id,done_id=U(),U(),U()
def F(name,label,typ,ph,value=None,field=None):
    f={'id':U(),'name':name,'label':label,'type':typ,'placeholder':ph}
    if value is not None: f['value']=value
    if field: f['settings']={'selectType':'EXISTING_FIELD','selectedFieldId':field}
    return f
form={'id':form_id,'name':'Agendar reunião','type':'FORM','settings':{'input':[
    F('agenda','Agenda de','SELECT','Quem vai fazer a reunião','{{trigger.responsavel}}',RESP_FIELD),
    F('data','Data','DATE','Dia da reunião'),
    F('horario','Horário (Brasília)','SELECT','Escolha o horário',None,HORA_FIELD),
    F('titulo','Título','TEXT','Binary XZ | assunto','Binary XZ | '),
    F('email','E-mail do cliente (se o negócio não tiver contato com e-mail)','TEXT','cliente@empresa.com'),
    F('observacoes','Observações (vão no convite)','TEXT','Pauta, links… (opcional)'),
  ],'outputSchema':{},'errorHandlingOptions':ERR}}
ref=lambda f:'{{%s.%s}}'%(form_id,f)
http={'id':http_id,'name':'Criar evento no Google e reunião no CRM','type':'HTTP_REQUEST','settings':{'input':{
    'url':url,'method':'POST','headers':{'Content-Type':'application/json','x-vs-key':key},
    'body':{'dealId':'{{trigger.id}}','agenda':ref('agenda'),'data':ref('data'),'horario':ref('horario'),
            'titulo':ref('titulo'),'email':ref('email'),'observacoes':ref('observacoes')}},
  'outputSchema':{},'errorHandlingOptions':ERR}}
done={'id':done_id,'name':'Mensagem para o cliente','type':'FORM','settings':{'input':[
    F('mensagem','Copie e envie ao cliente no chat','TEXT','','{{%s.mensagem}}'%http_id),
  ],'outputSchema':{},'errorHandlingOptions':ERR}}
trigger={'name':'Botão no negócio','type':'MANUAL','position':{'x':0,'y':0},'nextStepIds':[],
  'settings':{'objectType':'opportunity','outputSchema':{},'icon':'IconCalendarPlus','isPinned':True,
              'availability':{'type':'SINGLE_RECORD','objectNameSingular':'opportunity'}}}

ex=G('query($f:WorkflowFilterInput){workflows(filter:$f){edges{node{id}}}}',{'f':{'name':{'eq':NAME}}})['workflows']['edges']
for e in ex:  # replace the previous version of the button
    vs=G('query($f:WorkflowVersionFilterInput){workflowVersions(filter:$f){edges{node{id status}}}}',{'f':{'workflowId':{'eq':e['node']['id']}}})['workflowVersions']['edges']
    for v in vs:
        if v['node']['status']=='ACTIVE': G('mutation($v:UUID!){deactivateWorkflowVersion(workflowVersionId:$v)}',{'v':v['node']['id']})
    G('mutation($id:UUID!){deleteWorkflow(id:$id){id}}',{'id':e['node']['id']}); print('versão anterior removida',e['node']['id'])
wid=G('mutation($d:WorkflowCreateInput!){createWorkflow(data:$d){id}}',{'d':{'name':NAME}})['createWorkflow']['id']
vs=G('query($f:WorkflowVersionFilterInput){workflowVersions(filter:$f){edges{node{id status}}}}',{'f':{'workflowId':{'eq':wid}}})['workflowVersions']['edges']
vid=[x['node'] for x in vs if x['node']['status']=='DRAFT'][0]['id']
G('mutation($id:UUID!,$d:WorkflowVersionUpdateInput!){updateWorkflowVersion(id:$id,data:$d){id}}',{'id':vid,'d':{'trigger':trigger}})
parent='trigger'
for i,stp in enumerate([form,http,done]):
    G('mutation($i:CreateWorkflowVersionStepInput!){createWorkflowVersionStep(input:$i){__typename}}',
      {'i':{'workflowVersionId':vid,'stepType':stp['type'],'parentStepId':parent,'id':stp['id'],'position':{'x':0,'y':150*(i+1)},'defaultSettings':stp['settings']}})
    cur=[x for x in G('query($f:WorkflowVersionFilterInput){workflowVersion(filter:$f){steps}}',{'f':{'id':{'eq':vid}}})['workflowVersion']['steps'] if x['id']==stp['id']][0]
    cur.pop('__typename',None)
    cur.update({'name':stp['name'],'valid':True,'settings':{**cur['settings'],'input':stp['settings']['input'],'errorHandlingOptions':ERR}})
    G('mutation($i:UpdateWorkflowVersionStepInput!){updateWorkflowVersionStep(input:$i){id}}',{'i':{'workflowVersionId':vid,'step':cur}})
    parent=stp['id']
if activate: G('mutation($v:UUID!){activateWorkflowVersion(workflowVersionId:$v)}',{'v':vid})
print('ok', wid, vid, 'ativo' if activate else 'rascunho')
