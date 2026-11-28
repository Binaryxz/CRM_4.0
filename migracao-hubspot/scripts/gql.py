import json,sys,urllib.request
T=open('/tmp/claude-0/-home-user/7f254408-2553-5e0f-ad78-af4275bee129/scratchpad/vs/.twenty_key').read().strip()
def gql(q,v=None,ep='metadata'):
    r=urllib.request.Request(f"https://sales.app.runonflux.io/{ep}",method="POST",headers={"Authorization":"Bearer "+T,"Content-Type":"application/json"},data=json.dumps({"query":q,"variables":v or {}}).encode())
    try: return json.loads(urllib.request.urlopen(r,timeout=120).read())
    except urllib.error.HTTPError as e: return json.loads(e.read() or b'{}')
