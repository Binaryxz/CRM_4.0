# CRM workflow "Marcar como perdido": button pinned on the deal (manual trigger on one opportunity).
# 1. form asks the "Motivo de perda" (the deal field hsClosedLostReason, same options as HubSpot);
# 2. the deal goes to stage "Negócio perdido" with that reason saved.
# Needs the user login token files (.user_token/.user_refresh) used by ugql.py: workflow mutations are not
# allowed with the API key.
# usage: wf_perdido.py [--activate]
import json,os,sys,uuid
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from gql import gql
from ugql import ugql
U=lambda:str(uuid.uuid4())
activate='--activate' in sys.argv
NAME='Marcar como perdido'
def G(q,v=None):
    r=ugql(q,v)
    if r.get('errors'): raise SystemExit(json.dumps(r['errors'],ensure_ascii=False)[:1500])
    return r['data']
oid=[e['node']['id'] for e in gql('{objects(paging:{first:300}){edges{node{id nameSingular}}}}')['data']['objects']['edges']
     if e['node']['nameSingular']=='opportunity'][0]
FID={e['node']['name']:e['node']['id'] for e in gql('query($f:FieldFilter){fields(filter:$f,paging:{first:500}){edges{node{id name}}}}',
                                                     {'f':{'objectMetadataId':{'eq':oid}}})['data']['fields']['edges']}
ERR={'retryOnFailure':{'value':False},'continueOnFailure':{'value':False}}
form_id,upd_id=U(),U()
form={'id':form_id,'name':'Motivo da perda','type':'FORM','settings':{'input':[
    {'id':U(),'name':'motivo','label':'Motivo de perda','type':'SELECT','placeholder':'Por que o negócio foi perdido?',
     'settings':{'selectType':'EXISTING_FIELD','selectedFieldId':FID['hsClosedLostReason']}},
  ],'outputSchema':{},'errorHandlingOptions':ERR}}
upd={'id':upd_id,'name':'Move para Negócio perdido','type':'UPDATE_RECORD','settings':{'input':{
    'objectName':'opportunity','objectRecordId':'{{trigger.id}}',
    'objectRecord':{'stage':'NEGOCIO_PERDIDO','hsClosedLostReason':'{{%s.motivo}}'%form_id},
    'fieldsToUpdate':['stage','hsClosedLostReason']},
  'outputSchema':{},'errorHandlingOptions':ERR}}
trigger={'name':'Botão no negócio','type':'MANUAL','position':{'x':0,'y':0},'nextStepIds':[],
  'settings':{'objectType':'opportunity','outputSchema':{},'icon':'IconThumbDown','isPinned':True,
              'availability':{'type':'SINGLE_RECORD','objectNameSingular':'opportunity'}}}

for e in G('query($f:WorkflowFilterInput){workflows(filter:$f){edges{node{id}}}}',{'f':{'name':{'eq':NAME}}})['workflows']['edges']:
    for v in G('query($f:WorkflowVersionFilterInput){workflowVersions(filter:$f){edges{node{id status}}}}',{'f':{'workflowId':{'eq':e['node']['id']}}})['workflowVersions']['edges']:
        if v['node']['status']=='ACTIVE': G('mutation($v:UUID!){deactivateWorkflowVersion(workflowVersionId:$v)}',{'v':v['node']['id']})
    G('mutation($id:UUID!){deleteWorkflow(id:$id){id}}',{'id':e['node']['id']}); print('versão anterior removida')
wid=G('mutation($d:WorkflowCreateInput!){createWorkflow(data:$d){id}}',{'d':{'name':NAME}})['createWorkflow']['id']
vs=G('query($f:WorkflowVersionFilterInput){workflowVersions(filter:$f){edges{node{id status}}}}',{'f':{'workflowId':{'eq':wid}}})['workflowVersions']['edges']
vid=[x['node'] for x in vs if x['node']['status']=='DRAFT'][0]['id']
G('mutation($id:UUID!,$d:WorkflowVersionUpdateInput!){updateWorkflowVersion(id:$id,data:$d){id}}',{'id':vid,'d':{'trigger':trigger}})
parent='trigger'
for i,stp in enumerate([form,upd]):
    G('mutation($i:CreateWorkflowVersionStepInput!){createWorkflowVersionStep(input:$i){__typename}}',
      {'i':{'workflowVersionId':vid,'stepType':stp['type'],'parentStepId':parent,'id':stp['id'],'position':{'x':0,'y':150*(i+1)},'defaultSettings':stp['settings']}})
    cur=[x for x in G('query($f:WorkflowVersionFilterInput){workflowVersion(filter:$f){steps}}',{'f':{'id':{'eq':vid}}})['workflowVersion']['steps'] if x['id']==stp['id']][0]
    cur.pop('__typename',None)
    cur.update({'name':stp['name'],'valid':True,'settings':{**cur['settings'],'input':stp['settings']['input'],'errorHandlingOptions':ERR}})
    G('mutation($i:UpdateWorkflowVersionStepInput!){updateWorkflowVersionStep(input:$i){id}}',{'i':{'workflowVersionId':vid,'step':cur}})
    parent=stp['id']
if activate: G('mutation($v:UUID!){activateWorkflowVersion(workflowVersionId:$v)}',{'v':vid})
print('ok',wid,vid,'ativo' if activate else 'rascunho')
