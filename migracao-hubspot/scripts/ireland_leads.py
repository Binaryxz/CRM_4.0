# Registers every Chatwoot "Binary XZ - Ireland" (account 8) contact as a lead in the CRM:
# person (created when missing) + a deal in "Pipeline Irlanda - Inbound" / Lead when the
# person has no Ireland deal yet. Direct SQL (no workflow runs, no HubSpot push).
# usage: ireland_leads.py preview|apply
import json,sys,os,time,collections
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
import cwload as L
from neon import sql
S=L.S; OWNER='NATALIA_FARIAS'
contacts={}; convs=[]
for l in open(L.C+'/8_contacts.jsonl'): x=json.loads(l); x['_acc']=8; contacts[x['id']]=x
for l in open(L.C+'/8_conversations.jsonl'): x=json.loads(l); x['_acc']=8; convs.append(x)
for v in convs:
    s=(v.get('meta') or {}).get('sender') or {}
    if s.get('id') and s['id'] not in contacts: s['_acc']=8; contacts[s['id']]=s
has_conv={((v.get('meta') or {}).get('sender') or {}).get('id') for v in convs}
last_conv={}
for v in convs:
    sid=((v.get('meta') or {}).get('sender') or {}).get('id')
    if sid and (sid not in last_conv or (v.get('last_activity_at') or 0)>(last_conv[sid].get('last_activity_at') or 0)): last_conv[sid]=v
m,how=L.match_all(contacts)
ie_deal={r['p'] for r in sql(f'select distinct "pointOfContactId" p from {S}.opportunity where "deletedAt" is null and pipeline in (\'PIPELINE_IRLANDA_INBOUND\',\'PIPELINE_IRLANDA_SOCIAL_SELLING\') and "pointOfContactId" is not null')['rows']}
eligible={cid:c for cid,c in contacts.items() if c.get('phone_number') or c.get('email') or cid in has_conv}
new_people=[cid for cid in eligible if not m[cid]]
new_deals=[cid for cid in eligible if not m[cid] or m[cid] not in ie_deal]
print('contatos Chatwoot Irlanda:',len(contacts),'| com telefone/e-mail/conversa:',len(eligible))
print('já no CRM:',sum(1 for c in eligible if m[c]),dict(how))
print('contatos a criar:',len(new_people),'| negócios Irlanda a criar (Lead, responsável Natália):',len(new_deals))
if sys.argv[1]!='apply': sys.exit()
NOW=L.NOW(); BASE=L.BASE
people=[]; used=set(r['e'] for r in sql(f'select lower("emailsPrimaryEmail") e from {S}.person where coalesce("emailsPrimaryEmail",\'\')<>\'\'')['rows'])
for cid in new_people:
    c=contacts[cid]; name=(c.get('name') or '').strip() or (c.get('phone_number') or 'Sem nome'); parts=name.split(' ',1)
    d=L.digits(c.get('phone_number')); cc=num=cty=None
    if d.startswith('353'): cc,num,cty='+353',d[3:],'IE'
    elif d.startswith('55') and len(d)>=12: cc,num,cty='+55',d[2:],'BR'
    elif d.startswith('44'): cc,num,cty='+44',d[2:],'GB'
    elif d: cc,num='+'+d[:2],d[2:]
    e=(c.get('email') or '').lower() or None
    if e in used: e=None
    if e: used.add(e)
    pid=L.uid('person',cid); m[cid]=pid
    people.append({**BASE,'id':pid,'createdAt':L.ts(c.get('created_at')) or NOW,'updatedAt':NOW,'position':0.0,'nameFirstName':parts[0][:100],'nameLastName':(parts[1] if len(parts)>1 else '')[:100],
                   'emailsPrimaryEmail':e,'phonesPrimaryPhoneNumber':num,'phonesPrimaryPhoneCallingCode':cc,'phonesPrimaryPhoneCountryCode':cty,'telefoneOriginal':c.get('phone_number'),
                   'responsavel':OWNER,'chatwootContatoId':str(cid),'chatwootConta':'BINARY_XZ_IRELAND'})
for i in range(0,len(people),300): L.upsert('person',people[i:i+300])
deals=[]
for cid in new_deals:
    c=contacts[cid]; v=last_conv.get(cid); first=((c.get('name') or '').strip().split(' ')[0] or 'Lead')
    deals.append({**BASE,'id':L.uid('ie-deal',cid),'createdAt':L.ts((v or c).get('created_at')) or NOW,'updatedAt':NOW,'position':0.0,'name':f'{first} - [IE]',
                  'stage':'LEAD','pipeline':'PIPELINE_IRLANDA_INBOUND','responsavel':OWNER,'pointOfContactId':m[cid],
                  'chatwootEtiquetas':[L.key(x) for x in (v or {}).get('labels',[])] or None})
for i in range(0,len(deals),300): L.upsert('opportunity',deals[i:i+300])
print(time.strftime('%H:%M:%S'),'gravado: contatos',len(people),'| negócios',len(deals))
