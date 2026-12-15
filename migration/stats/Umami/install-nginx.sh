set -eu
cd /home/ubuntu/studio-umami-deploy
install -d /opt/studio-stats
install -m644 studio.js /opt/studio-stats/
install -m644 studio-umami.conf studio-send.inc /etc/nginx/snippets/
site=/etc/nginx/sites-available/architecture-library
if ! grep -q 'include /etc/nginx/snippets/studio-umami.conf;' "$site"; then
  backup=/root/architecture-before-umami-$(date +%Y%m%d%H%M%S)
  cp -a "$site" "$backup"
  echo "$backup"
  sed -i '/include \/etc\/nginx\/snippets\/moyu.conf;/i\    include /etc/nginx/snippets/studio-umami.conf;' "$site"
  if ! nginx -t; then cp -a "$backup" "$site"; exit 1; fi
fi
nginx -t && systemctl reload nginx