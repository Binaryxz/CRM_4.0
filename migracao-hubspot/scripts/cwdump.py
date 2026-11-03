# Read-only Chatwoot dump through the API: contacts, conversations and the last
# messages of each conversation, for the sales accounts. Resumable (cw/state.json).
# usage: cwdump.py <account> contacts|conversations|messages
import json,sys,os,time,urllib.request,urllib.parse,threading
from concurrent.futures import ThreadPoolExecutor
D=os.path.dirname(os.path.abspath(__file__)); C=D+'/cw'; os.makedirs(C,exist_ok=True)
T=open(D+'/.chatwoot_token').read().strip(); B='https://chat.binaryxz.com/api/v1'
STF=C+'/state.json'; st=json.load(open(STF)) if os.path.exists(STF) else {}
LOCK=threading.Lock()
def save():
    with LOCK: json.dump(st,open(STF+'.tmp','w')); os.replace(STF+'.tmp',STF)
def log(*a): print(time.strftime('%H:%M:%S'),*a,flush=True)
def get(path,params=None):
    url=B+path+('?'+urllib.parse.urlencode(params) if params else '')
    for i in range(6):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(url,headers={'api_access_token':T}),timeout=90).read())
        except urllib.error.HTTPError as e:
            if e.code in (404,): return None
            time.sleep(3*(i+1))
        except Exception: time.sleep(3*(i+1))
    raise RuntimeError('chatwoot falhou: '+path)
acc=int(sys.argv[1]); what=sys.argv[2]; k=f'{acc}:{what}'
if what in ('contacts','conversations'):
    page=st.get(k,0)+1; out=open(f'{C}/{acc}_{what}.jsonl','a')
    while True:
        if what=='contacts': d=get(f'/accounts/{acc}/contacts',{'page':page,'sort':'created_at'}); rows=(d or {}).get('payload',[])
        else: d=get(f'/accounts/{acc}/conversations',{'page':page,'status':'all','assignee_type':'all','sort_by':'created_at_asc'}); rows=((d or {}).get('data') or {}).get('payload',[])
        if not rows: break
        for r in rows: out.write(json.dumps(r,ensure_ascii=False)+'\n')
        out.flush(); st[k]=page; save()
        if page%50==0: log(k,'página',page)
        page+=1
    st[k+':done']=True; save(); log(k,'DONE')
elif what=='messages':
    convs={}
    for l in open(f'{C}/{acc}_conversations.jsonl'):
        x=json.loads(l); convs[x['id']]=x['id']
    done=set()
    mf=f'{C}/{acc}_messages.jsonl'
    if os.path.exists(mf):
        for l in open(mf):
            try: done.add(json.loads(l)['conversation_id'])
            except ValueError: pass
    todo=[c for c in convs if c not in done]; log('conversas',len(convs),'faltam',len(todo))
    out=open(mf,'a'); n=[0]
    def fetch(cid):
        msgs=[]; before=None
        for _ in range(3):  # up to ~60 messages (20 per call)
            d=get(f'/accounts/{acc}/conversations/{cid}/messages',{'before':before} if before else None)
            p=(d or {}).get('payload') or []
            if not p: break
            msgs=p+msgs; before=min(m['id'] for m in p)
            if len(p)<20: break
        slim=[{'id':m['id'],'t':m.get('created_at'),'type':m.get('message_type'),'private':m.get('private'),'content':(m.get('content') or '')[:2000],
               'sender':((m.get('sender') or {}).get('name')),'att':[a.get('file_type') for a in (m.get('attachments') or [])]} for m in msgs]
        with LOCK:
            out.write(json.dumps({'conversation_id':cid,'messages':slim},ensure_ascii=False)+'\n'); out.flush(); n[0]+=1
            if n[0]%500==0: log('mensagens: conversas',n[0],'/',len(todo))
    with ThreadPoolExecutor(6) as ex: list(ex.map(fetch,todo))
    log(k,'DONE',n[0])
