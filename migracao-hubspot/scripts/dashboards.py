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
def dashboards():
    funis=[]
    for i,(p,lbl) in enumerate(PIPES):
        funis.append(kpi(f'Negócios abertos · {lbl}',O,'COUNT','id',[SEL('pipeline',[p]),OPEN],pos=(i*8,0,2,3)))
        funis.append(kpi(f'Valor aberto · {lbl}',O,'SUM','amount',[SEL('pipeline',[p]),OPEN],prefix='R$ ',pos=(i*8,3,2,3)))
        funis.append(bar(f'Funil · {lbl}',O,'COUNT','id','stage',[SEL('pipeline',[p])],color='green',pos=(i*8+2,0,6,12)))
    receita=[kpi('Valor em aberto',O,'SUM','amount',[OPEN],prefix='R$ ',pos=(0,0,2,3)),
             kpi('Valor ganho',O,'SUM','amount',[WON],prefix='R$ ',pos=(0,3,2,3)),
             kpi('Previsão ponderada (temperatura)',O,'SUM','valorPrevistoTemperatura',[OPEN],prefix='R$ ',pos=(0,6,2,3)),
             kpi('Negócios ganhos',O,'COUNT','id',[WON],pos=(0,9,2,3)),
             bar('Valor por etapa (abertos)',O,'SUM','amount','stage',[OPEN],color='green',pos=(2,0,6,6)),
             pie('Valor por pipeline (abertos)',O,'SUM','amount','pipeline',[OPEN],color='blue',pos=(2,6,6,6)),
             line('Previsão por mês de fechamento',O,'SUM','amount','closeDate','MONTH',[OPEN],color='crimson',pos=(8,0,6,6)),
             bar('Valor aberto por responsável',O,'SUM','amount','responsavel',[OPEN],horizontal=True,color='orange',order='VALUE_DESC',pos=(8,6,6,6))]
    estrategico=[kpi('Leads (negócios) criados no mês',O,'COUNT','id',[('createdAt','DATE_TIME','IS_RELATIVE','THIS_1_MONTH;;America/Sao_Paulo;;MONDAY;;')],pos=(0,0,2,4)),
                 kpi('Negócios perdidos',O,'COUNT','id',[SEL('stage',['NEGOCIO_PERDIDO'])],pos=(0,4,2,4)),
                 kpi('Contatos no CRM','person','COUNT','id',pos=(0,8,2,4)),
                 line('Negócios criados por mês',O,'COUNT','id','dataCriacaoHubspot','MONTH',color='blue',pos=(2,0,6,6)),
                 pie('Status do lead (Lead/MQL/SAL/SQL)',O,'COUNT','id','statusDoLead',color='purple',pos=(2,6,6,6)),
                 pie('Origem dos negócios',O,'COUNT','id','origem',color='turquoise',pos=(8,0,6,6)),
                 bar('Negócios por pipeline',O,'COUNT','id','pipeline',color='green',order='VALUE_DESC',pos=(8,6,6,6)),
                 pie('Etiquetas do Chatwoot (negócios)',O,'COUNT','id','chatwootEtiquetas',color='orange',pos=(14,0,6,6)),
                 bar('Motivo / status da apresentação',O,'COUNT','id','statusDaApresentacao',color='sky',pos=(14,6,6,6))]
    operacional=[kpi('Tarefas abertas','task','COUNT','id',[('status','SELECT','IS_NOT',json.dumps(['DONE']))],pos=(0,0,2,3)),
                 kpi('Tarefas atrasadas (últimos 30 dias)','task','COUNT','id',[('status','SELECT','IS_NOT',json.dumps(['DONE'])),('dueAt','DATE_TIME','IS_RELATIVE','PAST_30_DAY;;America/Sao_Paulo;;MONDAY;;')],pos=(0,3,2,3)),
                 kpi('Ligações no mês','ligacao','COUNT','id',[('dataHora','DATE_TIME','IS_RELATIVE','THIS_1_MONTH;;America/Sao_Paulo;;MONDAY;;')],pos=(0,6,2,3)),
                 kpi('Reuniões no mês','reuniao','COUNT','id',[('dataHora','DATE_TIME','IS_RELATIVE','THIS_1_MONTH;;America/Sao_Paulo;;MONDAY;;')],pos=(0,9,2,3)),
                 pie('Tarefas por status','task','COUNT','id','status',color='blue',pos=(2,0,6,4)),
                 bar('Tarefas abertas por responsável','task','COUNT','id','responsavel',[('status','SELECT','IS_NOT',json.dumps(['DONE']))],horizontal=True,color='orange',order='VALUE_DESC',pos=(2,4,6,8)),
                 bar('Ligações por responsável','ligacao','COUNT','id','responsavel',horizontal=True,color='green',order='VALUE_DESC',pos=(8,0,6,6)),
                 bar('Negócios abertos por responsável',O,'COUNT','id','responsavel',[OPEN],horizontal=True,color='purple',order='VALUE_DESC',pos=(8,6,6,6)),
                 bar('Conversas do Chatwoot por agente','conversaChatwoot','COUNT','id','agente',horizontal=True,color='turquoise',order='VALUE_DESC',pos=(14,0,6,6)),
                 line('Ligações por semana','ligacao','COUNT','id','dataHora','WEEK',color='crimson',pos=(14,6,6,6))]
    THIS_WEEK=('createdAt','DATE_TIME','IS_RELATIVE','THIS_1_WEEK;;America/Sao_Paulo;;MONDAY;;')
    LOST=SEL('stage',['NEGOCIO_PERDIDO'])
    VENDAS=SEL('pipeline',['PIPELINE_DE_VENDAS'])
    operacional=[kpi('Negócios novos na semana',O,'COUNT','id',[('dataCriacaoHubspot',)+THIS_WEEK[1:]],pos=(0,0,2,3)),
                 kpi('Contatos novos na semana','person','COUNT','id',[('dataCriacaoHubspot',)+THIS_WEEK[1:]],pos=(0,3,2,3))]+[
                 (t,o,c,(r+2,col,rs,cs)) for t,o,c,(r,col,rs,cs) in operacional]+[
                 bar('Negócios abertos por etapa · Pipeline de vendas',O,'COUNT','id','stage',[VENDAS,OPEN],color='green',pos=(22,0,6,12))]
    historico=[line('Negócios criados por mês (Pipeline de vendas)',O,'COUNT','id','dataCriacaoHubspot','MONTH',[VENDAS],color='blue',pos=(0,0,6,12)),
               bar('Valor ganho por mês (data de fechamento)',O,'SUM','amount','closeDate',[WON],gran='MONTH',color='green',order='FIELD_ASC',pos=(6,0,6,6)),
               bar('Negócios ganhos por mês',O,'COUNT','id','closeDate',[WON],gran='MONTH',color='turquoise',order='FIELD_ASC',pos=(6,6,6,6)),
               bar('Negócios perdidos por mês',O,'COUNT','id','dataNegocioPerdido',[LOST],gran='MONTH',color='red',order='FIELD_ASC',pos=(12,0,6,6)),
               bar('Motivos de perda',O,'COUNT','id','hsClosedLostReason',[LOST],horizontal=True,color='orange',order='VALUE_DESC',pos=(12,6,6,6)),
               pie('Ganhos por origem',O,'COUNT','id','origem',[WON],color='purple',pos=(18,0,6,6)),
               line('Valor ganho acumulado',O,'SUM','amount','closeDate','MONTH',[WON],color='crimson',cumulative=True,pos=(18,6,6,6)),
               line('Contatos criados por mês','person','COUNT','id','createdAt','MONTH',color='sky',pos=(24,0,6,6)),
               line('Conversas do Chatwoot por mês','conversaChatwoot','COUNT','id','inicio','MONTH',color='orange',pos=(24,6,6,6))]
    WEEK=lambda f:(f,'DATE_TIME','IS_RELATIVE','THIS_1_WEEK;;America/Sao_Paulo;;MONDAY;;')
    TODO=('status','SELECT','IS_NOT',json.dumps(['DONE']))
    RECENT_LATE=('dueAt','DATE_TIME','IS_RELATIVE','PAST_30_DAY;;America/Sao_Paulo;;MONDAY;;')
    NEXT4=('dueAt','DATE_TIME','IS_RELATIVE','NEXT_4_WEEK;;America/Sao_Paulo;;MONDAY;;')
    inicio=[kpi('Contatos criados (semana)','person','COUNT','id',[WEEK('dataCriacaoHubspot')],pos=(0,0,2,3)),
            kpi('Valor do pipeline em aberto',O,'SUM','amount',[OPEN],prefix='R$ ',pos=(0,3,2,3)),
            kpi('Valor ponderado do pipeline',O,'SUM','valorPonderado',[OPEN],prefix='R$ ',pos=(0,6,2,3)),
            kpi('Receita de negócios ganhos (mês)',O,'SUM','amount',[WON,('closeDate','DATE_TIME','IS_RELATIVE','THIS_1_MONTH;;America/Sao_Paulo;;MONDAY;;')],prefix='R$ ',pos=(0,9,2,3)),
            kpi('Tarefas abertas','task','COUNT','id',[TODO],pos=(2,0,2,3)),
            kpi('Precisa de atenção: atrasadas (últimos 30 dias)','task','COUNT','id',[TODO,RECENT_LATE],pos=(2,3,2,3)),
            kpi('Reuniões na semana','reuniao','COUNT','id',[WEEK('dataHora')],pos=(2,6,2,3)),
            kpi('Negócios novos (semana)',O,'COUNT','id',[WEEK('dataCriacaoHubspot')],pos=(2,9,2,3)),
            bar('Tarefas a vencer (próximas 4 semanas)','task','COUNT','id','dueAt',[TODO,NEXT4],gran='DAY',color='orange',order='FIELD_ASC',pos=(4,0,6,6)),
            bar('Atrasadas nos últimos 30 dias por responsável','task','COUNT','id','responsavel',[TODO,RECENT_LATE],horizontal=True,color='blue',order='VALUE_DESC',pos=(4,6,6,6)),
            bar('Pipeline de vendas: negócios abertos por etapa',O,'COUNT','id','stage',[VENDAS,OPEN],color='green',pos=(10,0,6,12))]
    return [('Início',inicio),('Funis de vendas',funis),('Receita',receita),('Estratégico',estrategico),('Operacional',operacional),('Histórico',historico)]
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
    only=[a for a in sys.argv[1:]]
    for t,w in dashboards():
        if not only or t in only: create(t,w)
    demo=G('query($f:DashboardFilterInput){dashboards(filter:$f){edges{node{id}}}}',{'f':{'title':{'eq':'My First Dashboard'}}})['dashboards']['edges']
    for e in demo: G('mutation($id:UUID!){destroyDashboard(id:$id){id}}',{'id':e['node']['id']}); print('dashboard de exemplo (tradingview) removido')
