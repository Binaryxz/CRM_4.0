import json,sys,subprocess,os,urllib.request
S="/tmp/claude-0/-home-user-AI-power/b77dcec1-6e84-532d-bedd-0890414df448/scratchpad"; F=S+"/fupnew"
n=int(sys.argv[1]); tag=sys.argv[2]
q=open(F+"/export.sql").read().replace("LIMITE",str(n)).replace("\n"," ")
subprocess.run(["timeout","110","python3",S+"/pexec.py","pgvector_pgvector",f'psql -U postgres -d chatwoot -tA -o /tmp/fup_lote.json -c "{q}"',"90"],check=True,capture_output=True)
subprocess.run(["python3",S+"/pfetch.py","pgvector_pgvector","/tmp/fup_lote.json",f"{F}/{tag}.json"],check=True,capture_output=True)
d=json.load(open(f"{F}/{tag}.json")) or []
# audio: download lead audios via Chatwoot API and transcribe locally
T=os.environ["CHATWOOT_TOKEN"]; os.makedirs(S+"/audios/files",exist_ok=True)
todo=[]
for c in d:
  ids={m["id"] for m in c["msgs"] if m["quem"]=="LEAD" and m["anexos"] and "audio" in m["anexos"]}
  if not ids: continue
  api=json.load(urllib.request.urlopen(urllib.request.Request(f"https://chat.binaryxz.com/api/v1/accounts/2/conversations/{c['display_id']}/messages",headers={"api_access_token":T})))["payload"]
  for m in api:
    if m["id"] in ids:
      for a in m.get("attachments") or []:
        if a.get("file_type")=="audio":
          p=f"{S}/audios/files/{c['display_id']}_{m['id']}.audio"
          try:
            if not os.path.exists(p): open(p,"wb").write(urllib.request.urlopen(a["data_url"]).read())
            todo.append(p)
          except Exception: pass
json.dump(d,open(f"{F}/{tag}.json","w"),ensure_ascii=False)
print(len(d),"conversas |",len(todo),"áudios baixados")
