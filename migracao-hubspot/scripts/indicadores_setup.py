# Creates the "Campanha" field (Chatwoot campaign code, e.g. "02api emp") on people and deals, and the
# "Indicador semanal" object (one row per week x cut: Geral / Campanha / Responsável) used for weekly
# conversion rates and time series. Idempotent.
import json,sys,os
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from gql import gql
def M(q,v=None):
    r=gql(q,v,'metadata')
    if r.get('errors'): raise RuntimeError(json.dumps(r['errors'],ensure_ascii=False)[:400])
    return r['data']
def objects(): return {e['node']['nameSingular']:e['node'] for e in gql('{objects(paging:{first:300}){edges{node{id nameSingular}}}}')['data']['objects']['edges']}
def fields(oid):
    r=gql('query($f:FieldFilter){fields(filter:$f,paging:{first:500}){edges{node{id name}}}}',{'f':{'objectMetadataId':{'eq':oid}}})['data']['fields']['edges']
    return {e['node']['name'] for e in r}
def add_field(oid,name,label,typ='TEXT',desc='',icon='IconTag'):
    if name in fields(oid): return
    M('mutation($i:CreateOneFieldMetadataInput!){createOneField(input:$i){id}}',{'i':{'field':{'objectMetadataId':oid,'type':typ,'name':name,'label':label,'description':desc,'icon':icon}}})
    print('campo criado:',oid[:8],name)
O=objects()
for obj in ('person','opportunity'):
    add_field(O[obj]['id'],'campanha','Campanha','TEXT','Código de campanha do anúncio, no fim da 1ª mensagem do lead no Chatwoot (ex.: 02api emp)','IconSpeakerphone')
if 'indicadorSemanal' not in O:
    M('mutation($i:CreateOneObjectInput!){createOneObject(input:$i){id}}',{'i':{'object':{'nameSingular':'indicadorSemanal','namePlural':'indicadoresSemanais',
      'labelSingular':'Indicador semanal','labelPlural':'Indicadores semanais','icon':'IconChartLine','description':'Funil por semana de entrada do lead (atualizado a cada hora pelo n8n)'}}})
    print('objeto criado: Indicador semanal'); O=objects()
oid=O['indicadorSemanal']['id']
SPEC=[('semana','Semana','DATE','Segunda-feira da semana de entrada do lead','IconCalendar'),
      ('recorte','Recorte','TEXT','Geral, Campanha ou Responsável','IconFilter'),
      ('valorRecorte','Valor do recorte','TEXT','Ex.: 02api emp, ALINE_CRISTINA_VIEIRA, Todos','IconTag'),
      ('leadsNovos','Leads novos','NUMBER','','IconUserPlus'),('comResposta','Responderam (Conexão+)','NUMBER','','IconMessage'),
      ('reunioes','Reunião (Apresentação+)','NUMBER','','IconCalendarEvent'),('propostas','Proposta (Pré-proposta+)','NUMBER','','IconFileText'),
      ('ganhos','Ganhos','NUMBER','','IconTrophy'),('perdidos','Perdidos','NUMBER','','IconX'),('receitaGanha','Receita ganha (R$)','NUMBER','','IconCash'),
      ('taxaResposta','Taxa de resposta (%)','NUMBER','Responderam / leads novos','IconPercentage'),
      ('taxaReuniao','Taxa lead → reunião (%)','NUMBER','Reunião / leads novos','IconPercentage'),
      ('taxaProposta','Taxa lead → proposta (%)','NUMBER','Proposta / leads novos','IconPercentage'),
      ('taxaGanho','Taxa lead → ganho (%)','NUMBER','Ganhos / leads novos','IconPercentage')]
for n,l,t,d,i in SPEC: add_field(oid,n,l,t,d,i)
print('ok')
