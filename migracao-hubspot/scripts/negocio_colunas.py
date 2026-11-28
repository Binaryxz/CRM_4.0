# Shows "Telefone do contato" and "Motivo de perda" in every table view of deals (Oportunidades), so the team
# can see and filter them. Idempotent.
# usage: negocio_colunas.py
import json,os,sys
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from gql import gql
from ugql import ugql
def M(q,v=None):
    r=ugql(q,v,ep='metadata')
    if r.get('errors'): raise RuntimeError(json.dumps(r['errors'],ensure_ascii=False)[:400])
    return r['data']
oid=[e['node']['id'] for e in gql('{objects(paging:{first:300}){edges{node{id nameSingular}}}}')['data']['objects']['edges']
     if e['node']['nameSingular']=='opportunity'][0]
F={e['node']['name']:e['node']['id'] for e in gql('query($f:FieldFilter){fields(filter:$f,paging:{first:500}){edges{node{id name}}}}',
                                                   {'f':{'objectMetadataId':{'eq':oid}}})['data']['fields']['edges']}
WANT=[('telefoneContato',2),('hsClosedLostReason',3)]
for v in M('{getViews{id name type objectMetadataId}}')['getViews']:
    if v['objectMetadataId']!=oid or v['type']!='TABLE': continue
    vf={x['fieldMetadataId']:x for x in M('query($id:String!){getView(id:$id){viewFields{id fieldMetadataId isVisible position}}}',{'id':v['id']})['getView']['viewFields']}
    for name,pos in WANT:
        cur=vf.get(F[name])
        if cur and cur['isVisible']: continue
        if cur:
            M('mutation($i:[UpdateViewFieldInput!]!){updateManyViewFields(inputs:$i){id}}',{'i':[{'id':cur['id'],'update':{'isVisible':True}}]})
        else:
            M('mutation($i:[CreateViewFieldInput!]!){createManyViewFields(inputs:$i){id}}',
              {'i':[{'viewId':v['id'],'fieldMetadataId':F[name],'position':pos+0.5,'isVisible':True,'size':200}]})
        print('coluna',name,'em',v['name'])
print('ok')
