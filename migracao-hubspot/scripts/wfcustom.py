# Branching HubSpot workflows rebuilt as linear CRM workflows, using the n8n
# lookup webhook (value -> mapped value) instead of one branch per value.
# usage: wfcustom.py <name>[,<name>...] [--activate]
import json,sys,os,urllib.parse
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
_argv=sys.argv; sys.argv=['wfgen.py','none']
import wfgen as W
sys.argv=_argv
from wfgen import U,step,stage_filters,G,ERR,SOFT,FID,STAGE,PIPE,OPPF,FLOWS,st,save,sql,S,text,DUE_URL
LOOKUP='https://workflow.binaryxz.com/webhook/'+open(D+'/.lookup_path').read().strip()
def lookup(name,expr,mapping):
    return step('HTTP_REQUEST',name,{'url':LOOKUP+'?m='+urllib.parse.quote(json.dumps(mapping,ensure_ascii=False))+'&v='+expr,'method':'GET','headers':{}},SOFT)
def exact(expr,value,operand='IS',typ='UUID'):
    g=U(); return {'stepFilterGroups':[{'id':g,'logicalOperator':'AND'}],
                   'stepFilters':[{'id':U(),'type':typ,'stepOutputKey':expr,'operand':operand,'value':value,'stepFilterGroupId':g,'positionInStepFilterGroup':0,'isFullRecord':False}]}
def find_opp():
    return step('FIND_RECORDS','Ler negócio atual',{'objectName':'opportunity','limit':1,'filter':{'recordFilters':[{'id':U(),'type':'UUID','label':'Id','value':'{{trigger.properties.after.id}}','operand':'IS','displayValue':'','fieldMetadataId':FID['id']['id'],'recordFilterGroupId':'g1'}],'recordFilterGroups':[{'id':'g1','logicalOperator':'AND'}]}})
def publish(fid,name,steps,fields,enabled,activate):
    ex=G('query($f:WorkflowFilterInput){workflows(filter:$f){edges{node{id}}}}',{'f':{'name':{'eq':name}}})['workflows']['edges']
    wid=ex[0]['node']['id'] if ex else G('mutation($d:WorkflowCreateInput!){createWorkflow(data:$d){id}}',{'d':{'name':name}})['createWorkflow']['id']
    vs=G('query($f:WorkflowVersionFilterInput){workflowVersions(filter:$f){edges{node{id status}}}}',{'f':{'workflowId':{'eq':wid}}})['workflowVersions']['edges']
    drafts=[x['node'] for x in vs if x['node']['status']=='DRAFT']
    if not drafts:
        live=[x['node'] for x in vs if x['node']['status']=='ACTIVE']
        if live: G('mutation($v:UUID!){deactivateWorkflowVersion(workflowVersionId:$v)}',{'v':live[0]['id']})
        G('mutation($i:CreateDraftFromWorkflowVersionInput!){createDraftFromWorkflowVersion(input:$i){id}}',{'i':{'workflowId':wid,'workflowVersionIdToCopy':(live or [x['node'] for x in vs])[0]['id']}})
        vs=G('query($f:WorkflowVersionFilterInput){workflowVersions(filter:$f){edges{node{id status}}}}',{'f':{'workflowId':{'eq':wid}}})['workflowVersions']['edges']
        drafts=[x['node'] for x in vs if x['node']['status']=='DRAFT']
    vid=drafts[0]['id']
    sql(f'UPDATE {S}."workflowVersion" SET steps=\'[]\'::jsonb WHERE id=$1 AND status=\'DRAFT\'',[vid])
    trig={'name':'Negócio criado ou alterado','type':'DATABASE_EVENT','position':{'x':0,'y':0},'nextStepIds':[],
          'settings':{'eventName':'opportunity.upserted','fields':fields,'outputSchema':{}}}
    G('mutation($id:UUID!,$d:WorkflowVersionUpdateInput!){updateWorkflowVersion(id:$id,data:$d){id}}',{'id':vid,'d':{'trigger':trig}})
    parent='trigger'
    for i,stp in enumerate(steps):
        G('mutation($i:CreateWorkflowVersionStepInput!){createWorkflowVersionStep(input:$i){__typename}}',
          {'i':{'workflowVersionId':vid,'stepType':stp['type'],'parentStepId':parent,'id':stp['id'],'position':{'x':0,'y':150*(i+1)},'defaultSettings':stp['settings']}})
        cur=[x for x in G('query($f:WorkflowVersionFilterInput){workflowVersion(filter:$f){steps}}',{'f':{'id':{'eq':vid}}})['workflowVersion']['steps'] if x['id']==stp['id']][0]
        cur.pop('__typename',None)
        cur.update({'name':stp['name'],'valid':True,'settings':{**cur['settings'],'input':stp['settings']['input'],'errorHandlingOptions':stp['settings']['errorHandlingOptions']}})
        G('mutation($i:UpdateWorkflowVersionStepInput!){updateWorkflowVersionStep(input:$i){id}}',{'i':{'workflowVersionId':vid,'step':cur}})
        parent=stp['id']
    st[fid]={'workflowId':wid,'versionId':vid,'name':name,'hubspotEnabled':enabled,'active':False,'steps':len(steps)}; save()
    if activate and enabled:
        G('mutation($v:UUID!){activateWorkflowVersion(workflowVersionId:$v)}',{'v':vid}); st[fid]['active']=True; save()
    print('ok',fid,name,len(steps),'passos','| ativo' if st[fid]['active'] else '| rascunho')
def om(hs_prop): return OPPF[hs_prop][3]
def etapa_lead(act):
    f=FLOWS['1612455002']; br=f['actions'][0]['listBranches']; acts={a['actionId']:a for a in f['actions']}
    m={}
    for b in br:
        val=acts[b['connection']['nextActionId']]['fields']['value']['staticValue']; target=om('status_do_lead')[val]
        for fb in b['filterBranch']['filterBranches']:
            for x in fb['filters']:
                for s in x['operation']['values']: m[STAGE[s]]=target
    lk=lookup('Status do lead para esta etapa','{{trigger.properties.after.stage}}',m)
    steps=[lk, step('FILTER','Etapa tem status?',exact('{{%s.found}}'%lk['id'],'','IS_NOT_EMPTY')),
           step('UPDATE_RECORD','Atualizar status do lead',{'objectName':'opportunity','objectRecordId':'{{trigger.properties.after.id}}','objectRecord':{'statusDoLead':'{{%s.result}}'%lk['id']},'fieldsToUpdate':['statusDoLead']})]
    publish('1612455002','[HubSpot] '+f['name'],steps,['stage'],f['isEnabled'],act)
def temperatura(act):
    f=FLOWS['1612663125']; acts={a['actionId']:a for a in f['actions']}; m={}
    for b in f['actions'][0]['staticBranches']:
        m[om('temperatura____')[b['branchValue']]]=float(acts[b['connection']['nextActionId']]['fields']['value']['staticValue'])
    lk=lookup('Converter % em número','{{trigger.properties.after.temperatura}}',m)
    steps=[lk, step('FILTER','Valor reconhecido?',exact('{{%s.found}}'%lk['id'],'','IS_NOT_EMPTY')),
           step('UPDATE_RECORD','Atualizar temperatura (número)',{'objectName':'opportunity','objectRecordId':'{{trigger.properties.after.id}}','objectRecord':{'temperaturaNumero':'{{%s.result}}'%lk['id']},'fieldsToUpdate':['temperaturaNumero']})]
    publish('1612663125','[HubSpot] '+f['name'],steps,['temperatura'],f['isEnabled'],act)
def contato(fid,act):
    f=FLOWS[fid]; b=f['enrollmentCriteria']['listFilterBranch']['filterBranches'][0]
    stages=[STAGE[s] for x in b['filters'] if x['property']=='dealstage' for s in x['operation']['values']]
    excl=[v for sb in b['filterBranches'] for x in sb['filters'] if x['property']=='lifecyclestage' for v in x['operation']['values']]
    value=f['actions'][0]['fields']['value']['staticValue']
    fp=step('FIND_RECORDS','Ler contato principal',{'objectName':'person','limit':1,'filter':{'recordFilters':[{'id':U(),'type':'UUID','label':'Id','value':'{{trigger.properties.after.pointOfContactId}}','operand':'IS','displayValue':'','fieldMetadataId':[e['node'] for e in W.meta['objects']['edges'] if e['node']['nameSingular']=='person'][0]['fields']['edges'][0]['node']['id'] if False else PERSON_ID,'recordFilterGroupId':'g1'}],'recordFilterGroups':[{'id':'g1','logicalOperator':'AND'}]}})
    g=U(); notin={'stepFilterGroups':[{'id':g,'logicalOperator':'AND'}],'stepFilters':[{'id':U(),'type':'UUID','stepOutputKey':'{{%s.first.lifecycleStage}}'%fp['id'],'operand':'IS_NOT','value':v,'stepFilterGroupId':g,'positionInStepFilterGroup':i,'isFullRecord':False} for i,v in enumerate(excl)]}
    steps=[step('FILTER','Etapa confere',stage_filters(stages,[])),
           step('FILTER','Tem contato principal?',exact('{{trigger.properties.after.pointOfContactId}}','','IS_NOT_EMPTY')),
           fp, step('FILTER','Etapa do ciclo permite?',notin),
           step('UPDATE_RECORD','Atualizar etapa do ciclo do contato',{'objectName':'person','objectRecordId':'{{trigger.properties.after.pointOfContactId}}','objectRecord':{'lifecycleStage':value},'fieldsToUpdate':['lifecycleStage']})]
    publish(fid,'[HubSpot] '+f['name'].strip(),steps,['stage','pointOfContact'],f['isEnabled'],act)
def lembrete(fid,days,act):
    f=FLOWS[fid]; acts={a['actionId']:a for a in f['actions']}; br=[a for a in f['actions'] if a.get('type')=='STATIC_BRANCH'][0]
    titles={}; due={}
    for b in br['staticBranches']:
        a=acts[b['connection']['nextActionId']]['fields']; titles[STAGE[b['branchValue']]]=a['subject']; due=a.get('due_time') or due
    stages=list(titles)
    fr=find_opp(); lk=lookup('Título da tarefa para a etapa','{{trigger.properties.after.stage}}',titles)
    h=step('HTTP_REQUEST','Calcular prazo (dias úteis)',{'url':DUE_URL+'?delta=%d&hour=%d&minute=%d'%(due.get('delta',0),due.get('timeOfDay',{}).get('hour',8),due.get('timeOfDay',{}).get('minute',0)),'method':'GET','headers':{}},SOFT)
    t=step('CREATE_RECORD','Criar tarefa de lembrete',{'objectName':'task','objectRecord':{'title':'{{%s.result}}'%lk['id'],'status':'TODO','dueAt':'{{%s.dueAt}}'%h['id'],'responsavel':'{{trigger.properties.after.responsavel}}'}})
    steps=[step('FILTER','Etapa monitorada',stage_filters(stages,[])),
           step('DELAY','Esperar %d dias'%days,{'delayType':'DURATION','duration':{'days':days}}),
           fr, step('FILTER','Ainda parado na mesma etapa?',exact('{{%s.first.stage}}'%fr['id'],'{{trigger.properties.after.stage}}')),
           lk,h,t, step('CREATE_RECORD','Vincular ao negócio',{'objectName':'taskTarget','objectRecord':{'taskId':'{{%s.id}}'%t['id'],'targetOpportunityId':'{{trigger.properties.after.id}}'}})]
    publish(fid,'[HubSpot] '+f['name'],steps,['stage'],f['isEnabled'],act)
def lead_mql(act):
    f=dict(FLOWS['1668638015']); f['isEnabled']=False
    f['name']='Oficial - Lead para MQL (revisar: 14 dias em Lead → MQL Inativo)'
    f['startActionId']='D'; f['actions']=[{'actionId':'D','actionTypeId':'0-1','fields':{'delta':'14','time_unit':'DAYS'},'connection':{'nextActionId':'5'}},
        {**[a for a in FLOWS['1668638015']['actions'] if a['actionId']=='5'][0],'connection':{}}]
    W.FLOWS['X1668638015']=f; W.build('X1668638015',activate=False,guard=True)
PERSON_ID=None
def _pid():
    global PERSON_ID
    p=[e['node'] for e in W.meta['objects']['edges'] if e['node']['nameSingular']=='person'][0]
    PERSON_ID=[x['node']['id'] for x in p['fields']['edges'] if x['node']['name']=='id'][0]
_pid()
act='--activate' in sys.argv
for n in sys.argv[1].split(','):
    {'etapa':lambda:etapa_lead(act),'temperatura':lambda:temperatura(act),'mql':lambda:contato('1612463939',act),'sql':lambda:contato('1612463948',act),
     'lembrete48':lambda:lembrete('1612855463',2,act),'lembrete5':lambda:lembrete('1612861303',5,act),'leadmql':lambda:lead_mql(act)}[n]()
