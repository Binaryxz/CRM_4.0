# CRM workflow "Agendar reunião": a button pinned on the deal (manual trigger on one opportunity).
# Opens a form (data, horário, duração, título, observações) and posts it to the n8n flow built by
# n8n_agendar.py, which creates the Google Calendar event with Meet and the Reunião in the CRM.
# Needs the user login token files (.user_token/.user_refresh) used by ugql.py: workflow mutations
# are not allowed with the API key.
# usage: wf_agendar.py <n8n webhook url> <x-vs-key> [--activate]
import json,sys,os,uuid
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from ugql import ugql
U=lambda:str(uuid.uuid4())
url,key=sys.argv[1],sys.argv[2]; activate='--activate' in sys.argv
NAME='Agendar reunião'
def G(q,v=None):
    r=ugql(q,v)
    if r.get('errors'): raise SystemExit(json.dumps(r['errors'],ensure_ascii=False)[:1500])
    return r['data']
ERR={'retryOnFailure':{'value':False},'continueOnFailure':{'value':False}}
form_id,http_id=U(),U()
F=lambda name,label,typ,ph: {'id':U(),'name':name,'label':label,'type':typ,'placeholder':ph}
form={'id':form_id,'name':'Dados da reunião','type':'FORM','settings':{'input':[
    F('data','Data','DATE','Dia da reunião'),
    F('horario','Horário (Brasília)','TEXT','Ex.: 14:30'),
    F('duracao','Duração (minutos)','NUMBER','30'),
    F('titulo','Título (opcional)','TEXT','Em branco: Binary XZ | nome do negócio'),
    F('observacoes','Observações (vão no convite)','TEXT','Pauta, links…'),
  ],'outputSchema':{},'errorHandlingOptions':ERR}}
ref=lambda f:'{{%s.%s}}'%(form_id,f)
http={'id':http_id,'name':'Criar evento no Google e reunião no CRM','type':'HTTP_REQUEST','settings':{'input':{
    'url':url,'method':'POST','headers':{'Content-Type':'application/json','x-vs-key':key},
    'body':{'dealId':'{{trigger.id}}','data':ref('data'),'horario':ref('horario'),'duracao':ref('duracao'),
            'titulo':ref('titulo'),'observacoes':ref('observacoes')}},
  'outputSchema':{},'errorHandlingOptions':ERR}}
trigger={'name':'Botão no negócio','type':'MANUAL','position':{'x':0,'y':0},'nextStepIds':[],
  'settings':{'objectType':'opportunity','outputSchema':{},'icon':'IconCalendarPlus','isPinned':True,
              'availability':{'type':'SINGLE_RECORD','objectNameSingular':'opportunity'}}}

ex=G('query($f:WorkflowFilterInput){workflows(filter:$f){edges{node{id}}}}',{'f':{'name':{'eq':NAME}}})['workflows']['edges']
if ex: raise SystemExit(f'Já existe um workflow "{NAME}" ({ex[0]["node"]["id"]}). Apague ou renomeie antes de recriar.')
wid=G('mutation($d:WorkflowCreateInput!){createWorkflow(data:$d){id}}',{'d':{'name':NAME}})['createWorkflow']['id']
vs=G('query($f:WorkflowVersionFilterInput){workflowVersions(filter:$f){edges{node{id status}}}}',{'f':{'workflowId':{'eq':wid}}})['workflowVersions']['edges']
vid=[x['node'] for x in vs if x['node']['status']=='DRAFT'][0]['id']
G('mutation($id:UUID!,$d:WorkflowVersionUpdateInput!){updateWorkflowVersion(id:$id,data:$d){id}}',{'id':vid,'d':{'trigger':trigger}})
parent='trigger'
for i,stp in enumerate([form,http]):
    G('mutation($i:CreateWorkflowVersionStepInput!){createWorkflowVersionStep(input:$i){__typename}}',
      {'i':{'workflowVersionId':vid,'stepType':stp['type'],'parentStepId':parent,'id':stp['id'],'position':{'x':0,'y':150*(i+1)},'defaultSettings':stp['settings']}})
    cur=[x for x in G('query($f:WorkflowVersionFilterInput){workflowVersion(filter:$f){steps}}',{'f':{'id':{'eq':vid}}})['workflowVersion']['steps'] if x['id']==stp['id']][0]
    cur.pop('__typename',None)
    cur.update({'name':stp['name'],'valid':True,'settings':{**cur['settings'],'input':stp['settings']['input'],'errorHandlingOptions':ERR}})
    G('mutation($i:UpdateWorkflowVersionStepInput!){updateWorkflowVersionStep(input:$i){id}}',{'i':{'workflowVersionId':vid,'step':cur}})
    parent=stp['id']
if activate: G('mutation($v:UUID!){activateWorkflowVersion(workflowVersionId:$v)}',{'v':vid})
print('ok', wid, vid, 'ativo' if activate else 'rascunho')
