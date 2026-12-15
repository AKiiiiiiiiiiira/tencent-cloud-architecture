import requests,secrets,os,pathlib
os.umask(0o077)
f=pathlib.Path('/root/studio-umami-admin.txt')
if not f.exists():f.write_text(secrets.token_urlsafe(24)+'\n')
pw=f.read_text().strip()
base='http://127.0.0.1:18083/api/'
s=requests.Session()
def login(password):
 r=s.post(base+'auth/login',json=dict(username='admin',password=password),timeout=12)
 if not r.ok:return False
 s.headers.update({'Authorization':'Bearer '+r.json()['token']})
 return True
if not login(pw):
 assert login('umami')
 r=s.post(base+'me/password',json=dict(currentPassword='umami',newPassword=pw),timeout=12)
 print('password change',r.status_code)
 assert r.ok and login(pw)
r=s.get(base+'websites',timeout=12)
r.raise_for_status()
items=r.json()['data']
if not items:
 r=s.post(base+'websites',json=dict(name='Studio Hub',domain='studio.example.com'),timeout=10)
 if not r.ok:print(r.status_code,r.text[:160]);raise SystemExit(1)
 items=[r.json()]
print([(w['name'],w['id']) for w in items])