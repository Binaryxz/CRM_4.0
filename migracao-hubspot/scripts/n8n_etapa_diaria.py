# Builds the n8n flow "[Vendas Soberana] Estágio diário pelas conversas": every day at 19:00
# (Sao Paulo) it reads the Chatwoot conversations of the new / newsales / NewSales3 inboxes with
# activity in the last 26 h (new, newsales, NewSales-desativada, NewSales3, NovoSales) (straight from the Chatwoot database), finds the contact's open deal
# in the Pipeline de vendas, asks DeepSeek for the FACTS only and applies the fixed rules of
# docs/migracao-hubspot/criterio-estagios.md (same rules as etapa_v2.py). A secret webhook runs it
# on demand; with ?dry=1 it only reports.
# usage: n8n_etapa_diaria.py > flow.json
import json,uuid,sys,secrets,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from etapa_v3 import SYSTEM
U=lambda:str(uuid.uuid4())
INBOXES=[58,106,107,66,108,109,101]  # caixa new (59) fora: o Gabriel conduz pessoalmente. conta 2: newsales, NewSales-desativada, NewSales3, NovoSales, Instagram;
# conta 3: Technology; conta 8: Sales (Irlanda). Inbox ids are unique across Chatwoot accounts.
CRM={'httpHeaderAuth':{'id':'2MVt5hxyupiHB41N','name':'Vendas Soberana API'}}
PG={'postgres':{'id':'jQ9VGM9AERXCIV5p','name':'Postgres account'}}
DS={'deepSeekApi':{'id':'GbWJw5k4022zpqkv','name':'DeepSeek account'}}
BASE='https://sales.app.runonflux.io/rest'
hook_path=sys.argv[1]; hook_key=sys.argv[2]
SQL=f'''
with tpl as (
  select left(lower(regexp_replace(m.content,'[[:space:]]+',' ','g')),160) k from messages m join conversations c on c.id=m.conversation_id
  where c.inbox_id in ({",".join(map(str,INBOXES))}) and m.message_type=1 and m.created_at >= now() - interval '180 days' and m.content is not null
  group by 1 having count(distinct m.conversation_id) >= 10),
recent as (
  select distinct c.contact_id from conversations c
  where c.inbox_id in ({",".join(map(str,INBOXES))}) and c.last_activity_at >= now() - interval '26 hours'),
convs as (
  select c.id, c.display_id, c.contact_id, c.created_at,
         coalesce((select string_agg(t.name, ',') from taggings g join tags t on t.id=g.tag_id
                   where g.taggable_type='Conversation' and g.taggable_id=c.id and g.context='labels'),'') labels
  from conversations c join recent r on r.contact_id=c.contact_id
  where c.inbox_id in ({",".join(map(str,INBOXES))}))
select v.contact_id, (select phone_number from contacts where id=v.contact_id) phone,
       string_agg(distinct nullif(v.labels,''), ',') labels,
       extract(epoch from min(v.created_at))::bigint first_at,
       (select extract(epoch from max(m.created_at))::bigint from messages m join convs x on x.id=m.conversation_id
         where x.contact_id=v.contact_id and m.message_type=0) last_lead_at,
       (select json_agg(json_build_object('conv',x.display_id,'at',extract(epoch from m.created_at)::bigint,'type',m.message_type,'private',m.private,'text',left(m.content,500),'tpl',(m.message_type=1 and left(lower(regexp_replace(m.content,'[[:space:]]+',' ','g')),160) in (select k from tpl))) order by m.created_at)
          from (select m.* from messages m join convs x2 on x2.id=m.conversation_id where x2.contact_id=v.contact_id and m.content is not null and m.message_type in (0,1)
                order by m.created_at desc limit 160) m join convs x on x.id=m.conversation_id) msgs
from convs v group by v.contact_id
'''
TRANSCRIPT_JS=r'''
const r = $('Chatwoot: conversas do dia').item.json;
const fmt = t => { const d = new Date(t*1000); return d.toLocaleDateString('pt-BR',{timeZone:'America/Sao_Paulo'}); };
let lines = [`--- etiquetas: ${r.labels || 'nenhuma'}`];
for (const m of (r.msgs || [])) {
  let who = m.private ? '[nota interna]' : (m.type === 0 ? 'Lead' : 'Vendedor');
  if (m.tpl) who += ' [mensagem padrao]';
  lines.push(`${fmt(m.at)} ${who}: ${(m.text||'').trim()}`);
}
let t = lines.join('\n'); if (t.length > 10000) t = t.slice(0,1500) + '\n[...]\n' + t.slice(-8500);
const today = new Date().toLocaleDateString('pt-BR',{timeZone:'America/Sao_Paulo'});
return { json: { messages: [ {role:'system', content: SYSTEM}, {role:'user', content: `Hoje: ${today}\n\n${t}`} ] } };
'''.replace('SYSTEM',json.dumps(SYSTEM))
DECIDE_JS=r'''
// Same rules as etapa_v2.py / docs/migracao-hubspot/criterio-estagios.md
const ORDER=['MQL_INATIVO','LEAD','CONEXAO','AGENDAR_REUNIAO','APRESENTACAO','DEFININDO_ESCOPO','PRE_PROPOSTA_ENVIADA','NEGOCIACAO','CONTRATO','ACCOUNT_MANAGEMENT'];
const LOCKED=['ACCOUNT_MANAGEMENT','CONTRATO','CONTRATO_ENVIADO','NEGOCIO_FECHADO'];
const FACTS=['lead_respondeu','reuniao','escopo_discutido','proposta_enviada','negociando_condicoes','contrato_enviado','fechou','recusa'];
const r = $('Chatwoot: conversas do dia').item.json;
const opp = ((($('CRM: negócio aberto').item.json||{}).data||{}).opportunities||[])[0];
let raw; try { raw = JSON.parse($json.choices[0].message.content); } catch(e) { return { json: { skip: 'IA sem resposta valida', negocio: opp.id } }; }
const norm = t => (t||'').toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g,'').replace(/\s+/g,' ').trim();
const texts = (r.msgs||[]).filter(m => !m.tpl).map(m => norm(m.text));
const f = {}; const dropped = [];
for (const k of FACTS) {
  const v = raw[k] || {}; const val = v.valor; const ev = norm(v.evidencia);
  const positive = !(val === false || val == null || val === 'nenhuma');
  let ok = positive && ev.length >= 8 && texts.some(t => t.includes(ev.slice(0,60)));
  if (ok && k === 'reuniao' && !/(reuni|agend|horari|\bhora|\bcall\b|meet|videocham|chamada|amanha|segunda|terca|quarta|quinta|sexta|sabado|\b\d{1,2} ?h\b|\b\d{1,2}:\d{2}|as \d{1,2}\b|falamos|conversa(r|mos)|ligar|ligacao|apresenta)/.test(ev)) ok = false;
  f[k] = (ok || !positive) ? val : (typeof val === 'boolean' ? false : 'nenhuma');
  f['ev_'+k] = ok ? v.evidencia : null; if (positive && !ok) dropped.push(k);
}
const now = Date.now()/1000;
const labels = (r.labels||'').toLowerCase().split(',').filter(Boolean);
const idle = (now - (r.last_lead_at || r.first_at)) / 86400;
const parse = d => { if(!d) return null; const [a,b,c]=d.split('/'); const t=Date.UTC(+c,+b-1,+a)/1000; return isNaN(t)?null:t; };
let s, why;
if (f.fechou || labels.includes('cliente')) { s='ACCOUNT_MANAGEMENT'; why='fechou'; }
else if (f.recusa !== 'nenhuma') { s='NEGOCIO_PERDIDO'; why='recusa: '+f.recusa; }
else if (f.contrato_enviado) { s='CONTRATO'; why='contrato enviado'; }
else if (f.negociando_condicoes && f.proposta_enviada) { s='NEGOCIACAO'; why='negociando condicoes'; }
else if (f.proposta_enviada) { s='PRE_PROPOSTA_ENVIADA'; why='proposta enviada'; }
else if (f.escopo_discutido && f.reuniao==='realizada') { s='DEFININDO_ESCOPO'; why='escopo discutido apos reuniao'; }
else if (['agendada','realizada'].includes(f.reuniao)) { s='APRESENTACAO'; why='reuniao '+f.reuniao; }
else if (f.reuniao==='tentando_agendar' || (f.reuniao==='nao_compareceu' && f.lead_respondeu)) { s='AGENDAR_REUNIAO'; why='agendando reuniao'; }
else if (f.lead_respondeu) { s='CONEXAO'; why='lead respondeu'; }
else if ((now - r.first_at)/86400 <= 7) { s='LEAD'; why='primeiro contato recente'; }
else { s='MQL_INATIVO'; why='lead nunca respondeu'; }
const fut = parse(raw.retorno_futuro); const waiting = !!(fut && fut > now);
if (!waiting && ['LEAD','CONEXAO','AGENDAR_REUNIAO'].includes(s) && idle > 30) { why += `; sem resposta ha ${Math.floor(idle)} dias`; s='MQL_INATIVO'; }
if (!waiting && ['APRESENTACAO','DEFININDO_ESCOPO','PRE_PROPOSTA_ENVIADA','NEGOCIACAO'].includes(s) && idle > 90) { why += `; sem resposta ha ${Math.floor(idle)} dias`; s='MQL_INATIVO'; }
const reengaged = idle <= 30 && ORDER.indexOf(s) >= ORDER.indexOf('AGENDAR_REUNIAO');
if (labels.some(l => l.startsWith('perdido')) && s!=='ACCOUNT_MANAGEMENT' && !reengaged) { s='NEGOCIO_PERDIDO'; why='etiqueta perdido'; }
const textsAll = (r.msgs||[]).filter(m => !m.tpl).map(m => norm(m.text));
const money = (k) => { const v = raw[k] || {}; const n = Number(v.valor); const ev = norm(v.evidencia);
  return (n > 0 && ev.length >= 4 && /\d/.test(ev) && textsAll.some(t => t.includes(ev.slice(0,60)))) ? n : null; };
const vp = money('valor_proposta'), vf = money('valor_fechado');
const cur = opp.stage;
if (LOCKED.includes(cur) && s!==cur && s!=='ACCOUNT_MANAGEMENT') { s=cur; why='travado: '+cur; }
if (cur==='NEGOCIO_PERDIDO' && s!=='NEGOCIO_PERDIDO' && !reengaged && s!=='ACCOUNT_MANAGEMENT') { s=cur; why='perdido sem reengajamento'; }
const ev = ['fechou','recusa','contrato_enviado','negociando_condicoes','proposta_enviada','escopo_discutido','reuniao','lead_respondeu'].map(k=>f['ev_'+k]).find(Boolean) || null;
const msgs = (r.msgs||[]).filter(m => !m.private);
let valor = null, fechamento = null;
const curValue = ((opp.amount||{}).amountMicros||0)/1e6;
if (s==='ACCOUNT_MANAGEMENT' && (vf||vp)) valor = vf||vp;
else if (['PRE_PROPOSTA_ENVIADA','NEGOCIACAO','CONTRATO'].includes(s) && vp && !curValue) valor = vp;
if (s==='ACCOUNT_MANAGEMENT' && cur!=='ACCOUNT_MANAGEMENT') { const d = parse(raw.data_fechamento); fechamento = new Date(((d && d < now) ? d : now)*1000).toISOString(); }
const update = { stage: s }; if (valor) update.amount = { amountMicros: Math.round(valor*1e6), currencyCode: 'BRL' }; if (fechamento) update.closeDate = fechamento;
return { json: { negocio: opp.id, nome: opp.name, de: cur, para: s, muda: s!==cur || !!valor || !!fechamento, update, valor, fechamento, motivo: why, evidencia: ev, descartados: dropped,
  dias_sem_resposta: Math.floor(idle), responder: msgs.length>0 && msgs[msgs.length-1].type===0, pendente: raw.pergunta_pendente || null } };
'''
def http(name,method,url,pos,cred,body=None,qs=None,auth='genericCredentialType'):
    p={'method':method,'url':url,'options':{'timeout':120000}}
    if auth=='genericCredentialType': p.update({'authentication':'genericCredentialType','genericAuthType':'httpHeaderAuth'})
    else: p.update({'authentication':'predefinedCredentialType','nodeCredentialType':auth})
    if body: p.update({'sendBody':True,'specifyBody':'json','jsonBody':body})
    return {'id':U(),'name':name,'type':'n8n-nodes-base.httpRequest','typeVersion':4.2,'position':pos,'credentials':cred,'onError':'continueRegularOutput','parameters':p}
def throttle(node,batch=2,wait=1500):
    # DeepSeek limits concurrency: small batches, and retry on 429
    node['parameters']['options']['batching']={'batch':{'batchSize':batch,'batchInterval':wait}}
    node.update({'retryOnFail':True,'maxTries':5,'waitBetweenTries':5000})
    return node
def code(name,js,pos,mode='runOnceForEachItem'):
    return {'id':U(),'name':name,'type':'n8n-nodes-base.code','typeVersion':2,'position':pos,'parameters':{'mode':mode,'jsCode':js}}
nodes=[
 {'id':U(),'name':'Todo dia 19h','type':'n8n-nodes-base.scheduleTrigger','typeVersion':1.2,'position':[0,0],
  'parameters':{'rule':{'interval':[{'field':'cronExpression','expression':'0 19 * * *'}]}}},
 {'id':U(),'name':'Rodar agora (webhook)','type':'n8n-nodes-base.webhook','typeVersion':2,'position':[0,200],'webhookId':U(),
  'parameters':{'httpMethod':'POST','path':hook_path,'responseMode':'lastNode','options':{}}},
 code('Modo',f"""const h=$input.first().json.headers||{{}};
if ($input.first().json.headers && h['x-vs-key']!=={json.dumps(hook_key)}) throw new Error('chave invalida');
const q=($input.first().json.query)||{{}};
return [{{json:{{dry: q.dry==='1'}}}}];""",[220,100],'runOnceForAllItems'),
 {'id':U(),'name':'Chatwoot: conversas do dia','type':'n8n-nodes-base.postgres','typeVersion':2.5,'position':[440,100],'credentials':PG,
  'parameters':{'operation':'executeQuery','query':SQL,'options':{}}},
 http('CRM: contato','GET',"={{ '"+BASE+"/people?limit=1&filter=' + encodeURIComponent('or(chatwootContatoId[eq]:\"' + $json.contact_id + '\",phones.primaryPhoneNumber[like]:\"%' + (String($json.phone||'').replace(/\\D/g,'').slice(-9) || 'sem-telefone') + '\")') }}",[660,100],CRM),
 http('CRM: negócio aberto','GET',"={{ '"+BASE+"/opportunities?limit=1&order_by=updatedAt[DescNullsLast]&filter=' + encodeURIComponent('pointOfContactId[eq]:\"' + ((($json.data||{}).people||[])[0]||{id:'00000000-0000-0000-0000-000000000000'}).id + '\",pipeline[in]:[PIPELINE_DE_VENDAS,PIPELINE_IRLANDA_INBOUND,PIPELINE_IRLANDA_SOCIAL_SELLING,PIPELINE_BRASIL_SOCIAL_SELLING]') }}",[880,100],CRM),
 {'id':U(),'name':'Tem negócio?','type':'n8n-nodes-base.if','typeVersion':2,'position':[1000,100],
  'parameters':{'conditions':{'options':{'caseSensitive':True,'leftValue':'','typeValidation':'loose','version':2},'combinator':'and','conditions':[
    {'id':U(),'leftValue':'={{ ((($json.data||{}).opportunities)||[]).length > 0 }}','rightValue':'','operator':{'type':'boolean','operation':'true','singleValue':True}}]},'options':{}}},
 code('Monta pedido à IA',TRANSCRIPT_JS,[1100,100]),
 throttle(http('DeepSeek: fatos','POST','https://api.deepseek.com/chat/completions',[1320,100],DS,
      "={{ JSON.stringify({model:'deepseek-chat',temperature:0,response_format:{type:'json_object'},messages:$json.messages}) }}",auth='deepSeekApi')),
 code('Aplica critério',DECIDE_JS,[1540,100]),
 {'id':U(),'name':'Muda e não é teste?','type':'n8n-nodes-base.if','typeVersion':2,'position':[1760,100],
  'parameters':{'conditions':{'options':{'caseSensitive':True,'leftValue':'','typeValidation':'loose','version':2},'combinator':'and','conditions':[
    {'id':U(),'leftValue':'={{ $json.muda === true }}','rightValue':'','operator':{'type':'boolean','operation':'true','singleValue':True}},
    {'id':U(),'leftValue':"={{ $('Modo').first().json.dry }}",'rightValue':'','operator':{'type':'boolean','operation':'false','singleValue':True}}]},'options':{}}},
 http('CRM: atualiza estágio','PATCH',"={{ '"+BASE+"/opportunities/' + $json.negocio }}",[1980,0],CRM,"={{ JSON.stringify($json.update) }}"),
 code('Relatório',"""const all=$('Aplica critério').all().map(i=>i.json);
const ch=all.filter(x=>x.muda);
return [{json:{dry:$('Modo').first().json.dry, analisados:all.length, mudancas:ch.length, sem_negocio:all.filter(x=>x.skip).length, detalhes:ch}}];""",[2200,100],'runOnceForAllItems'),
]
conn={'Todo dia 19h':{'main':[[{'node':'Modo','type':'main','index':0}]]},
 'Rodar agora (webhook)':{'main':[[{'node':'Modo','type':'main','index':0}]]},
 'Modo':{'main':[[{'node':'Chatwoot: conversas do dia','type':'main','index':0}]]},
 'Chatwoot: conversas do dia':{'main':[[{'node':'CRM: contato','type':'main','index':0}]]},
 'CRM: contato':{'main':[[{'node':'CRM: negócio aberto','type':'main','index':0}]]},
 'CRM: negócio aberto':{'main':[[{'node':'Tem negócio?','type':'main','index':0}]]},
 'Tem negócio?':{'main':[[{'node':'Monta pedido à IA','type':'main','index':0}]]},
 'Monta pedido à IA':{'main':[[{'node':'DeepSeek: fatos','type':'main','index':0}]]},
 'DeepSeek: fatos':{'main':[[{'node':'Aplica critério','type':'main','index':0}]]},
 'Aplica critério':{'main':[[{'node':'Muda e não é teste?','type':'main','index':0}]]},
 'Muda e não é teste?':{'main':[[{'node':'CRM: atualiza estágio','type':'main','index':0}],[{'node':'Relatório','type':'main','index':0}]]},
 'CRM: atualiza estágio':{'main':[[{'node':'Relatório','type':'main','index':0}]]}}
print(json.dumps({'name':'[Vendas Soberana] Estágio diário pelas conversas','nodes':nodes,'connections':conn,
                  'settings':{'executionOrder':'v1','timezone':'America/Sao_Paulo','saveDataSuccessExecution':'all'}}))
