import json,sys
S="/tmp/claude-0/-home-user-AI-power/b77dcec1-6e84-532d-bedd-0890414df448/scratchpad/fupnew"; tag=sys.argv[1]
l=json.load(open(f"{S}/{tag}.json")); d=json.load(open(f"{S}/drafts_{tag}.json")); s=json.load(open(f"{S}/skips_{tag}.json"))
base=int(sys.argv[2])
q=lambda x: "$q$"+(x or "")+"$q$"
out=["BEGIN;"]
for i,c in enumerate(l):
  k=str(c["display_id"]); ag=c["atribuido"] or c["ultimo_agente"] or ""
  if k in d: st,msg,rs="pending",d[k],None
  elif k in s: st,msg,rs="skipped","(pulado)",s[k]
  else: continue
  out.append(f"INSERT INTO n8n_fup_new (display_id,lead,phone,agent,message,snapshot_msg_id,priority,status,skip_reason) VALUES ({c['display_id']},{q(c['lead'])},{q(c['phone'])},{q(ag)},{q(msg)},{c['snap']},{base+i},'{st}',{q(rs) if rs else 'NULL'}) ON CONFLICT (display_id) DO NOTHING;")
out.append("COMMIT;")
open(f"{S}/insert_{tag}.sql","w").write("\n".join(out)); print(len(out)-2,"linhas")
