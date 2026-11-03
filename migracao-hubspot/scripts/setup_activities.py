import json,sys,os,re,unicodedata
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from gql import gql
COLORS=['gray','sky','blue','green','turquoise','yellow','orange','red','pink','purple']
def key(s): return re.sub(r'[^A-Z0-9]+','_',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().upper()).strip('_') or 'VAZIO'
def props(o): return {p['name']:p for p in json.load(open(f'{D}/hs/props_{o}.json'))['results']}
def opts_from(o,prop,extra=()):
    seen={}; out=[]
    for op in props(o)[prop]['options']+[{'label':x,'value':x} for x in extra]:
        k=key(op['label'])
        if k in seen: continue
        seen[k]=op['value']; out.append({'label':op['label'][:60],'value':k,'color':COLORS[len(out)%len(COLORS)],'position':len(out)})
    return out
def load_meta():
    r=gql('{objects(paging:{first:200}){edges{node{id nameSingular fields(paging:{first:1000}){edges{node{id name type options}}}}}}}')
    return {e['node']['nameSingular']:e['node'] for e in r['data']['objects']['edges']}
DISP=[]
for d in json.loads(json.load(open(D+'/hs/dispositions.json'))['data']):
    if key(d['label']) not in [x['value'] for x in DISP]: DISP.append({'label':d['label'],'value':key(d['label']),'color':COLORS[len(DISP)%10],'position':len(DISP)})
M=load_meta()
RESP=[f['node'] for f in M['person']['fields']['edges'] if f['node']['name']=='responsavel'][0]['options']
RESP=[{k:o[k] for k in ('label','value','color','position')} for o in RESP]
def ensure_object(ns,np,ls,lp,icon):
    if ns in M: return M[ns]['id']
    r=gql('mutation($i:CreateOneObjectInput!){createOneObject(input:$i){id}}',{'i':{'object':{'nameSingular':ns,'namePlural':np,'labelSingular':ls,'labelPlural':lp,'icon':icon,'isLabelSyncedWithName':False}}})
    if 'errors' in r: raise SystemExit(f'{ns}: {r["errors"]}')
    print('objeto criado',ns); return r['data']['createOneObject']['id']
def ensure_field(obj,name,typ,label,icon='IconAbc',options=None,rel=None):
    global M
    if obj in M and any(f['node']['name']==name for f in M[obj]['fields']['edges']): return
    f={'objectMetadataId':M[obj]['id'],'name':name,'label':label,'type':typ,'icon':icon,'isNullable':True}
    if options: f['options']=options
    if rel: f['relationCreationPayload']=rel
    r=gql('mutation($i:CreateOneFieldMetadataInput!){createOneField(input:$i){id}}',{'i':{'field':f}})
    if 'errors' in r: print('ERRO campo',obj,name,json.dumps(r['errors'][0].get('extensions',r['errors'][0]))[:400]); return
    print('  campo',obj,name)
OBJS=[('ligacao','ligacoes','Ligação','Ligações','IconPhone'),('reuniao','reunioes','Reunião','Reuniões','IconCalendarEvent'),
      ('emailHubspot','emailsHubspot','E-mail (HubSpot)','E-mails (HubSpot)','IconMail'),('mensagem','mensagens','Mensagem','Mensagens','IconMessage')]
for o in OBJS: ensure_object(*o)
M=load_meta()
ids={k:M[k]['id'] for k in ('person','company','opportunity')}
common=[('dataHora','DATE_TIME','Data e hora','IconCalendar',None),('responsavel','SELECT','Responsável','IconUserCircle',RESP),
        ('descricao','RICH_TEXT','Descrição','IconFileText',None),('hubspotId','TEXT','ID HubSpot','IconHash',None),('dadosHubspot','RAW_JSON','Dados HubSpot','IconBraces',None)]
spec={
 'ligacao':[('duracaoSegundos','NUMBER','Duração (s)','IconClock',None),('direcao','SELECT','Direção','IconArrowsExchange',opts_from('calls','hs_call_direction')),
            ('resultado','SELECT','Resultado','IconFlag',DISP),('status','SELECT','Status','IconProgress',opts_from('calls','hs_call_status')),
            ('tipoAtividade','TEXT','Tipo de atividade','IconTag',None),
            ('deNumero','TEXT','De (número)','IconPhoneOutgoing',None),('paraNumero','TEXT','Para (número)','IconPhoneIncoming',None),('gravacao','LINKS','Gravação','IconMicrophone',None)],
 'reuniao':[('fim','DATE_TIME','Fim','IconCalendarDue',None),('local','TEXT','Local','IconMapPin',None),('tipoLocal','SELECT','Tipo de local','IconMap',opts_from('meetings','hs_meeting_location_type')),
            ('resultado','SELECT','Resultado','IconFlag',opts_from('meetings','hs_meeting_outcome')),('tipoAtividade','TEXT','Tipo de atividade','IconTag',None),
            ('notasInternas','TEXT','Notas internas','IconNotes',None),('linkReuniao','LINKS','Link da reunião','IconLink',None),('gravacao','LINKS','Gravação','IconVideo',None)],
 'emailHubspot':[('direcao','SELECT','Direção','IconArrowsExchange',opts_from('emails','hs_email_direction')),('status','SELECT','Status','IconProgress',opts_from('emails','hs_email_status')),
            ('de','TEXT','De','IconMailForward',None),('para','TEXT','Para','IconMailbox',None),('cc','TEXT','Cc','IconMailbox',None)],
 'mensagem':[('canal','SELECT','Canal','IconBrandWhatsapp',opts_from('communications','hs_communication_channel_type'))],
}
for obj,fields in spec.items():
    for f in common+fields: ensure_field(obj,f[0],f[1],f[2],f[3],f[4])
    lab=dict((o[0],o[3]) for o in OBJS)[obj]; ic=dict((o[0],o[4]) for o in OBJS)[obj]
    for nm,lb,t in (('pessoa','Pessoa','person'),('empresa','Empresa','company'),('negocio','Negócio','opportunity')):
        ensure_field(obj,nm,'RELATION',lb,'IconLink',rel={'type':'MANY_TO_ONE','targetObjectMetadataId':ids[t],'targetFieldLabel':lab,'targetFieldIcon':ic})
for obj,extra in (('task',[('prioridade','SELECT','Prioridade','IconFlag',opts_from('tasks','hs_task_priority')),('tipoTarefa','SELECT','Tipo','IconTag',opts_from('tasks','hs_task_type'))]),('note',[])):
    for f in [('responsavel','SELECT','Responsável','IconUserCircle',RESP),('hubspotId','TEXT','ID HubSpot','IconHash',None),('dadosHubspot','RAW_JSON','Dados HubSpot','IconBraces',None)]+extra:
        ensure_field(obj,*f)
print('OK')
