# n8n flow "[Vendas Soberana] Agenda: dados e horários (janela do CRM)" — read-only API behind the CRM's
# "Agendar reunião" window (ScheduleMeetingModal in twenty-front). One GET webhook, answered with CORS:
#   ?acao=dados&obj=opportunity|person|company&id=<record id>&k=<key>
#       -> { sellers:[{key,name}], seller, dealId, nome, email, titulo }   (deal, contact, owner, default title)
#   ?acao=horarios&seller=<CRM Responsável option>&date=YYYY-MM-DD&k=<key>
#       -> { livres:["10:00",…], proximos:[{date,livres}] }               (Cal.com free slots, next 14 days)
# Booking itself goes to "[Vendas Soberana] Agendar reunião (botão do negócio) → Cal.com + CRM".
# usage: n8n_agenda_api.py <webhook path> <key> > flow.json
import json,uuid,sys
U=lambda:str(uuid.uuid4())
CRM={'httpHeaderAuth':{'id':'2MVt5hxyupiHB41N','name':'Vendas Soberana API'}}
B='https://sales.app.runonflux.io/rest'
path,key=sys.argv[1],sys.argv[2]
sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from agenda_config import SELLERS,DEFAULT

ROUTE=r'''
const q = $json.query || {};
if (q.k !== '%KEY%') return [{ json: { acao: 'negado' } }];
const SELLERS = %SELLERS%;
const sellers = Object.entries(SELLERS).map(([key, s]) => ({ key, name: s.name, ativo: !!s.calUser }));
const ok = k => SELLERS[k] && SELLERS[k].calUser;
if (q.acao === 'horarios') {
  const seller = ok(q.seller) ? q.seller : '%DEFAULT%';
  const day = String(q.date || '').slice(0, 10);
  const end = new Date(new Date(day + 'T12:00:00Z').getTime() + 14 * 864e5).toISOString().slice(0, 10);
  return [{ json: { acao: 'horarios', day, url: `https://api.cal.com/v2/slots?username=${SELLERS[seller].calUser}&eventTypeSlug=${SELLERS[seller].slug}&start=${day}&end=${end}&timeZone=America/Sao_Paulo` } }];
}
const obj = q.obj === 'person' ? 'person' : q.obj === 'company' ? 'company' : 'opportunity';
const filter = obj === 'opportunity' ? `id[eq]:${q.id}` : obj === 'person' ? `pointOfContactId[eq]:${q.id}` : `companyId[eq]:${q.id}`;
return [{ json: { acao: 'dados', obj, id: q.id, sellers,
  url: '%B%/opportunities?limit=1&order_by=updatedAt[DescNullsLast]&filter=' + encodeURIComponent(filter) } }];
'''.replace('%KEY%',key).replace('%SELLERS%',json.dumps(SELLERS)).replace('%DEFAULT%',DEFAULT).replace('%B%',B)

SLOTS=r'''
const r = $('Rota').first().json;
const all = $json.data || {};
const hm = s => new Date(new Date(s).getTime() - 3 * 3600e3).toISOString().slice(11, 16);
const livres = (all[r.day] || []).map(x => hm(x.start));
const proximos = Object.keys(all).filter(k => k > r.day && (all[k] || []).length).sort().slice(0, 5)
  .map(k => ({ date: k, livres: all[k].map(x => hm(x.start)) }));
return [{ json: { livres, proximos } }];
'''

DATA=r'''
const r = $('Rota').first().json;
const deal = ((($('CRM: negócio').first().json.data || {}).opportunities) || [])[0] || null;
const person = (($json.data || {}).person) || null;
const nome = person ? [person.name && person.name.firstName, person.name && person.name.lastName].filter(Boolean).join(' ').replace(/\s*-\s*\[BC\]\s*$/, '') : '';
const email = person && person.emails ? (person.emails.primaryEmail || '') : '';
const base = deal ? String(deal.name || '').replace(/\s*-\s*\[BC\]\s*$/, '') : '';
const seller = deal && r.sellers.some(s => s.key === deal.responsavel && s.ativo) ? deal.responsavel : '%DEFAULT%';
return [{ json: { sellers: r.sellers, seller, dealId: deal ? deal.id : null, nome, email, titulo: `Binary XZ | ${nome || base}`.trim() } }];
'''.replace('%DEFAULT%',DEFAULT)

def http(name,url,pos,cred=CRM,headers=None):
    p={'method':'GET','url':url,'options':{'timeout':30000}}
    if cred: p.update({'authentication':'genericCredentialType','genericAuthType':'httpHeaderAuth'})
    if headers: p.update({'sendHeaders':True,'headerParameters':{'parameters':[{'name':k,'value':v} for k,v in headers.items()]}})
    n={'id':U(),'name':name,'type':'n8n-nodes-base.httpRequest','typeVersion':4.2,'position':pos,'onError':'continueRegularOutput','parameters':p}
    if cred: n['credentials']=cred
    return n
def code(name,js,pos): return {'id':U(),'name':name,'type':'n8n-nodes-base.code','typeVersion':2,'position':pos,'parameters':{'jsCode':js}}
CORS={'entries':[{'name':'Access-Control-Allow-Origin','value':'*'},{'name':'Cache-Control','value':'no-store'}]}
def respond(name,pos,body='={{ JSON.stringify($json) }}',code_=200): return {'id':U(),'name':name,'type':'n8n-nodes-base.respondToWebhook','typeVersion':1.1,'position':pos,
    'parameters':{'respondWith':'json','responseBody':body,'options':{'responseCode':code_,'responseHeaders':CORS}}}
sw={'id':U(),'name':'Ação','type':'n8n-nodes-base.switch','typeVersion':3.2,'position':[400,0],
    'parameters':{'rules':{'values':[{'conditions':{'options':{'caseSensitive':True,'leftValue':'','typeValidation':'loose','version':2},'combinator':'and',
       'conditions':[{'id':U(),'leftValue':'={{ $json.acao }}','rightValue':v,'operator':{'type':'string','operation':'equals'}}]},'renameOutput':True,'outputKey':v}
       for v in ('horarios','dados')]},'options':{'fallbackOutput':'extra','renameFallbackOutput':'negado'}}}
nodes=[
 {'id':U(),'name':'Janela do CRM','type':'n8n-nodes-base.webhook','typeVersion':2,'position':[0,0],'webhookId':U(),
  'parameters':{'httpMethod':'GET','path':path,'responseMode':'responseNode','options':{}}},
 code('Rota',ROUTE,[200,0]), sw,
 http('Cal.com: horários livres','={{ $json.url }}',[600,-150],cred=None,headers={'cal-api-version':'2024-09-04'}),
 code('Horários',SLOTS,[800,-150]), respond('Responde horários',[1000,-150]),
 http('CRM: negócio','={{ $json.url }}',[600,50]),
 http('CRM: contato',"={{ '"+B+"/people/' + ((((($json.data||{}).opportunities)||[])[0]||{}).pointOfContactId || '00000000-0000-0000-0000-000000000000') }}",[800,50]),
 code('Dados',DATA,[1000,50]), respond('Responde dados',[1200,50]),
 respond('Nega',[600,250],'={{ JSON.stringify({erro:"chave inválida"}) }}',403),
]
c=lambda a,b,i=0:(a,i,b)
links=[c('Janela do CRM','Rota'),c('Rota','Ação'),c('Ação','Cal.com: horários livres',0),c('Ação','CRM: negócio',1),c('Ação','Nega',2),
       c('Cal.com: horários livres','Horários'),c('Horários','Responde horários'),
       c('CRM: negócio','CRM: contato'),c('CRM: contato','Dados'),c('Dados','Responde dados')]
conn={}
for a,i,b in links:
    m=conn.setdefault(a,{'main':[]})['main']
    while len(m)<=i: m.append([])
    m[i].append({'node':b,'type':'main','index':0})
if __name__=='__main__':
    print(json.dumps({'name':'[Vendas Soberana] Agenda: dados e horários (janela do CRM)','nodes':nodes,'connections':conn,
                      'settings':{'executionOrder':'v1','timezone':'America/Sao_Paulo'}},ensure_ascii=False,indent=1))
