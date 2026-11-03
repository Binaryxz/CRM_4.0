# Builds the n8n "CRM -> HubSpot" reverse mirror: every 10 min, deals and contacts edited by
# a person in the CRM (updatedBy.source = MANUAL) are pushed to HubSpot. Records without a
# HubSpot id are created there and the id is written back to the CRM (as API, so no loop).
import json,uuid,re,unicodedata,sys
def key(s): return re.sub(r'[^A-Z0-9]+','_',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().upper()).strip('_')
M=json.load(open('mapping.json')); FM=json.load(open('fieldmap.json'))
PIPE={o['value']:p['id'] for p,o in zip(M['pipelines'],M['pipeline'])}
STAGE={o['value']:{key(s['label']):s['id'] for s in p['stages']} for p,o in zip(M['pipelines'],M['pipeline'])}
OWNER={}
for hid,v in FM['owners'].items(): OWNER.setdefault(v,hid)
CRM={'httpHeaderAuth':{'id':'2MVt5hxyupiHB41N','name':'Vendas Soberana API'}}
HS={'hubspotAppToken':{'id':'a7GmxMxdYl3EpsaS','name':'HubSpot account'}}
BASE='https://sales.app.runonflux.io/rest'
def U(): return str(uuid.uuid4())
def http(name,method,url,pos,cred,body=None,hs=False):
    p={'method':method,'url':url,'options':{'timeout':60000}}
    if hs: p.update({'authentication':'predefinedCredentialType','nodeCredentialType':'hubspotAppToken'})
    else: p.update({'authentication':'genericCredentialType','genericAuthType':'httpHeaderAuth'})
    if body: p.update({'sendBody':True,'specifyBody':'json','jsonBody':body})
    return {'id':U(),'name':name,'type':'n8n-nodes-base.httpRequest','typeVersion':4.2,'position':pos,'credentials':cred,'onError':'continueRegularOutput','parameters':p}
def code(name,js,pos): return {'id':U(),'name':name,'type':'n8n-nodes-base.code','typeVersion':2,'position':pos,'parameters':{'jsCode':js}}
def iff(name,expr,pos):
    return {'id':U(),'name':name,'type':'n8n-nodes-base.if','typeVersion':2,'position':pos,'parameters':{'conditions':{'options':{'caseSensitive':True,'leftValue':'','typeValidation':'loose','version':2},'combinator':'and',
            'conditions':[{'id':U(),'leftValue':expr,'rightValue':'','operator':{'type':'string','operation':'notEmpty','singleValue':True}}]},'options':{}}}
window=code('Janela de tempo',"""const sd=$getWorkflowStaticData('global');
const now=Date.now(); const since=sd.last||(now-15*60*1000); sd.last=now-60*1000;
return [{json:{since:new Date(since).toISOString()}}];""",[0,0])
def flt(obj): return "={{ '%s/%s?limit=200&filter=' + encodeURIComponent('updatedAt[gte]:\"' + $('Janela de tempo').first().json.since + '\",updatedBy.source[neq]:API,updatedBy.source[neq]:IMPORT') }}"%(BASE,obj)
get_d=http('CRM: negócios editados por pessoas','GET',flt('opportunities'),[220,-150],CRM)
get_p=http('CRM: contatos editados por pessoas','GET',flt('people'),[220,150],CRM)
maps="const PIPE=%s; const STAGE=%s; const OWNER=%s;"%(json.dumps(PIPE),json.dumps(STAGE),json.dumps(OWNER))
split_d=code('Montar negócios (HubSpot)',maps+"""
const out=[]; const rows=($json.data&&$json.data.opportunities)||[];
for (const r of rows){
  const pr={dealname:r.name||'Negócio sem nome'};
  const pipe=PIPE[r.pipeline]; if(pipe) pr.pipeline=pipe;
  const st=(STAGE[r.pipeline]||{})[r.stage]; if(st) pr.dealstage=st;
  if(r.amount&&r.amount.amountMicros!=null) pr.amount=String(r.amount.amountMicros/1e6);
  if(r.closeDate) pr.closedate=r.closeDate;
  if(r.responsavel&&OWNER[r.responsavel]) pr.hubspot_owner_id=OWNER[r.responsavel];
  out.push({json:{crmId:r.id,hubspotId:r.hubspotDealId||'',properties:pr}});
}
return out;""",[440,-150])
split_p=code('Montar contatos (HubSpot)',"const OWNER=%s;"%json.dumps(OWNER)+"""
const out=[]; const rows=($json.data&&$json.data.people)||[];
for (const r of rows){
  const pr={firstname:(r.name&&r.name.firstName)||'',lastname:(r.name&&r.name.lastName)||''};
  if(r.emails&&r.emails.primaryEmail) pr.email=r.emails.primaryEmail;
  if(r.phones&&r.phones.primaryPhoneNumber) pr.phone=(r.phones.primaryPhoneCallingCode||'')+r.phones.primaryPhoneNumber;
  if(r.city) pr.city=r.city; if(r.jobTitle) pr.jobtitle=r.jobTitle;
  if(r.responsavel&&OWNER[r.responsavel]) pr.hubspot_owner_id=OWNER[r.responsavel];
  out.push({json:{crmId:r.id,hubspotId:r.hubspotContactId||'',properties:pr}});
}
return out;""",[440,150])
if_d=iff('Negócio já está no HubSpot?','={{ $json.hubspotId }}',[660,-150])
if_p=iff('Contato já está no HubSpot?','={{ $json.hubspotId }}',[660,150])
upd_d=http('HubSpot: atualizar negócio','PATCH',"={{ 'https://api.hubapi.com/crm/v3/objects/deals/' + $json.hubspotId }}",[880,-250],HS,"={{ JSON.stringify({properties:$json.properties}) }}",True)
new_d=http('HubSpot: criar negócio','POST','https://api.hubapi.com/crm/v3/objects/deals',[880,-50],HS,"={{ JSON.stringify({properties:$json.properties}) }}",True)
link_d=http('CRM: gravar ID HubSpot (negócio)','PATCH',"={{ '%s/opportunities/' + $('Negócio já está no HubSpot?').item.json.crmId }}"%BASE,[1100,-50],CRM,"={{ JSON.stringify({hubspotDealId:String($json.id)}) }}")
upd_p=http('HubSpot: atualizar contato','PATCH',"={{ 'https://api.hubapi.com/crm/v3/objects/contacts/' + $json.hubspotId }}",[880,50],HS,"={{ JSON.stringify({properties:$json.properties}) }}",True)
new_p=http('HubSpot: criar contato','POST','https://api.hubapi.com/crm/v3/objects/contacts',[880,250],HS,"={{ JSON.stringify({properties:$json.properties}) }}",True)
link_p=http('CRM: gravar ID HubSpot (contato)','PATCH',"={{ '%s/people/' + $('Contato já está no HubSpot?').item.json.crmId }}"%BASE,[1100,250],CRM,"={{ JSON.stringify({hubspotContactId:String($json.id)}) }}")
sched={'id':U(),'name':'A cada 10 min','type':'n8n-nodes-base.scheduleTrigger','typeVersion':1.2,'position':[-220,0],'parameters':{'rule':{'interval':[{'field':'minutes','minutesInterval':10}]}}}
nodes=[sched,window,get_d,get_p,split_d,split_p,if_d,if_p,upd_d,new_d,link_d,upd_p,new_p,link_p]
c=lambda a,b:{'node':b,'type':'main','index':0}
conns={sched['name']:{'main':[[c(0,window['name'])]]},
       window['name']:{'main':[[c(0,get_d['name']),c(0,get_p['name'])]]},
       get_d['name']:{'main':[[c(0,split_d['name'])]]}, get_p['name']:{'main':[[c(0,split_p['name'])]]},
       split_d['name']:{'main':[[c(0,if_d['name'])]]}, split_p['name']:{'main':[[c(0,if_p['name'])]]},
       if_d['name']:{'main':[[c(0,upd_d['name'])],[c(0,new_d['name'])]]}, new_d['name']:{'main':[[c(0,link_d['name'])]]},
       if_p['name']:{'main':[[c(0,upd_p['name'])],[c(0,new_p['name'])]]}, new_p['name']:{'main':[[c(0,link_p['name'])]]}}
wf={'name':'[Vendas Soberana] Espelho reverso CRM → HubSpot (a cada 10 min)','nodes':nodes,'connections':conns,'settings':{'executionOrder':'v1'}}
json.dump(wf,sys.stdout,ensure_ascii=False)
