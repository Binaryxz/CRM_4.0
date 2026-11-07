# n8n flow "[Vendas Soberana] Agendar reunião (botão do negócio) -> Google Agenda + CRM".
# Called by the CRM workflow "Agendar reunião" (manual button on the deal, see wf_agendar.py).
# Creates the event on the deal owner's Google Calendar with a Meet link, invites the deal's contact,
# records a Reunião in the CRM linked to deal/contact/company, and moves deals still before
# "Apresentação" to it (that stage's CRM workflow creates the follow-up tasks, as in HubSpot).
#
# Google: one n8n credential per seller of type "Google Service Account API" (googleApi) with
# "Impersonate a User" = the seller's e-mail and scope https://www.googleapis.com/auth/calendar.events
# (domain-wide delegation in the Google Workspace admin). OAuth2 credentials ("Google Calendar OAuth2
# API", one per seller logged in) also work: pass type googleCalendarOAuth2Api in SELLERS.
#
# usage: n8n_agendar.py <webhook path> <x-vs-key> > flow.json
#   then import in n8n, pick the Google credential on each "Google: ..." node, activate.
import json,uuid,sys
U=lambda:str(uuid.uuid4())
CRM={'httpHeaderAuth':{'id':'2MVt5hxyupiHB41N','name':'Vendas Soberana API'}}
B='https://sales.app.runonflux.io/rest'
path,key=sys.argv[1],sys.argv[2]
# CRM "Responsável" option -> seller e-mail and n8n credential (type, id, name). Fill the ids after creating the credentials.
SELLERS={
 'GABRIEL_SANTOS':        {'email':'gsantos@binaryxz.com',      'cred':('googleApi','GOOGLE_GABRIEL','Google Agenda - Gabriel')},
 'ALINE_CRISTINA_VIEIRA': {'email':'aline.viera@binaryxz.com',  'cred':('googleApi','GOOGLE_ALINE','Google Agenda - Aline')},
}
DEFAULT='GABRIEL_SANTOS'  # deals with no owner (or an owner without a calendar) go to this calendar

PARSE=r'''
const b = $json.body || {};
const h = $json.headers || {};
if ((h['x-vs-key'] || b.key) !== '%KEY%') throw new Error('chave inválida');
const pad = n => String(n).padStart(2,'0');
// form: data (DATE, may come as ISO with time), horario "14:30" or "14h30" or "14", duracao in minutes
const day = String(b.data || '').slice(0,10);
if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) throw new Error('data inválida: ' + b.data);
const m = String(b.horario || '').match(/(\d{1,2})\s*[:hH]?\s*(\d{2})?/);
if (!m || +m[1] > 23) throw new Error('horário inválido: ' + b.horario);
const hh = pad(m[1]), mm = pad(m[2] || 0);
const dur = Math.max(15, Math.min(240, parseInt(b.duracao, 10) || 30));
// São Paulo has no daylight saving since 2019: fixed -03:00
const start = new Date(`${day}T${hh}:${mm}:00-03:00`);
const end = new Date(start.getTime() + dur * 60000);
return [{ json: { dealId: b.dealId, titulo: (b.titulo || '').trim(), obs: (b.observacoes || '').trim(),
  start: start.toISOString(), end: end.toISOString(), startLocal: `${day}T${hh}:${mm}:00`, dur } }];
'''.replace('%KEY%',key)

BUILD_EVENT=r'''
const d = $('Dados do formulário').first().json;
const deal = ($('CRM: negócio').first().json.data || {}).opportunity || {};
const person = ($json.data || {}).person || null;
const SELLERS = %SELLERS%;
const owner = SELLERS[deal.responsavel] ? deal.responsavel : '%DEFAULT%';
const email = person && person.emails ? (person.emails.primaryEmail || '') : '';
const contato = person ? [person.name && person.name.firstName, person.name && person.name.lastName].filter(Boolean).join(' ') : '';
const summary = d.titulo || ('Binary XZ | ' + (deal.name || 'Reunião').replace(/\s*-\s*\[BC\]\s*$/,''));
const description = [d.obs, contato ? 'Contato: ' + contato : '', 'Negócio no CRM: https://sales.app.runonflux.io/object/opportunity/' + deal.id].filter(Boolean).join('\n');
const event = { summary, description,
  start: { dateTime: d.start, timeZone: 'America/Sao_Paulo' }, end: { dateTime: d.end, timeZone: 'America/Sao_Paulo' },
  attendees: email ? [{ email }] : [],
  conferenceData: { createRequest: { requestId: $execution.id + '-' + Date.now(), conferenceSolutionKey: { type: 'hangoutsMeet' } } },
  reminders: { useDefault: true } };
return [{ json: { owner, ownerEmail: SELLERS[owner].email, event, deal, person, email, summary } }];
'''.replace('%SELLERS%',json.dumps({k:{'email':v['email']} for k,v in SELLERS.items()})).replace('%DEFAULT%',DEFAULT)

BUILD_MEETING=r'''
const b = $('Monta evento').first().json;
const ev = $json;
if (!ev || !ev.id) throw new Error('Google não criou o evento: ' + JSON.stringify(ev).slice(0,500));
const meet = ev.hangoutLink || ((ev.conferenceData || {}).entryPoints || []).filter(e => e.entryPointType === 'video').map(e => e.uri)[0] || '';
const d = $('Dados do formulário').first().json;
const ORDER = ['TARGET_OUTBOUND','MQL_INATIVO','LEAD','CONEXAO','MAPEAMENTO','AGENDAR_REUNIAO','APRESENTACAO'];
const meeting = { name: b.summary, dataHora: d.start, fim: d.end, local: meet || null, tipoLocal: meet ? 'VIDEO_CONFERENCE' : null, resultado: 'SCHEDULED',
  responsavel: b.owner, negocioId: b.deal.id, pessoaId: b.person ? b.person.id : null,
  empresaId: b.deal.companyId || (b.person && b.person.companyId) || null,
  linkReuniao: meet ? { primaryLinkUrl: meet, primaryLinkLabel: 'Entrar na reunião' } : null,
  notasInternas: 'Google Agenda: ' + ev.id + ' (' + b.ownerEmail + ')' + (ev.htmlLink ? '\n' + ev.htmlLink : '') + (d.obs ? '\n' + d.obs : '') +
    (b.email ? '' : '\nContato sem e-mail no CRM: convite não enviado ao cliente.') };
const advance = ORDER.indexOf(b.deal.stage) >= 0 && ORDER.indexOf(b.deal.stage) < ORDER.indexOf('APRESENTACAO');
return [{ json: { meeting, advance, meet, eventId: ev.id } }];
'''

def http(name,method,url,pos,body=None,cred=CRM,auth='genericCredentialType',extra=None):
    p={'method':method,'url':url,'authentication':auth,'options':{'timeout':60000}}
    if auth=='genericCredentialType': p['genericAuthType']='httpHeaderAuth'
    if body: p.update({'sendBody':True,'specifyBody':'json','jsonBody':body})
    if extra: p.update(extra)
    return {'id':U(),'name':name,'type':'n8n-nodes-base.httpRequest','typeVersion':4.2,'position':pos,'credentials':cred,
            'retryOnFail':True,'maxTries':3,'waitBetweenTries':3000,'parameters':p}
def code(name,js,pos): return {'id':U(),'name':name,'type':'n8n-nodes-base.code','typeVersion':2,'position':pos,'parameters':{'jsCode':js}}
def iff(name,expr,pos): return {'id':U(),'name':name,'type':'n8n-nodes-base.if','typeVersion':2,'position':pos,'parameters':{'conditions':{'options':{'caseSensitive':True,'leftValue':'','typeValidation':'loose','version':2},
    'combinator':'and','conditions':[{'id':U(),'leftValue':expr,'rightValue':'','operator':{'type':'boolean','operation':'true','singleValue':True}}]},'options':{}}}

GCAL='https://www.googleapis.com/calendar/v3/calendars/primary/events?conferenceDataVersion=1&sendUpdates=all'
owners=list(SELLERS)
switch={'id':U(),'name':'Agenda do responsável','type':'n8n-nodes-base.switch','typeVersion':3.2,'position':[1000,0],
  'parameters':{'rules':{'values':[{'conditions':{'options':{'caseSensitive':True,'leftValue':'','typeValidation':'strict','version':2},'combinator':'and',
     'conditions':[{'id':U(),'leftValue':'={{ $json.owner }}','rightValue':o,'operator':{'type':'string','operation':'equals'}}]},
     'renameOutput':True,'outputKey':o} for o in owners]},'options':{}}}
nodes=[
 {'id':U(),'name':'Botão do CRM','type':'n8n-nodes-base.webhook','typeVersion':2,'position':[0,0],'webhookId':U(),
  'parameters':{'httpMethod':'POST','path':path,'responseMode':'lastNode','options':{}}},
 code('Dados do formulário',PARSE,[200,0]),
 http('CRM: negócio','GET',"={{ '"+B+"/opportunities/' + $json.dealId }}",[400,0]),
 http('CRM: contato','GET',"={{ '"+B+"/people/' + (($json.data||{}).opportunity||{}).pointOfContactId }}",[600,0]),
 code('Monta evento',BUILD_EVENT,[800,0]),
 switch,
]
for i,o in enumerate(owners):
    t,cid,cname=SELLERS[o]['cred']
    nodes.append(http('Google: '+cname,'POST',GCAL,[1200,-150+150*i],'={{ JSON.stringify($json.event) }}',
                      {t:{'id':cid,'name':cname}},'predefinedCredentialType',{'nodeCredentialType':t}))
nodes+=[
 code('Monta reunião',BUILD_MEETING,[1400,0]),
 http('CRM: cria reunião','POST',B+'/reunioes',[1600,0],"={{ JSON.stringify($json.meeting) }}"),
 iff('Avança negócio?',"={{ $('Monta reunião').first().json.advance === true }}",[1800,0]),
 http('CRM: negócio → Apresentação','PATCH',"={{ '"+B+"/opportunities/' + $('Monta evento').first().json.deal.id }}",[2000,-100],"={{ JSON.stringify({stage:'APRESENTACAO'}) }}"),
 code('Resposta',"const r=$('Monta reunião').first().json; return [{json:{ok:true, meet:r.meet, eventId:r.eventId}}];",[2200,0]),
]
# the CRM: contato node must not stop the flow when the deal has no contact
for n in nodes:
    if n['name']=='CRM: contato': n['onError']='continueRegularOutput'
c=lambda a,b,i=0:(a,i,b)
links=[c('Botão do CRM','Dados do formulário'),c('Dados do formulário','CRM: negócio'),c('CRM: negócio','CRM: contato'),
       c('CRM: contato','Monta evento'),c('Monta evento','Agenda do responsável')]
links+=[c('Agenda do responsável','Google: '+SELLERS[o]['cred'][2],i) for i,o in enumerate(owners)]
links+=[c('Google: '+SELLERS[o]['cred'][2],'Monta reunião') for o in owners]
links+=[c('Monta reunião','CRM: cria reunião'),c('CRM: cria reunião','Avança negócio?'),c('Avança negócio?','CRM: negócio → Apresentação'),
        c('Avança negócio?','Resposta',1),c('CRM: negócio → Apresentação','Resposta')]
conn={}
for a,i,b in links:
    m=conn.setdefault(a,{'main':[]})['main']
    while len(m)<=i: m.append([])
    m[i].append({'node':b,'type':'main','index':0})
print(json.dumps({'name':'[Vendas Soberana] Agendar reunião (botão do negócio) → Google Agenda + CRM','nodes':nodes,'connections':conn,
                  'settings':{'executionOrder':'v1','timezone':'America/Sao_Paulo'}},ensure_ascii=False,indent=1))
