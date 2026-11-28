# Sidebar folder "Ranking": the "Ranking de códigos" dashboard (charts: week Tuesday→Tuesday, last week,
# semester, year) first, then the "Ranking semanal" and "Códigos de anúncio" tables. Idempotent.
# usage: menu_ranking.py
import json,os,sys
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from gql import gql
def M(q,v=None):
    r=gql(q,v,'metadata')
    if r.get('errors'): raise RuntimeError(json.dumps(r['errors'],ensure_ascii=False)[:400])
    return r['data']
OBJ={e['node']['nameSingular']:e['node']['id'] for e in gql('{objects(paging:{first:300}){edges{node{id nameSingular}}}}')['data']['objects']['edges']}
dash=gql('query($f:DashboardFilterInput){dashboards(filter:$f){edges{node{id}}}}',{'f':{'title':{'eq':'Ranking de códigos'}}},'graphql')['data']['dashboards']['edges']
if not dash: raise SystemExit('rode dashboards_ranking.py antes')
dash_id=dash[0]['node']['id']
items=M('{navigationMenuItems{id type name position folderId targetObjectMetadataId targetRecordId userWorkspaceId}}')['navigationMenuItems']
ws=[i for i in items if not i['userWorkspaceId']]
folder=next((i for i in ws if i['type']=='FOLDER' and i['name']=='Ranking'),None)
pos=next((i['position'] for i in ws if i['targetObjectMetadataId']==OBJ['rankingSemanal'] and not i['folderId']),None)
if not folder:
    folder=M('mutation($i:CreateNavigationMenuItemInput!){createNavigationMenuItem(input:$i){id}}',
             {'i':{'type':'FOLDER','name':'Ranking','icon':'IconTrophy','position':pos if pos is not None else 14}})['createNavigationMenuItem']
    print('pasta Ranking criada')
fid=folder['id']
for i in ws:  # painel recriado: o atalho antigo aponta para um id que não existe mais
    if i['type']=='RECORD' and i['folderId']==fid and i['targetRecordId']!=dash_id:
        M('mutation($id:UUID!){deleteNavigationMenuItem(id:$id){id}}',{'id':i['id']}); print('atalho antigo removido')
if not any(i['type']=='RECORD' and i['targetRecordId']==dash_id for i in ws):
    M('mutation($i:CreateNavigationMenuItemInput!){createNavigationMenuItem(input:$i){id}}',
      {'i':{'type':'RECORD','targetRecordId':dash_id,'targetObjectMetadataId':OBJ['dashboard'],'folderId':fid,'position':0,
            'name':'Painel do ranking','icon':'IconChartBar'}})
    print('painel no menu')
for n,obj in enumerate(['rankingSemanal','codigoAnuncio'],1):
    it=next((i for i in ws if i['type']=='OBJECT' and i['targetObjectMetadataId']==OBJ[obj]),None)
    if it and it['folderId']!=fid:
        M('mutation($i:UpdateOneNavigationMenuItemInput!){updateNavigationMenuItem(input:$i){id}}',{'i':{'id':it['id'],'update':{'folderId':fid,'position':n}}})
        print('movido para a pasta:',obj)
print('ok')
