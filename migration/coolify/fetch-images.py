import requests,hashlib,io,tarfile,json,concurrent.futures,time
from pathlib import Path
def fetch(url,headers,digest=None):
    for attempt in range(4):
        try:
            r=requests.get(url,headers=headers,timeout=45)
            r.raise_for_status()
            if digest and hashlib.sha256(r.content).hexdigest()!=digest.split(':')[1]: raise ValueError('checksum')
            return r.content
        except Exception as e:
            print(type(e).__name__,getattr(getattr(e,'response',None),'status_code',None),url.split('?')[0][:85],flush=True)
            if attempt==3: raise RuntimeError('download failed') from None
            time.sleep(2)
def pull(host,repo,tag):
    base='https://'+host+'/v2/'+repo+'/'
    headers={'Accept':'application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json'}
    if host=='ghcr.io':
        token=requests.get('https://ghcr.io/token?scope=repository:'+repo+':pull&service=ghcr.io',timeout=12).json()['token']
        headers['Authorization']='Bearer '+token
    doc=json.loads(fetch(base+'manifests/'+tag,headers))
    if 'manifests' in doc:
        d=next(i['digest'] for i in doc['manifests'] if i['platform']['architecture']=='amd64' and i['platform']['os']=='linux')
        doc=json.loads(fetch(base+'manifests/'+d,headers,d))
    blobs=[doc['config']]+doc['layers']
    print(repo,sum(b['size'] for b in blobs),flush=True)
    def blob(b):
        d=b['digest']
        p=Path(d.split(':')[1])
        if not p.exists(): p.write_bytes(fetch(base+'blobs/'+d,headers,d))
        return p
    with concurrent.futures.ThreadPoolExecutor(7) as pool: paths=list(pool.map(blob,blobs))
    ref=('ghcr.io/'+repo if host=='ghcr.io' else repo.split('/')[-1])+':'+tag
    name=repo.split('/')[-1]+'.tar'
    with tarfile.open(name,'w') as tar:
        for p in paths: tar.add(p,arcname=p.name)
        manifest=json.dumps([{'Config':paths[0].name,'Layers':[p.name for p in paths[1:]],'RepoTags':[ref]}]).encode()
        info=tarfile.TarInfo('manifest.json')
        info.size=len(manifest)
        tar.addfile(info,io.BytesIO(manifest))
    print('Ready',name,flush=True)
with concurrent.futures.ThreadPoolExecutor(3) as pool:
    jobs=[pool.submit(pull,*args) for args in [('ghcr.io','coollabsio/coolify','4.7.10'),('mirror.gcr.io','library/postgres','15-alpine'),('mirror.gcr.io','library/redis','7-alpine')]]
    for j in jobs: j.result()
