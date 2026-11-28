# n8n flows for the call bot (Vexa + copiloto, deploy/vexa):
#  agenda  "[Vendas Soberana] Bot da call: agenda o Vexa nas reuniões" — every 5 min, CRM Reuniões with a
#          Google Meet link starting in the next 40 min (from the "Agendar reunião" button, Cal.com or the
#          HubSpot mirror) are planned in Vexa via the copiloto (auto-join ~60 s before start); the Reunião
#          gets "Vexa: agendado" in Notas internas so it is sent once.
#  resumo  "[Vendas Soberana] Bot da call: resumo no CRM" — the copiloto posts the transcript when a call
#          ends; DeepSeek writes the summary; the Reunião gets it in Descrição and the full transcript
#          (and the questions the bot answered) as a Note linked to the Reunião, the deal and the contact.
# usage: n8n_vexa.py agenda <copiloto api token> > agenda.json
#        n8n_vexa.py resumo <webhook path> <x-vs-key> > resumo.json
import json,os,uuid,sys
U=lambda:str(uuid.uuid4())
CRM={'httpHeaderAuth':{'id':'2MVt5hxyupiHB41N','name':'Vendas Soberana API'}}
DEEPSEEK={'deepSeekApi':{'id':'GbWJw5k4022zpqkv','name':'DeepSeek account'}}
B='https://sales.app.runonflux.io/rest'
COPILOTO='http://vexa_copiloto:3000/copiloto/api/agendar'

def http(name,method,url,pos,body=None,cred=CRM,extra=None,auth=None):
    p={'method':method,'url':url,'options':{'timeout':60000}}
    if cred is CRM: p.update({'authentication':'genericCredentialType','genericAuthType':'httpHeaderAuth'})
    elif auth: p.update({'authentication':'predefinedCredentialType','nodeCredentialType':auth})
    if body: p.update({'sendBody':True,'specifyBody':'json','jsonBody':body})
    if extra: p.update(extra)
    n={'id':U(),'name':name,'type':'n8n-nodes-base.httpRequest','typeVersion':4.2,'position':pos,'retryOnFail':True,'maxTries':3,'waitBetweenTries':3000,'parameters':p}
    if cred: n['credentials']=cred
    return n
def code(name,js,pos,mode=None):
    p={'jsCode':js}
    if mode: p['mode']=mode
    return {'id':U(),'name':name,'type':'n8n-nodes-base.code','typeVersion':2,'position':pos,'parameters':p}
def connect(links):
    conn={}
    for a,i,b in links:
        m=conn.setdefault(a,{'main':[]})['main']
        while len(m)<=i: m.append([])
        m[i].append({'node':b,'type':'main','index':0})
    return conn
c=lambda a,b,i=0:(a,i,b)

def agenda(token):
    PICK=r'''
const rows = (($json.data || {}).reunioes) || [];
return rows.filter(r => !/Vexa: agendado/.test(r.notasInternas || '') && /^https:\/\/meet\.google\.com\//.test(r.local || ''))
  .map(r => ({ json: { id: r.id, meetingUrl: r.local.split('?')[0], scheduledAt: r.dataHora, title: r.name, notas: r.notasInternas || '' } }));
'''
    since="new Date(Date.now()-5*60000).toISOString()"; until="new Date(Date.now()+40*60000).toISOString()"
    url=("={{ '"+B+"/reunioes?limit=50&filter=' + encodeURIComponent('dataHora[gte]:\"' + "+since+" + '\",dataHora[lte]:\"' + "+until+
         " + '\",local[like]:\"%meet.google.com%\",resultado[neq]:CANCELED') }}")
    nodes=[
     {'id':U(),'name':'A cada 5 min','type':'n8n-nodes-base.scheduleTrigger','typeVersion':1.2,'position':[0,0],
      'parameters':{'rule':{'interval':[{'field':'minutes','minutesInterval':5}]}}},
     http('CRM: reuniões que vão começar','GET',url,[200,0]),
     code('Ainda sem bot',PICK,[400,0]),
     http('Copiloto: agenda o bot','POST',COPILOTO,[600,0],
          "={{ JSON.stringify({meetingUrl:$json.meetingUrl, scheduledAt:$json.scheduledAt, title:$json.title}) }}",cred=None,
          extra={'sendHeaders':True,'headerParameters':{'parameters':[{'name':'x-vs-key','value':token}]}}),
     http('CRM: marca Vexa agendado','PATCH',"={{ '"+B+"/reunioes/' + $('Ainda sem bot').item.json.id }}",[800,0],
          "={{ JSON.stringify({notasInternas: ($('Ainda sem bot').item.json.notas ? $('Ainda sem bot').item.json.notas + '\\n' : '') + 'Vexa: agendado ' + new Date().toISOString()}) }}"),
    ]
    # every Google Calendar event of the accounts connected in the CRM (Configurações > Contas), so the bot also
    # joins meetings booked outside the CRM; the copiloto keys by Meet code, so an event that is also a Reunião
    # is sent once
    CAL=r'''
const rows = (($json.data || {}).calendarEvents) || [];
const link = e => [((e.conferenceLink || {}).primaryLinkUrl) || '', e.location || '', e.description || '']
  .map(x => (String(x).match(/https:\/\/meet\.google\.com\/[a-z0-9-]+/i) || [])[0]).find(Boolean);
return rows.filter(e => !e.isCanceled && link(e))
  .map(e => ({ json: { meetingUrl: link(e), scheduledAt: e.startsAt, title: e.title || 'Reunião (agenda)' } }));
'''
    cal_url=("={{ '"+B+"/calendarEvents?limit=100&filter=' + encodeURIComponent('startsAt[gte]:\"' + "+since+" + '\",startsAt[lte]:\"' + "+until+" + '\"') }}")
    nodes+=[
     http('CRM: eventos da agenda Google','GET',cal_url,[200,200]),
     code('Eventos com Meet',CAL,[400,200]),
     http('Copiloto: agenda o bot (agenda Google)','POST',COPILOTO,[600,200],
          "={{ JSON.stringify({meetingUrl:$json.meetingUrl, scheduledAt:$json.scheduledAt, title:$json.title}) }}",cred=None,
          extra={'sendHeaders':True,'headerParameters':{'parameters':[{'name':'x-vs-key','value':token}]}}),
    ]
    # secret iCal address of each Google Calendar listed in the CRM object "Agendas do Felipe" (no Google Cloud app):
    # every event with a Meet link starting in the next 40 min, recurring ones included
    ICS=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'ical_meet.js')).read().replace('if (typeof module','// if (typeof module')
    ICS+=r'''
const seen = new Set(), out = [];
for (const item of $input.all()) for (const e of parseIcs(item.json.data, Date.now())) {
  if (seen.has(e.meetingUrl + e.scheduledAt)) continue; seen.add(e.meetingUrl + e.scheduledAt); out.push({ json: e });
}
return out;
'''
    nodes+=[
     http('CRM: agendas do Felipe','GET',B+"/agendasFelipe?limit=50&filter=ativo%5Beq%5D%3Atrue",[200,400]),
     code('Uma por agenda',r"return ((($json.data || {}).agendasFelipe) || []).filter(a => /^https:\/\//.test(a.linkIcal || '')).map(a => ({ json: { url: a.linkIcal.trim(), dono: a.name } }));",[400,400]),
     http('Google Agenda (iCal)','GET','={{ $json.url }}',[600,400],cred=None,extra={'options':{'timeout':60000,'response':{'response':{'responseFormat':'text'}}}}),
     code('Eventos do iCal com Meet',ICS,[800,400]),
     http('Copiloto: agenda o bot (iCal)','POST',COPILOTO,[1000,400],
          "={{ JSON.stringify({meetingUrl:$json.meetingUrl, scheduledAt:$json.scheduledAt, title:$json.title}) }}",cred=None,
          extra={'sendHeaders':True,'headerParameters':{'parameters':[{'name':'x-vs-key','value':token}]}}),
    ]
    nodes[-3]['onError']='continueRegularOutput'
    links=[c('A cada 5 min','CRM: reuniões que vão começar'),c('CRM: reuniões que vão começar','Ainda sem bot'),
           c('Ainda sem bot','Copiloto: agenda o bot'),c('Copiloto: agenda o bot','CRM: marca Vexa agendado'),
           c('A cada 5 min','CRM: eventos da agenda Google'),c('CRM: eventos da agenda Google','Eventos com Meet'),
           c('Eventos com Meet','Copiloto: agenda o bot (agenda Google)'),
           c('A cada 5 min','CRM: agendas do Felipe'),c('CRM: agendas do Felipe','Uma por agenda'),c('Uma por agenda','Google Agenda (iCal)'),
           c('Google Agenda (iCal)','Eventos do iCal com Meet'),c('Eventos do iCal com Meet','Copiloto: agenda o bot (iCal)')]
    return {'name':'[Vendas Soberana] Bot da call: agenda o Vexa nas reuniões','nodes':nodes,'connections':connect(links),
            'settings':{'executionOrder':'v1','timezone':'America/Sao_Paulo'}}

def resumo(path,key):
    PARSE=r'''
const b = $json.body || {}; const h = $json.headers || {};
if (h['x-vs-key'] !== '%KEY%') throw new Error('chave inválida');
const segs = b.segments || [];
// consecutive segments of the same speaker become one paragraph
const lines = [];
for (const s of segs) {
  const who = s.speaker || 'Participante';
  if (lines.length && lines[lines.length-1].who === who) lines[lines.length-1].text += ' ' + s.text;
  else lines.push({ who, text: s.text, start: s.start });
}
const mmss = t => { t = Math.max(0, Math.round(+t || 0)); return String(Math.floor(t/60)).padStart(2,'0') + ':' + String(t%60).padStart(2,'0'); };
const transcript = lines.map(l => `[${mmss(l.start)}] ${l.who}: ${l.text}`).join('\n');
const qa = (b.qa || []).filter(q => q.answer).map(q => `- **${q.who || 'Participante'}** (${q.origin}): ${q.question}\n  - Bot: ${q.answer}${q.inBase === false ? ' _(fora da base)_' : ''}`).join('\n');
return [{ json: { nativeId: b.nativeId, meetingUrl: b.meetingUrl || ('https://meet.google.com/' + b.nativeId), transcript, qa, falas: segs.length,
  recordingUrl: b.recordingUrl || null, language: b.language || null } }];
'''.replace('%KEY%',key)
    PROMPT=r'''
const d = $('Dados da call').first().json;
const r = ((($json.data || {}).reunioes) || [])[0] || null;
const text = d.transcript.length > 180000 ? d.transcript.slice(0, 180000) + '\n[transcrição cortada]' : d.transcript;
return [{ json: { reuniao: r, body: { model: 'deepseek-chat', temperature: 0.2, response_format: { type: 'json_object' }, messages: [
  { role: 'system', content: 'Você resume reuniões de vendas da Binary XZ (desenvolvimento de software). A transcrição pode estar em qualquer idioma; escreva o resumo sempre em português do Brasil, objetivo. ' +
    'Use só o que foi dito na transcrição; não invente valores, prazos ou nomes. Responda em JSON: ' +
    '{"resumo": "3 a 6 frases", "necessidades": ["..."], "objecoes": ["..."], "proximos_passos": ["quem faz o quê e quando"], ' +
    '"valores_citados": ["..."], "temperatura": "quente|morno|frio", "motivo_temperatura": "1 frase"}' },
  { role: 'user', content: 'Reunião: ' + (r ? r.name : d.nativeId) + '\n\nTranscrição:\n' + (text || '(vazia)') } ] } } }];
'''
    BUILD=r'''
const d = $('Dados da call').first().json;
const p = $('Monta pedido à IA').first().json;
const r = p.reuniao;
let ia = {}; try { ia = JSON.parse((($json.choices || [])[0] || {}).message.content || '{}'); } catch (e) { ia = { resumo: 'Não foi possível gerar o resumo: ' + e.message }; }
const list = (t, a) => (a && a.length) ? `\n**${t}**\n` + a.map(x => '- ' + x).join('\n') + '\n' : '';
const resumoMd = `## Resumo da call (IA)\n${ia.resumo || ''}\n` + list('Necessidades', ia.necessidades) + list('Objeções', ia.objecoes) +
  list('Próximos passos', ia.proximos_passos) + list('Valores citados', ia.valores_citados) +
  (ia.temperatura ? `\n**Temperatura:** ${ia.temperatura}${ia.motivo_temperatura ? ' — ' + ia.motivo_temperatura : ''}\n` : '');
const old = r && r.descricao && r.descricao.markdown ? r.descricao.markdown + '\n\n' : '';
const LANG = { pt: 'português', en: 'inglês', es: 'espanhol', fr: 'francês', de: 'alemão', it: 'italiano', zh: 'chinês', ja: 'japonês' };
const nota = `# Transcrição da call\n${d.meetingUrl}\n` + (d.language ? `Idioma: ${LANG[d.language] || d.language}\n` : '') +
  (d.recordingUrl ? `Gravação: ${d.recordingUrl}\n` : '') + '\n' + (d.qa ? `## Perguntas respondidas pelo bot\n${d.qa}\n\n` : '') + `## Transcrição\n${d.transcript || '(vazia)'}`;
return [{ json: { reuniaoId: r ? r.id : null, negocioId: r ? r.negocioId : null, pessoaId: r ? r.pessoaId : null, title: 'Transcrição — ' + (r ? r.name : d.nativeId),
  descricao: { markdown: old + resumoMd, blocknote: null },
  reuniaoPatch: Object.assign({ descricao: { markdown: old + resumoMd, blocknote: null } },
    d.recordingUrl ? { gravacao: { primaryLinkUrl: d.recordingUrl, primaryLinkLabel: 'Ouvir gravação', secondaryLinks: [] } } : {}),
  noteBody: { title: 'Transcrição — ' + (r ? r.name : d.nativeId), bodyV2: { markdown: nota, blocknote: null } } } }];
'''
    TARGETS=r'''
const b = $('Monta resumo').first().json; const noteId = (($json.data || {}).createNote || {}).id;
const t = [];
if (b.reuniaoId) t.push({ noteId, targetReuniaoId: b.reuniaoId });
if (b.negocioId) t.push({ noteId, targetOpportunityId: b.negocioId });
if (b.pessoaId) t.push({ noteId, targetPersonId: b.pessoaId });
return t.map(x => ({ json: x }));
'''
    find="={{ '"+B+"/reunioes?limit=1&order_by=dataHora[DescNullsLast]&filter=' + encodeURIComponent('local[like]:\"%' + $json.nativeId + '%\"') }}"
    nodes=[
     {'id':U(),'name':'Copiloto: call terminou','type':'n8n-nodes-base.webhook','typeVersion':2,'position':[0,0],'webhookId':U(),
      'parameters':{'httpMethod':'POST','path':path,'responseMode':'onReceived','options':{}}},
     code('Dados da call',PARSE,[200,0]),
     http('CRM: acha reunião','GET',find,[400,0]),
     code('Monta pedido à IA',PROMPT,[600,0]),
     http('DeepSeek: resumo','POST','https://api.deepseek.com/chat/completions',[800,0],'={{ JSON.stringify($json.body) }}',
          cred=DEEPSEEK,auth='deepSeekApi',extra={'options':{'timeout':180000}}),
     code('Monta resumo',BUILD,[1000,0]),
     {'id':U(),'name':'Achou a reunião?','type':'n8n-nodes-base.if','typeVersion':2,'position':[1200,0],'parameters':{'conditions':{
       'options':{'caseSensitive':True,'leftValue':'','typeValidation':'loose','version':2},'combinator':'and',
       'conditions':[{'id':U(),'leftValue':'={{ $json.reuniaoId }}','rightValue':'','operator':{'type':'string','operation':'notEmpty','singleValue':True}}]},'options':{}}},
     http('CRM: resumo na reunião','PATCH',"={{ '"+B+"/reunioes/' + $json.reuniaoId }}",[1400,-100],"={{ JSON.stringify($json.reuniaoPatch) }}"),
     http('CRM: nota com transcrição','POST',B+'/notes',[1600,0],
          "={{ JSON.stringify($('Monta resumo').first().json.noteBody) }}"),
     code('Vínculos da nota',TARGETS,[1800,0]),
     http('CRM: liga nota','POST',B+'/noteTargets',[2000,0],'={{ JSON.stringify($json) }}'),
    ]
    links=[c('Copiloto: call terminou','Dados da call'),c('Dados da call','CRM: acha reunião'),c('CRM: acha reunião','Monta pedido à IA'),
           c('Monta pedido à IA','DeepSeek: resumo'),c('DeepSeek: resumo','Monta resumo'),c('Monta resumo','Achou a reunião?'),
           c('Achou a reunião?','CRM: resumo na reunião'),c('Achou a reunião?','CRM: nota com transcrição',1),
           c('CRM: resumo na reunião','CRM: nota com transcrição'),c('CRM: nota com transcrição','Vínculos da nota'),c('Vínculos da nota','CRM: liga nota')]
    return {'name':'[Vendas Soberana] Bot da call: resumo no CRM','nodes':nodes,'connections':connect(links),
            'settings':{'executionOrder':'v1','timezone':'America/Sao_Paulo'}}

if __name__=='__main__':
    kind=sys.argv[1]
    flow=agenda(sys.argv[2]) if kind=='agenda' else resumo(sys.argv[2],sys.argv[3])
    print(json.dumps(flow,ensure_ascii=False,indent=1))
