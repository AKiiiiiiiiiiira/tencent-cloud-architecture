import requests,hashlib,concurrent.futures,time
from pathlib import Path
repo='umami-software/umami'
token=requests.get('https://ghcr.io/token?scope=repository:'+repo+':pull&service=ghcr.io',timeout=20).json()['token']
def part(args):
 d,a,b=args
 for i in range(4):
  try:
   with requests.get('https://ghcr.io/v2/'+repo+'/blobs/sha256:'+d,headers={'Authorization':'Bearer '+token,'Range':f'bytes={a}-{b}'},stream=True,timeout=75) as r:
    if r.status_code!=206 or not r.headers.get('Content-Range','').startswith(f'bytes {a}-{b}/'):
     print(r.status_code,r.headers.get('Content-Range'),flush=True);return None
    return r.content
  except Exception as e:print(type(e).__name__,flush=True)
for d,size in [('87aaee1f6667374a3b8e33a252954e01b1fac9749bb0c570022533b9120d13a1',56249638),('4c8ccec9d4c53a20e217c25647ad71a3795e2d2135e8daef2230e6738fc0c96b',55353415),('e94b53ce5ca25d30df274c3ae1a9b5b7951cb090a6312dd15037ea5ad77d9dc2',154494749)]:
 if Path(d).exists():continue
 step=8000000
 with concurrent.futures.ThreadPoolExecutor(5) as pool:
  parts=list(pool.map(part,[(d,a,min(a+step,size)-1) for a in range(0,size,step)]))
  if not all(parts):break
  data=b''.join(parts)
  assert hashlib.sha256(data).hexdigest()==d
  Path(d).write_bytes(data);print('ok',size,flush=True)