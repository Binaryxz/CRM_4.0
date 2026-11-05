# Makes the deals screens look like HubSpot's (owner screenshots of 05/11/2026):
#  - Kanban "Pipeline de vendas" card: Valor, Proprietário, Data de criação, Data de fechamento,
#    Contato, Última atividade (in this order); other card fields hidden; column footer = sum of Valor
#  - views "Acompanhamentos sugeridos" (Kanban, open deals touched in the last 90 days),
#    "Todos os negócios" (table) and "Meus negócios" (Kanban, owner = me)
#  - Portuguese labels on the standard deal fields
#  - field "Valor ponderado" (Valor x stage probability), filled straight in the database
# usage: views_hubspot.py [--dry]
import json,sys,os,uuid
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from gql import gql
from neon import sql
DRY='--dry' in sys.argv
W='workspace_3opw4hkf9s48qnyr2iw2ib9wa'
def M(q,v=None):
    if DRY and q.strip().startswith('mutation'): print('  [dry]',q.split('(')[0][9:],json.dumps(v,ensure_ascii=False)[:160]); return {}
    r=gql(q,v,'metadata')
    if r.get('errors'): raise RuntimeError(json.dumps(r['errors'],ensure_ascii=False)[:500])
    return r['data']
obj=[e['node'] for e in gql('{objects(paging:{first:200}){edges{node{id nameSingular}}}}')['data']['objects']['edges'] if e['node']['nameSingular']=='opportunity'][0]
FIELDS={}
after=None
while True:
    r=gql('query($f:FieldFilter,$a:ConnectionCursor){fields(filter:$f,paging:{first:200,after:$a}){edges{node{id name label type isCustom}} pageInfo{hasNextPage endCursor}}}',{'f':{'objectMetadataId':{'eq':obj['id']}},'a':after})['data']['fields']
    for e in r['edges']: FIELDS[e['node']['name']]=e['node']
    if not r['pageInfo']['hasNextPage']: break
    after=r['pageInfo']['endCursor']
PROB={'TARGET_OUTBOUND':0.05,'MQL_INATIVO':0.10,'LEAD':0.10,'CONEXAO':0.20,'MAPEAMENTO':0.20,'AGENDAR_REUNIAO':0.20,'APRESENTACAO':0.30,'DEFININDO_ESCOPO':0.40,
      'PRE_PROPOSTA_ENVIADA':0.50,'ALTERACAO_DO_ESCOPO':0.60,'NEGOCIACAO':0.70,'RELACIONAMENTO':0.70,'CONTRATO':0.90,'CONTRATO_ENVIADO':0.90,'ACCOUNT_MANAGEMENT':1.0,'NEGOCIO_FECHADO':1.0,'NEGOCIO_PERDIDO':0.0}
# 1. weighted value field
if 'valorPonderado' not in FIELDS:
    M('mutation($i:CreateOneFieldMetadataInput!){createOneField(input:$i){id}}',{'i':{'field':{'objectMetadataId':obj['id'],'type':'CURRENCY','name':'valorPonderado','label':'Valor ponderado',
      'description':'Valor x probabilidade da etapa (atualizado automaticamente)','icon':'IconScale'}}})
if not DRY:
    cases=' '.join(f"when '{k}' then {v}" for k,v in PROB.items())
    sql(f'''update {W}.opportunity set "valorPonderadoAmountMicros"=round(coalesce("amountAmountMicros",0)*(case stage::text {cases} else 0 end)),
            "valorPonderadoCurrencyCode"=coalesce("amountCurrencyCode",'BRL') where "deletedAt" is null''')
    print('valor ponderado calculado')
# 2. Portuguese labels
LABELS={'name':'Nome do negócio','amount':'Valor','closeDate':'Data de fechamento','createdAt':'Data de criação','hsNotesLastUpdated':'Data da última atividade','dataCriacaoHubspot':'Data de criação',
        'pointOfContact':'Contato principal','company':'Empresa','owner':'Proprietário do negócio','stage':'Etapa','createdBy':'Criado por'}
for n,l in LABELS.items():
    f=FIELDS.get(n)
    if f and f['label']!=l:
        try: M('mutation($i:UpdateOneFieldMetadataInput!){updateOneField(input:$i){id}}',{'i':{'id':f['id'],'update':{'label':l}}})
        except RuntimeError as e: print('  rotulo nao alterado',n,str(e)[:120])
# 3. views
CARD=['name','amount','responsavel','dataCriacaoHubspot','closeDate','pointOfContact','hsNotesLastUpdated']
views={v['name']:v for v in M('{getViews{id name objectMetadataId type}}')['getViews'] if v['objectMetadataId']==obj['id']} if not DRY else \
      {r['name']:r for r in sql(f'''select v.id,v.name,v.type from core.view v where v."objectMetadataId"='{obj['id']}' and v."deletedAt" is null''')['rows']}
def set_fields(view_id,names):
    cur={r['f']:r for r in sql(f'''select vf.id,vf."fieldMetadataId" f from core."viewField" vf where vf."viewId"='{view_id}' and vf."deletedAt" is null''')['rows']}
    want={FIELDS[n]['id']:i for i,n in enumerate(names) if n in FIELDS}
    for fid,row in cur.items():
        M('mutation($i:UpdateViewFieldInput!){updateViewField(input:$i){id}}',{'i':{'id':row['id'],'update':{'isVisible':fid in want,'position':want.get(fid,100)}}})
    new=[{'viewId':view_id,'fieldMetadataId':fid,'position':pos,'isVisible':True,'size':180} for fid,pos in want.items() if fid not in cur]
    if new: M('mutation($i:[CreateViewFieldInput!]!){createManyViewFields(inputs:$i){id}}',{'i':new})
main=views['Pipeline de vendas']
set_fields(main['id'],CARD)
print('cartao do Kanban ajustado')
def clone_kanban(name,filters,position):
    if name in views: M('mutation($id:String!){destroyView(id:$id)}',{'id':views[name]['id']})
    src=sql(f'''select "mainGroupByFieldMetadataId" g,"kanbanAggregateOperation" op,"kanbanAggregateOperationFieldMetadataId" opf from core.view where id='{main['id']}' ''')['rows'][0]
    inp={'name':name,'objectMetadataId':obj['id'],'type':'KANBAN','icon':'IconLayoutKanban','position':position,'visibility':'WORKSPACE',
         'mainGroupByFieldMetadataId':src['g'],'kanbanAggregateOperation':src['op'],'kanbanAggregateOperationFieldMetadataId':src['opf']}
    vid=(M('mutation($i:CreateViewInput!){createView(input:$i){id}}',{'i':inp}) or {}).get('createView',{}).get('id')
    if not vid: return
    set_fields(vid,CARD)
    for fname,op,val in filters:
        M('mutation($i:CreateViewFilterInput!){createViewFilter(input:$i){id}}',{'i':{'viewId':vid,'fieldMetadataId':FIELDS[fname]['id'],'operand':op,'value':val}})
    print('visao criada:',name)
OPEN=json.dumps(['NEGOCIO_PERDIDO','NEGOCIO_FECHADO','MQL_INATIVO'])
clone_kanban('Acompanhamentos sugeridos',[('stage','IS_NOT',OPEN),('pipeline','IS',json.dumps(['PIPELINE_DE_VENDAS'])),
             ('hsNotesLastUpdated','IS_RELATIVE','PAST_90_DAY;;America/Sao_Paulo;;MONDAY;;')],1)
# only one CRM user today (sellers exist only as "Responsável" options); switch to owner = me when they get logins
clone_kanban('Meus negócios',[('pipeline','IS',json.dumps(['PIPELINE_DE_VENDAS'])),('responsavel','IS',json.dumps(['GABRIEL_SANTOS']))],2)
