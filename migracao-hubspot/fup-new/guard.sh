#!/bin/bash
# Pausa o fluxo se o número cair ou se os envios pela Evolution não forem entregues
S=/tmp/claude-0/-home-user-AI-power/b77dcec1-6e84-532d-bedd-0890414df448/scratchpad
E=https://evolution.binaryxz.com; AK=$(cat $S/NOVA_CHAVE_EVOLUTION.txt); K=$(cat $S/.n8nkey); W=$(cat $S/fupnew/.wfid); START=$(cat $S/fupnew/.guard_start)
pause(){ curl -sS -X POST -H "X-N8N-API-KEY: $K" https://workflow.binaryxz.com/api/v1/workflows/$W/deactivate >/dev/null; echo "PAUSADO: $1"; exit 0; }
while true; do
  st=$(curl -sS -m 20 -H "apikey: $AK" $E/instance/connectionState/new | python3 -c 'import json,sys;print(json.load(sys.stdin)["instance"]["state"])' 2>/dev/null || echo erro)
  [ "$st" != "open" ] && [ "$st" != "erro" ] && pause "instância new está '$st'"
  r=$(curl -sS -m 20 -X POST -H "apikey: $AK" -H 'Content-Type: application/json' -d '{"where":{"key":{"fromMe":true}},"limit":40}' "$E/chat/findMessages/new" | python3 -c '
import json,sys,time
now=time.time(); start=int(sys.argv[1]); recs=json.load(sys.stdin).get("messages",{}).get("records",[])
old=[m for m in recs if m.get("source")=="web" and int(m["messageTimestamp"])>=start and now-int(m["messageTimestamp"])>300]
ok=[m for m in old if any(u.get("status") in ("DELIVERY_ACK","READ","PLAYED") for u in (m.get("MessageUpdate") or []))]
print(len(old),len(ok))' $START 2>/dev/null)
  n=${r% *}; ok=${r#* }
  echo "ok: estado=$st entregues=$ok/$n" > $S/fupnew/guard_last.txt
  sleep 120
done
