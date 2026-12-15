# Studio Hub 空站迁移

这里保存 2026-12-15 的脱敏源码快照。目标是从空库启动。不要把这套配置直接覆盖到原站。摸鱼工位只有静态占位页，没有游戏服务、源码或素材包。

## 准备新主机

1. Ubuntu 安装 Nginx、Python 3.11+、Docker、Compose、GoAccess。原站使用 Coolify 4.7.10 和 1Panel，控制面请独立安装、重新初始化。宿主机 Nginx 独占 80，Coolify 代理设为 Custom (None)。管理端口限制在本机或 SSH 隧道。
2. 在独立部署副本中搜索 studio.example.com，换成站点域名，核对 SSH 用户 ubuntu、私钥路径和主机指纹。启用 HTTPS 后同时调整统计来源校验。所有凭据在新环境生成。不要提交实际配置。
3. 原站使用本地镜像。预拉 postgres:15-alpine 和 ghcr.io/umami-software/umami:3.5.1。按需调整 Dockerfile 的镜像源。Coolify 可导入各应用的 compose.yaml。deploy.php 是针对原版 Coolify 的可选管理脚本，先核对团队、服务器和目标 ID。不要同时用两种方式创建同名服务。

## 启动顺序

- **静态站**　创建 /srv/architecture-library/releases，并把父目录和 releases 的写权限给部署用户。在工作站运行 python site/library/_tools/build_library.py，再运行 python site/publish-gallery.py。空索引会生成空图库。脚本包含首页、两张界面图和 /moyu/ 占位页。使用独立发布目录，避免覆盖已有站点。
- **日历**　创建 /srv/studio-calendar/public/events.json，内容为 []，允许 UID 65534 读取。在 calendar 中运行 docker build -t studio-calendar:initial .，将 Compose 的 REVISION 换为 initial 后部署。可选的 notices.py 使用 Pillow 和本地 SQLite，草稿目录 private 不入库。
- **情报**　在 brief 构建 docker build -t archbrief:initial .，替换 Compose 中的 REVISION。创建 /srv/archbrief/pgdata、/var/backups/archbrief/daily，复制 backup.sh 到 /srv/archbrief。生成相同的随机数据库密码到 pg-password 和 app-password，分别限制给 PostgreSQL 与采集器读取。备份目录需允许数据库用户写入。创建 /var/lib/archbrief 下的 public 和 private，允许 995:982 写入，Nginx 仅读取。另行安装 Argos 英中模型到 /opt/archbrief/translate-en_zh-1_9。部署后在 collector 运行 python /app/collect.py，验证后在 Coolify 设置每日采集和 briefdb 的 sh /backup.sh 任务。check.sh 中的 BRIEF_SERVICE_ID 需要替换。post-receive 只适用于以 brief 为根的独立部署仓库。
- **统计**　在 stats/Umami 的 Compose 中用新的随机十六进制值替换 DBPASS、APPKEY、TWOFAKEY（分别 24、32、32 字节），两处 DBPASS 必须相同。部署后在服务器首次运行 setup.py 初始化管理员和站点（依赖 requests），妥善保管生成的密码。运行 python make.py 站点UUID，复制 studio.js 到 /opt/studio-stats。将 stats 的 report.py、template.html 放到同一目录。创建 studio-stats 系统用户，允许读取 Nginx 日志、写入 /srv/studio-stats。安装 studio-stats.service 和 .timer，执行 systemctl daemon-reload 与 systemctl enable --now studio-stats.timer。
- **路由**　将 brief/archbrief.conf、calendar/studio-calendar.conf、生成的 studio-umami.conf 和 studio-send.inc 放到 /etc/nginx/snippets。启用 nginx/architecture-library 并避免重复 default_server。暂不启用统计时移除 studio-umami.conf 的 include。可选的 archbrief-status.conf 和 studio-stats.conf 分别作为独立站点配置，仅监听回环地址。先为前者创建 /etc/nginx/archbrief.users。执行 nginx -t 通过后再重载。
- **管理**　Windows 安装 psutil 后可运行 console/console.py。按实际管理端口与 1Panel 登录入口调整。coolify 下的镜像工具只在需要离线传输时使用。

## 验收

检查 /、/library/、/moyu/、/studio-calendar/ 和 /studio-calendar/api/events，最后一项应返回空数组。首次采集完成后检查 /brief/news.json。确认管理端口仅供本机访问。情报测试在 brief 下运行 python -m unittest discover -s tests，日历测试在 calendar 下运行 python test_notices.py。新机器需要重新配置域名、证书、访问权限和定时任务。
