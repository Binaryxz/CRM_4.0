# n8n flow "[Vendas Soberana] Agendar reunião (botão do negócio) → Cal.com + CRM".
# Called by the CRM workflow "Agendar reunião" (button on the deal, see wf_agendar.py), whose form sends:
# agenda (CRM "Responsável" option of the seller whose calendar to use), data, horario (option like
# H14_30 or "14:30"), titulo ("Binary XZ | …") and observacoes.
#
# Google, without Google Cloud: Cal.com (cloud) is the gateway. Each seller signs in to cal.com with
# their Google account, connects Google Calendar + Google Meet and creates one event type (slug in
# SELLERS). This flow checks the free slots of that day, books through Cal.com's public booking API
# (POST /v2/bookings, by username + slug — no API key) and answers the CRM with a ready-to-send message
# (date, time, Meet link) that the CRM form shows for copy-and-paste; the same text goes to a Note on the
# deal. Cal.com creates the Google event with Meet and e-mails the contact; its webhook hits
# "[Vendas Soberana] Agendamento Cal.com → CRM", which records the Reunião on the deal (metadata.dealId),
# moves it to Apresentação and sends Felipe to the call. A busy time is not booked: the answer lists the
# free times of that day instead.
#
# usage: n8n_agendar.py <webhook path> <x-vs-key> > flow.json
import json,uuid,sys
U=lambda:str(uuid.uuid4())
CRM={'httpHeaderAuth':{'id':'2MVt5hxyupiHB41N','name':'Vendas Soberana API'}}
B='https://sales.app.runonflux.io/rest'
path,key=sys.argv[1],sys.argv[2]
sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from agenda_config import SELLERS,DEFAULT

PARSE=r'''
let b = $json.body || {};
if (typeof b === 'string') { try { b = JSON.parse(b); } catch (e) { b = {}; } }
const h = $json.headers || {};
if ((h['x-vs-key'] || b.key) !== '%KEY%') throw new Error('chave inválida');
const pad = n => String(n).padStart(2,'0');
const day = String(b.data || '').slice(0,10);
// horario: select option "H14_30" or typed "14:30" / "14h30" / "14"
const m = String(b.horario || '').match(/(\d{1,2})\D*(\d{2})?/);
const bad = !/^\d{4}-\d{2}-\d{2}$/.test(day) ? 'Escolha a data da reunião.' : (!m || +m[1] > 23) ? 'Escolha o horário da reunião.' : '';
const hh = m ? pad(m[1]) : '00', mm = m ? pad(m[2] || 0) : '00';
// São Paulo has no daylight saving since 2019: fixed -03:00
const start = bad ? null : new Date(`${day}T${hh}:${mm}:00-03:00`).toISOString();
const formEmail = String(b.email || '').trim().toLowerCase();
const guests = String(b.participantes || '').split(/[\s,;]+/).map(x => x.trim().toLowerCase()).filter(x => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(x));
return [{ json: { dealId: b.dealId, agenda: String(b.agenda || ''), titulo: String(b.titulo || '').trim(), obs: String(b.observacoes || '').trim(),
  notasInternas: String(b.notasInternas || '').trim(), guests,
  formEmail: /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(formEmail) ? formEmail : '',
  day, hhmm: `${hh}:${mm}`, start, bad } }];
'''.replace('%KEY%',key)

PREPARE=r'''
const d = $('Dados do formulário').first().json;
const deal = ($('CRM: negócio').first().json.data || {}).opportunity || {};
const person = ($json.data || {}).person || null;
const SELLERS = %SELLERS%;
const ok = k => SELLERS[k] && SELLERS[k].calUser;
// calendar: the one picked in the form, else the deal owner, else the default; sellers without Cal.com fall back
const wanted = d.agenda || deal.responsavel || '%DEFAULT%';
const owner = ok(wanted) ? wanted : '%DEFAULT%';
const aviso = owner !== wanted && SELLERS[wanted] ? `A agenda de ${SELLERS[wanted].name} ainda não está no Cal.com; usei a de ${SELLERS[owner].name}.` : '';
const contactEmail = person && person.emails ? (person.emails.primaryEmail || '') : '';
// e-mail typed in the form wins (deal without contact, or contact without e-mail)
const email = d.formEmail || contactEmail;
const nome = person ? [person.name && person.name.firstName, person.name && person.name.lastName].filter(Boolean).join(' ').replace(/\s*-\s*\[BC\]\s*$/,'') : '';
const base = (deal.name || 'Reunião').replace(/\s*-\s*\[BC\]\s*$/,'');
// title: "Binary XZ | …"; the form starts with "Binary XZ | " and an untouched default gets the contact name
const t = d.titulo.replace(/\s+/g,' ').trim().replace(/^binary\s*xz\s*\|\s*/i, 'Binary XZ | ').trim();
const titulo = (!t || /^binary xz\s*\|?$/i.test(t)) ? `Binary XZ | ${nome || base}` : (/^binary xz/i.test(t) ? t : `Binary XZ | ${t}`);
const erro = d.bad || (!email ? 'Falta o e-mail do cliente: preencha "E-mail do cliente" no formulário (o negócio não tem contato com e-mail).' : '');
// contact to fix in the CRM: create one for a deal without contact, or fill the e-mail of a contact without it
const contato = !d.formEmail ? null : (!person ? 'criar' : (!contactEmail ? 'email' : null));
return [{ json: { erro, aviso, owner, user: SELLERS[owner].calUser, slug: SELLERS[owner].slug, sellerName: SELLERS[owner].name,
  email, nome: nome || base, titulo, contato, deal: { id: deal.id, name: deal.name }, personId: person ? person.id : null } }];
'''.replace('%SELLERS%',json.dumps(SELLERS)).replace('%DEFAULT%',DEFAULT)

CHECK=r'''
const p = $('Prepara').first().json;
const d = $('Dados do formulário').first().json;
const all = $json.data || {};
const hm = s => new Date(new Date(s).getTime() - 3 * 3600e3).toISOString().slice(11,16);
const slots = (all[d.day] || []).map(s => s.start);
const free = slots.map(hm);
// next days with free times (shown when the chosen day is full)
const next = Object.keys(all).filter(k => k > d.day && (all[k] || []).length).sort().slice(0, 3)
  .map(k => `${k.slice(8,10)}/${k.slice(5,7)}: ${all[k].map(x => hm(x.start)).join(', ')}`);
const disponivel = !p.erro && slots.some(s => new Date(s).getTime() === new Date(d.start).getTime());
return [{ json: { disponivel, free, next } }];
'''

BOOKING=r'''
const p = $('Prepara').first().json;
const d = $('Dados do formulário').first().json;
const booking = { start: d.start, username: p.user, eventTypeSlug: p.slug,
  attendee: { name: p.nome || p.email, email: p.email, timeZone: 'America/Sao_Paulo', language: 'pt' },
  metadata: { dealId: String(p.deal.id), origem: 'crm-botao', titulo: p.titulo } };
if (d.obs) booking.bookingFieldsResponses = { notes: d.obs };
if (d.guests.length) booking.guests = d.guests;
return [{ json: { booking } }];
'''

CONTACT=r'''
const p = $('Prepara').first().json;
const parts = (p.nome || '').split(' ');
if (p.contato === 'criar') return [{ json: { method: 'POST', url: '%B%/people',
  body: { name: { firstName: parts[0] || p.email, lastName: parts.slice(1).join(' ') }, emails: { primaryEmail: p.email } } } }];
return [{ json: { method: 'PATCH', url: '%B%/people/' + p.personId, body: { emails: { primaryEmail: p.email } } } }];
'''.replace('%B%',B)

MESSAGE=r'''
const p = $('Prepara').first().json;
const d = $('Dados do formulário').first().json;
const bk = ($('Cal.com: agenda').first().json.data) || {};
const r = ((($json.data || {}).reunioes) || [])[0] || {};
const meet = (/meet\.google\.com/.test(r.local || '') && r.local) || bk.meetingUrl || (/^https?:/.test(bk.location || '') ? bk.location : '') || (bk.uid ? `https://cal.com/booking/${bk.uid}` : '');
const DIAS = ['domingo','segunda-feira','terça-feira','quarta-feira','quinta-feira','sexta-feira','sábado'];
const dt = new Date(`${d.day}T12:00:00-03:00`);
const quando = `${DIAS[dt.getUTCDay()]}, ${d.day.slice(8,10)}/${d.day.slice(5,7)} às ${d.hhmm}`;
const primeiro = (p.nome || '').split(' ')[0];
const mensagem = [
  `Olá${primeiro ? ', ' + primeiro : ''}! Tudo certo 😊`,
  `Nossa reunião está agendada para ${quando} (horário de Brasília).`,
  meet ? `Link da reunião: ${meet}` : '',
  `O convite também foi enviado para ${p.email}. Até lá!`,
].filter(Boolean).join('\n');
return [{ json: { ok: true, mensagem: (p.aviso ? p.aviso + '\n\n' : '') + mensagem, meet, bookingUid: bk.uid || null,
  nota: { title: 'Convite da reunião — ' + quando, bodyV2: { markdown: `${p.titulo}\n\n${mensagem}` + (d.notasInternas ? `\n\n**Notas internas:**\n${d.notasInternas}` : ''), blocknote: null } } } }];
'''

BUSY=r'''
const p = $('Prepara').first().json;
const d = $('Dados do formulário').first().json;
const c = $('Confere horário').first().json;
const dia = d.day ? `${d.day.slice(8,10)}/${d.day.slice(5,7)}` : '';
const livres = c.free.length ? `Horários livres de ${p.sellerName} em ${dia}: ${c.free.join(', ')}.`
  : `${p.sellerName} não tem horários livres em ${dia}.` + (c.next.length ? ` Próximos horários livres: ${c.next.join(' · ')}.` : '');
const mensagem = p.erro || `⚠️ ${d.hhmm} não está livre na agenda. ${livres} Clique em Agendar reunião de novo e escolha um desses horários.`;
return [{ json: { ok: false, mensagem } }];
'''

def http(name,method,url,pos,body=None,cred=CRM,extra=None,headers=None,onerror=None):
    p={'method':method,'url':url,'options':{'timeout':60000}}
    if cred: p.update({'authentication':'genericCredentialType','genericAuthType':'httpHeaderAuth'})
    if body: p.update({'sendBody':True,'specifyBody':'json','jsonBody':body})
    if headers: p.update({'sendHeaders':True,'headerParameters':{'parameters':[{'name':k,'value':v} for k,v in headers.items()]}})
    if extra: p.update(extra)
    n={'id':U(),'name':name,'type':'n8n-nodes-base.httpRequest','typeVersion':4.2,'position':pos,'retryOnFail':True,'maxTries':2,'waitBetweenTries':2000,'parameters':p}
    if cred: n['credentials']=cred
    if onerror: n['onError']=onerror
    return n
def code(name,js,pos): return {'id':U(),'name':name,'type':'n8n-nodes-base.code','typeVersion':2,'position':pos,'parameters':{'jsCode':js}}
def iff(name,expr,pos): return {'id':U(),'name':name,'type':'n8n-nodes-base.if','typeVersion':2,'position':pos,'parameters':{'conditions':{'options':{'caseSensitive':True,'leftValue':'','typeValidation':'loose','version':2},
    'combinator':'and','conditions':[{'id':U(),'leftValue':expr,'rightValue':'','operator':{'type':'boolean','operation':'true','singleValue':True}}]},'options':{}}}
def respond(name,pos): return {'id':U(),'name':name,'type':'n8n-nodes-base.respondToWebhook','typeVersion':1.1,'position':pos,
    'parameters':{'respondWith':'json','responseBody':'={{ JSON.stringify({ok:$json.ok, mensagem:$json.mensagem, meet:$json.meet || null}) }}',
                  'options':{'responseHeaders':{'entries':[{'name':'Access-Control-Allow-Origin','value':'*'}]}}}}
SLOTS=("={{ 'https://api.cal.com/v2/slots?username=' + $json.user + '&eventTypeSlug=' + $json.slug + '&start=' + $('Dados do formulário').first().json.day"
       " + '&end=' + new Date(new Date($('Dados do formulário').first().json.day + 'T12:00:00Z').getTime() + 14 * 864e5).toISOString().slice(0,10) + '&timeZone=America/Sao_Paulo' }}")
nodes=[
 {'id':U(),'name':'Botão do CRM','type':'n8n-nodes-base.webhook','typeVersion':2,'position':[0,0],'webhookId':U(),
  'parameters':{'httpMethod':'POST','path':path,'responseMode':'responseNode','options':{}}},
 code('Dados do formulário',PARSE,[200,0]),
 http('CRM: negócio','GET',"={{ '"+B+"/opportunities/' + $json.dealId }}",[400,0]),
 http('CRM: contato','GET',"={{ '"+B+"/people/' + ((($json.data||{}).opportunity||{}).pointOfContactId || '00000000-0000-0000-0000-000000000000') }}",[600,0],onerror='continueRegularOutput'),
 code('Prepara',PREPARE,[800,0]),
 http('Cal.com: horários livres','GET',SLOTS,[1000,0],cred=None,headers={'cal-api-version':'2024-09-04'},onerror='continueRegularOutput'),
 code('Confere horário',CHECK,[1200,0]),
 iff('Horário livre?',"={{ $json.disponivel === true }}",[1400,0]),
 code('Monta agendamento',BOOKING,[1600,-100]),
 http('Cal.com: agenda','POST','https://api.cal.com/v2/bookings',[1800,-100],'={{ JSON.stringify($json.booking) }}',cred=None,headers={'cal-api-version':'2024-08-13'}),
 {'id':U(),'name':'Espera o Meet','type':'n8n-nodes-base.wait','typeVersion':1.1,'position':[2000,-100],'webhookId':U(),'parameters':{'amount':8}},
 http('CRM: reunião criada','GET',"={{ '"+B+"/reunioes?limit=1&filter=' + encodeURIComponent('notasInternas[like]:\"%' + ($('Cal.com: agenda').first().json.data||{}).uid + '%\"') }}",[2200,-100],onerror='continueRegularOutput'),
 code('Mensagem',MESSAGE,[2400,-100]),
 respond('Responde ao CRM',[2600,-200]),
 http('CRM: nota do convite','POST',B+'/notes',[2600,0],'={{ JSON.stringify($json.nota) }}',onerror='continueRegularOutput'),
 http('CRM: liga nota ao negócio','POST',B+'/noteTargets',[2800,0],
      "={{ JSON.stringify({noteId: (($json.data||{}).createNote||{}).id, targetOpportunityId: $('Prepara').first().json.deal.id}) }}",onerror='continueRegularOutput'),
 {'id':U(),'name':'Ajusta contato?','type':'n8n-nodes-base.if','typeVersion':2,'position':[1800,-260],'parameters':{'conditions':{'options':{'caseSensitive':True,'leftValue':'','typeValidation':'loose','version':2},
   'combinator':'and','conditions':[{'id':U(),'leftValue':"={{ $('Prepara').first().json.contato }}",'rightValue':'','operator':{'type':'string','operation':'notEmpty','singleValue':True}}]},'options':{}}},
 code('Monta contato',CONTACT,[2000,-260]),
 http('CRM: contato (cria/atualiza)','={{ $json.method }}','={{ $json.url }}',[2200,-260],'={{ JSON.stringify($json.body) }}',onerror='continueRegularOutput'),
 http('CRM: liga contato ao negócio','PATCH',"={{ '"+B+"/opportunities/' + $('Prepara').first().json.deal.id }}",[2400,-260],
      "={{ JSON.stringify({pointOfContactId: ((($json.data||{}).createPerson)||{}).id}) }}",onerror='continueRegularOutput'),
 code('Horário ocupado',BUSY,[1600,150]),
 respond('Responde ocupado',[1800,150]),
]
c=lambda a,b,i=0:(a,i,b)
links=[c('Botão do CRM','Dados do formulário'),c('Dados do formulário','CRM: negócio'),c('CRM: negócio','CRM: contato'),c('CRM: contato','Prepara'),
       c('Prepara','Cal.com: horários livres'),c('Cal.com: horários livres','Confere horário'),c('Confere horário','Horário livre?'),
       c('Horário livre?','Monta agendamento',0),c('Horário livre?','Horário ocupado',1),
       c('Monta agendamento','Cal.com: agenda'),c('Cal.com: agenda','Ajusta contato?'),c('Ajusta contato?','Monta contato'),c('Monta contato','CRM: contato (cria/atualiza)'),
       c('CRM: contato (cria/atualiza)','CRM: liga contato ao negócio'),c('Cal.com: agenda','Espera o Meet'),c('Espera o Meet','CRM: reunião criada'),c('CRM: reunião criada','Mensagem'),
       c('Mensagem','Responde ao CRM'),c('Mensagem','CRM: nota do convite'),c('CRM: nota do convite','CRM: liga nota ao negócio'),
       c('Horário ocupado','Responde ocupado')]
conn={}
for a,i,b in links:
    m=conn.setdefault(a,{'main':[]})['main']
    while len(m)<=i: m.append([])
    m[i].append({'node':b,'type':'main','index':0})
print(json.dumps({'name':'[Vendas Soberana] Agendar reunião (botão do negócio) → Cal.com + CRM','nodes':nodes,'connections':conn,
                  'settings':{'executionOrder':'v1','timezone':'America/Sao_Paulo'}},ensure_ascii=False,indent=1))
