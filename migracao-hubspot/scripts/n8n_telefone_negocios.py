# n8n flow "[Vendas Soberana] Telefone nos negócios" — every 10 min copies the point of contact's phones into the
# deal field "Telefone do contato" (telefoneContato), so deals can be filtered by phone. The value has the
# formatted number and the digits with and without country code ("+55 11987654321 · 5511987654321 · 11987654321"),
# plus additional phones, so any way of typing matches a "contém" filter. Only rows whose value changed are written,
# straight in the database (no API calls, no workflow triggers).
# usage: n8n_telefone_negocios.py > flow.json
import json,uuid
U=lambda:str(uuid.uuid4())
PG={'postgres':{'id':'WehpHDkMrGNP9XST','name':'Vendas Soberana CRM (Neon)'}}
S='workspace_3opw4hkf9s48qnyr2iw2ib9wa'
SQL=f'''WITH v AS (
  SELECT o.id,
    NULLIF(concat_ws(' · ',
      NULLIF(trim(concat(p."phonesPrimaryPhoneCallingCode", ' ', p."phonesPrimaryPhoneNumber")), ''),
      NULLIF(regexp_replace(concat(p."phonesPrimaryPhoneCallingCode", p."phonesPrimaryPhoneNumber"), '\\D', '', 'g'), ''),
      NULLIF(regexp_replace(coalesce(p."phonesPrimaryPhoneNumber", ''), '\\D', '', 'g'), ''),
      NULLIF(regexp_replace(coalesce(p."phonesAdditionalPhones"::text, ''), '[^0-9,]', '', 'g'), '')
    ), '') AS tel
  FROM {S}."opportunity" o LEFT JOIN {S}."person" p ON p.id = o."pointOfContactId"
  WHERE o."deletedAt" IS NULL
)
UPDATE {S}."opportunity" AS o SET "telefoneContato" = v.tel
FROM v WHERE o.id = v.id AND o."telefoneContato" IS DISTINCT FROM v.tel'''
nodes=[
 {'id':U(),'name':'A cada 10 min','type':'n8n-nodes-base.scheduleTrigger','typeVersion':1.2,'position':[0,0],
  'parameters':{'rule':{'interval':[{'field':'minutes','minutesInterval':10}]}}},
 {'id':U(),'name':'Copia telefones','type':'n8n-nodes-base.postgres','typeVersion':2.5,'position':[220,0],'credentials':PG,
  'parameters':{'operation':'executeQuery','query':SQL,'options':{}}},
]
conn={'A cada 10 min':{'main':[[{'node':'Copia telefones','type':'main','index':0}]]}}
print(json.dumps({'name':'[Vendas Soberana] Telefone nos negócios','nodes':nodes,'connections':conn,
                  'settings':{'executionOrder':'v1','timezone':'America/Sao_Paulo'}},ensure_ascii=False,indent=1))
