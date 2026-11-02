import json
PG={"postgres":{"id":"jQ9VGM9AERXCIV5p","name":"Postgres account"}}
CW={"httpHeaderAuth":{"id":"RL8NqC0X0uQeIKkU","name":"Chatwoot API"}}
BASE="https://chat.binaryxz.com/api/v1/accounts/2/conversations/"
claim="""WITH cota AS (
  SELECT count(*) AS n FROM n8n_fup_new
  WHERE status = 'sent'
    AND sent_at >= (date_trunc('day', now() AT TIME ZONE 'America/Sao_Paulo') AT TIME ZONE 'America/Sao_Paulo')
)
UPDATE n8n_fup_new SET status = 'sending'
WHERE id = (
  SELECT f.id FROM n8n_fup_new f, cota
  WHERE f.status = 'pending' AND cota.n < 400
  ORDER BY f.priority
  LIMIT 1 FOR UPDATE SKIP LOCKED
)
RETURNING id, display_id, message, snapshot_msg_id;"""
decide="""// Só envia se nada mudou desde que o follow-up foi escrito
const row = $('Pega próximo da fila').first().json;
const conv = $('Conversa').first().json;
const msgs = $('Mensagens').first().json.payload || [];
const labels = conv.labels || [];
let reason = null;
if (conv.inbox_id !== 59) reason = 'caixa_diferente';
else if (conv.status === 'resolved') reason = 'conversa_resolvida';
else if (labels.some(l => l.includes('perdido'))) reason = 'etiqueta_perdido';
else if (labels.includes('fup_desligado')) reason = 'fup_desligado';
else if (msgs.some(m => m.id > row.snapshot_msg_id && (m.message_type === 0 || (m.message_type === 1 && !m.private)))) reason = 'conversa_mudou';
return [{ json: { id: row.id, display_id: row.display_id, message: row.message, ok: reason === null, reason } }];"""
window="""// Seg-sex, 9h às 18h (America/Sao_Paulo)
const now = DateTime.now().setZone('America/Sao_Paulo');
if (now.weekday > 5 || now.hour < 9 || now.hour >= 18) return [];
return [{ json: { at: now.toISO() } }];"""
nodes=[
 {"parameters":{"rule":{"interval":[{"field":"minutes","minutesInterval":1}]}},"name":"A cada 14 min","type":"n8n-nodes-base.scheduleTrigger","typeVersion":1.2,"position":[0,0]},
 {"parameters":{"jsCode":window},"name":"Horário comercial","type":"n8n-nodes-base.code","typeVersion":2,"position":[200,0]},
 {"parameters":{"operation":"executeQuery","query":claim,"options":{}},"name":"Pega próximo da fila","type":"n8n-nodes-base.postgres","typeVersion":2.6,"position":[400,0],"credentials":PG},
 {"parameters":{"amount":"={{ Math.floor(Math.random() * 15) }}","unit":"seconds"},"name":"Espera aleatória","type":"n8n-nodes-base.wait","typeVersion":1.1,"position":[600,0],"webhookId":"fup-new-jitter"},
 {"parameters":{"url":"="+BASE+"{{ $('Pega próximo da fila').item.json.display_id }}","authentication":"genericCredentialType","genericAuthType":"httpHeaderAuth","options":{}},"name":"Conversa","type":"n8n-nodes-base.httpRequest","typeVersion":4.2,"position":[800,0],"credentials":CW},
 {"parameters":{"url":"="+BASE+"{{ $('Pega próximo da fila').item.json.display_id }}/messages","authentication":"genericCredentialType","genericAuthType":"httpHeaderAuth","options":{}},"name":"Mensagens","type":"n8n-nodes-base.httpRequest","typeVersion":4.2,"position":[1000,0],"credentials":CW},
 {"parameters":{"jsCode":decide},"name":"Ainda vale enviar?","type":"n8n-nodes-base.code","typeVersion":2,"position":[1200,0]},
 {"parameters":{"conditions":{"options":{"caseSensitive":True,"typeValidation":"strict","version":2},"conditions":[{"id":"ok","leftValue":"={{ $json.ok }}","rightValue":"","operator":{"type":"boolean","operation":"true","singleValue":True}}],"combinator":"and"},"options":{}},"name":"OK?","type":"n8n-nodes-base.if","typeVersion":2,"position":[1400,0]},
 {"parameters":{"method":"POST","url":"="+BASE+"{{ $json.display_id }}/messages","authentication":"genericCredentialType","genericAuthType":"httpHeaderAuth","sendBody":True,"specifyBody":"json","jsonBody":"={{ JSON.stringify({ content: $json.message, message_type: 'outgoing', private: false }) }}","options":{}},"name":"Envia follow-up","type":"n8n-nodes-base.httpRequest","typeVersion":4.2,"position":[1600,-100],"credentials":CW,"onError":"continueErrorOutput"},
 {"parameters":{"operation":"executeQuery","query":"UPDATE n8n_fup_new SET status = 'sent', sent_at = now(), sent_message_id = $1 WHERE id = $2;","options":{"queryReplacement":"={{ $json.id }},{{ $('Ainda vale enviar?').item.json.id }}"}},"name":"Marca enviado","type":"n8n-nodes-base.postgres","typeVersion":2.6,"position":[1800,-200],"credentials":PG},
 {"parameters":{"operation":"executeQuery","query":"UPDATE n8n_fup_new SET status = 'failed', skip_reason = 'erro_envio' WHERE id = $1;","options":{"queryReplacement":"={{ $('Ainda vale enviar?').item.json.id }}"}},"name":"Marca falha","type":"n8n-nodes-base.postgres","typeVersion":2.6,"position":[1800,0],"credentials":PG},
 {"parameters":{"operation":"executeQuery","query":"UPDATE n8n_fup_new SET status = 'skipped', skip_reason = $1 WHERE id = $2;","options":{"queryReplacement":"={{ $json.reason }},{{ $json.id }}"}},"name":"Marca pulado","type":"n8n-nodes-base.postgres","typeVersion":2.6,"position":[1600,150],"credentials":PG},
]
c=lambda a,b,i=0:(a,i,b)
edges=[("A cada 14 min",0,"Horário comercial"),("Horário comercial",0,"Pega próximo da fila"),("Pega próximo da fila",0,"Espera aleatória"),("Espera aleatória",0,"Conversa"),("Conversa",0,"Mensagens"),("Mensagens",0,"Ainda vale enviar?"),("Ainda vale enviar?",0,"OK?"),("OK?",0,"Envia follow-up"),("OK?",1,"Marca pulado"),("Envia follow-up",0,"Marca enviado"),("Envia follow-up",1,"Marca falha")]
conn={}
for a,i,b in edges:
  m=conn.setdefault(a,{"main":[]})["main"]
  while len(m)<=i: m.append([])
  m[i].append({"node":b,"type":"main","index":0})
json.dump({"name":"FUP caixa new - envio da fila (Claude)","nodes":nodes,"connections":conn,"settings":{"executionOrder":"v1"}},open("/tmp/claude-0/-home-user-AI-power/b77dcec1-6e84-532d-bedd-0890414df448/scratchpad/fupnew/wf_sender.json","w"),ensure_ascii=False)
print("ok",len(nodes))
