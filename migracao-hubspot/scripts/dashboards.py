# Creates the sales dashboards (funnels, revenue, strategic, operational) and removes the
# install demo dashboard (it embeds tradingview.com). Re-running recreates them.
import json,sys,os,uuid
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from gql import gql
try:
    from ugql import ugql
    open(D+'/.user_token').close()
except Exception:
    ugql=gql  # no user session in this container: the workspace API key is enough for dashboards
def G(q,v=None,ep='graphql'):
    r=ugql(q,v,ep=ep)
    if r.get('errors'): raise RuntimeError(json.dumps(r['errors'])[:600])
    return r['data']
meta=gql('{objects(paging:{first:200}){edges{node{id nameSingular}}}}')['data']['objects']['edges']
OBJ={e['node']['nameSingular']:e['node']['id'] for e in meta}
FID={}
def F(o,n):
    if o not in FID:
        FID[o]={}; after=None
        while True:
            r=gql('query($f:FieldFilter,$a:ConnectionCursor){fields(filter:$f,paging:{first:200,after:$a}){edges{node{id name}} pageInfo{hasNextPage endCursor}}}',{'f':{'objectMetadataId':{'eq':OBJ[o]}},'a':after})['data']['fields']
            for e in r['edges']: FID[o][e['node']['name']]=e['node']['id']
            if not r['pageInfo']['hasNextPage']: break
            after=r['pageInfo']['endCursor']
    return FID[o][n]
def flt(o,items):
    g=str(uuid.uuid4())
    return {'recordFilters':[{'id':str(uuid.uuid4()),'type':t,'label':f,'value':v,'operand':op,'displayValue':v,'fieldMetadataId':F(o,f),'recordFilterGroupId':g} for f,t,op,v in items],
            'recordFilterGroups':[{'id':g,'logicalOperator':'AND'}]}
SEL=lambda f,vals,op='IS':(f,'SELECT',op,json.dumps(vals))
OPEN=SEL('stage',['NEGOCIO_PERDIDO','NEGOCIO_FECHADO','ACCOUNT_MANAGEMENT','MQL_INATIVO'],'IS_NOT')
WON=SEL('stage',['NEGOCIO_FECHADO','ACCOUNT_MANAGEMENT'])
def kpi(title,o,op,field,filters=None,prefix='',pos=(0,0,2,3)):
    c={'configurationType':'AGGREGATE_CHART','aggregateOperation':op,'aggregateFieldMetadataId':F(o,field),'prefix':prefix,'displayDataLabel':False,'timezone':'America/Sao_Paulo','firstDayOfTheWeek':1}
    if filters: c['filter']=flt(o,filters)
    return (title,o,c,pos)
def bar(title,o,op,field,group,filters=None,sub=None,gran=None,horizontal=False,color='green',order='FIELD_POSITION_ASC',pos=(0,0,6,6)):
    c={'configurationType':'BAR_CHART','aggregateOperation':op,'aggregateFieldMetadataId':F(o,field),'primaryAxisGroupByFieldMetadataId':F(o,group),
       'layout':'HORIZONTAL' if horizontal else 'VERTICAL','displayDataLabel':True,'displayLegend':False,'axisNameDisplay':'NONE','color':color,
       'primaryAxisOrderBy':order,'omitNullValues':True,'timezone':'America/Sao_Paulo','firstDayOfTheWeek':1}
    if sub: c['primaryAxisGroupBySubFieldName']=sub
    if gran: c['primaryAxisDateGranularity']=gran
    if filters: c['filter']=flt(o,filters)
    return (title,o,c,pos)
def pie(title,o,op,field,group,filters=None,color='blue',pos=(0,0,6,6)):
    c={'configurationType':'PIE_CHART','aggregateOperation':op,'aggregateFieldMetadataId':F(o,field),'groupByFieldMetadataId':F(o,group),
       'displayLegend':True,'showCenterMetric':True,'hideEmptyCategory':True,'orderBy':'VALUE_DESC','color':color,'timezone':'America/Sao_Paulo','firstDayOfTheWeek':1}
    if filters: c['filter']=flt(o,filters)
    return (title,o,c,pos)
def line(title,o,op,field,group,gran='MONTH',filters=None,color='crimson',cumulative=False,pos=(0,0,6,6)):
    c={'configurationType':'LINE_CHART','aggregateOperation':op,'aggregateFieldMetadataId':F(o,field),'primaryAxisGroupByFieldMetadataId':F(o,group),
       'primaryAxisDateGranularity':gran,'primaryAxisOrderBy':'FIELD_ASC','isCumulative':cumulative,'displayLegend':False,'axisNameDisplay':'NONE','color':color,'timezone':'America/Sao_Paulo','firstDayOfTheWeek':1}
    if filters: c['filter']=flt(o,filters)
    return (title,o,c,pos)
PIPES=[('PIPELINE_DE_VENDAS','Pipeline de vendas'),('PIPELINE_IRLANDA_INBOUND','Irlanda – Inbound'),('PIPE_LINE_REPRESENTANTES_BRASIL','Representantes – Brasil'),
       ('PIPELINE_BRASIL_SOCIAL_SELLING','Social Selling – Brasil'),('PIPELINE_IRLANDA_SOCIAL_SELLING','Social Selling – Irlanda')]
O='opportunity'
def rel(field,spec): return (field,'DATE_TIME','IS_RELATIVE',spec+';;America/Sao_Paulo;;MONDAY;;')
def dashboards():
    VENDAS=SEL('pipeline',['PIPELINE_DE_VENDAS'])
    LOST=SEL('stage',['NEGOCIO_PERDIDO'])
    TODO=('status','SELECT','IS_NOT',json.dumps(['DONE']))
    C='dataCriacaoHubspot'  # real creation date (HubSpot createdate; the lead flows fill it too)
    operacao=[
        kpi('Leads novos hoje',O,'COUNT','id',[rel(C,'THIS_1_DAY')],pos=(0,0,2,3)),
        kpi('Leads novos na semana',O,'COUNT','id',[rel(C,'THIS_1_WEEK')],pos=(0,3,2,3)),
        kpi('Tarefas para hoje','task','COUNT','id',[TODO,rel('dueAt','THIS_1_DAY')],pos=(0,6,2,3)),
        kpi('Tarefas atrasadas (últimos 30 dias)','task','COUNT','id',[TODO,rel('dueAt','PAST_30_DAY')],pos=(0,9,2,3)),
        kpi('Negócios em andamento (Pipeline de vendas)',O,'COUNT','id',[VENDAS,OPEN],pos=(2,0,2,3)),
        kpi('Valor em andamento',O,'SUM','amount',[VENDAS,OPEN],prefix='R$ ',pos=(2,3,2,3)),
        kpi('Reuniões na semana','reuniao','COUNT','id',[rel('dataHora','THIS_1_WEEK')],pos=(2,6,2,3)),
        kpi('Conversas novas no Chatwoot (semana)','conversaChatwoot','COUNT','id',[rel('inicio','THIS_1_WEEK')],pos=(2,9,2,3)),
        bar('Negócios em andamento por etapa',O,'COUNT','id','stage',[VENDAS,OPEN],color='green',pos=(4,0,6,6)),
        bar('Valor em andamento por etapa',O,'SUM','amount','stage',[VENDAS,OPEN],color='turquoise',pos=(4,6,6,6)),
        bar('Negócios em andamento por responsável',O,'COUNT','id','responsavel',[VENDAS,OPEN],horizontal=True,color='purple',order='VALUE_DESC',pos=(10,0,6,6)),
        bar('Tarefas atrasadas (últimos 30 dias) por responsável','task','COUNT','id','responsavel',[TODO,rel('dueAt','PAST_30_DAY')],horizontal=True,color='orange',order='VALUE_DESC',pos=(10,6,6,6)),
        bar('Tarefas a vencer (próximas 2 semanas)','task','COUNT','id','dueAt',[TODO,rel('dueAt','NEXT_14_DAY')],gran='DAY',color='orange',order='FIELD_ASC',pos=(16,0,6,6)),
        line('Leads novos por dia (últimos 30 dias)',O,'COUNT','id',C,'DAY',[rel(C,'PAST_30_DAY')],color='blue',pos=(16,6,6,6)),
        bar('Conversas do Chatwoot por agente (mês)','conversaChatwoot','COUNT','id','agente',[rel('inicio','THIS_1_MONTH')],horizontal=True,color='sky',order='VALUE_DESC',pos=(22,0,6,6)),
        bar('Ligações por responsável (mês)','ligacao','COUNT','id','responsavel',[rel('dataHora','THIS_1_MONTH')],horizontal=True,color='green',order='VALUE_DESC',pos=(22,6,6,6)),
        bar('Perdidos na semana por motivo',O,'COUNT','id','hsClosedLostReason',[LOST,rel('dataNegocioPerdido','THIS_1_WEEK')],horizontal=True,color='red',order='VALUE_DESC',pos=(28,0,6,12)),
    ]
    # weekly funnel (object "Indicador semanal", refreshed hourly by n8n): conversion and time series
    I='indicadorSemanal'
    GERAL=('recorte','TEXT','CONTAINS','Geral'); CAMP=('recorte','TEXT','CONTAINS','Campanha'); RESPC=('recorte','TEXT','CONTAINS','Responsável')
    COM=('valorRecorte','TEXT','DOES_NOT_CONTAIN','sem ')  # drops "(sem campanha)" and "sem código · ..." 
    SEM=lambda spec:('semana','DATE','IS_RELATIVE',spec+';;America/Sao_Paulo;;MONDAY;;')
    L26=SEM('PAST_26_WEEK')
    operacao+=[
        kpi('Conversão da semana: responderam (%)',I,'AVG','taxaResposta',[GERAL,SEM('THIS_1_WEEK')],pos=(34,0,2,3)),
        kpi('Conversão da semana: lead → reunião (%)',I,'AVG','taxaReuniao',[GERAL,SEM('THIS_1_WEEK')],pos=(34,3,2,3)),
        kpi('Conversão da semana: lead → proposta (%)',I,'AVG','taxaProposta',[GERAL,SEM('THIS_1_WEEK')],pos=(34,6,2,3)),
        kpi('Conversão da semana: lead → ganho (%)',I,'AVG','taxaGanho',[GERAL,SEM('THIS_1_WEEK')],pos=(34,9,2,3)),
        line('Série semanal: leads novos',I,'SUM','leadsNovos','semana','WEEK',[GERAL,L26],color='blue',pos=(36,0,6,6)),
        line('Série semanal: taxa de resposta (%)',I,'AVG','taxaResposta','semana','WEEK',[GERAL,L26],color='turquoise',pos=(36,6,6,6)),
        line('Série semanal: reuniões (Apresentação+)',I,'SUM','reunioes','semana','WEEK',[GERAL,L26],color='purple',pos=(42,0,6,6)),
        line('Série semanal: taxa lead → reunião (%)',I,'AVG','taxaReuniao','semana','WEEK',[GERAL,L26],color='orange',pos=(42,6,6,6)),
        line('Série semanal: ganhos',I,'SUM','ganhos','semana','WEEK',[GERAL,L26],color='green',pos=(48,0,6,6)),
        line('Série semanal: taxa lead → ganho (%)',I,'AVG','taxaGanho','semana','WEEK',[GERAL,L26],color='crimson',pos=(48,6,6,6)),
        bar('Campanhas campeãs: leads',I,'SUM','leadsNovos','valorRecorte',[CAMP,COM],horizontal=True,color='blue',order='VALUE_DESC',pos=(54,0,6,4)),
        bar('Campanhas campeãs: reuniões',I,'SUM','reunioes','valorRecorte',[CAMP,COM],horizontal=True,color='purple',order='VALUE_DESC',pos=(54,4,6,4)),
        bar('Campanhas campeãs: ganhos',I,'SUM','ganhos','valorRecorte',[CAMP,COM],horizontal=True,color='green',order='VALUE_DESC',pos=(54,8,6,4)),
        line('Leads por campanha por semana',I,'SUM','leadsNovos','semana','WEEK',[CAMP,COM,L26],color='sky',pos=(60,0,6,6)),
        bar('Reuniões por responsável (26 semanas)',I,'SUM','reunioes','valorRecorte',[RESPC,L26],horizontal=True,color='orange',order='VALUE_DESC',pos=(60,6,6,6)),
    ]
    # TEMPO REAL: straight from the deals (no refresh delay), leads from newsales / NewSales3 only
    CX=('caixaChatwoot','TEXT','CONTAINS','newsales')   # matches "newsales" and "NewSales3"
    TEMCAMP=('campanha','TEXT','DOES_NOT_CONTAIN','sem ')  # real campaign codes only
    MEETPLUS=SEL('stage',['APRESENTACAO','DEFININDO_ESCOPO','PRE_PROPOSTA_ENVIADA','ALTERACAO_DO_ESCOPO','NEGOCIACAO','RELACIONAMENTO','CONTRATO','ACCOUNT_MANAGEMENT','NEGOCIO_FECHADO'])
    operacao+=[
        kpi('Tempo real · newsales + NewSales3: leads hoje',O,'COUNT','id',[CX,rel(C,'THIS_1_DAY')],pos=(66,0,2,4)),
        kpi('Tempo real · newsales + NewSales3: leads na semana',O,'COUNT','id',[CX,rel(C,'THIS_1_WEEK')],pos=(66,4,2,4)),
        kpi('Tempo real · leads com campanha na semana',O,'COUNT','id',[CX,TEMCAMP,rel(C,'THIS_1_WEEK')],pos=(66,8,2,4)),
        bar('Tempo real · campanhas (últimos 30 dias): leads',O,'COUNT','id','campanha',[CX,TEMCAMP,rel(C,'PAST_30_DAY')],horizontal=True,color='blue',order='VALUE_DESC',pos=(68,0,6,6)),
        bar('Tempo real · campanhas (últimos 30 dias): chegaram a reunião',O,'COUNT','id','campanha',[CX,TEMCAMP,MEETPLUS,rel(C,'PAST_30_DAY')],horizontal=True,color='purple',order='VALUE_DESC',pos=(68,6,6,6)),
        bar('Tempo real · leads por dia e caixa (últimos 30 dias)',O,'COUNT','id',C,[CX,rel(C,'PAST_30_DAY')],gran='DAY',color='sky',order='FIELD_ASC',pos=(74,0,6,6)),
        bar('Tempo real · etapa atual dos leads das campanhas (30 dias)',O,'COUNT','id','stage',[CX,TEMCAMP,rel(C,'PAST_30_DAY')],color='green',pos=(74,6,6,6)),
    ]
    # SÉRIE HISTÓRICA: todo o período, sem corte de data (para mudar o período, edite o filtro do gráfico)
    operacao+=[
        line('Série histórica · leads novos por semana (todo o período)',I,'SUM','leadsNovos','semana','WEEK',[GERAL],color='blue',pos=(80,0,6,6)),
        line('Série histórica · reuniões por semana (todo o período)',I,'SUM','reunioes','semana','WEEK',[GERAL],color='purple',pos=(80,6,6,6)),
        line('Série histórica · taxa lead → reunião por semana (%)',I,'AVG','taxaReuniao','semana','WEEK',[GERAL],color='orange',pos=(86,0,6,6)),
        line('Série histórica · ganhos por semana (todo o período)',I,'SUM','ganhos','semana','WEEK',[GERAL],color='green',pos=(86,6,6,6)),
        line('Série histórica · leads novos por mês (todo o período)',O,'COUNT','id',C,'MONTH',color='sky',pos=(92,0,6,12)),
    ]
    estrategico=[
        kpi('Receita ganha no ano',O,'SUM','amount',[WON,rel('closeDate','THIS_1_YEAR')],prefix='R$ ',pos=(0,0,2,3)),
        kpi('Receita ganha no mês',O,'SUM','amount',[WON,rel('closeDate','THIS_1_MONTH')],prefix='R$ ',pos=(0,3,2,3)),
        kpi('Ticket médio dos ganhos',O,'AVG','amount',[WON],prefix='R$ ',pos=(0,6,2,3)),
        kpi('Negócios ganhos no ano',O,'COUNT','id',[WON,rel('closeDate','THIS_1_YEAR')],pos=(0,9,2,3)),
        kpi('Pipeline em aberto (todos)',O,'SUM','amount',[OPEN],prefix='R$ ',pos=(2,0,2,3)),
        kpi('Pipeline ponderado (probabilidade da etapa)',O,'SUM','valorPonderado',[OPEN],prefix='R$ ',pos=(2,3,2,3)),
        kpi('Leads criados no ano',O,'COUNT','id',[rel(C,'THIS_1_YEAR')],pos=(2,6,2,3)),
        kpi('Perdidos no ano',O,'COUNT','id',[LOST,rel('dataNegocioPerdido','THIS_1_YEAR')],pos=(2,9,2,3)),
        line('Leads criados por mês (últimos 24 meses)',O,'COUNT','id',C,'MONTH',[VENDAS,rel(C,'PAST_24_MONTH')],color='blue',pos=(4,0,6,6)),
        bar('Receita ganha por mês',O,'SUM','amount','closeDate',[WON,rel('closeDate','PAST_24_MONTH')],gran='MONTH',color='green',order='FIELD_ASC',pos=(4,6,6,6)),
        bar('Negócios ganhos por mês',O,'COUNT','id','closeDate',[WON,rel('closeDate','PAST_24_MONTH')],gran='MONTH',color='turquoise',order='FIELD_ASC',pos=(10,0,6,6)),
        bar('Negócios perdidos por mês',O,'COUNT','id','dataNegocioPerdido',[LOST,rel('dataNegocioPerdido','PAST_24_MONTH')],gran='MONTH',color='red',order='FIELD_ASC',pos=(10,6,6,6)),
        bar('Funil: todos os negócios do Pipeline de vendas por etapa',O,'COUNT','id','stage',[VENDAS],color='green',pos=(16,0,6,6)),
        bar('Motivos de perda',O,'COUNT','id','hsClosedLostReason',[LOST],horizontal=True,color='orange',order='VALUE_DESC',pos=(16,6,6,6)),
        line('Previsão: valor em aberto por mês de fechamento',O,'SUM','amount','closeDate','MONTH',[OPEN],color='crimson',pos=(22,0,6,6)),
        bar('Receita ganha por responsável',O,'SUM','amount','responsavel',[WON],horizontal=True,color='green',order='VALUE_DESC',pos=(22,6,6,6)),
        pie('Origem dos negócios (preencher Origem nos novos)',O,'COUNT','id','origem',color='purple',pos=(28,0,6,4)),
        pie('Status do lead (Lead/MQL/SAL/SQL)',O,'COUNT','id','statusDoLead',color='blue',pos=(28,4,6,4)),
        pie('Valor em aberto por pipeline',O,'SUM','amount','pipeline',[OPEN],color='turquoise',pos=(28,8,6,4)),
        line('Receita ganha acumulada',O,'SUM','amount','closeDate','MONTH',[WON],color='crimson',cumulative=True,pos=(34,0,6,12)),
        # SÉRIE HISTÓRICA: todo o período, sem corte de data
        line('Série histórica · leads criados por mês (todo o período)',O,'COUNT','id',C,'MONTH',color='blue',pos=(40,0,6,6)),
        bar('Série histórica · receita ganha por mês (todo o período)',O,'SUM','amount','closeDate',[WON],gran='MONTH',color='green',order='FIELD_ASC',pos=(40,6,6,6)),
        bar('Série histórica · negócios ganhos por mês (todo o período)',O,'COUNT','id','closeDate',[WON],gran='MONTH',color='turquoise',order='FIELD_ASC',pos=(46,0,6,6)),
        bar('Série histórica · negócios perdidos por mês (todo o período)',O,'COUNT','id','dataNegocioPerdido',[LOST],gran='MONTH',color='red',order='FIELD_ASC',pos=(46,6,6,6)),
        line('Série histórica · reuniões realizadas por mês (todo o período)','reuniao','COUNT','id','dataHora','MONTH',color='purple',pos=(52,0,6,12)),
    ]
    return [('Operação',operacao),('Estratégico',estrategico)]
OLD=['Início','Funis de vendas','Receita','Operacional','Histórico']
def create(title,widgets):
    old=G('query($f:DashboardFilterInput){dashboards(filter:$f){edges{node{id pageLayoutId}}}}',{'f':{'title':{'eq':title}}})['dashboards']['edges']
    for e in old: G('mutation($id:UUID!){destroyDashboard(id:$id){id}}',{'id':e['node']['id']})
    d=G('mutation($d:DashboardCreateInput!){createDashboard(data:$d){id pageLayoutId}}',{'d':{'title':title}})['createDashboard']
    pl=d['pageLayoutId']
    tabs=G('query($id:String!){getPageLayout(id:$id){tabs{id}}}',{'id':pl},ep='metadata')['getPageLayout']['tabs']
    tab=tabs[0]['id'] if tabs else G('mutation($i:CreatePageLayoutTabInput!){createPageLayoutTab(input:$i){id}}',{'i':{'title':title,'pageLayoutId':pl,'position':0}},ep='metadata')['createPageLayoutTab']['id']
    for t,o,c,(r,col,rs,cs) in widgets:
        G('mutation($i:CreatePageLayoutWidgetInput!){createPageLayoutWidget(input:$i){id}}',
          {'i':{'pageLayoutTabId':tab,'title':t,'type':'GRAPH','objectMetadataId':OBJ[o],'gridPosition':{'row':r,'column':col,'rowSpan':rs,'columnSpan':cs},'configuration':c}},ep='metadata')
    print('dashboard ok:',title,len(widgets),'gráficos')
if __name__=='__main__':
    for t in OLD:  # replaced by the two complete boards
        for e in G('query($f:DashboardFilterInput){dashboards(filter:$f){edges{node{id}}}}',{'f':{'title':{'eq':t}}})['dashboards']['edges']:
            G('mutation($id:UUID!){destroyDashboard(id:$id){id}}',{'id':e['node']['id']}); print('removido:',t)
    only=[a for a in sys.argv[1:]]
    for t,w in dashboards():
        if not only or t in only: create(t,w)
    demo=G('query($f:DashboardFilterInput){dashboards(filter:$f){edges{node{id}}}}',{'f':{'title':{'eq':'My First Dashboard'}}})['dashboards']['edges']
    for e in demo: G('mutation($id:UUID!){destroyDashboard(id:$id){id}}',{'id':e['node']['id']}); print('dashboard de exemplo (tradingview) removido')
