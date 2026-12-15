import re, datetime as dt, gzip, subprocess, ipaddress, json, os
from pathlib import Path
from zoneinfo import ZoneInfo
now=dt.datetime.now(ZoneInfo("Asia/Shanghai"))
apps={'/':'工作室主页','/library/':'建筑分析图库','/brief/':'建筑设计情报中心','/studio-calendar/':'部门 Studio 日历','/moyu/':'摸鱼工位'}
days={}
out=Path('/srv/studio-stats')
rx=re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "GET (/[^? ]*)(?:\?[^ ]*)? (HTTP/[\d.]+)" (200|304) (\d+) "[^"]*" "([^"]*)"')
def logs():
    for f in sorted(Path('/var/log/nginx').glob('access.log*')):
        if not re.fullmatch(r'access\.log(?:\.\d+(?:\.gz)?)?',f.name): continue
        with (gzip.open if f.suffix=='.gz' else open)(f,'rt',errors='replace') as stream:
            for line in stream:
                m=rx.match(line)
                if not m: continue
                ip,ts,path,proto,status,size,ua=m.groups()
                if path not in apps or ip in ('127.0.0.1','::1','studio.example.com'):continue
                try:
                    ip=ipaddress.ip_address(ip)
                    day=dt.datetime.strptime(ts,'%d/%b/%Y:%H:%M:%S %z').astimezone(now.tzinfo).date()
                except ValueError:continue
                age=(now.date()-day).days
                if not 0<=age<7:continue
                days.setdefault(age,[]).append((path,ip))
                ua=re.sub(r'[^a-zA-Z0-9_ ./();:+,-]','',ua[:300])
                yield f'{ip} - - [{ts}] "GET {path} {proto}" {status} {size} "-" "{ua}"\n'
with subprocess.Popen(['goaccess','-','--no-global-config','--log-format=COMBINED','--anonymize-ip','--no-progress','--html-report-title=Studio · 入口访问明细','-o',str(out/'new.html')],stdin=subprocess.PIPE,text=True) as p:
    p.stdin.writelines(logs())
    p.stdin.close()
    if p.wait():raise RuntimeError('GoAccess failed')
def summary(ages):
    rows=[x for age in ages for x in days.get(age,[])]
    return [[len(rows),len(set(i for _,i in rows))]]+[[sum(p==k for p,i in rows),len(set(i for p,i in rows if p==k))] for k in apps]
data=dict(names=list(apps.values()),paths=list(apps),time=now.strftime('%Y.%m.%d  %H:%M'),periods=[summary([0]),summary([1]),summary(range(7))],trend=[(str(now.date()-dt.timedelta(days=a))[5:],len(days.get(a,[])) if a in days else None) for a in reversed(range(7))])
(out/'new-index.html').write_text(Path('/opt/studio-stats/template.html').read_text().replace('__DATA__',json.dumps(data)))
for src,dst in [('new.html','detail.html'),('new-index.html','index.html')]:
    (out/src).chmod(0o644)
    os.replace(out/src,out/dst)
print(data['time'],data['periods'][0],flush=True)
