# SQL that rebuilds the "Indicador semanal" rows (cohort = week the deal was created, Pipeline de vendas,
# last 104 weeks). Each row: week x cut (Geral / Campanha / Responsável) with funnel counts and rates.
# "Reached" a step = current stage is at or past it (lost deals count only as lost), or, for meetings,
# a Reunião record linked to the deal. Used by the hourly n8n flow; run directly to refresh now.
import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
W='workspace_3opw4hkf9s48qnyr2iw2ib9wa'
RESP="('CONEXAO','MAPEAMENTO','AGENDAR_REUNIAO','APRESENTACAO','DEFININDO_ESCOPO','PRE_PROPOSTA_ENVIADA','ALTERACAO_DO_ESCOPO','NEGOCIACAO','RELACIONAMENTO','CONTRATO','CONTRATO_ENVIADO','ACCOUNT_MANAGEMENT','NEGOCIO_FECHADO')"
MEET="('APRESENTACAO','DEFININDO_ESCOPO','PRE_PROPOSTA_ENVIADA','ALTERACAO_DO_ESCOPO','NEGOCIACAO','RELACIONAMENTO','CONTRATO','CONTRATO_ENVIADO','ACCOUNT_MANAGEMENT','NEGOCIO_FECHADO')"
PROP="('PRE_PROPOSTA_ENVIADA','ALTERACAO_DO_ESCOPO','NEGOCIACAO','CONTRATO','CONTRATO_ENVIADO','ACCOUNT_MANAGEMENT','NEGOCIO_FECHADO')"
WON="('ACCOUNT_MANAGEMENT','NEGOCIO_FECHADO')"
SQL=f'''
delete from {W}."_indicadorSemanal";
with base as (
  select o.id, date_trunc('week', (coalesce(o."dataCriacaoHubspot", o."createdAt") at time zone 'America/Sao_Paulo'))::date semana,
         coalesce(nullif(o.campanha,''),'(sem campanha)') campanha, coalesce(o.responsavel::text,'(sem responsável)') resp, o.stage::text st,
         coalesce(o."amountAmountMicros",0)/1e6 valor,
         exists(select 1 from {W}."_reuniao" r where r."negocioId"=o.id and r."deletedAt" is null) teve_reuniao
  from {W}.opportunity o
  where o."deletedAt" is null and o.pipeline='PIPELINE_DE_VENDAS'
    and coalesce(o."dataCriacaoHubspot", o."createdAt") >= now() - interval '104 weeks'),
agg as (
  select semana,
         case when grouping(campanha)=0 then 'Campanha' when grouping(resp)=0 then 'Responsável' else 'Geral' end recorte,
         case when grouping(campanha)=0 then campanha when grouping(resp)=0 then resp else 'Todos' end valor,
         count(*) leads,
         count(*) filter (where st in {RESP} or teve_reuniao) resp_n,
         count(*) filter (where st in {MEET} or teve_reuniao) reun,
         count(*) filter (where st in {PROP}) prop,
         count(*) filter (where st in {WON}) won,
         count(*) filter (where st='NEGOCIO_PERDIDO') lost,
         sum(valor) filter (where st in {WON}) receita
  from base group by grouping sets ((semana),(semana,campanha),(semana,resp)))
insert into {W}."_indicadorSemanal" (name,"createdBySource","createdByName","updatedBySource","updatedByName",semana,recorte,"valorRecorte",
   "leadsNovos","comResposta",reunioes,propostas,ganhos,perdidos,"receitaGanha","taxaResposta","taxaReuniao","taxaProposta","taxaGanho")
select to_char(semana,'DD/MM/YYYY')||' · '||recorte||' · '||valor,'API','n8n','API','n8n',semana,recorte,valor,
   leads,resp_n,reun,prop,won,lost,coalesce(receita,0),
   round(100.0*resp_n/leads,1),round(100.0*reun/leads,1),round(100.0*prop/leads,1),round(100.0*won/leads,1)
from agg;
'''
if __name__=='__main__':
    from neon import sql
    for stmt in [s for s in SQL.split(';\n') if s.strip()]: sql(stmt)
    print(sql(f'''select recorte,count(*) n from {W}."_indicadorSemanal" group by 1''')['rows'])
    print(sql(f'''select semana::text s,"leadsNovos" l,"comResposta" r,reunioes m,ganhos g,"taxaResposta" tr,"taxaReuniao" tm from {W}."_indicadorSemanal" where recorte='Geral' order by semana desc limit 6''')['rows'])
