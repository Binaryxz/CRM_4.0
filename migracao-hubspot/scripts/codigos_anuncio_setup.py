# Creates the CRM objects filled by the server routines (docs/rotinas):
#  - "Códigos de anúncio" (codigoAnuncio): one row per ad tracking code (the code at the end of the WhatsApp
#    pre-filled message) with leads, meetings, ranking and the campaign/ad text behind it. Updated daily by
#    agent_monitor (leads, reuniões) and weekly by ads_audit (campanha, anúncio, qualificados, vendas).
#  - "Ranking semanal" (rankingSemanal): one row per week (Tuesday to Tuesday) and code with the meetings
#    scheduled that week from leads of that code.
# Idempotent: existing objects/fields are kept.
# usage: codigos_anuncio_setup.py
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
def obj(single,plural,label,labels,icon,desc):
    O=objects()
    if single not in O:
        M('mutation($i:CreateOneObjectInput!){createOneObject(input:$i){id}}',{'i':{'object':{'nameSingular':single,'namePlural':plural,
          'labelSingular':label,'labelPlural':labels,'icon':icon,'description':desc}}})
        print('objeto criado:',labels); O=objects()
    return O[single]['id']
def add(oid,name,label,typ,desc,icon,extra=None):
    if name in fields(oid): return
    f={'objectMetadataId':oid,'type':typ,'name':name,'label':label,'description':desc,'icon':icon}
    if extra: f.update(extra)
    M('mutation($i:CreateOneFieldMetadataInput!){createOneField(input:$i){id}}',{'i':{'field':f}}); print('campo criado:',name)

c=obj('codigoAnuncio','codigosAnuncio','Código de anúncio','Códigos de anúncio','IconSpeakerphone',
      'Ranking dos códigos dos anúncios (fim da mensagem pronta do WhatsApp). Atualizado todo dia pelas rotinas; não editar à mão.')
for name,label,typ,desc,icon in [
    ('posicao','Posição','NUMBER','Posição no ranking geral (reuniões agendadas, depois taxa)','IconTrophy'),
    ('leads','Leads','NUMBER','Leads que chegaram com este código no período','IconUsers'),
    ('respondidos','Respondidos','NUMBER','Leads respondidos por uma pessoa','IconMessageCircle'),
    ('reunioes','Reuniões','NUMBER','Leads deste código com reunião agendada (convite do Meet enviado)','IconCalendarEvent'),
    ('taxaReuniao','Taxa de reunião (%)','NUMBER','Reuniões / leads','IconPercentage'),
    ('reunioesSemana','Reuniões na semana','NUMBER','Agendamentos da semana atual (terça a terça)','IconCalendarWeek'),
    ('qualificados','Qualificados','NUMBER','Leads com negócio em Agendar reunião ou além (rotina semanal)','IconStar'),
    ('vendas','Vendas','NUMBER','Leads com negócio em Account Management/Negócio fechado (rotina semanal)','IconCash'),
    ('campanha','Campanha','TEXT','Campanha/conjunto da Meta ligados ao código (quando houver acesso à Meta)','IconTarget'),
    ('anuncio','Anúncio','TEXT','Título e texto do anúncio clicado (referral do WhatsApp)','IconAd'),
    ('anuncioId','ID do anúncio','TEXT','ID do anúncio na Meta','IconHash'),
    ('periodo','Período','TEXT','Janela usada nos números (ex.: últimos 180 dias)','IconCalendar'),
    ('ultimoLead','Último lead','DATE_TIME','Quando chegou o lead mais recente com este código','IconClock'),
    ('atualizadoEm','Atualizado em','DATE_TIME','Última atualização pela rotina','IconRefresh')]:
    add(c,name,label,typ,desc,icon)

r=obj('rankingSemanal','rankingsSemanais','Ranking semanal','Ranking semanal','IconChartBar',
      'Agendamentos por código de anúncio em cada semana (terça a terça). Gerado todo dia pela rotina.')
for name,label,typ,desc,icon in [
    ('semanaInicio','Início (terça)','DATE','Terça-feira em que a semana começa','IconCalendar'),
    ('semanaFim','Fim (terça)','DATE','Terça-feira seguinte (não incluída)','IconCalendar'),
    ('codigo','Código','TEXT','Código do anúncio','IconHash'),
    ('agendamentos','Agendamentos','NUMBER','Reuniões agendadas na semana com leads deste código','IconCalendarEvent'),
    ('leads','Leads novos','NUMBER','Leads que chegaram na semana com este código','IconUsers'),
    ('posicao','Posição','NUMBER','Posição do código na semana','IconTrophy'),
    ('atualizadoEm','Atualizado em','DATE_TIME','Última atualização pela rotina','IconRefresh')]:
    add(r,name,label,typ,desc,icon)
# marks kept up to date by the routine, used by the dashboard charts (the CRM's own "this week" starts on Monday)
for name,label,desc in [('semanaAtual','Semana atual','Semana de terça a terça em andamento'),
                        ('semanaPassada','Semana passada','Última semana completa (terça a terça)')]:
    add(r,name,label,'BOOLEAN',desc,'IconCalendarCheck',{'defaultValue':False})
print('ok')

# "Funil por caixa": leads that came in through NovoSales / NewSales3 vs meetings scheduled, per week
# (Tuesday to Tuesday) and as semester/year totals, with the conversion rate.
f=obj('funilCaixa','funisCaixa','Funil por caixa','Funil por caixa','IconFilter',
      'Leads novos nas caixas NovoSales e NewSales3 x agendamentos e taxa de conversão. Gerado todo dia pela rotina.')
for name,label,typ,desc,icon in [
    ('caixa','Caixa','TEXT','NovoSales, NewSales3 ou Total (as duas)','IconInbox'),
    ('semanaInicio','Início (terça)','DATE','Terça-feira em que a semana começa (vazio nos totais)','IconCalendar'),
    ('semanaFim','Fim (terça)','DATE','Terça-feira seguinte (não incluída)','IconCalendar'),
    ('leads','Leads novos','NUMBER','Contatos que mandaram a 1ª mensagem por esta caixa no período','IconUsers'),
    ('agendamentos','Agendamentos','NUMBER','Desses leads, quantos tiveram reunião agendada (convite do Meet) no período','IconCalendarEvent'),
    ('taxaConversao','Taxa de conversão (%)','NUMBER','Agendamentos / leads','IconPercentage'),
    ('atualizadoEm','Atualizado em','DATE_TIME','Última atualização pela rotina','IconRefresh')]:
    add(f,name,label,typ,desc,icon)
add(f,'periodo','Período','SELECT','Semana (uma linha por semana) ou total do semestre/ano','IconCalendarStats',
    {'options':[{'value':v,'label':l,'color':c,'position':i} for i,(v,l,c) in
                enumerate([('SEMANA','Semana','blue'),('SEMESTRE','Semestre (26 semanas)','green'),('ANO','Ano (52 semanas)','purple')])]})
for name,label,desc in [('semanaAtual','Semana atual','Semana de terça a terça em andamento'),
                        ('semanaPassada','Semana passada','Última semana completa (terça a terça)')]:
    add(f,name,label,'BOOLEAN',desc,'IconCalendarCheck',{'defaultValue':False})
print('ok funil')
