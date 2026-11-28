# n8n flow "[Vendas Soberana] Agendamento Cal.com -> CRM": Cal.com (each seller connects their own
# Google account there with OAuth) calls this webhook on every booking. BOOKING_CREATED creates a
# Reunião in the CRM linked to the contact (e-mail, then phone) and to the contact's open deal in the
# Pipeline de vendas, and moves deals still before "Apresentação" to it (that stage's CRM workflow
# creates the follow-up tasks, as in HubSpot). BOOKING_CANCELLED marks the meeting as cancelled.
# usage: n8n_calcom.py <webhook path> > flow.json
import json,uuid,sys
U=lambda:str(uuid.uuid4())
CRM={'httpHeaderAuth':{'id':'2MVt5hxyupiHB41N','name':'Vendas Soberana API'}}
B='https://sales.app.runonflux.io/rest'
path=sys.argv[1]
COPILOTO_TOKEN=sys.argv[2] if len(sys.argv)>2 else ''  # copiloto API_TOKEN: send Felipe right away
PARSE=r'''
const b = $json.body || {};
const p = b.payload || {};
const ev = b.triggerEvent || '';
const att = (p.attendees || [])[0] || {};
const resp = p.responses || {};
const phone = String(att.phoneNumber || (resp.attendeePhoneNumber && resp.attendeePhoneNumber.value) || (resp.phone && resp.phone.value) || '').replace(/\D/g,'');
const org = ((p.organizer || {}).email || '').toLowerCase();
// Cal.com organizer e-mail -> CRM "Responsável" option
const OWNERS = { 'aline.viera@binaryxz.com':'ALINE_CRISTINA_VIEIRA', 'aline.vieira@binaryxz.com':'ALINE_CRISTINA_VIEIRA', 'gsantos@binaryxz.com':'GABRIEL_SANTOS', 'natalia.farias@binaryxz.com':'NATALIA_FARIAS', 'bianca.reis@binaryxz.com':'BIANCA_REIS' };
const meet = (p.metadata && p.metadata.videoCallUrl) || (p.videoCallData && p.videoCallData.url) || (typeof p.location === 'string' && p.location.startsWith('http') ? p.location : '');
return [{ json: { event: ev, uid: p.uid || p.bookingId || '', title: ((p.metadata || {}).titulo) || p.title || 'Reunião', start: p.startTime, end: p.endTime,
  email: (att.email || '').toLowerCase(), name: att.name || '', phone9: phone.slice(-9), owner: OWNERS[org] || null, organizer: org, meet,
  notes: [p.description, p.additionalNotes].filter(Boolean).join('\n'),
  // bookings made from the CRM button carry the deal id
  dealId: ((p.metadata || {}).dealId) || '' } }];
'''
BUILD=r'''
const d = $('Dados do agendamento').first().json;
const person = ((($('CRM: contato por e-mail').first().json.data||{}).people)||[])[0] || ((($('CRM: contato por telefone').first().json.data||{}).people)||[])[0] || null;
const deal = ((($json.data||{}).opportunities)||[])[0] || null;
const ORDER=['TARGET_OUTBOUND','MQL_INATIVO','LEAD','CONEXAO','MAPEAMENTO','AGENDAR_REUNIAO','APRESENTACAO'];
const meeting = { name: d.title, dataHora: d.start, fim: d.end, local: d.meet || null, tipoLocal: d.meet ? 'VIDEO_CONFERENCE' : null, resultado: 'SCHEDULED',
  responsavel: d.owner, pessoaId: person ? person.id : null, negocioId: deal ? deal.id : null, empresaId: person && person.companyId ? person.companyId : null,
  linkReuniao: d.meet ? { primaryLinkUrl: d.meet, primaryLinkLabel: 'Entrar na reunião' } : null,
  notasInternas: 'Cal.com: ' + d.uid + (d.notes ? '\n' + d.notes : '') + (person ? '' : '\nContato não encontrado no CRM: ' + d.name + ' ' + d.email + ' ' + d.phone9) };
const advance = deal && ORDER.indexOf(deal.stage) >= 0 && ORDER.indexOf(deal.stage) < ORDER.indexOf('APRESENTACAO');
return [{ json: { meeting, deal: deal ? deal.id : null, advance } }];
'''
def http(name,method,url,pos,body=None):
    p={'method':method,'url':url,'authentication':'genericCredentialType','genericAuthType':'httpHeaderAuth','options':{'timeout':60000}}
    if body: p.update({'sendBody':True,'specifyBody':'json','jsonBody':body})
    return {'id':U(),'name':name,'type':'n8n-nodes-base.httpRequest','typeVersion':4.2,'position':pos,'credentials':CRM,'onError':'continueRegularOutput',
            'retryOnFail':True,'maxTries':5,'waitBetweenTries':5000,'parameters':p}
def code(name,js,pos): return {'id':U(),'name':name,'type':'n8n-nodes-base.code','typeVersion':2,'position':pos,'parameters':{'jsCode':js}}
def iff(name,expr,pos): return {'id':U(),'name':name,'type':'n8n-nodes-base.if','typeVersion':2,'position':pos,'parameters':{'conditions':{'options':{'caseSensitive':True,'leftValue':'','typeValidation':'loose','version':2},
    'combinator':'and','conditions':[{'id':U(),'leftValue':expr,'rightValue':'','operator':{'type':'boolean','operation':'true','singleValue':True}}]},'options':{}}}
F=lambda f: "={{ '"+B+"/people?limit=1&filter=' + encodeURIComponent("+f+") }}"
nodes=[
 {'id':U(),'name':'Cal.com','type':'n8n-nodes-base.webhook','typeVersion':2,'position':[0,0],'webhookId':U(),'parameters':{'httpMethod':'POST','path':path,'responseMode':'onReceived','options':{}}},
 code('Dados do agendamento',PARSE,[200,0]),
 iff('É agendamento novo?',"={{ $json.event === 'BOOKING_CREATED' }}",[400,0]),
 http('CRM: contato por e-mail','GET',F("'emails.primaryEmail[eq]:\"' + ($json.email || 'nenhum@x') + '\"'"),[600,-100]),
 http('CRM: contato por telefone','GET',F("'phones.primaryPhoneNumber[like]:\"%' + ($('Dados do agendamento').first().json.phone9 || 'nenhum') + '\"'"),[800,-100]),
 http('CRM: negócio aberto','GET',"={{ '"+B+"/opportunities?limit=1&order_by=updatedAt[DescNullsLast]&filter=' + encodeURIComponent($('Dados do agendamento').first().json.dealId ? 'id[eq]:' + $('Dados do agendamento').first().json.dealId : 'pointOfContactId[eq]:\"' + ((((($('CRM: contato por e-mail').first().json.data||{}).people)||[])[0] || ((($('CRM: contato por telefone').first().json.data||{}).people)||[])[0] || {id:'00000000-0000-0000-0000-000000000000'}).id) + '\",pipeline[eq]:PIPELINE_DE_VENDAS,stage[neq]:NEGOCIO_PERDIDO,stage[neq]:NEGOCIO_FECHADO') }}",[1000,-100]),
 code('Monta reunião',BUILD,[1200,-100]),
 http('CRM: cria reunião','POST',B+'/reunioes',[1400,-100],"={{ JSON.stringify($json.meeting) }}"),
 iff('Avança negócio?',"={{ $('Monta reunião').first().json.advance === true }}",[1600,-100]),
 {'id':U(),'name':'Felipe: entra na reunião','type':'n8n-nodes-base.httpRequest','typeVersion':4.2,'position':[1600,100],'onError':'continueRegularOutput',
  'parameters':{'method':'POST','url':'http://vexa_copiloto:3000/copiloto/api/agendar','options':{'timeout':30000},'sendHeaders':True,
    'headerParameters':{'parameters':[{'name':'x-vs-key','value':COPILOTO_TOKEN}]},'sendBody':True,'specifyBody':'json',
    'jsonBody':"={{ JSON.stringify({meetingUrl:$('Dados do agendamento').first().json.meet, scheduledAt:$('Dados do agendamento').first().json.start, title:$('Dados do agendamento').first().json.title}) }}"}},
 http('CRM: negócio → Apresentação','PATCH',"={{ '"+B+"/opportunities/' + $('Monta reunião').first().json.deal }}",[1800,-200],"={{ JSON.stringify({stage:'APRESENTACAO'}) }}"),
 iff('É cancelamento?',"={{ $('Dados do agendamento').first().json.event === 'BOOKING_CANCELLED' }}",[600,150]),
 http('CRM: acha reunião','GET',"={{ '"+B+"/reunioes?limit=1&filter=' + encodeURIComponent('notasInternas[like]:\"%' + $('Dados do agendamento').first().json.uid + '%\"') }}",[800,150]),
 http('CRM: marca cancelada','PATCH',"={{ '"+B+"/reunioes/' + (((($json.data||{}).reunioes)||[])[0]||{id:'00000000-0000-0000-0000-000000000000'}).id }}",[1000,150],"={{ JSON.stringify({resultado:'CANCELED'}) }}"),
]
c=lambda a,b,i=0:(a,i,b)
links=[c('Cal.com','Dados do agendamento'),c('Dados do agendamento','É agendamento novo?'),c('É agendamento novo?','CRM: contato por e-mail'),c('É agendamento novo?','É cancelamento?',1),
       c('CRM: contato por e-mail','CRM: contato por telefone'),c('CRM: contato por telefone','CRM: negócio aberto'),c('CRM: negócio aberto','Monta reunião'),
       c('Monta reunião','CRM: cria reunião'),c('CRM: cria reunião','Avança negócio?'),c('CRM: cria reunião','Felipe: entra na reunião'),c('Avança negócio?','CRM: negócio → Apresentação'),
       c('É cancelamento?','CRM: acha reunião'),c('CRM: acha reunião','CRM: marca cancelada')]
conn={}
for a,i,b in links:
    m=conn.setdefault(a,{'main':[]})['main']
    while len(m)<=i: m.append([])
    m[i].append({'node':b,'type':'main','index':0})
print(json.dumps({'name':'[Vendas Soberana] Agendamento Cal.com → CRM','nodes':nodes,'connections':conn,'settings':{'executionOrder':'v1','timezone':'America/Sao_Paulo'}}))
