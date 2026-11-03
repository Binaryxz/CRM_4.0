import json,sys,os
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from wfgen import G,sql,S,st,save
def publish(fid,name,steps,trig,enabled=False,activate=False):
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
