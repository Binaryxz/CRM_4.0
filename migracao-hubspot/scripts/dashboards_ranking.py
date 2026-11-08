# Dashboard "Ranking de códigos": meetings scheduled per ad tracking code, by week (Tuesday to Tuesday),
# semester (26 weeks) and year (52 weeks), from the objects "Ranking semanal" and "Códigos de anúncio"
# that the daily routine fills (docs/rotinas). Re-running recreates it.
# usage: dashboards_ranking.py
import json,os,sys
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from dashboards import bar,create,kpi,line

R='rankingSemanal'; C='codigoAnuncio'
YES=lambda f:(f,'BOOLEAN','IS','true')
SEM=lambda spec:('semanaInicio','DATE','IS_RELATIVE',spec+';;America/Sao_Paulo;;MONDAY;;')
ATUAL,PASSADA,SEMESTRE,ANO=YES('semanaAtual'),YES('semanaPassada'),SEM('PAST_26_WEEK'),SEM('PAST_52_WEEK')
COM=('agendamentos','NUMBER','GREATER_THAN_OR_EQUAL','1')  # only codes that scheduled something
H=dict(horizontal=True,order='VALUE_DESC')
widgets=[
    kpi('Agendamentos na semana (terça a terça)',R,'SUM','agendamentos',[ATUAL],pos=(0,0,2,3)),
    kpi('Agendamentos na semana passada',R,'SUM','agendamentos',[PASSADA],pos=(0,3,2,3)),
    kpi('Agendamentos no semestre (26 semanas)',R,'SUM','agendamentos',[SEMESTRE],pos=(0,6,2,3)),
    kpi('Agendamentos no ano (52 semanas)',R,'SUM','agendamentos',[ANO],pos=(0,9,2,3)),
    bar('Ranking semanal: agendamentos por código (semana atual)',R,'SUM','agendamentos','codigo',[ATUAL,COM],color='purple',pos=(2,0,7,6),**H),
    bar('Ranking da semana passada (terça a terça)',R,'SUM','agendamentos','codigo',[PASSADA,COM],color='blue',pos=(2,6,7,6),**H),
    bar('Ranking semestral: agendamentos por código (26 semanas)',R,'SUM','agendamentos','codigo',[SEMESTRE,COM],color='green',pos=(9,0,8,6),**H),
    bar('Ranking anual: agendamentos por código (52 semanas)',R,'SUM','agendamentos','codigo',[ANO,COM],color='turquoise',pos=(9,6,8,6),**H),
    line('Agendamentos por semana (52 semanas)',R,'SUM','agendamentos','semanaInicio','WEEK',[ANO],color='purple',pos=(17,0,6,6)),
    line('Leads com código por semana (52 semanas)',R,'SUM','leads','semanaInicio','WEEK',[ANO],color='sky',pos=(17,6,6,6)),
    bar('Leads por código no semestre',R,'SUM','leads','codigo',[SEMESTRE],color='sky',pos=(23,0,8,6),**H),
    bar('Taxa de reunião por código (%) — período do ranking geral',C,'AVG','taxaReuniao','name',[('leads','NUMBER','GREATER_THAN_OR_EQUAL','5')],color='orange',pos=(23,6,8,6),**H),
]
# Funil NovoSales + NewSales3: leads novos x agendamentos e taxa de conversão (objeto "Funil por caixa")
F='funilCaixa'
TOT=('caixa','TEXT','CONTAINS','Total'); CX=('caixa','TEXT','DOES_NOT_CONTAIN','Total')
PER=lambda v:('periodo','SELECT','IS',json.dumps([v]))
widgets+=[
    kpi('NovoSales + NewSales3 · leads na semana',F,'SUM','leads',[TOT,ATUAL],pos=(29,0,2,3)),
    kpi('NovoSales + NewSales3 · agendamentos na semana',F,'SUM','agendamentos',[TOT,ATUAL],pos=(29,3,2,3)),
    kpi('NovoSales + NewSales3 · conversão na semana (%)',F,'AVG','taxaConversao',[TOT,ATUAL],pos=(29,6,2,3)),
    kpi('NovoSales + NewSales3 · conversão semana passada (%)',F,'AVG','taxaConversao',[TOT,PASSADA],pos=(29,9,2,3)),
    kpi('Conversão no semestre (%)',F,'AVG','taxaConversao',[TOT,PER('SEMESTRE')],pos=(31,0,2,3)),
    kpi('Conversão no ano (%)',F,'AVG','taxaConversao',[TOT,PER('ANO')],pos=(31,3,2,3)),
    kpi('Leads no semestre (NovoSales + NewSales3)',F,'SUM','leads',[TOT,PER('SEMESTRE')],pos=(31,6,2,3)),
    kpi('Agendamentos no semestre (NovoSales + NewSales3)',F,'SUM','agendamentos',[TOT,PER('SEMESTRE')],pos=(31,9,2,3)),
    bar('Leads por caixa (semana atual)',F,'SUM','leads','caixa',[CX,ATUAL],color='sky',pos=(33,0,6,4),**H),
    bar('Agendamentos por caixa (semana atual)',F,'SUM','agendamentos','caixa',[CX,ATUAL],color='purple',pos=(33,4,6,4),**H),
    bar('Conversão por caixa (semana atual, %)',F,'AVG','taxaConversao','caixa',[CX,ATUAL],color='orange',pos=(33,8,6,4),**H),
    bar('Leads por caixa (semestre)',F,'SUM','leads','caixa',[CX,PER('SEMESTRE')],color='sky',pos=(39,0,6,4),**H),
    bar('Agendamentos por caixa (semestre)',F,'SUM','agendamentos','caixa',[CX,PER('SEMESTRE')],color='purple',pos=(39,4,6,4),**H),
    bar('Conversão por caixa (ano, %)',F,'AVG','taxaConversao','caixa',[CX,PER('ANO')],color='orange',pos=(39,8,6,4),**H),
    # SÉRIE HISTÓRICA: todo o período (para mudar o período, edite o filtro do gráfico)
    line('Série histórica · leads novos por semana (NovoSales + NewSales3)',F,'SUM','leads','semanaInicio','WEEK',[TOT,PER('SEMANA')],color='sky',pos=(45,0,6,6)),
    line('Série histórica · agendamentos por semana (NovoSales + NewSales3)',F,'SUM','agendamentos','semanaInicio','WEEK',[TOT,PER('SEMANA')],color='purple',pos=(45,6,6,6)),
    line('Série histórica · conversão por semana (%)',F,'AVG','taxaConversao','semanaInicio','WEEK',[TOT,PER('SEMANA')],color='orange',pos=(51,0,6,6)),
    line('Série histórica · agendamentos com código por semana',R,'SUM','agendamentos','semanaInicio','WEEK',color='green',pos=(51,6,6,6)),
]
create('Ranking de códigos',widgets)
