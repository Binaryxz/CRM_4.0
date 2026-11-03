# Builds the n8n nodes that also write a new lead (contact + deal) into the CRM.
# They run after the HubSpot nodes, never stop the flow (onError: continue) and keep
# the HubSpot ids on the CRM records so both sides stay linked.
import json,uuid
CRED={'httpHeaderAuth':{'id':'2MVt5hxyupiHB41N','name':'Vendas Soberana API'}}
BASE='https://sales.app.runonflux.io/rest'
def nodes(owner,pipeline,stage,contact_node='Cria Contato',deal_node='Cria Negocio (Outbound)',x=0,y=600,suffix=' [BC]'):
    prep_code=r'''const c = $('%s').first().json;
const d = $('%s').first().json;
const p = c.properties || {};
const val = (k) => (p[k] && p[k].value) || '';
const raw = String(val('phone') || '').replace(/[^0-9+]/g, '');
let number = raw.replace(/^\+/, ''), calling = '', country = '';
if (number.startsWith('55') && number.length >= 12) { number = number.slice(2); calling = '+55'; country = 'BR'; }
else if (number.startsWith('353')) { number = number.slice(3); calling = '+353'; country = 'IE'; }
const first = val('firstname') || 'Sem nome';
return [{ json: {
  email: String(val('email') || '').toLowerCase(),
  person: {
    name: { firstName: first, lastName: val('lastname') },
    emails: { primaryEmail: String(val('email') || '').toLowerCase(), additionalEmails: null },
    phones: { primaryPhoneNumber: number, primaryPhoneCallingCode: calling, primaryPhoneCountryCode: country, additionalPhones: null },
    telefoneOriginal: raw || null,
    responsavel: '%s',
    hubspotContactId: String(c.vid || ''),
  },
  opportunity: {
    name: first + '%s',
    stage: '%s',
    pipeline: '%s',
    responsavel: '%s',
    hubspotDealId: String(d.dealId || ''),
  },
} }];'''%(contact_node,deal_node,owner,suffix,stage,pipeline,owner)
    def http(name,method,url,body,pos):
        n={'id':str(uuid.uuid4()),'name':name,'type':'n8n-nodes-base.httpRequest','typeVersion':4.2,'position':pos,'credentials':CRED,
           'onError':'continueRegularOutput','alwaysOutputData':True,
           'parameters':{'method':method,'url':url,'authentication':'genericCredentialType','genericAuthType':'httpHeaderAuth','options':{'timeout':30000}}}
        if body: n['parameters'].update({'sendBody':True,'specifyBody':'json','jsonBody':body})
        return n
    prep={'id':str(uuid.uuid4()),'name':'CRM: dados do lead','type':'n8n-nodes-base.code','typeVersion':2,'position':[x,y],'onError':'continueRegularOutput','parameters':{'jsCode':prep_code}}
    find=http('CRM: contato já existe?','GET',"={{ '%s/people?limit=1&filter=' + encodeURIComponent('emails.primaryEmail[eq]:\"' + $json.email + '\"') }}"%BASE,None,[x+220,y])
    iff={'id':str(uuid.uuid4()),'name':'CRM: contato novo?','type':'n8n-nodes-base.if','typeVersion':2,'position':[x+440,y],
         'parameters':{'conditions':{'options':{'caseSensitive':True,'leftValue':'','typeValidation':'loose','version':2},'combinator':'and',
            'conditions':[{'id':str(uuid.uuid4()),'leftValue':"={{ ($json.data && $json.data.people || []).length }}",'rightValue':0,'operator':{'type':'number','operation':'equals'}}]},'options':{}}}
    create=http('CRM: cria contato','POST',BASE+'/people',"={{ JSON.stringify($('CRM: dados do lead').first().json.person) }}",[x+660,y-100])
    deal=http('CRM: cria negócio','POST',BASE+'/opportunities',
              "={{ JSON.stringify(Object.assign({}, $('CRM: dados do lead').first().json.opportunity, { pointOfContactId: ($json.data && $json.data.createPerson) ? $json.data.createPerson.id : (($json.data && $json.data.people && $json.data.people[0]) ? $json.data.people[0].id : null) })) }}",[x+880,y])
    ns=[prep,find,iff,create,deal]
    conns={prep['name']:{'main':[[{'node':find['name'],'type':'main','index':0}]]},
           find['name']:{'main':[[{'node':iff['name'],'type':'main','index':0}]]},
           iff['name']:{'main':[[{'node':create['name'],'type':'main','index':0}],[{'node':deal['name'],'type':'main','index':0}]]},
           create['name']:{'main':[[{'node':deal['name'],'type':'main','index':0}]]}}
    return ns,conns,prep['name']
