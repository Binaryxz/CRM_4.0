# Creates the CRM object "Base de conhecimento" (one row per article) that the call copiloto (Felipe)
# reads every 5 minutes: only rows with Ativo = sim are used. The team edits it in the CRM like any record.
# usage: base_conhecimento_setup.py [--seed <file.md> ...]   (seed: one article per "# " / "## " section)
import json,sys,os,re,urllib.request
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from gql import gql,T
def M(q,v=None):
    r=gql(q,v,'metadata')
    if r.get('errors'): raise RuntimeError(json.dumps(r['errors'],ensure_ascii=False)[:400])
    return r['data']
def objects(): return {e['node']['nameSingular']:e['node'] for e in gql('{objects(paging:{first:300}){edges{node{id nameSingular}}}}')['data']['objects']['edges']}
def fields(oid):
    r=gql('query($f:FieldFilter){fields(filter:$f,paging:{first:500}){edges{node{id name}}}}',{'f':{'objectMetadataId':{'eq':oid}}})['data']['fields']['edges']
    return {e['node']['name'] for e in r}
def add_field(oid,name,label,typ,desc,icon,extra=None):
    if name in fields(oid): return
    f={'objectMetadataId':oid,'type':typ,'name':name,'label':label,'description':desc,'icon':icon}
    if extra: f.update(extra)
    M('mutation($i:CreateOneFieldMetadataInput!){createOneField(input:$i){id}}',{'i':{'field':f}}); print('campo criado:',name)

CATS=[('PRODUTO','Produto','blue'),('PRECO','Preços e planos','green'),('TAXAS','Taxas e comparativos','turquoise'),
      ('EMPRESA','Empresa','purple'),('ESCOPO','O que fazemos / não fazemos','orange'),('OUTRO','Outro','gray')]
O=objects()
if 'baseConhecimento' not in O:
    M('mutation($i:CreateOneObjectInput!){createOneObject(input:$i){id}}',{'i':{'object':{'nameSingular':'baseConhecimento','namePlural':'basesConhecimento',
      'labelSingular':'Artigo da base','labelPlural':'Base de conhecimento','icon':'IconBook',
      'description':'O que o Felipe (bot das calls) sabe. Só artigos com Ativo = sim são usados; mudanças valem em até 5 minutos.'}}})
    print('objeto criado: Base de conhecimento'); O=objects()
oid=O['baseConhecimento']['id']
add_field(oid,'conteudo','Conteúdo','TEXT','Texto que o Felipe usa para responder (pode ser longo; tabelas em Markdown funcionam)','IconFileText')
add_field(oid,'categoria','Categoria','SELECT','Assunto do artigo','IconTag',
          {'options':[{'value':v,'label':l,'color':c,'position':i} for i,(v,l,c) in enumerate(CATS)],'defaultValue':"'OUTRO'"})
add_field(oid,'ativo','Ativo','BOOLEAN','Desligue para o Felipe ignorar o artigo sem apagar','IconToggleRight',{'defaultValue':True})
add_field(oid,'fonte','Fonte','TEXT','De onde veio (site, PDF, playbook…)','IconLink')
add_field(oid,'tipo','Tipo','SELECT','Conhecimento: o que o Felipe sabe. Instrução: como ele deve se comportar (vira parte do prompt)','IconAdjustments',
          {'options':[{'value':'CONHECIMENTO','label':'Conhecimento','color':'blue','position':0},
                      {'value':'INSTRUCAO','label':'Instrução (prompt)','color':'red','position':1}],'defaultValue':"'CONHECIMENTO'"})
add_field(oid,'textoArquivos','Texto dos arquivos','TEXT','Preenchido automaticamente com o texto dos arquivos anexados na aba Files (PDF, TXT, CSV, XLSX)','IconFileText')

def rest(method,path,body=None):
    r=urllib.request.Request('https://sales.app.runonflux.io/rest/'+path,method=method,headers={'Authorization':'Bearer '+T,'Content-Type':'application/json'},
                             data=json.dumps(body).encode() if body is not None else None)
    return json.loads(urllib.request.urlopen(r,timeout=60).read())

def guess(title,text):
    t=(title+' '+text[:400]).lower()
    if re.search(r'taxa|pix|boleto|cart[aã]o|antecipa|tap on phone|sub-adquir',t): return 'TAXAS'
    if re.search(r'plano|pre[cç]o|r\$',t): return 'PRECO'
    if re.search(r'n[aã]o operamos|o que podemos operar|escopo',t): return 'ESCOPO'
    if re.search(r'dossi|quem somos|imprensa|n[uú]meros|sobre a binary',t): return 'EMPRESA'
    if re.search(r'tech operations|fintech|lite|m[aá]quina|produto',t): return 'PRODUTO'
    return 'OUTRO'

if '--seed' in sys.argv:
    have={x['name'] for x in rest('GET','basesConhecimento?limit=200')['data']['basesConhecimento']}
    for f in sys.argv[sys.argv.index('--seed')+1:]:
        src=os.path.basename(f); txt=open(f).read()
        # split on top-level headings; small pieces are merged into the previous article
        parts=re.split(r'\n(?=#{1,2} )',txt); arts=[]
        for p in parts:
            p=p.strip()
            if not p: continue
            title=p.split('\n',1)[0].lstrip('# ').strip()[:120] or src
            if arts and len(p)<400: arts[-1][1]+='\n\n'+p; continue
            arts.append([title,p])
        for title,body in arts:
            name=title if title not in have else f'{title} ({src})'
            if name in have: continue
            for i in range(0,len(body),60000):  # TEXT limit safety: split very long articles
                chunk=body[i:i+60000]; n=name if i==0 else f'{name} (parte {i//60000+1})'
                rest('POST','basesConhecimento',{'name':n,'conteudo':chunk,'categoria':guess(title,chunk),'ativo':True,'fonte':src})
                have.add(n); print('artigo:',n[:70],len(chunk))
print('ok')
