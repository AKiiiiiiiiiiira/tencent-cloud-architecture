# 腾讯云 · Studio Hub 服务器架构

2026-12-15 根据 Ubuntu 主机的 Nginx 生效配置、Docker 运行清单、systemd 状态及应用维护记录整理。

一台 VPS 承载五个公开入口。宿主机 Nginx 统一接收 HTTP 请求，直接提供静态文件，并将日历、游戏实时连接和统计事件转发给本机服务。Coolify 负责容器部署，代理保持 Custom (None)。

## 请求与数据流

```mermaid
flowchart TB
  visitor[访客] -->|HTTP 80| nginx[Nginx]
  subgraph host["腾讯云 VPS · Ubuntu"]
    nginx --> hub["Studio Hub 与图库 · 静态文件"]
    nginx --> brief["建筑设计情报 · 公开页面"]
    nginx --> game["摸鱼工位 · 静态客户端"]
    nginx -->|WebSocket| worker["moyu.service · workerd"]
    worker --> saves[(SQLite 玩家存档)]
    nginx -->|指定统计事件| analytics
    nginx -->|日历页面和接口| calendar
    nginx --> logs[访问日志]
    logs --> report["GoAccess · 每 5 分钟生成报表"]
    subgraph apps["Coolify 管理的应用"]
      collector[情报采集器] --> briefdb[(情报 PostgreSQL)]
      collector -->|生成| brief
      collector --> records[内部采集记录]
      calendar[部门日历] -->|只读| events[公开事件 JSON]
      analytics[Umami] --> statsdb[(统计 PostgreSQL)]
    end
    tunnel[SSH 本地转发] --> panels[1Panel 与 Coolify 控制台]
    tunnel --> report
    tunnel --> records
    tunnel --> analytics
  end
  admin[运维电脑] --> tunnel
```

## 路由与服务

| 公开路径 | 处理方式 | 数据或上游 |
| --- | --- | --- |
| `/`、`/library/` | Nginx 静态站点 | `/srv/architecture-library/current/www` |
| `/brief/` | Nginx 读取采集器生成的页面 | `/var/lib/archbrief/public/` |
| `/studio-calendar/` | Nginx 去掉路径前缀后转发 | 本机 18736 → 容器 8080 |
| `/moyu/` | 独立发布的游戏客户端 | 站点根目录 `/srv/moyu/current/www` |
| `/moyu/ws` | WebSocket 实时同步 | 本机 18787 的 `/ws` |
| `/_studio/visit.js`、`/_studio/collect/…` | 静态脚本和预定义的事件路径 | 事件转发至本机 18083 的 `/api/send` |

## 管理与统计

运维电脑通过 SSH 隧道访问 1Panel、Coolify、采集记录、GoAccess 和 Umami。采集记录另有 HTTP 身份验证。公开统计路径仅用于接收特定事件。GoAccess 根据访问日志统计，Umami 根据浏览器上报统计，两套数字的口径不同，均不能据此确认成员身份。

## 发布与恢复边界

- **主页与图库**由 publish-gallery.py 发布到 releases，切换 current 软链接。图库发布不更新游戏服务或日历容器。
- **摸鱼工位**单独切换版本。更新前单独备份 `/var/lib/moyu`，切换后检查两端玩家同步。
- **部门日历**只读挂载 `/srv/studio-calendar/public` 至容器的 `/data`。单独保存公开 events.json，发布后检查 `/studio-calendar/api/events`。
- **情报与统计**分别使用独立的 PostgreSQL 数据库。恢复时分别核对数据库、采集输出和统计报表。静态站点回滚不会还原数据库。
- **控制面**由 Coolify 使用独立的 PostgreSQL 和 Redis。1Panel 与 Coolify 共用宿主机 Docker 环境，应用由原部署工具维护。

## 更新本记录

变更后核对 Nginx 路由与配置测试、容器端口映射、systemd 服务和定时任务，再同步修改图和表。新增公网入口或调整托管方式前先确认范围。

[迁移指南](migration/README.md) 和脱敏源码用于重建空站。上图记录原站，迁移版仅保留摸鱼工位占位页。凭据、业务记录、图库图版、日志和备份均未收录。
