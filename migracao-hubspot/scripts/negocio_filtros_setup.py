# Deal ("Oportunidade") usability:
#  - "Telefone do contato" (telefoneContato): text copy of the point of contact's phones (formatted and digits
#    only), so the deal list can be filtered by phone. Kept in sync by n8n_telefone_negocios.py.
#  - the HubSpot field "Closed Lost Reason" is shown as "Motivo de perda".
# usage: negocio_filtros_setup.py
import json,os,sys
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from gql import gql
def M(q,v=None):
    r=gql(q,v,'metadata')
    if r.get('errors'): raise RuntimeError(json.dumps(r['errors'],ensure_ascii=False)[:400])
    return r['data']
oid=[e['node']['id'] for e in gql('{objects(paging:{first:300}){edges{node{id nameSingular}}}}')['data']['objects']['edges']
     if e['node']['nameSingular']=='opportunity'][0]
F={e['node']['name']:e['node'] for e in gql('query($f:FieldFilter){fields(filter:$f,paging:{first:500}){edges{node{id name label}}}}',
                                          {'f':{'objectMetadataId':{'eq':oid}}})['data']['fields']['edges']}
if 'telefoneContato' not in F:
    M('mutation($i:CreateOneFieldMetadataInput!){createOneField(input:$i){id}}',{'i':{'field':{
        'objectMetadataId':oid,'type':'TEXT','name':'telefoneContato','label':'Telefone do contato','icon':'IconPhone',
        'description':'Telefones do contato do negócio (formatado e só números), para filtrar. Atualizado automaticamente a cada 10 min.'}}})
    print('campo criado: Telefone do contato')
lr=F['hsClosedLostReason']
if lr['label']!='Motivo de perda':
    M('mutation($i:UpdateOneFieldMetadataInput!){updateOneField(input:$i){id}}',{'i':{'id':lr['id'],'update':{
        'label':'Motivo de perda','icon':'IconThumbDown','description':'Por que o negócio foi perdido (obrigatório no botão "Marcar como perdido")'}}})
    print('campo renomeado: Motivo de perda')
print('ok')
