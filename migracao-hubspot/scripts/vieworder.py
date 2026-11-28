# Orders views and their columns by relevance. The INDEX (default) view of deals becomes
# the "Pipeline de vendas" Kanban; other objects keep a table as default, with HubSpot-like
# columns in the most useful order, and their Kanbans listed first.
import json,sys,os
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from ugql import ugql
from gql import gql
def M(q,v=None):
    r=ugql(q,v,ep='metadata')
    if r.get('errors'): raise RuntimeError(json.dumps(r['errors'])[:500])
    return r['data']
meta=gql('{objects(paging:{first:200}){edges{node{id nameSingular labelIdentifierFieldMetadataId}}}}')['data']['objects']['edges']
OBJ={e['node']['nameSingular']:e['node'] for e in meta}
def _fields(oid):
    out=[]; after=None
    while True:
        r=gql('query($f:FieldFilter,$a:ConnectionCursor){fields(filter:$f,paging:{first:200,after:$a}){edges{node{id name options}} pageInfo{hasNextPage endCursor}}}',{'f':{'objectMetadataId':{'eq':oid}},'a':after})['data']['fields']
        out+=r['edges']
        if not r['pageInfo']['hasNextPage']: return out
        after=r['pageInfo']['endCursor']
for o in OBJ.values(): o['fields']={'edges':_fields(o['id'])}
def F(o,n):
    r=[f['node'] for f in OBJ[o]['fields']['edges'] if f['node']['name']==n]
    return r[0] if r else None
views=M('{getViews{id name type key position objectMetadataId}}')['getViews']
def V(o,name=None,key=None):
    oid=OBJ[o]['id']
    for v in views:
        if v['objectMetadataId']==oid and ((key and v['key']==key) or (name and v['name']==name and v['key']!='INDEX')): return v
def set_fields(vid,o,fields):
    have={f['fieldMetadataId']:f for f in M('query($id:String!){getView(id:$id){viewFields{id fieldMetadataId position isVisible}}}',{'id':vid})['getView']['viewFields']}
    fields=[n for n in fields if F(o,n)] ; order={F(o,n)['id']:i for i,n in enumerate(fields)}
    missing=[{'viewId':vid,'fieldMetadataId':fid,'position':p,'isVisible':True,'size':200} for fid,p in order.items() if fid not in have]
    if missing: M('mutation($i:[CreateViewFieldInput!]!){createManyViewFields(inputs:$i){id}}',{'i':missing})
    lid=OBJ[o]['labelIdentifierFieldMetadataId']
    if lid in have and (have[lid]['position']!=-1 or not have[lid]['isVisible']):
        M('mutation($i:UpdateViewFieldInput!){updateViewField(input:$i){id}}',{'i':{'id':have[lid]['id'],'update':{'position':-1,'isVisible':True}}}); have[lid]['position']=-1; have[lid]['isVisible']=True
    order.pop(lid,None)
    for fid,f in have.items():
        if fid==lid: continue
        upd={'position':order[fid],'isVisible':True} if fid in order else {'isVisible':False,'position':100+f['position']}
        if f['position']!=upd['position'] or f['isVisible']!=upd['isVisible']:
            M('mutation($i:UpdateViewFieldInput!){updateViewField(input:$i){id}}',{'i':{'id':f['id'],'update':upd}})
def upd_view(vid,**kw): M('mutation($id:String!,$i:UpdateViewInput!){updateView(id:$id,input:$i){id}}',{'id':vid,'i':{'id':vid,**kw}})
CARD=['name','amount','responsavel','closeDate','pointOfContact','company','statusDoLead','chatwootEtiquetas']
DEAL_TABLE=['name','stage','pipeline','responsavel','amount','closeDate','pointOfContact','company','statusDoLead','origemDoLead','chatwootEtiquetas','dataCriacaoHubspot']
# --- deals: default view = Kanban "Pipeline de vendas"
idx=V('opportunity',key='INDEX'); pv=V('opportunity',name='Pipeline de vendas')
upd_view(idx['id'],name='Pipeline de vendas',type='KANBAN',icon='IconLayoutKanban',position=0,mainGroupByFieldMetadataId=F('opportunity','stage')['id'],
         kanbanAggregateOperation='SUM',kanbanAggregateOperationFieldMetadataId=F('opportunity','amount')['id'])
src=M('query($id:String!){getView(id:$id){viewGroups{fieldValue isVisible position} viewFilters{fieldMetadataId operand value}}}',{'id':(pv or idx)['id']})['getView']
cur=M('query($id:String!){getView(id:$id){viewGroups{id fieldValue} viewFilters{id}}}',{'id':idx['id']})['getView']
want={g['fieldValue']:g for g in src['viewGroups']}; seen=set()
for g in cur['viewGroups']:
    if g['fieldValue'] in seen: M('mutation($i:DestroyViewGroupInput!){destroyViewGroup(input:$i){id}}',{'i':{'id':g['id']}}); continue
    seen.add(g['fieldValue']); w=want.get(g['fieldValue'])
    if w: M('mutation($i:UpdateViewGroupInput!){updateViewGroup(input:$i){id}}',{'i':{'id':g['id'],'update':{'isVisible':w['isVisible'],'position':w['position']}}})
miss=[w for k,w in want.items() if k not in seen]
if miss: M('mutation($i:[CreateViewGroupInput!]!){createManyViewGroups(inputs:$i){id}}',{'i':[{'viewId':idx['id'],'fieldValue':w['fieldValue'],'isVisible':w['isVisible'],'position':w['position']} for w in miss]})
if not cur['viewFilters']:
    for f in src['viewFilters']: M('mutation($i:CreateViewFilterInput!){createViewFilter(input:$i){id}}',{'i':{'viewId':idx['id'],'fieldMetadataId':f['fieldMetadataId'],'operand':f['operand'],'value':f['value']}})
set_fields(idx['id'],'opportunity',CARD)
if pv and pv['key']!='INDEX': M('mutation($id:String!){destroyView(id:$id)}',{'id':pv['id']})
for i,n in enumerate(['Pipeline Irlanda - Inbound','Pipe-line Representantes - Brasil','Pipeline Brasil - Social Selling','Pipeline Irlanda - Social Selling'],1):
    v=V('opportunity',name=n); upd_view(v['id'],position=i); set_fields(v['id'],'opportunity',CARD)
v=V('opportunity',name='Todos os negócios'); upd_view(v['id'],position=5); set_fields(v['id'],'opportunity',DEAL_TABLE)
for n,p in (('Kanban',20),('By Stage',21)):
    v=V('opportunity',name=n)
    if v: upd_view(v['id'],position=p)
print('negócios ok')
# --- people / companies / tasks / conversations / calls / meetings
PLAN={
 'person':[('INDEX','Todos os contatos',['name','phones','emails','responsavel','company','lifecycleStage','chatwootEtiquetas','chatwootUltimaMensagem','chatwootStatus','chatwootLink','origemDoLead','city','dataCriacaoHubspot'])],
 'company':[('Etapa do ciclo de vida',None,None),('INDEX','Todas as empresas',['name','domainName','responsavel','hsLifecyclestage','hsIndustry','address','hsPhone','hsCountry','people','opportunities','dataCriacaoHubspot'])],
 'task':[('By Status','Tarefas por status',None),('INDEX','Todas as tarefas',['title','status','dueAt','responsavel','prioridade','tipoTarefa','taskTargets','assignee'])],
 'conversaChatwoot':[('INDEX','Todas as conversas',['name','pessoa','negocio','etiquetas','status','agente','ultimaMensagem','mensagens','linkChatwoot','conta','inicio'])],
 'ligacao':[('INDEX','Todas as ligações',['name','dataHora','responsavel','resultado','duracaoSegundos','direcao','pessoa','empresa','negocio','gravacao'])],
 'reuniao':[('INDEX','Todas as reuniões',['name','dataHora','fim','responsavel','resultado','pessoa','empresa','negocio','linkReuniao'])],
}
for o,items in PLAN.items():
    for pos,(sel,newname,fields) in enumerate(items):
        v=V(o,key='INDEX') if sel=='INDEX' else V(o,name=sel)
        if not v: print('sem visão',o,sel); continue
        kw={'position':pos}
        if newname: kw['name']=newname
        upd_view(v['id'],**kw)
        if fields:
            ok=[f for f in fields if any(x['node']['name']==f for x in OBJ[o]['fields']['edges'])]
            set_fields(v['id'],o,ok)
    if o=='company':
        old=V('company',name='Todas as empresas')
        if old and old['key']!='INDEX': M('mutation($id:String!){destroyView(id:$id)}',{'id':old['id']})
    if o=='person':
        old=V('person',name='Todos os contatos')
        if old and old['key']!='INDEX': M('mutation($id:String!){destroyView(id:$id)}',{'id':old['id']})
    print(o,'ok')
