import subprocess, hashlib, io, tarfile, base64
from pathlib import Path

def ssh(command, data=None):
    subprocess.run(["ssh","-i",str(Path.home()/".ssh/studio_ed25519"),
                    "-o","IdentitiesOnly=yes","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes",
                    "ubuntu@studio.example.com",command],input=data,check=True)

if __name__=="__main__":
    buf=io.BytesIO()
    with tarfile.open(fileobj=buf,mode="w") as tar:
        for name in "Dockerfile server.py index.html style.css app.js".split():
            data=Path(name).read_bytes()
            entry=tarfile.TarInfo(name)
            entry.size=len(data)
            tar.addfile(entry,io.BytesIO(data))
    bundle=buf.getvalue()
    rev=hashlib.sha256(bundle).hexdigest()[:16]
    Path(rev+".tar").write_bytes(bundle)
    compose=Path("compose.yaml").read_text().replace("REVISION",rev)
    php=Path("deploy.php").read_text(encoding="utf8").replace("COMPOSE64",base64.b64encode(compose.encode()).decode())
    code=base64.b64encode(php.encode()).decode()
    print(rev,flush=True)
    ssh(f"""set -eu
sudo install -d -m755 /srv/studio-calendar/public
cd /srv/studio-calendar/public
if ! test -f events.json; then echo '[]' | sudo tee events.json >/dev/null; fi
sudo docker build -t studio-calendar:{rev} -
sudo docker exec coolify php artisan tinker --execute="$(echo {code} | base64 -d)"
""",bundle)
