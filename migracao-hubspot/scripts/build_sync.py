import json,sys,urllib.request
K=open(sys.argv[1]).read().strip(); B="https://workflow.binaryxz.com/api/v1"
CRED_ID=open('.cred_id').read().strip()
MAP=json.load(open('mapping.json'))
FM=json.load(open('fieldmap.json'))
def req(m,u,b=None):
    r=urllib.request.Request(B+u,method=m,headers={"X-N8N-API-KEY":K,"Content-Type":"application/json"},data=json.dumps(b).encode() if b is not None else None)
    return json.loads(urllib.request.urlopen(r,timeout=60).read() or b'{}')
HS={"hubspotAppToken":{"id":"a7GmxMxdYl3EpsaS","name":"HubSpot account"}}
TW={"httpHeaderAuth":{"id":CRED_ID,"name":"Vendas Soberana API"}}
TWB="https://sales.app.runonflux.io/rest"
import re,unicodedata
def key(s): return re.sub(r'[^A-Z0-9]+','_',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().upper()).strip('_')
stagekey={s['id']:key(s['label']) for p in MAP['pipelines'] for s in p['stages']}
pipekey={p['id']:o['value'] for p,o in zip(MAP['pipelines'],MAP['pipeline'])}
nodes=[];conn={};X=[0]
def add(name,typ,params,ver,cred=None,extra=None,after=None,y=0):
    X[0]+=220; n={"parameters":params,"name":name,"type":typ,"typeVersion":ver,"position":[X[0],y]}
    if cred: n["credentials"]=cred
    if extra: n.update(extra)
    nodes.append(n)
    if after: conn.setdefault(after,{"main":[[]]})["main"][0].append({"node":name,"type":"main","index":0})
    return name
def http(name,method,url,cred,body=None,after=None,y=0,cont=True):
    p={"method":method,"url":url,"authentication":"predefinedCredentialType" if cred is HS else "genericCredentialType","options":{"timeout":60000}}
    if cred is HS: p["nodeCredentialType"]="hubspotAppToken"
    else: p["genericAuthType"]="httpHeaderAuth"
    if body: p.update({"sendBody":True,"specifyBody":"json","jsonBody":body})
    ex={"retryOnFail":True,"maxTries":3,"waitBetweenTries":2000}
    if cont: ex["onError"]="continueRegularOutput"
    return add(name,"n8n-nodes-base.httpRequest",p,4.2,cred,ex,after,y)
def code(name,js,after=None,y=0,mode="runOnceForAllItems"):
    return add(name,"n8n-nodes-base.code",{"jsCode":js,"mode":mode},2,None,None,after,y)

add("A cada 10 min","n8n-nodes-base.scheduleTrigger",{"rule":{"interval":[{"field":"minutes","minutesInterval":10}]}},1.2)
code("Janela de tempo","""const sd=$getWorkflowStaticData('global');
const now=Date.now(); const since=sd.last||(now-15*60*1000); sd.last=now-60*1000;
return [{json:{since:String(since)}}];""","A cada 10 min")
P=lambda t,b: b+['createdate']+[f[0] for f in FM['fields'][t]]
objs=[("companies","companies","hubspotCompanyId",P('company',["name","domain","city","numberofemployees","hubspot_owner_id"]),None),
      ("contacts","people","hubspotContactId",P('person',["firstname","lastname","email","phone","mobilephone","city","jobtitle","lifecyclestage","origem_do_lead","hubspot_owner_id"]),"companies"),
      ("deals","opportunities","hubspotDealId",P('opportunity',["dealname","dealstage","pipeline","amount","closedate","hubspot_owner_id","origem_do_lead"]),"companies,contacts")]
TOBJ={"companies":"company","people":"person","opportunities":"opportunity"}
builders={
"companies":"""const p=r.properties; const rec={name:(p.name||p.domain||'Sem nome').slice(0,255),hubspotCompanyId:r.id};
if(p.domain) rec.domainName={primaryLinkUrl:'https://'+p.domain.replace(/^https?:\\/\\//,'')};
if(p.city) rec.address={addressCity:p.city};
if(/^\\d+$/.test(p.numberofemployees||'')) rec.employees=+p.numberofemployees;""",
"people":"""const p=r.properties; const rec={name:{firstName:(p.firstname||'').slice(0,100),lastName:(p.lastname||'').slice(0,100)},hubspotContactId:r.id};
if(!rec.name.firstName&&!rec.name.lastName) rec.name.firstName=p.email||p.phone||'Sem nome';
if(p.email) rec.emails={primaryEmail:p.email.trim().toLowerCase()};
const d=String(p.mobilephone||p.phone||'').replace(/\\D/g,'');
if(d){ if(d.startsWith('55')&&d.length>=12) rec.phones={primaryPhoneNumber:d.slice(2),primaryPhoneCallingCode:'+55',primaryPhoneCountryCode:'BR'};
 else if(d.length===10||d.length===11) rec.phones={primaryPhoneNumber:d,primaryPhoneCallingCode:'+55',primaryPhoneCountryCode:'BR'};
 else if(d.startsWith('353')&&d.length>=11) rec.phones={primaryPhoneNumber:d.slice(3),primaryPhoneCallingCode:'+353',primaryPhoneCountryCode:'IE'}; rec.telefoneOriginal=String(p.mobilephone||p.phone).slice(0,100); }
for (const [s,t] of [['city','city'],['jobtitle','jobTitle'],['lifecyclestage','lifecycleStage'],['origem_do_lead','origemDoLead'],['hubspot_owner_id','hubspotOwnerId']]) if(p[s]) rec[t]=String(p[s]).slice(0,255);""",
"opportunities":"""const p=r.properties; const SK=%s; const PK=%s;
const rec={name:(p.dealname||'Negócio sem nome').slice(0,255),hubspotDealId:r.id};
if(SK[p.dealstage]) rec.stage=SK[p.dealstage]; if(PK[p.pipeline]) rec.pipeline=PK[p.pipeline];
if(p.amount&&!isNaN(+p.amount)) rec.amount={amountMicros:Math.round(+p.amount*1e6),currencyCode:'BRL'};
if(p.closedate) rec.closeDate=p.closedate;
if(p.hubspot_owner_id) rec.hubspotOwnerId=p.hubspot_owner_id; if(p.origem_do_lead) rec.origemDoLead=p.origem_do_lead;"""%(json.dumps(stagekey),json.dumps(pipekey))}
y=0
for hsobj,plural,idf,props,assoc in objs:
    y+=300; T=hsobj.capitalize()
    body="={{ JSON.stringify({filterGroups:[{filters:[{propertyName:'hs_lastmodifieddate',operator:'GTE',value:$('Janela de tempo').first().json.since}]}],properties:%s,limit:100,sorts:[{propertyName:'hs_lastmodifieddate',direction:'ASCENDING'}]}) }}"%json.dumps(props)
    s=http(f"HubSpot {T} alterados","POST",f"https://api.hubapi.com/crm/v3/objects/{hsobj}/search",HS,body,"Janela de tempo",y,cont=False)
    nodes[-1]["parameters"]["options"]["pagination"]={"pagination":{"parameters":{"parameters":[{"type":"body","name":"after","value":"={{ $response.body.paging?.next?.after }}"}]},"paginationCompleteWhen":"other","completeExpression":"={{ !$response.body.paging?.next?.after }}","limitPagesFetched":True,"maxRequests":20}}
    sp=code(f"Separar {T}","return $input.all().flatMap(i=>(i.json.results||[]).map(r=>({json:r})));",s,y)
    last=sp
    if assoc:
        last=http(f"Associações {T}","GET",f"={{{{ 'https://api.hubapi.com/crm/v3/objects/{hsobj}/' + $json.id + '?associations={assoc}&properties={','.join(props)}' }}}}",HS,None,sp,y)
    ex=http(f"Existe no CRM ({T})","GET",f"={{{{ '{TWB}/{plural}?limit=1&filter=' + encodeURIComponent('{idf}[eq]:\"' + $json.id + '\"') }}}}",TW,None,last,y)
    prev=ex; finds=[]
    if assoc:
        for assocName,pl2,f2 in (("companies","companies","hubspotCompanyId"),)+((("contacts","people","hubspotContactId"),) if plural=='opportunities' else ()):
            nm=f"Buscar {assocName} no CRM ({T})"
            prev=http(nm,"GET","={{ '%s/%s?limit=1&filter=' + encodeURIComponent('%s[eq]:\"' + ((($('%s').item.json.associations||{})['%s']||{}).results?.[0]?.id || 'nenhum') + '\"') }}"%(TWB,pl2,f2,last,assocName),TW,None,prev,y)
            finds.append((nm,'companyId' if assocName=='companies' else 'pointOfContactId'))
    ENR="""{const FM=%s, OW=%s; const pp=r.properties||{};
if(OW[pp.hubspot_owner_id]) rec.responsavel=OW[pp.hubspot_owner_id]; if(pp.createdate) rec.dataCriacaoHubspot=pp.createdate;
for(const [hp,tf,typ,om] of FM){ const v=pp[hp]; if(v===null||v===undefined||v==='') continue;
 if(typ==='SELECT'){ if(om[v]) rec[tf]=om[v]; }
 else if(typ==='MULTI_SELECT'){ const a=String(v).split(';').map(x=>om[x]).filter(Boolean); if(a.length) rec[tf]=a; }
 else if(typ==='NUMBER'){ if(!isNaN(+v)) rec[tf]=+v; }
 else if(typ==='BOOLEAN'){ rec[tf]=String(v).toLowerCase()==='true'; }
 else if(typ==='DATE_TIME'){ rec[tf]=String(v).includes('T')?v:v+'T00:00:00Z'; }
 else rec[tf]=String(v).slice(0,10000); } }"""%(json.dumps(FM['fields'][TOBJ[plural]],ensure_ascii=False),json.dumps(FM['owners']))
    b=builders[plural]+"\n"+ENR
    fl="".join("const %s_=$('%s').all();"%(fld,nm) for nm,fld in finds)
    fs="".join("{const x=(Object.values((%s_[i]&&%s_[i].json.data)||{})[0]||[])[0]; if(x) rec.%s=x.id;}"%(fld,fld,fld) for nm,fld in finds)
    js="const out=[]; const src=$('%s').all(); const ex=$('%s').all(); %s\nfor (let i=0;i<src.length;i++){ const r=src[i].json; if(!r||!r.id) continue;\n%s\n%s\nconst found=(Object.values((ex[i]&&ex[i].json.data)||{})[0]||[])[0];\nout.push({json:{id:found?found.id:'',rec}}); }\nreturn out;"%(last,ex,fl,b,fs)
    m=code(f"Montar {T}",js,prev,y)
    iff=add(f"Já existe? ({T})","n8n-nodes-base.if",{"conditions":{"options":{"caseSensitive":True,"typeValidation":"loose"},"conditions":[{"leftValue":"={{ $json.id }}","rightValue":"","operator":{"type":"string","operation":"notEmpty","singleValue":True}}],"combinator":"and"},"options":{}},2.2,None,None,m,y)
    up=http(f"Atualizar {T}","PATCH",f"={{{{ '{TWB}/{plural}/' + $json.id }}}}",TW,"={{ JSON.stringify($json.rec) }}",None,y-80)
    cr=http(f"Criar {T}","POST",f"{TWB}/{plural}",TW,"={{ JSON.stringify($json.rec) }}",None,y+80)
    conn[iff]={"main":[[{"node":up,"type":"main","index":0}],[{"node":cr,"type":"main","index":0}]]}
json.dump({"nodes":nodes,"connections":conn},open('sync_wf.json','w'),ensure_ascii=False)
print(len(nodes),'nodes')
