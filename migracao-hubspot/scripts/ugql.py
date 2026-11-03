import json,urllib.request,os,time
D=os.path.dirname(os.path.abspath(__file__)); O='https://sales.app.runonflux.io'
def _post(ep,q,v,tok=None):
    h={'Content-Type':'application/json'}
    if tok: h['Authorization']='Bearer '+tok
    r=urllib.request.Request(f'{O}/{ep}',method='POST',headers=h,data=json.dumps({'query':q,'variables':v or {}}).encode())
    try: return json.loads(urllib.request.urlopen(r,timeout=120).read())
    except urllib.error.HTTPError as e: return json.loads(e.read() or b'{}')
def refresh():
    rt=open(D+'/.user_refresh').read().strip()
    r=_post('metadata','mutation($t:String!){renewToken(appToken:$t){tokens{accessOrWorkspaceAgnosticToken{token} refreshToken{token}}}}',{'t':rt})
    t=r['data']['renewToken']['tokens']
    open(D+'/.user_token','w').write(t['accessOrWorkspaceAgnosticToken']['token']); open(D+'/.user_refresh','w').write(t['refreshToken']['token'])
def ugql(q,v=None,ep='graphql'):
    for i in range(2):
        r=_post(ep,q,v,open(D+'/.user_token').read().strip())
        errs=r.get('errors') or []
        if errs and any('xpired' in json.dumps(e) or 'UNAUTHENTICATED' in json.dumps(e) for e in errs) and i==0: refresh(); continue
        return r
