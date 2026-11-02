import json,os,glob,subprocess,numpy as np,time
from faster_whisper import WhisperModel
S="/tmp/claude-0/-home-user-AI-power/b77dcec1-6e84-532d-bedd-0890414df448/scratchpad"; cache=S+"/fupnew/transcricoes.json"
tr=json.load(open(cache)) if os.path.exists(cache) else {}
files=sorted(glob.glob(S+"/audios/files/*.audio"))
todo=[f for f in files if f.split("_")[-1].split(".")[0] not in tr]
print("pendentes",len(todo),flush=True)
m=WhisperModel("small",device="cpu",compute_type="int8",cpu_threads=os.cpu_count())
for f in todo:
  try:
    raw=subprocess.run(["ffmpeg","-nostdin","-loglevel","error","-i",f,"-f","s16le","-ac","1","-ar","16000","-"],capture_output=True,check=True).stdout
    a=np.frombuffer(raw,np.int16).astype(np.float32)/32768.0
    segs,_=m.transcribe(a,language="pt",vad_filter=True)
    tr[f.split("_")[-1].split(".")[0]]=" ".join(s.text.strip() for s in segs)
  except Exception as e: tr[f.split("_")[-1].split(".")[0]]="(áudio ilegível)"
  json.dump(tr,open(cache+".tmp","w"),ensure_ascii=False); os.replace(cache+".tmp",cache)
print("ok",len(tr),flush=True)
