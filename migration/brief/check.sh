#!/bin/bash
# Read only. Run as root on the VPS.
set -eo pipefail
export TZ=Asia/Shanghai
date -Iseconds
docker ps --filter name=BRIEF_SERVICE_ID --format '{{.Names}} {{.Image}} {{.Status}}'
docker exec coolify-db psql -U coolify coolify -Atc "
select t.name,t.enabled,t.frequency,x.created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Shanghai',x.status,left(x.message,850)
from scheduled_tasks t join services s on s.id=t.service_id
left join lateral (select * from scheduled_task_executions where scheduled_task_id=t.id order by id desc limit 1) x on true
where s.uuid='BRIEF_SERVICE_ID';"
curl -fsS --max-time 15 http://127.0.0.1/brief/news.json -H 'Host: studio.example.com' | python3 -c "import json,sys; d=json.load(sys.stdin);print(d['updated'],len(d['items']),d['failed'])"
backup=brief-$(date +%F).dump
docker exec briefdb-BRIEF_SERVICE_ID pg_restore -f /dev/null "/backups/$backup"
stat -c '%n %s %y' "/var/backups/archbrief/daily/$backup"
