# n8n flow "[Vendas Soberana] Felipe aprende com as calls": every hour reads the new call transcripts (notes
# "Transcrição — …" written by the end-of-call flow), compares them with the knowledge base and creates SUGGESTED
# articles (Ativo = não, fonte "Sugestão da call: …") with facts said in the call that the base doesn't have.
# The team reviews and switches on what is right; nothing enters Felipe's answers by itself.
# usage: n8n_kb_aprende.py <ia webhook url> <x-vs-key> > flow.json
import json,sys,uuid
U=lambda:str(uuid.uuid4())
ia_url,ia_key=sys.argv[1:3]
CRM={'httpHeaderAuth':{'id':'2MVt5hxyupiHB41N','name':'Vendas Soberana API'}}
B='https://sales.app.runonflux.io/rest'
NEW=r'''
const sd = $getWorkflowStaticData('global');
const since = sd.last || new Date(Date.now() - 24 * 3600e3).toISOString();
sd.next = new Date().toISOString();
const notes = (($('Transcrições novas').first().json.data || {}).notes || []).filter(n => n.createdAt > since);
const kb = (($('Base atual').first().json.data || {}).basesConhecimento || [])
  .map(a => `- ${a.name}: ${String(a.conteudo || '').slice(0, 300).replace(/\s+/g, ' ')}`).join('\n').slice(0, 40000);
const SYS = 'Você mantém a base de conhecimento do Felipe, assistente das calls de vendas da Binary XZ (software sob medida, '
 + 'Tech Operations, Fintech OS, banco digital white label). Leia a transcrição e a lista do que a base já tem. Extraia SÓ fatos '
 + 'novos e úteis para responder clientes (preços, prazos, funcionalidades, integrações, processos, objeções e boas respostas) '
 + 'ditos pela equipe da Binary XZ na call e que NÃO estejam na base. Nada inventado: cada item precisa de um trecho literal da '
 + 'transcrição como evidência. Ignore conversa social, dados pessoais do cliente e o que já está na base. Se não houver nada, '
 + 'devolva lista vazia. Responda SOMENTE JSON: {"artigos":[{"titulo":"curto","categoria":"PRODUTO|PRECO|TAXAS|EMPRESA|ESCOPO|OUTRO",'
 + '"conteudo":"texto pronto para a base","evidencia":"trecho literal"}]}';
return notes.slice(0, 5).map(n => {
  const md = ((n.bodyV2 || {}).markdown || '').slice(0, 60000);
  return { json: { title: n.title, body: { messages: [
    { role: 'system', content: SYS },
    { role: 'user', content: 'BASE ATUAL:\n' + kb + '\n\nCALL: ' + n.title + '\n' + md } ] } } };
});
'''
BUILD=r'''
const out = [];
for (const item of $input.all()) {
  const call = $('Prepara').all()[item.index ?? 0]?.json.title || 'call';
  let a = []; try { a = JSON.parse(item.json.content || '{}').artigos || []; } catch (e) {}
  for (const x of a.slice(0, 8)) {
    if (!x.titulo || !x.conteudo || !x.evidencia) continue;
    out.push({ json: { body: { name: ('Sugestão: ' + x.titulo).slice(0, 120), categoria: x.categoria || 'OUTRO', ativo: false,
      tipo: 'CONHECIMENTO', fonte: ('Sugestão da call: ' + call).slice(0, 200),
      conteudo: x.conteudo + '\n\nEvidência (trecho da call): "' + x.evidencia + '"' } } });
  }
}
$getWorkflowStaticData('global').last = $getWorkflowStaticData('global').next;
return out;
'''
def http(name,method,url,pos,body=None,cred=CRM,headers=None):
    p={'method':method,'url':url,'options':{'timeout':180000}}
    if cred: p.update({'authentication':'genericCredentialType','genericAuthType':'httpHeaderAuth'})
    if body: p.update({'sendBody':True,'specifyBody':'json','jsonBody':body})
    if headers: p.update({'sendHeaders':True,'headerParameters':{'parameters':[{'name':k,'value':v} for k,v in headers.items()]}})
    n={'id':U(),'name':name,'type':'n8n-nodes-base.httpRequest','typeVersion':4.2,'position':pos,'retryOnFail':True,'maxTries':3,'waitBetweenTries':5000,'parameters':p}
    if cred: n['credentials']=cred
    return n
code=lambda name,js,pos:{'id':U(),'name':name,'type':'n8n-nodes-base.code','typeVersion':2,'position':pos,'parameters':{'jsCode':js}}
nodes=[
 {'id':U(),'name':'A cada hora','type':'n8n-nodes-base.scheduleTrigger','typeVersion':1.2,'position':[0,0],'parameters':{'rule':{'interval':[{'field':'hours','hoursInterval':1}]}}},
 http('Transcrições novas','GET',"={{ '"+B+"/notes?limit=20&order_by=createdAt[DescNullsLast]&filter=' + encodeURIComponent('title[like]:Transcrição —%') }}",[200,0]),
 http('Base atual','GET',B+'/basesConhecimento?limit=200',[400,0]),
 code('Prepara',NEW,[600,0]),
 http('IA compara com a base','POST',ia_url,[800,0],'={{ JSON.stringify($json.body) }}',cred=None,headers={'x-vs-key':ia_key}),
 code('Monta sugestões',BUILD,[1000,0]),
 http('Cria sugestão no CRM','POST',B+'/basesConhecimento',[1200,0],'={{ JSON.stringify($json.body) }}'),
]
names=[n['name'] for n in nodes]
conn={a:{'main':[[{'node':b,'type':'main','index':0}]]} for a,b in zip(names,names[1:])}
print(json.dumps({'name':'[Vendas Soberana] Felipe aprende com as calls','nodes':nodes,'connections':conn,
                  'settings':{'executionOrder':'v1','timezone':'America/Sao_Paulo'}},ensure_ascii=False,indent=1))
