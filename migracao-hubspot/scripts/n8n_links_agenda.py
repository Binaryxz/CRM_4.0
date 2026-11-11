# n8n flow "[Vendas Soberana] Links de agenda nos negócios" — every 10 min fills the deal field
# "Agendar reunião" (LINKS) with one Cal.com link per seller ("Agenda Gabriel", "Agenda Aline"…), the deal's
# owner first. The link opens that seller's booking page with free slots, contact name/e-mail prefilled and
# metadata[dealId]; the booking comes back through "[Vendas Soberana] Agendamento Cal.com → CRM", which
# records the Reunião on this deal and sends Felipe to the call.
# Written straight in the database (no API calls: no workflow triggers, no Redis load). Only open deals;
# links are rebuilt when the deal or its contact changed in the last 20 minutes.
# usage: n8n_links_agenda.py > flow.json
import json,uuid
U=lambda:str(uuid.uuid4())
PG={'postgres':{'id':'WehpHDkMrGNP9XST','name':'Vendas Soberana CRM (Neon)'}}
S='workspace_3opw4hkf9s48qnyr2iw2ib9wa'
# CRM "Responsável" option -> Cal.com user and event type; add a seller here once their Cal.com is set up
SELLERS=[
 {'key':'GABRIEL_SANTOS','label':'Agenda Gabriel','user':'gabriel-oliveira-santos-enmyg1','slug':'reuniao-binary-xz'},
 {'key':'ALINE_CRISTINA_VIEIRA','label':'Agenda Aline','user':'aline-cristina-vieira-mdimii','slug':'30min'},
]
CLOSED=['NEGOCIO_PERDIDO','NEGOCIO_FECHADO','CONTRATO','CONTRATO_ENVIADO','ACCOUNT_MANAGEMENT','RELACIONAMENTO','MQL_INATIVO','TARGET_OUTBOUND']
SELECT=f'''SELECT o.id, o.responsavel::text AS resp, o."agendarReuniaoPrimaryLinkUrl" AS link,
  o."agendarReuniaoSecondaryLinks"::text AS sec, p."nameFirstName" AS fn, p."nameLastName" AS ln, p."emailsPrimaryEmail" AS email
FROM {S}."opportunity" o LEFT JOIN {S}."person" p ON p.id = o."pointOfContactId"
WHERE o."deletedAt" IS NULL AND o.stage::text NOT IN ({",".join("'"+x+"'" for x in CLOSED)})
  AND (coalesce(o."agendarReuniaoPrimaryLinkUrl",'') = '' OR o."updatedAt" > now() - interval '20 minutes'
       OR p."updatedAt" > now() - interval '20 minutes')
LIMIT 3000'''
BUILD=r'''
const SELLERS = %SELLERS%;
const q = s => "'" + String(s).replace(/'/g, "''") + "'";
const rows = $input.all().map(i => i.json).filter(r => r.id);
const changed = [];
for (const r of rows) {
  const name = [r.fn, r.ln].filter(Boolean).join(' ').replace(/\s*-\s*\[BC\]\s*$/, '');
  const link = s => {
    // n8n's Code sandbox has no URL class: build the query string by hand
    const qs = [name ? 'name=' + encodeURIComponent(name) : '', r.email ? 'email=' + encodeURIComponent(r.email) : '',
                'metadata%5BdealId%5D=' + encodeURIComponent(r.id)].filter(Boolean).join('&');
    return { primaryLinkUrl: `https://cal.com/${s.user}/${s.slug}?${qs}`, primaryLinkLabel: s.label };
  };
  // deal owner's calendar first, then the other sellers
  const order = SELLERS.slice().sort((a, b) => (b.key === r.resp) - (a.key === r.resp));
  const all = order.map(link);
  const primary = all[0], secondary = all.slice(1).map(l => ({ url: l.primaryLinkUrl, label: l.primaryLinkLabel }));
  const sec = JSON.stringify(secondary);
  if (r.link === primary.primaryLinkUrl && (r.sec || '[]').replace(/\s/g, '') === sec.replace(/\s/g, '')) continue;
  changed.push(`(${q(r.id)}::uuid, ${q(primary.primaryLinkUrl)}, ${q(primary.primaryLinkLabel)}, ${q(sec)}::jsonb)`);
}
if (!changed.length) return [];
const out = [];
for (let i = 0; i < changed.length; i += 300) {
  out.push({ json: { n: Math.min(300, changed.length - i), sql:
    `UPDATE %S%."opportunity" AS o SET "agendarReuniaoPrimaryLinkUrl" = v.url, "agendarReuniaoPrimaryLinkLabel" = v.label, "agendarReuniaoSecondaryLinks" = v.sec
     FROM (VALUES ${changed.slice(i, i + 300).join(',')}) AS v(id, url, label, sec) WHERE o.id = v.id` } });
}
return out;
'''.replace('%SELLERS%',json.dumps(SELLERS)).replace('%S%',S)
nodes=[
 {'id':U(),'name':'A cada 10 min','type':'n8n-nodes-base.scheduleTrigger','typeVersion':1.2,'position':[0,0],'parameters':{'rule':{'interval':[{'field':'minutes','minutesInterval':10}]}}},
 {'id':U(),'name':'Negócios abertos','type':'n8n-nodes-base.postgres','typeVersion':2.5,'position':[200,0],'credentials':PG,
  'parameters':{'operation':'executeQuery','query':SELECT,'options':{}}},
 {'id':U(),'name':'Monta links','type':'n8n-nodes-base.code','typeVersion':2,'position':[400,0],'parameters':{'jsCode':BUILD}},
 {'id':U(),'name':'Grava links','type':'n8n-nodes-base.postgres','typeVersion':2.5,'position':[600,0],'credentials':PG,
  'parameters':{'operation':'executeQuery','query':'={{ $json.sql }}','options':{}}},
]
conn={'A cada 10 min':{'main':[[{'node':'Negócios abertos','type':'main','index':0}]]},
      'Negócios abertos':{'main':[[{'node':'Monta links','type':'main','index':0}]]},
      'Monta links':{'main':[[{'node':'Grava links','type':'main','index':0}]]}}
print(json.dumps({'name':'[Vendas Soberana] Links de agenda nos negócios','nodes':nodes,'connections':conn,
                  'settings':{'executionOrder':'v1','timezone':'America/Sao_Paulo'}},ensure_ascii=False,indent=1))
