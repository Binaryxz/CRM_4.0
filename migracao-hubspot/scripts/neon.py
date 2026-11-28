import json,urllib.request,time
U=open('/tmp/claude-0/-home-user/7f254408-2553-5e0f-ad78-af4275bee129/scratchpad/vs/.neon_url').read().strip()
H="https://ep-curly-sun-b4rks4p5.c-6.us-east-2.aws.neon.tech/sql"
def sql(q,params=None):
    for i in range(5):
        r=urllib.request.Request(H,method="POST",headers={"Neon-Connection-String":U,"Content-Type":"application/json"},data=json.dumps({"query":q,"params":params or []}).encode())
        try: return json.loads(urllib.request.urlopen(r,timeout=120).read())
        except urllib.error.HTTPError as e:
            b=e.read().decode(errors='replace')
            if e.code>=500: time.sleep(3*(i+1)); continue
            raise RuntimeError(b[:500])
    raise RuntimeError('neon gave up')
