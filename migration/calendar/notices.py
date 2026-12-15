"""Local editorial database. Only approved snapshots can leave this machine."""
import argparse,base64,datetime,hashlib,io,json,re,sqlite3,unicodedata
from pathlib import Path
from deploy import ssh

def connect(folder):
    folder.mkdir(exist_ok=True)
    db=sqlite3.connect(folder/'records.db')
    db.execute('CREATE TABLE IF NOT EXISTS notices (id TEXT PRIMARY KEY, fingerprint TEXT UNIQUE, draft TEXT, approved TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS sync (digest TEXT)')
    return db

def save(db,key,data,folder):
    if not re.fullmatch('[a-zA-Z0-9_-]{1,64}',key):raise ValueError('Invalid ID')
    row={k:data[k].strip() for k in ('date','title','publisher','details','deadline')}
    if not row['publisher'] or not row['title']:raise ValueError('Missing publisher or title')
    if datetime.date.fromisoformat(row['date']).isoformat()!=row['date']:raise ValueError('Use YYYY-MM-DD')
    if row['deadline']:
        datetime.datetime.strptime(row['deadline'],'%Y-%m-%d %H:%M' if ' ' in row['deadline'] else '%Y-%m-%d')
    if data.get('avatar'):
        from PIL import Image,ImageOps
        path=(folder/data['avatar']).resolve()
        if not path.is_relative_to(folder.resolve()):raise ValueError('Avatar outside private folder')
        with Image.open(path) as im:
            if max(im.size)>1024:raise ValueError('Use a cropped portrait')
            thumb=ImageOps.fit(im.convert('RGB'),(80,80))
            buf=io.BytesIO()
            thumb.save(buf,'JPEG',quality=85)
            row['avatar']='data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()
    fp=json.dumps([unicodedata.normalize('NFKC',''.join(row[k].split())).casefold() for k in ('publisher','date','title')])
    with db:
        db.execute('INSERT INTO notices VALUES (?,?,?,NULL) ON CONFLICT(id) DO UPDATE SET fingerprint=excluded.fingerprint,draft=excluded.draft',(key,fp,json.dumps(row)))

def approve(db,key,avatar=False):
    row=db.execute('SELECT draft FROM notices WHERE id=?',(key,)).fetchone()
    if not row:raise KeyError(key)
    event=json.loads(row[0])
    if not avatar:event.pop('avatar',None)
    with db:db.execute('UPDATE notices SET approved=? WHERE id=?',(json.dumps(event),key))

def withdraw(db,key):
    with db:
        if not db.execute('UPDATE notices SET approved=NULL WHERE id=?',(key,)).rowcount:raise KeyError(key)

def snapshot(db):
    events=[json.loads(r[0]) for r in db.execute('SELECT approved FROM notices WHERE approved IS NOT NULL ORDER BY id')]
    if len({(e['date'],e['publisher'],e['title']) for e in events})!=len(events):raise ValueError('Duplicate public event')
    events.sort(key=lambda e:(e['date'],e['deadline'] or 'z'))
    return (json.dumps(events,ensure_ascii=False)+'\n').encode()

def publish(db):
    body=snapshot(db)
    old=db.execute('SELECT digest FROM sync').fetchone()
    expected=old[0] if old else hashlib.sha256(b'[]\n').hexdigest()
    digest=hashlib.sha256(body).hexdigest()
    ssh(f"""set -eu
cd /srv/studio-calendar/public
exec 9<.
flock -x 9
actual=$(sha256sum events.json | cut -d' ' -f1)
tmp=$(sudo mktemp .incoming.XXXXXXXX)
trap 'sudo unlink "$tmp"' EXIT
sudo tee "$tmp" >/dev/null
echo '{digest}  '"$tmp" | sudo sha256sum -c -
test "$actual" = '{expected}' || test "$actual" = '{digest}' || exit 42
sudo chmod 644 "$tmp"
sudo mv "$tmp" events.json
trap - EXIT
""",body)
    with db:
        db.execute('DELETE FROM sync')
        db.execute('INSERT INTO sync VALUES (?)',(digest,))

if __name__=='__main__':
    folder=Path(__file__).resolve().parent/'private'
    db=connect(folder)
    cli=argparse.ArgumentParser()
    sub=cli.add_subparsers(dest='action',required=True)
    for verb in ('save','approve','withdraw'):
        cmd=sub.add_parser(verb)
        cmd.add_argument('id')
        if verb=='approve':
            cmd.add_argument('--public-confirmed',action='store_true',required=True)
            cmd.add_argument('--avatar-confirmed',action='store_true')
    sub.add_parser('preview')
    sub.add_parser('publish')
    sub.add_parser('list')
    a=cli.parse_args()
    if a.action=='save':
        if not re.fullmatch('[a-zA-Z0-9_-]{1,64}',a.id):cli.error('Invalid ID')
        save(db,a.id,json.loads((folder/(a.id+'.json')).read_text(encoding='utf-8-sig')),folder)
    elif a.action=='approve':approve(db,a.id,a.avatar_confirmed)
    elif a.action=='withdraw':withdraw(db,a.id)
    elif a.action=='preview':print(snapshot(db).decode())
    elif a.action=='publish':publish(db)
    else:
        for key,draft,approved in db.execute('SELECT id,draft,approved FROM notices'):
            item=json.loads(draft)
            print(key,item['date'],item['title'],'approved snapshot exists' if approved else 'private')
