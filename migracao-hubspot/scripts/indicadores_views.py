# Table views for "Indicador semanal": Geral, Por campanha, Por responsável (newest week first).
# Viewers filter further (week range, campaign, owner) with the CRM's normal filters.
import json,sys,os
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from gql import gql
def M(q,v=None):
    r=gql(q,v,'metadata')
    if r.get('errors'): raise RuntimeError(json.dumps(r['errors'],ensure_ascii=False)[:400])
    return r['data']
obj=[e['node'] for e in gql('{objects(paging:{first:300}){edges{node{id nameSingular}}}}')['data']['objects']['edges'] if e['node']['nameSingular']=='indicadorSemanal'][0]
F={e['node']['name']:e['node']['id'] for e in gql('query($f:FieldFilter){fields(filter:$f,paging:{first:200}){edges{node{id name}}}}',{'f':{'objectMetadataId':{'eq':obj['id']}}})['data']['fields']['edges']}
COLS=['semana','valorRecorte','leadsNovos','comResposta','taxaResposta','reunioes','taxaReuniao','propostas','taxaProposta','ganhos','taxaGanho','perdidos','receitaGanha']
existing={v['name']:v['id'] for v in M('{getViews{id name objectMetadataId}}')['getViews'] if v['objectMetadataId']==obj['id']}
for i,(name,cut) in enumerate([('Geral (por semana)','Geral'),('Por campanha','Campanha'),('Por responsável','Responsável')]):
    if name in existing: M('mutation($id:String!){destroyView(id:$id)}',{'id':existing[name]})
    vid=M('mutation($i:CreateViewInput!){createView(input:$i){id}}',{'i':{'name':name,'objectMetadataId':obj['id'],'type':'TABLE','icon':'IconChartLine','position':i,'visibility':'WORKSPACE'}})['createView']['id']
    M('mutation($i:[CreateViewFieldInput!]!){createManyViewFields(inputs:$i){id}}',{'i':[{'viewId':vid,'fieldMetadataId':F[c],'position':p,'isVisible':True,'size':150} for p,c in enumerate(COLS)]})
    M('mutation($i:CreateViewFilterInput!){createViewFilter(input:$i){id}}',{'i':{'viewId':vid,'fieldMetadataId':F['recorte'],'operand':'CONTAINS','value':cut}})
    M('mutation($i:CreateViewSortInput!){createViewSort(input:$i){id}}',{'i':{'viewId':vid,'fieldMetadataId':F['semana'],'direction':'DESC'}})
    print('visao:',name)
