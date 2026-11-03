# Recreates HubSpot "deal enters stage X -> create task" workflows as CRM workflows.
# usage: wfbuild.py list | build <hubspotFlowId> [--activate] | all [--activate]
import json,sys,os,re,uuid,html,unicodedata
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from gql import gql
from ugql import ugql
from neon import sql
S='workspace_3opw4hkf9s48qnyr2iw2ib9wa'
def key(s): return re.sub(r'[^A-Z0-9]+','_',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().upper()).strip('_')
MAP=json.load(open(D+'/mapping.json'))
STAGE={s['id']:key(s['label']) for p in MAP['pipelines'] for s in p['stages']}
PIPE={p['id']:o['value'] for p,o in zip(MAP['pipelines'],MAP['pipeline'])}
FLOWS={f['id']:f for f in json.load(open(D+'/hs_flows.json'))['flows']}
STF=D+'/wf_state.json'; st=json.load(open(STF)) if os.path.exists(STF) else {}
def save(): json.dump(st,open(STF,'w'),indent=1)
def G(q,v=None):
    r=ugql(q,v)
    if r.get('errors'): raise RuntimeError(json.dumps(r['errors'])[:800])
    return r['data']
meta=gql('{objects(paging:{first:200}){edges{node{id nameSingular fields(paging:{first:1000}){edges{node{id name options}}}}}}}')['data']
OPP=[e['node'] for e in meta['objects']['edges'] if e['node']['nameSingular']=='opportunity'][0]
FID={f['node']['name']:f['node'] for f in OPP['fields']['edges']}
STAGE_VALUES=[o['value'] for o in FID['stage']['options']]
def text(h): return html.unescape(re.sub(r'<[^>]+>','',re.sub(r'(?i)<br\s*/?>|</p>','\n',h or ''))).strip()
DUE_URL='https://workflow.binaryxz.com/webhook/'+open(D+'/.due_path').read().strip()
ERR={'retryOnFailure':{'value':False},'continueOnFailure':{'value':False}}
def is_stage_task_flow(f):
    acts=f.get('actions',[])
    return f.get('objectTypeId')=='0-3' and len(acts)==1 and acts[0].get('actionTypeId')=='0-3'
def criteria(f):
    out={}
    for b in f['enrollmentCriteria']['listFilterBranch']['filterBranches']:
        for x in b['filters']:
            if x['property'] in ('pipeline','dealstage'): out[x['property']]=x['operation']['values']
    return out
def sel_filter(group,field,values,operand='IS'):
    return {'id':str(uuid.uuid4()),'type':'SELECT','stepOutputKey':'{{trigger.properties.after.%s}}'%field,'operand':operand,
            'value':json.dumps(values),'stepFilterGroupId':group,'fieldMetadataId':FID[field]['id'],'isFullRecord':False}
def build(fid,activate=False):
    f=FLOWS[fid]; c=criteria(f); a=f['actions'][0]['fields']
    stages=[STAGE[s] for s in c.get('dealstage',[]) if s in STAGE]; pipes=[PIPE[p] for p in c.get('pipeline',[]) if p in PIPE]
    if not stages: raise SystemExit(f'{fid}: etapa não mapeada {c}')
    g=str(uuid.uuid4()); filters=[sel_filter(g,'stage',stages)]
    if pipes: filters.append(sel_filter(g,'pipeline',pipes))
    # SELECT "IS" matches substrings (CONTRATO also matches CONTRATO_ENVIADO): exclude the longer values
    longer=[v for v in STAGE_VALUES for s in stages if v!=s and s in v and v not in stages]
    if longer: filters.append(sel_filter(g,'stage',longer,'IS_NOT'))
    for i,x in enumerate(filters): x['positionInStepFilterGroup']=i
    s_filter,s_due,s_task,s_target=(str(uuid.uuid4()) for _ in range(4))
    due=a.get('due_time') or {}
    prio={'HIGH':'HIGH','MEDIUM':'MEDIUM','LOW':'LOW'}.get(a.get('priority'))
    rec={'title':a.get('subject') or 'Tarefa','status':'TODO','bodyV2':{'markdown':text(a.get('body')),'blocknote':None},
         'responsavel':'{{trigger.properties.after.responsavel}}'}
    if due: rec['dueAt']='{{%s.dueAt}}'%s_due
    if prio: rec['prioridade']=prio
    tt={'TODO':'TO_DO','CALL':'CALL','EMAIL':'EMAIL'}.get(a.get('task_type'))
    if tt: rec['tipoTarefa']=tt
    trigger={'name':'Negócio criado ou mudou de etapa','type':'DATABASE_EVENT','position':{'x':0,'y':0},'nextStepIds':[s_filter],
             'settings':{'eventName':'opportunity.upserted','fields':['stage'],'outputSchema':{}}}
    steps=[{'id':s_filter,'name':'Etapa/pipeline conferem','type':'FILTER','valid':True,'position':{'x':0,'y':150},'nextStepIds':[s_task],
            'settings':{'input':{'stepFilterGroups':[{'id':g,'logicalOperator':'AND'}],'stepFilters':filters},'outputSchema':{},'errorHandlingOptions':ERR}},
           *([{'id':s_due,'name':'Calcular prazo (dias úteis)','type':'HTTP_REQUEST','valid':True,'position':{'x':0,'y':225},
            'settings':{'input':{'url':DUE_URL+'?delta=%d&hour=%d&minute=%d'%(due.get('delta',0),due.get('timeOfDay',{}).get('hour',8),due.get('timeOfDay',{}).get('minute',0)),
                        'method':'GET','headers':{}},'outputSchema':{},'errorHandlingOptions':{'retryOnFailure':{'value':True},'continueOnFailure':{'value':True}}}}] if due else []),
           {'id':s_task,'name':'Criar tarefa','type':'CREATE_RECORD','valid':True,'position':{'x':0,'y':300},'nextStepIds':[s_target],
            'settings':{'input':{'objectName':'task','objectRecord':rec},'outputSchema':{},'errorHandlingOptions':ERR}},
           {'id':s_target,'name':'Vincular tarefa ao negócio','type':'CREATE_RECORD','valid':True,'position':{'x':0,'y':450},'nextStepIds':[],
            'settings':{'input':{'objectName':'taskTarget','objectRecord':{'taskId':'{{%s.id}}'%s_task,'targetOpportunityId':'{{trigger.properties.after.id}}'}},
                        'outputSchema':{},'errorHandlingOptions':ERR}}]
    name=f['name'].replace('O pipeline é ','').replace('a fase do negócio é ','fase ').replace('a fase é ','fase ')
    name=f"[HubSpot] {name}"[:120]
    if fid in st: wid=st[fid]['workflowId']
    else:
        ex=G('query($f:WorkflowFilterInput){workflows(filter:$f){edges{node{id}}}}',{'f':{'name':{'eq':name}}})['workflows']['edges']
        wid=ex[0]['node']['id'] if ex else G('mutation($d:WorkflowCreateInput!){createWorkflow(data:$d){id}}',{'d':{'name':name}})['createWorkflow']['id']
    st[fid]={'workflowId':wid,'name':name,'hubspotEnabled':f['isEnabled'],'active':False}; save()
    vs=G('query($f:WorkflowVersionFilterInput){workflowVersions(filter:$f){edges{node{id status steps}}}}',{'f':{'workflowId':{'eq':wid}}})['workflowVersions']['edges']
    drafts=[x['node'] for x in vs if x['node']['status']=='DRAFT']
    if not drafts:
        live=[x['node'] for x in vs if x['node']['status']=='ACTIVE']
        if live: G('mutation($v:UUID!){deactivateWorkflowVersion(workflowVersionId:$v)}',{'v':live[0]['id']})
        src=(live or [x['node'] for x in vs])[0]['id']
        G('mutation($i:CreateDraftFromWorkflowVersionInput!){createDraftFromWorkflowVersion(input:$i){id}}',{'i':{'workflowId':wid,'workflowVersionIdToCopy':src}})
        vs=G('query($f:WorkflowVersionFilterInput){workflowVersions(filter:$f){edges{node{id status steps}}}}',{'f':{'workflowId':{'eq':wid}}})['workflowVersions']['edges']
        drafts=[x['node'] for x in vs if x['node']['status']=='DRAFT']
    v=drafts[0]; vid=v['id']; st[fid]['versionId']=vid; save()
    # reset the draft, then add steps through the editor endpoints so output schemas get computed
    trigger['nextStepIds']=[]
    sql(f'UPDATE {S}."workflowVersion" SET steps=\'[]\'::jsonb WHERE id=$1 AND status=\'DRAFT\'',[vid])
    G('mutation($id:UUID!,$d:WorkflowVersionUpdateInput!){updateWorkflowVersion(id:$id,data:$d){id}}',{'id':vid,'d':{'trigger':trigger}})
    parent='trigger'
    for stp in steps:
        G('mutation($i:CreateWorkflowVersionStepInput!){createWorkflowVersionStep(input:$i){__typename}}',
          {'i':{'workflowVersionId':vid,'stepType':stp['type'],'parentStepId':parent,'id':stp['id'],'position':stp['position'],'defaultSettings':stp['settings']}})
        cur=[x for x in G('query($f:WorkflowVersionFilterInput){workflowVersion(filter:$f){steps}}',{'f':{'id':{'eq':vid}}})['workflowVersion']['steps'] if x['id']==stp['id']][0]
        cur.pop('__typename',None)
        cur.update({'name':stp['name'],'valid':True,'settings':{**cur['settings'],'input':stp['settings']['input'],'errorHandlingOptions':ERR}})
        G('mutation($i:UpdateWorkflowVersionStepInput!){updateWorkflowVersionStep(input:$i){id}}',{'i':{'workflowVersionId':vid,'step':cur}})
        parent=stp['id']
    if activate and f['isEnabled']:
        G('mutation($v:UUID!){activateWorkflowVersion(workflowVersionId:$v)}',{'v':vid}); st[fid]['active']=True; save()
    print('ok',fid,name,'| ativo' if st[fid]['active'] else '| rascunho')
cmd=sys.argv[1]; act='--activate' in sys.argv
if cmd=='list':
    for fid,f in FLOWS.items():
        if is_stage_task_flow(f): print(fid,'🟢' if f['isEnabled'] else '⚪',f['name'][:90],criteria(f))
elif cmd=='build': build(sys.argv[2],act)
elif cmd=='all':
    for fid,f in FLOWS.items():
        if is_stage_task_flow(f): build(fid,act)
