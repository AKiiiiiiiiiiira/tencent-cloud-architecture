#!/bin/sh
set -eu
umask 077
file=/backups/brief-$(TZ=Asia/Shanghai date +%F).dump
pg_dump -Fc -U archbrief archbrief > "$file.tmp"
pg_restore -f /dev/null "$file.tmp"
mv "$file.tmp" "$file"
find /backups -type f -name 'brief-????-??-??.dump' -mtime +29 -delete
echo "Verified $file"
