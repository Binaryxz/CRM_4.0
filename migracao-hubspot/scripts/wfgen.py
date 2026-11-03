# Generic HubSpot deal-workflow converter for linear flows made of
# create task (0-3), delay (0-1) and set deal property (0-5) actions.
# usage: wfgen.py build <flowId> [--activate] [--guard]
#   --guard: before updating the deal at the end, check it is still in the enrollment stage
import json,sys,os,re,uuid,html,unicodedata
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from gql import gql
from ugql import ugql
from neon import sql
S='workspace_3opw4hkf9s48qnyr2iw2ib9wa'
def key(s): return re.sub(r'[^A-Z0-9]+','_',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().upper()).strip('_')
MAP=json.load(open(D+'/mapping.json')); FM=json.load(open(D+'/fieldmap.json'))
STAGE={s['id']:key(s['label']) for p in MAP['pipelines'] for s in p['stages']}
PIPE={p['id']:o['value'] for p,o in zip(MAP['pipelines'],MAP['pipeline'])}
FLOWS={f['id']:f for f in json.load(open(D+'/hs_flows.json'))['flows']}
OPPF={x[0]:x for x in FM['fields']['opportunity']}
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
DUE_URL='https://workflow.binaryxz.com/webhook/'+open(D+'/.due_path').read().strip()
ERR={'retryOnFailure':{'value':False},'continueOnFailure':{'value':False}}
SOFT={'retryOnFailure':{'value':True},'continueOnFailure':{'value':True}}
def text(h): return html.unescape(re.sub(r'<[^>]+>','',re.sub(r'(?i)<br\s*/?>|</p>','\n',h or ''))).strip()
def U(): return str(uuid.uuid4())
def sel_filter(group,field,values,operand='IS',key_expr=None):
    return {'id':U(),'type':'SELECT','stepOutputKey':key_expr or '{{trigger.properties.after.%s}}'%field,'operand':operand,
            'value':json.dumps(values),'stepFilterGroupId':group,'fieldMetadataId':FID[field]['id'],'isFullRecord':False}
def stage_filters(stages,pipes,src=None):
    g=U(); k=(lambda f:'{{%s.%s}}'%(src,f)) if src else (lambda f:None)
    fl=[sel_filter(g,'stage',stages,key_expr=k('stage'))]
    if pipes: fl.append(sel_filter(g,'pipeline',pipes,key_expr=k('pipeline')))
    longer=[v for v in STAGE_VALUES for s in stages if v!=s and s in v and v not in stages]
    if longer: fl.append(sel_filter(g,'stage',longer,'IS_NOT',key_expr=k('stage')))
    for i,x in enumerate(fl): x['positionInStepFilterGroup']=i
    return {'stepFilterGroups':[{'id':g,'logicalOperator':'AND'}],'stepFilters':fl}
def step(typ,name,inp,err=ERR): return {'id':U(),'name':name,'type':typ,'settings':{'input':inp,'outputSchema':{},'errorHandlingOptions':err}}
def task_steps(a):
    due=a.get('due_time') or {}; out=[]
    rec={'title':a.get('subject') or 'Tarefa','status':'TODO','bodyV2':{'markdown':text(a.get('body')),'blocknote':None},
         'responsavel':'{{trigger.properties.after.responsavel}}'}
    if a.get('priority') in ('HIGH','MEDIUM','LOW'): rec['prioridade']=a['priority']
    tt={'TODO':'TO_DO','CALL':'CALL','EMAIL':'EMAIL'}.get(a.get('task_type'))
    if tt: rec['tipoTarefa']=tt
    if due:
        h=step('HTTP_REQUEST','Calcular prazo (dias úteis)',{'url':DUE_URL+'?delta=%d&hour=%d&minute=%d'%(due.get('delta',0),due.get('timeOfDay',{}).get('hour',8),due.get('timeOfDay',{}).get('minute',0)),'method':'GET','headers':{}},SOFT)
        out.append(h); rec['dueAt']='{{%s.dueAt}}'%h['id']
    t=step('CREATE_RECORD','Tarefa: '+rec['title'][:60],{'objectName':'task','objectRecord':rec})
    out+= [t, step('CREATE_RECORD','Vincular ao negócio',{'objectName':'taskTarget','objectRecord':{'taskId':'{{%s.id}}'%t['id'],'targetOpportunityId':'{{trigger.properties.after.id}}'}})]
    return out
def prop_value(a):
    n=a['property_name']; v=(a.get('value') or {}).get('staticValue', (a.get('value') or {}).get('staticAppendValue'))
    if n=='dealstage': return 'stage',STAGE.get(v)
    if n not in OPPF: return None,None
    _,tf,typ,om=OPPF[n]
    if typ=='BOOLEAN': return tf,str(v).lower()=='true'
    if typ=='SELECT': return tf,om.get(v,key(str(v)))
    if typ=='MULTI_SELECT': return tf,[om.get(v,key(str(v)))]
    if typ=='NUMBER': return tf,float(v)
    return tf,v
def build(fid,activate=False,guard=False):
    f=FLOWS[fid]; acts={a['actionId']:a for a in f['actions']}
    crit={}
    for b in f['enrollmentCriteria']['listFilterBranch']['filterBranches']:
        for x in b['filters']:
            if x['property'] in ('pipeline','dealstage'): crit[x['property']]=x['operation']['values']
    stages=[STAGE[s] for s in crit.get('dealstage',[])]; pipes=[PIPE[p] for p in crit.get('pipeline',[])]
    steps=[step('FILTER','Etapa/pipeline conferem',stage_filters(stages,pipes))]
    cur=f['startActionId']; pending={}
    def flush_update():
        if not pending: return
        if guard:
            fr=step('FIND_RECORDS','Ler negócio atual',{'objectName':'opportunity','limit':1,'filter':{'recordFilters':[{'id':U(),'type':'UUID','label':'Id','value':'{{trigger.properties.after.id}}','operand':'IS','displayValue':'','fieldMetadataId':FID['id']['id'],'recordFilterGroupId':'g1'}],'recordFilterGroups':[{'id':'g1','logicalOperator':'AND'}]}})
            steps.append(fr); steps.append(step('FILTER','Ainda na mesma etapa?',stage_filters(stages,pipes,src=fr['id']+'.first')))
        steps.append(step('UPDATE_RECORD','Atualizar negócio',{'objectName':'opportunity','objectRecordId':'{{trigger.properties.after.id}}','objectRecord':dict(pending),'fieldsToUpdate':list(pending)}))
        pending.clear()
    while cur:
        a=acts[cur]; t=a.get('actionTypeId'); fl_=a.get('fields',{})
        if t=='0-3': flush_update(); steps+=task_steps(fl_)
        elif t=='0-1':
            flush_update(); d=int(fl_.get('delta') or 0); u=fl_.get('time_unit')
            if d: steps.append(step('DELAY','Esperar %d %s'%(d,'min' if u=='MINUTES' else 'dias'),{'delayType':'DURATION','duration':{'minutes':d} if u=='MINUTES' else {'days':d}}))
        elif t=='0-5':
            k,v=prop_value(fl_)
            if k: pending[k]=v
        else: raise SystemExit(f'ação não suportada {t}')
        cur=(a.get('connection') or {}).get('nextActionId')
    flush_update()
    name=f"[HubSpot] {f['name']}"[:120]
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
    trigger={'name':'Negócio criado ou mudou de etapa','type':'DATABASE_EVENT','position':{'x':0,'y':0},'nextStepIds':[],
             'settings':{'eventName':'opportunity.upserted','fields':['stage'],'outputSchema':{}}}
    G('mutation($id:UUID!,$d:WorkflowVersionUpdateInput!){updateWorkflowVersion(id:$id,data:$d){id}}',{'id':vid,'d':{'trigger':trigger}})
    parent='trigger'
    for i,stp in enumerate(steps):
        G('mutation($i:CreateWorkflowVersionStepInput!){createWorkflowVersionStep(input:$i){__typename}}',
          {'i':{'workflowVersionId':vid,'stepType':stp['type'],'parentStepId':parent,'id':stp['id'],'position':{'x':0,'y':150*(i+1)},'defaultSettings':stp['settings']}})
        cur=[x for x in G('query($f:WorkflowVersionFilterInput){workflowVersion(filter:$f){steps}}',{'f':{'id':{'eq':vid}}})['workflowVersion']['steps'] if x['id']==stp['id']][0]
        cur.pop('__typename',None)
        cur.update({'name':stp['name'],'valid':True,'settings':{**cur['settings'],'input':stp['settings']['input'],'errorHandlingOptions':stp['settings']['errorHandlingOptions']}})
        G('mutation($i:UpdateWorkflowVersionStepInput!){updateWorkflowVersionStep(input:$i){id}}',{'i':{'workflowVersionId':vid,'step':cur}})
        parent=stp['id']
    st[fid]={'workflowId':wid,'versionId':vid,'name':name,'hubspotEnabled':f['isEnabled'],'active':False,'steps':len(steps)}; save()
    if activate and f['isEnabled']:
        G('mutation($v:UUID!){activateWorkflowVersion(workflowVersionId:$v)}',{'v':vid}); st[fid]['active']=True; save()
    print('ok',fid,name,len(steps),'passos','| ativo' if st[fid]['active'] else '| rascunho')
if sys.argv[1]=='build':
    for fid in sys.argv[2].split(','): build(fid,'--activate' in sys.argv,'--guard' in sys.argv)
