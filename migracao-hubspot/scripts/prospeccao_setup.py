# CRM object "Indicadores Prospecção Wati" (filled every day by wati_prospeccao.py in the routine) and the
# dashboard "Prospecção · Europa e Wati", which joins it with "Indicadores Prospecção Europa" (filled every day
# by the Europe prospecting agent). Replaces the older board "Prospecção Europa - Fintechs". Re-running recreates it.
# usage: prospeccao_setup.py
import os,sys
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from codigos_anuncio_setup import add,obj  # noqa: E402

w=obj('indicadorProspeccaoWati','indicadoresProspeccaoWati','Indicador Prospecção Wati','Indicadores Prospecção Wati','IconBrandWhatsapp',
      'Disparos do Wati por dia e por mensagem: enviados, entregues, lidos, respostas, opt-outs e reuniões. Gerado todo dia pela rotina; não editar à mão.')
add(w,'data','Data','DATE','Dia do disparo','IconCalendar')
add(w,'recorte','Recorte','TEXT','Tipo de recorte (Mensagem)','IconFilter')
add(w,'valorRecorte','Mensagem','TEXT','Qual mensagem (template) foi disparada','IconMessage')
for name,label,icon in [('enviados','Enviados','IconSend'),('entregues','Entregues','IconChecks'),('lidos','Lidos','IconEye'),
                        ('falhas','Falhas','IconAlertTriangle'),('respostas','Respostas','IconMessageReply'),('optouts','Opt-outs','IconUserOff'),
                        ('reunioes','Reuniões','IconCalendarEvent'),('taxaEntrega','Taxa de entrega (%)','IconPercentage'),
                        ('taxaLeitura','Taxa de leitura (%)','IconPercentage'),('taxaResposta','Taxa de resposta (%)','IconPercentage'),
                        ('taxaReuniao','Taxa de reunião (%)','IconPercentage')]:
    add(w,name,label,'NUMBER',label,icon)

from dashboards import G,bar,create,kpi,line  # noqa: E402

E='indicadorProspeccaoEuropa'; W='indicadorProspeccaoWati'
GERAL=('recorte','TEXT','CONTAINS','Geral'); VAR=('recorte','TEXT','DOES_NOT_CONTAIN','Geral')
H=dict(horizontal=True,order='VALUE_DESC')
widgets=[
    # Europa (agente de prospecção de fintechs)
    kpi('Europa · enviados',E,'SUM','enviados',[GERAL],pos=(0,0,2,2)),
    kpi('Europa · respostas',E,'SUM','respostas',[GERAL],pos=(0,2,2,2)),
    kpi('Europa · reuniões',E,'SUM','reunioes',[GERAL],pos=(0,4,2,2)),
    kpi('Europa · follow-ups',E,'SUM','followups',[GERAL],pos=(0,6,2,2)),
    kpi('Europa · opt-outs',E,'SUM','optouts',[GERAL],pos=(0,8,2,2)),
    kpi('Europa · falhas',E,'SUM','falhas',[GERAL],pos=(0,10,2,2)),
    kpi('Europa · base com opt-in (último dia)',E,'MAX','optins',[GERAL],pos=(2,0,2,3)),
    kpi('Europa · taxa de resposta média (%)',E,'AVG','taxaResposta',[GERAL],pos=(2,3,2,3)),
    kpi('Europa · taxa de reunião média (%)',E,'AVG','taxaReuniao',[GERAL],pos=(2,6,2,3)),
    kpi('Europa · melhor P(melhor) entre variantes (%)',E,'MAX','probabilidadeMelhor',[VAR],pos=(2,9,2,3)),
    bar('Europa · enviados por variante (teste A/B)',E,'SUM','enviados','valorRecorte',[VAR],color='blue',pos=(4,0,6,4),**H),
    bar('Europa · respostas por variante',E,'SUM','respostas','valorRecorte',[VAR],color='green',pos=(4,4,6,4),**H),
    bar('Europa · P(melhor) por variante (%)',E,'MAX','probabilidadeMelhor','valorRecorte',[VAR],color='purple',pos=(4,8,6,4),**H),
    bar('Europa · taxa de resposta por variante (%)',E,'AVG','taxaResposta','valorRecorte',[VAR],color='orange',pos=(10,0,6,6),**H),
    bar('Europa · reuniões por variante',E,'SUM','reunioes','valorRecorte',[VAR],color='turquoise',pos=(10,6,6,6),**H),
    line('Europa · enviados por dia',E,'SUM','enviados','data','DAY',[GERAL],color='blue',pos=(16,0,6,6)),
    line('Europa · respostas por dia',E,'SUM','respostas','data','DAY',[GERAL],color='green',pos=(16,6,6,6)),
    # Wati (disparos de templates no Brasil)
    kpi('Wati · enviados',W,'SUM','enviados',pos=(22,0,2,2)),
    kpi('Wati · entregues',W,'SUM','entregues',pos=(22,2,2,2)),
    kpi('Wati · lidos',W,'SUM','lidos',pos=(22,4,2,2)),
    kpi('Wati · respostas',W,'SUM','respostas',pos=(22,6,2,2)),
    kpi('Wati · reuniões',W,'SUM','reunioes',pos=(22,8,2,2)),
    kpi('Wati · falhas',W,'SUM','falhas',pos=(22,10,2,2)),
    kpi('Wati · opt-outs',W,'SUM','optouts',pos=(24,0,2,3)),
    kpi('Wati · taxa de entrega média (%)',W,'AVG','taxaEntrega',pos=(24,3,2,3)),
    kpi('Wati · taxa de leitura média (%)',W,'AVG','taxaLeitura',pos=(24,6,2,3)),
    kpi('Wati · taxa de resposta média (%)',W,'AVG','taxaResposta',pos=(24,9,2,3)),
    bar('Wati · enviados por mensagem',W,'SUM','enviados','valorRecorte',color='blue',pos=(26,0,6,4),**H),
    bar('Wati · respostas por mensagem',W,'SUM','respostas','valorRecorte',color='green',pos=(26,4,6,4),**H),
    bar('Wati · reuniões por mensagem',W,'SUM','reunioes','valorRecorte',color='turquoise',pos=(26,8,6,4),**H),
    bar('Wati · taxa de resposta por mensagem (%)',W,'AVG','taxaResposta','valorRecorte',color='orange',pos=(32,0,6,4),**H),
    bar('Wati · taxa de leitura por mensagem (%)',W,'AVG','taxaLeitura','valorRecorte',color='sky',pos=(32,4,6,4),**H),
    bar('Wati · falhas por mensagem',W,'SUM','falhas','valorRecorte',color='red',pos=(32,8,6,4),**H),
    line('Wati · enviados por dia',W,'SUM','enviados','data','DAY',color='blue',pos=(38,0,6,6)),
    line('Wati · respostas por dia',W,'SUM','respostas','data','DAY',color='green',pos=(38,6,6,6)),
]
for t in ['Prospecção Europa - Fintechs']:
    for e in G('query($f:DashboardFilterInput){dashboards(filter:$f){edges{node{id}}}}',{'f':{'title':{'eq':t}}})['dashboards']['edges']:
        G('mutation($id:UUID!){destroyDashboard(id:$id){id}}',{'id':e['node']['id']}); print('removido:',t)
create('Prospecção · Europa e Wati',widgets)
