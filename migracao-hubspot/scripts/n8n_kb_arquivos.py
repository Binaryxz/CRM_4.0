# n8n flow "[Vendas Soberana] Base de conhecimento: lê arquivos anexados" — every 10 min, files attached
# (aba Files) to a CRM "Base de conhecimento" article are downloaded, their text extracted (PDF, HTML,
# and as plain text: TXT, MD, CSV) and written to the article's "Texto dos arquivos" field, which the copiloto (Felipe) reads.
# Each attachment is processed once (staticData keeps the ids); re-uploading creates a new attachment.
# usage: n8n_kb_arquivos.py > flow.json
import json,uuid
U=lambda:str(uuid.uuid4())
CRM={'httpHeaderAuth':{'id':'2MVt5hxyupiHB41N','name':'Vendas Soberana API'}}
B='https://sales.app.runonflux.io/rest'

NEW=r'''
const sd = $getWorkflowStaticData('global'); sd.done = sd.done || {};
const rows = (($json.data || {}).attachments) || [];
const out = [];
for (const a of rows) {
  if (!a.targetBaseConhecimentoId || sd.done[a.id]) continue;
  const f = Array.isArray(a.file) ? a.file[0] : (a.file || {});
  const url = (f && (f.url || f.signedUrl)) || (/^https?:/.test(a.fullPath || '') ? a.fullPath : null);
  const name = a.name || (f && f.label) || 'arquivo';
  const ext = ((f && f.extension) || name.split('.').pop() || '').replace('.', '').toLowerCase();
  if (!url) { sd.done[a.id] = 'sem-url'; continue; }
  out.push({ json: { id: a.id, articleId: a.targetBaseConhecimentoId, name, ext, url } });
}
return out.slice(0, 10);
'''
TEXT=r'''
const meta = $('Arquivos novos').item.json;
let text = $json.text || $json.data || '';
if (typeof text !== 'string') text = JSON.stringify(text);
text = text.replace(/\u0000/g, '').replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').trim();
return [{ json: { ...meta, text: text.slice(0, 200000) } }];
'''
MERGE=r'''
const f = $('Texto do arquivo').item.json;
const art = (($json.data || {}).baseConhecimento) || {};
const marker = `### Arquivo: ${f.name}`;
// replace this file's previous section (same name), keep the others
const parts = String(art.textoArquivos || '').split(/\n(?=### Arquivo: )/).filter(p => p.trim() && !p.startsWith(marker));
parts.push(`${marker}\n${f.text || '(sem texto extraível — se for imagem/scan, envie como texto ou PDF com texto)'}`);
const sd = $getWorkflowStaticData('global'); sd.done = sd.done || {}; sd.done[f.id] = new Date().toISOString();
return [{ json: { articleId: f.articleId, body: { textoArquivos: parts.join('\n\n').slice(0, 900000) } } }];
'''
def http(name,method,url,pos,body=None,extra=None,cred=CRM):
    p={'method':method,'url':url,'options':{'timeout':120000}}
    if cred: p.update({'authentication':'genericCredentialType','genericAuthType':'httpHeaderAuth'})
    if body: p.update({'sendBody':True,'specifyBody':'json','jsonBody':body})
    if extra: p['options'].update(extra)
    n={'id':U(),'name':name,'type':'n8n-nodes-base.httpRequest','typeVersion':4.2,'position':pos,'retryOnFail':True,'maxTries':3,'waitBetweenTries':3000,'parameters':p}
    if cred: n['credentials']=cred
    return n
def code(name,js,pos): return {'id':U(),'name':name,'type':'n8n-nodes-base.code','typeVersion':2,'position':pos,'parameters':{'jsCode':js}}
def extract(name,op,pos): return {'id':U(),'name':name,'type':'n8n-nodes-base.extractFromFile','typeVersion':1,'position':pos,'onError':'continueRegularOutput',
                                  'parameters':{'operation':op,'binaryPropertyName':'data','options':{}}}
sw={'id':U(),'name':'Tipo do arquivo','type':'n8n-nodes-base.switch','typeVersion':3.2,'position':[800,0],
    'parameters':{'rules':{'values':[{'conditions':{'options':{'caseSensitive':False,'leftValue':'','typeValidation':'loose','version':2},'combinator':'and',
       'conditions':[{'id':U(),'leftValue':"={{ $('Arquivos novos').item.json.ext }}",'rightValue':v,'operator':{'type':'string','operation':'equals'}}]},
       'renameOutput':True,'outputKey':k} for k,v in (('PDF','pdf'),('HTML','html'))]},'options':{'fallbackOutput':'extra','renameFallbackOutput':'Texto'}}}
nodes=[
 {'id':U(),'name':'A cada 10 min','type':'n8n-nodes-base.scheduleTrigger','typeVersion':1.2,'position':[0,0],'parameters':{'rule':{'interval':[{'field':'minutes','minutesInterval':10}]}}},
 http('CRM: anexos da base','GET',"={{ '"+B+"/attachments?limit=200&order_by=createdAt[DescNullsLast]&filter=' + encodeURIComponent('targetBaseConhecimentoId[is]:NOT_NULL') }}",[200,0]),
 code('Arquivos novos',NEW,[400,0]),
 http('Baixa o arquivo','GET','={{ $json.url }}',[600,0],extra={'response':{'response':{'responseFormat':'file','outputPropertyName':'data'}}},cred=None),
 sw,
 extract('Lê PDF','pdf',[1000,-100]), extract('Lê HTML','html',[1000,0]), extract('Lê texto','text',[1000,100]),
 code('Texto do arquivo',TEXT,[1200,0]),
 http('CRM: artigo','GET',"={{ '"+B+"/basesConhecimento/' + $json.articleId }}",[1400,0]),
 code('Junta no artigo',MERGE,[1600,0]),
 http('CRM: grava texto','PATCH',"={{ '"+B+"/basesConhecimento/' + $json.articleId }}",[1800,0],'={{ JSON.stringify($json.body) }}'),
]
c=lambda a,b,i=0:(a,i,b)
links=[c('A cada 10 min','CRM: anexos da base'),c('CRM: anexos da base','Arquivos novos'),c('Arquivos novos','Baixa o arquivo'),c('Baixa o arquivo','Tipo do arquivo'),
       c('Tipo do arquivo','Lê PDF',0),c('Tipo do arquivo','Lê HTML',1),c('Tipo do arquivo','Lê texto',2),
       c('Lê PDF','Texto do arquivo'),c('Lê HTML','Texto do arquivo'),c('Lê texto','Texto do arquivo'),
       c('Texto do arquivo','CRM: artigo'),c('CRM: artigo','Junta no artigo'),c('Junta no artigo','CRM: grava texto')]
conn={}
for a,i,b in links:
    m=conn.setdefault(a,{'main':[]})['main']
    while len(m)<=i: m.append([])
    m[i].append({'node':b,'type':'main','index':0})
print(json.dumps({'name':'[Vendas Soberana] Base de conhecimento: lê arquivos anexados','nodes':nodes,'connections':conn,
                  'settings':{'executionOrder':'v1','timezone':'America/Sao_Paulo'}},ensure_ascii=False,indent=1))
