# n8n flow "[Vendas Soberana] E-mail das rotinas": webhook that sends an e-mail through the Zoho SMTP
# credential stored in n8n. Used by the routines when they run where SMTP is not reachable (cloud sessions):
# POST {para, assunto, texto, html, anexos:[{nome, tipo, base64}]} with header x-vs-key (same key as the IA webhook).
# usage: n8n_email_rotinas.py <webhook path> <x-vs-key> <smtp credential id or -> <from address> > flow.json
# With "-" the "Envia" node has no credential yet: open it in n8n and pick/create the SMTP credential.
import json,sys,uuid
U=lambda:str(uuid.uuid4())
path,key,cred,sender=sys.argv[1:5]
PREP=r'''
const out = [];
for (const item of $input.all()) {
  const h = item.json.headers || {}, b = item.json.body || {};
  if (h['x-vs-key'] !== %KEY%) throw new Error('chave inválida');
  if (!b.para || !b.assunto) throw new Error('faltam para/assunto');
  const binary = {};
  for (const [i, a] of (b.anexos || []).entries()) {
    binary['anexo' + i] = await this.helpers.prepareBinaryData(Buffer.from(a.base64, 'base64'), a.nome, a.tipo || 'application/octet-stream');
  }
  out.push({ json: { para: b.para, assunto: b.assunto, texto: b.texto || '', html: b.html || '', anexos: Object.keys(binary).join(',') }, binary });
}
return out;
'''.replace('%KEY%',json.dumps(key))
nodes=[
 {'id':U(),'name':'Webhook','type':'n8n-nodes-base.webhook','typeVersion':2,'position':[0,0],'webhookId':U(),
  'parameters':{'httpMethod':'POST','path':path,'responseMode':'responseNode','options':{'rawBody':False}}},
 {'id':U(),'name':'Prepara','type':'n8n-nodes-base.code','typeVersion':2,'position':[200,0],'parameters':{'jsCode':PREP}},
 {'id':U(),'name':'Envia','type':'n8n-nodes-base.emailSend','typeVersion':2.1,'position':[400,0],
  **({} if cred=='-' else {'credentials':{'smtp':{'id':cred,'name':'Zoho (rotinas)'}}}),
  'parameters':{'fromEmail':sender,'toEmail':'={{ $json.para }}','subject':'={{ $json.assunto }}','emailFormat':'both',
                'text':'={{ $json.texto }}','html':'={{ $json.html || $json.texto.replace(/\\n/g, "<br>") }}','options':{'attachments':'={{ $json.anexos }}','appendAttribution':False}}},
 {'id':U(),'name':'Responde','type':'n8n-nodes-base.respondToWebhook','typeVersion':1.1,'position':[600,0],
  'parameters':{'respondWith':'json','responseBody':'={{ JSON.stringify({ok: true}) }}','options':{}}},
]
conn={'Webhook':{'main':[[{'node':'Prepara','type':'main','index':0}]]},'Prepara':{'main':[[{'node':'Envia','type':'main','index':0}]]},
      'Envia':{'main':[[{'node':'Responde','type':'main','index':0}]]}}
print(json.dumps({'name':'[Vendas Soberana] E-mail das rotinas','nodes':nodes,'connections':conn,
                  'settings':{'executionOrder':'v1','timezone':'America/Sao_Paulo'}},ensure_ascii=False,indent=1))
