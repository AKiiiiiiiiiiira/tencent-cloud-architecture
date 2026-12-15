import json,sys,uuid
from pathlib import Path
site=str(uuid.UUID(sys.argv[1]))
apps={'home':('/','工作室主页'),'library':('/library/','建筑分析图库'),'brief':('/brief/','建筑设计情报中心'),'moyu':('/moyu/','摸鱼工位'),'calendar':('/studio-calendar/','部门 Studio 日历')}
cfg="""sub_filter '</title>' '</title><script defer src="/_studio/visit.js"></script>';
sub_filter_once on;
location = /_studio/visit.js {
    alias /opt/studio-stats/studio.js;
    default_type application/javascript;
    access_log off;
}
"""
for k,(path,title) in apps.items():
 for dest in [None]+[a for a in apps if a!=k]:
  payload=dict(website=site,url=path,title=title,hostname='studio.example.com')
  action=k
  if dest:
   action+='/open-'+dest
   payload['name']='open-'+dest
  body=json.dumps(dict(type='event',payload=payload),ensure_ascii=False,separators=(',',':'))
  cfg+='location = /_studio/collect/'+action+' {\n    proxy_set_body '+chr(39)+body+chr(39)+';\n    include /etc/nginx/snippets/studio-send.inc;\n}\n'
Path('studio-umami.conf').write_text(cfg,encoding='utf-8')