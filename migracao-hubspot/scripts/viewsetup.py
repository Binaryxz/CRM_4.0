# Creates HubSpot-like views: one deal Kanban per pipeline, company Kanban by lifecycle,
# and tables with HubSpot's default columns. Re-running replaces views with the same name.
import json,sys,os,re,unicodedata
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from ugql import ugql
from gql import gql
def key(s): return re.sub(r'[^A-Z0-9]+','_',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().upper()).strip('_')
def M(q,v=None):
    r=ugql(q,v,ep='metadata')
    if r.get('errors'): raise RuntimeError(json.dumps(r['errors'])[:600])
    return r['data']
meta=gql('{objects(paging:{first:200}){edges{node{id nameSingular fields(paging:{first:1000}){edges{node{id name type options}}}}}}}')['data']['objects']['edges']
OBJ={e['node']['nameSingular']:e['node'] for e in meta}
def F(obj,name): return [f['node'] for f in OBJ[obj]['fields']['edges'] if f['node']['name']==name][0]
MAP=json.load(open(D+'/mapping.json'))
existing=M('{getViews{id name objectMetadataId}}')['getViews']
def make_view(obj,name,typ,icon,fields,group_field=None,groups=None,filters=(),sort=None,agg=None,position=10):
    oid=OBJ[obj]['id']
    for v in existing:
        if v['name']==name and v['objectMetadataId']==oid: M('mutation($id:String!){destroyView(id:$id)}',{'id':v['id']})
    inp={'name':name,'objectMetadataId':oid,'type':typ,'icon':icon,'position':position,'visibility':'WORKSPACE'}
    if group_field: inp['mainGroupByFieldMetadataId']=F(obj,group_field)['id']
    if agg: inp.update({'kanbanAggregateOperation':'SUM','kanbanAggregateOperationFieldMetadataId':F(obj,agg)['id']})
    vid=M('mutation($i:CreateViewInput!){createView(input:$i){id}}',{'i':inp})['createView']['id']
    M('mutation($i:[CreateViewFieldInput!]!){createManyViewFields(inputs:$i){id}}',
      {'i':[{'viewId':vid,'fieldMetadataId':F(obj,f)['id'],'position':i,'isVisible':True,'size':180 if i else 240} for i,f in enumerate(fields)]})
    if groups is not None:
        # the CRM creates one group per option by itself; only fix order/visibility and drop duplicates
        vg=M('query($id:String!){getView(id:$id){viewGroups{id fieldValue}}}',{'id':vid})['getView']['viewGroups']
        seen={}; order={v:i for i,v in enumerate(groups)}
        for g in vg:
            if g['fieldValue'] in seen: M('mutation($i:DestroyViewGroupInput!){destroyViewGroup(input:$i){id}}',{'i':{'id':g['id']}}); continue
            seen[g['fieldValue']]=g['id']
        missing=[o for o in groups if o not in seen]
        if missing: M('mutation($i:[CreateViewGroupInput!]!){createManyViewGroups(inputs:$i){id}}',{'i':[{'viewId':vid,'fieldValue':o,'isVisible':True,'position':order[o]} for o in missing]})
        M('mutation($i:[UpdateViewGroupInput!]!){updateManyViewGroups(inputs:$i){id}}',
          {'i':[{'id':gid,'update':{'isVisible':fv in order,'position':order.get(fv,100+k)}} for k,(fv,gid) in enumerate(seen.items())]})
    for fname,operand,value in filters:
        M('mutation($i:CreateViewFilterInput!){createViewFilter(input:$i){id}}',{'i':{'viewId':vid,'fieldMetadataId':F(obj,fname)['id'],'operand':operand,'value':value}})
    if sort: M('mutation($i:CreateViewSortInput!){createViewSort(input:$i){id}}',{'i':{'viewId':vid,'fieldMetadataId':F(obj,sort[0])['id'],'direction':sort[1]}})
    print('visão ok:',obj,'|',name,'|',typ); return vid
CARD=['name','amount','responsavel','closeDate','pointOfContact','company']
for i,(p,o) in enumerate(zip(MAP['pipelines'],MAP['pipeline'])):
    stages=[]
    for s in p['stages']:
        k=key(s['label'])
        if k not in stages: stages.append(k)
    make_view('opportunity',p['label'],'KANBAN','IconLayoutKanban',CARD,'stage',stages,[('pipeline','IS',[o['value']])],agg='amount',position=i)
make_view('opportunity','Todos os negócios','TABLE','IconList',
          ['name','stage','pipeline','closeDate','responsavel','amount','dataCriacaoHubspot','origemDoLead','statusDoLead','pointOfContact','company'],sort=('dataCriacaoHubspot','DESC'),position=6)
co_stages=[o['value'] for o in F('company','hsLifecyclestage')['options']]
make_view('company','Etapa do ciclo de vida','KANBAN','IconLayoutKanban',['name','responsavel','hsWebsite','address'],'hsLifecyclestage',co_stages,position=1)
make_view('company','Todas as empresas','TABLE','IconList',['name','responsavel','dataCriacaoHubspot','hsPhone','address','hsCountry','hsIndustry','hsWebsite','domainName'],sort=('dataCriacaoHubspot','DESC'),position=2)
make_view('person','Todos os contatos','TABLE','IconList',['name','emails','phones','responsavel','company','lifecycleStage','origemDoLead','city','dataCriacaoHubspot'],sort=('dataCriacaoHubspot','DESC'),position=1)
