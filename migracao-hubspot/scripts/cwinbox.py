# Read-only Chatwoot download of the conversations (with messages and labels) of some inboxes,
# for the stage review. Resumable: skips conversations already saved.
# usage: cwinbox.py <account> <inbox_id> [<inbox_id> ...]
import json,sys,os,time,urllib.request,urllib.parse
from concurrent.futures import ThreadPoolExecutor
TOKEN=open('/tmp/claude-0/-home-user/7f254408-2553-5e0f-ad78-af4275bee129/scratchpad/vs/.chatwoot_token').read().strip()
OUT='/tmp/claude-0/-home-user/7f254408-2553-5e0f-ad78-af4275bee129/scratchpad/cwinbox'; os.makedirs(OUT,exist_ok=True)
BASE='https://chat.binaryxz.com/api/v1'
def get(path,params=None):
    url=BASE+path+('?'+urllib.parse.urlencode(params) if params else '')
    for attempt in range(6):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(url,headers={'api_access_token':TOKEN}),timeout=90).read())
        except urllib.error.HTTPError as error:
            if error.code==404: return None
            time.sleep(3*(attempt+1))
        except Exception: time.sleep(3*(attempt+1))
    raise RuntimeError('chatwoot falhou: '+path)
def messages(account,conversation_id):
    collected=[]; before=None
    while len(collected)<400:
        page=get(f'/accounts/{account}/conversations/{conversation_id}/messages',{'before':before} if before else None)
        batch=(page or {}).get('payload') or []
        if not batch: break
        collected=batch+collected; before=batch[0]['id']
        if len(batch)<20: break
    return [{'id':m['id'],'type':m.get('message_type'),'at':m.get('created_at'),'text':m.get('content'),'private':m.get('private'),
             'sender':(m.get('sender') or {}).get('name')} for m in collected if m.get('content')]
account=int(sys.argv[1])
for inbox in sys.argv[2:]:
    path=f'{OUT}/{account}_{inbox}.jsonl'
    done=set()
    if os.path.exists(path): done={json.loads(l)['id'] for l in open(path)}
    conversations=[]; page=1
    while True:
        data=(get(f'/accounts/{account}/conversations',{'inbox_id':inbox,'status':'all','page':page}) or {}).get('data',{})
        batch=data.get('payload') or []
        if not batch: break
        conversations+=batch; page+=1
    todo=[c for c in conversations if c['id'] not in done]
    print(time.strftime('%H:%M:%S'),'caixa',inbox,len(conversations),'conversas,',len(todo),'a baixar',flush=True)
    def fetch(c):
        sender=(c.get('meta') or {}).get('sender') or {}
        return {'id':c['id'],'inbox':int(inbox),'status':c.get('status'),'labels':c.get('labels') or [],'created':c.get('created_at'),
                'last':c.get('last_activity_at'),'contact_id':sender.get('id'),'contact_name':sender.get('name'),'phone':sender.get('phone_number'),
                'assignee':((c.get('meta') or {}).get('assignee') or {}).get('name'),'messages':messages(account,c['id'])}
    with open(path,'a') as out, ThreadPoolExecutor(4) as pool:
        for n,row in enumerate(pool.map(fetch,todo),1):
            out.write(json.dumps(row,ensure_ascii=False)+'\n')
            if n%250==0: print(time.strftime('%H:%M:%S'),'caixa',inbox,n,'/',len(todo),flush=True)
    print(time.strftime('%H:%M:%S'),'caixa',inbox,'pronta',flush=True)
