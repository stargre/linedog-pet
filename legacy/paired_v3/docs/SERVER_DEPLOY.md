# 私有服务器部署

仅提供部署文件，本次未创建或部署真实公网服务器。CPU 服务器即可，不需要 GPU。
所有命令从仓库根目录执行，服务入口是 server.main:create_app --factory。

## Windows 本地开发

见 QUICKSTART.md。服务绑定 127.0.0.1:8765，start_server_dev.bat 使用独立
.dev-profiles/server/remote.db。注册邀请 CLI 必须设置相同 LINEDOG_SERVER_DB。

## Ubuntu + Python venv + systemd

把源码复制至 /opt/linedog，创建专用用户与数据目录：

```bash
sudo useradd --system --home /opt/linedog --shell /usr/sbin/nologin linedog
sudo install -d -o linedog -g linedog -m 700 /var/lib/linedog
cd /opt/linedog
python3.12 -m venv .venv
.venv/bin/python -m pip install -r server/requirements.txt
sudo cp server/linedog.service /etc/systemd/system/
sudo sh -c 'printf "LINEDOG_SERVER_DB=/var/lib/linedog/remote.db\nLINEDOG_RETENTION_DAYS=90\n" > /etc/linedog.env'
sudo chmod 600 /etc/linedog.env
sudo systemctl daemon-reload
sudo systemctl enable --now linedog
curl --fail http://127.0.0.1:8765/health
```

若环境的 Python 命令为 python3，可用相同版本替换。源码须让 linedog 用户可读，
venv 安装由部署管理员完成。应用只有 /var/lib/linedog 可写。

生成两个独立注册邀请（输出是秘密，仅交给对应用户）：

```bash
sudo -u linedog env LINEDOG_SERVER_DB=/var/lib/linedog/remote.db /opt/linedog/.venv/bin/python -m server.main --issue-invite
sudo -u linedog env LINEDOG_SERVER_DB=/var/lib/linedog/remote.db /opt/linedog/.venv/bin/python -m server.main --issue-invite
```

## Caddy 与 WSS

配置域名 A/AAAA 到服务器，安装 Caddy，将 server/Caddyfile.example 的变量替换为真实域名：

```caddyfile
pet.your-domain.example {
    reverse_proxy 127.0.0.1:8765
}
```

Caddy 终止 HTTPS 并代理 WebSocket。保持证书正常校验，不使用自签证书绕过。
开放必要的 443；若使用 HTTP ACME 挑战/重定向，还需要 80。8765 不开放公网。
SSH 端口根据管理员访问策略限制。两个 Windows 客户端填 https://真实域名，不填写 /ws。

## Docker Compose

```bash
docker compose -f server/docker-compose.yml up -d --build
docker compose -f server/docker-compose.yml exec relay python -m server.main --issue-invite
docker compose -f server/docker-compose.yml exec relay python -m server.main --issue-invite
docker compose -f server/docker-compose.yml ps
```

容器内非 root 用户运行，数据库在 remote-data 卷，重启不丢失。
映射端口只绑定宿主 127.0.0.1，由宿主 Caddy 代理。仅允许一个 relay 实例、一个 Worker。
Docker 构建文件已提供，当前 Windows 环境未运行 Docker 镜像，需部署时验证。

## 备份、恢复与日志

SQLite 启用 WAL，不要仅在运行中复制 remote.db 而遗漏 WAL。
推荐 SQLite 在线备份：

```bash
sudo -u linedog /opt/linedog/.venv/bin/python -c "import sqlite3; a=sqlite3.connect('/var/lib/linedog/remote.db'); b=sqlite3.connect('/var/lib/linedog/backup.db'); a.backup(b); b.close(); a.close()"
sudo chmod 600 /var/lib/linedog/backup.db
journalctl -u linedog --since today
```

恢复：先停止服务，备份当前文件，将备份恢复为数据目录的 remote.db，
清理由本次停止的数据库留下的 remote.db-wal / remote.db-shm，恢复 linedog 所有权及 600 权限，再启动服务。
恢复前确认文件属于同一备份快照；不要在服务运行中替换数据库文件。
容器使用相同 SQLite backup API，通过 compose exec 在 /data 创建备份，再由管理员导出。

生产启动关闭访问日志；不要添加消息正文、Token、密码或邀请到日志。
配置 journald 或宿主日志轮转与保留策略。服务故障可重启，但切勿增加 worker 数量。

客户端在线状态来自服务端有效连接；应用心跳 30 秒，最长 90 秒静默连接会被清理。
应用服务检查每帧凭据有效期。若客户端 Token 到期，重新登录；
可以调用 /auth/refresh 主动轮换（基础 GUI 目前使用重新登录）。

## 部署验收

1. /health 返回 ok，HTTPS 证书可信。
2. 两端登录、配对码申请与邀请方确认。
3. 双向发消息、查看送达/已读、发送动作。
4. 断开 B，A 留言，B 重连恢复。
5. 重启服务，观察退避重连与绑定恢复。
6. 解除绑定后再发事件被拒绝，旧历史不出现在新配对。

本次只实测 Windows 本机 HTTP/WS。Ubuntu、Caddy 证书、跨公网 WSS、Docker 与打包 exe
尚未进行环境实测，不能据此声称已完成真实公网验收。
