# 双人空间完整部署教程（2026-11-28，新目录版）

当前项目根目录：D:\deepseek-harness\items\LineDogPet。
应用源码仍在 LineDogPetv2.8.3 子目录，目录名不表示当前代码版本。

## 0. 当前检查结论

本次“打不开”是项目 .venv 缺少 PyQt6，已经安装完整 requirements-dev.txt 并启动桌宠。
47项单元/集成测试、6项完整应用菜单/窗口检查、真实双 Qt 客户端端到端流程通过。
端到端覆盖配对、实时/离线消息、回执、动作去重、访客、共同陪伴、Mock LLM 工具、
服务端被关闭后重启恢复。测试不使用你的付费 AI，也不使用真实 D 盘用户数据库。

尚未在你的公网服务器实际部署，Ubuntu/systemd、Docker、证书和跨城市 WSS 仍待验收。
不能将这些本机测试理解为全部功能和全部环境的保证。
详细边界见 ITEMS_RECHECK_20261128.md。

## 1. 先区分客户端与服务器

两台电脑分别运行自己的桌宠；统一服务器负责账号、配对、消息和共享状态。
AI 模型请求由各自桌宠独立完成，不需要给服务器安装模型或 GPU。

本机演示：一台电脑启动服务器、客户端 A、客户端 B。
异地使用：一台公网 Linux 服务器 + 域名 + HTTPS，两台 Windows 电脑连接同一域名。
双方 Windows 电脑不需要公网 IP，也不用修改家庭路由器端口映射。

教程里的 pet.example.com、服务器IP、SSH用户都是占位值，需要换成你的实际值。
本次未创建、购买或部署任何云资源。

## 2. 修复当前电脑和以后迁移目录的依赖

在 PowerShell 执行：

~~~powershell
Set-Location 'D:\deepseek-harness\items\LineDogPet'
& .\.venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements-dev.txt
& .\.venv\Scripts\python.exe -m pip check
& .\.venv\Scripts\python.exe -c "import PyQt6.QtWidgets, PyQt6.QtWebSockets, requests, jsonschema, keyring; print('OK')"
~~~

这台电脑本次已完成安装，不需要反复重建环境。
如果以后 .venv 不存在或解释器损坏，先关闭桌宠，安装 Python 3.12，然后运行：

~~~powershell
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements-dev.txt
~~~

Python 虚拟环境依赖创建它的基础 Python，不要把复制 .venv 当作换电脑安装方法。
不要删除 D:\LineDogPet，也不要为了修复依赖删除 .dev-profiles 或服务器数据库。
已有 .venv 需要重建时可先重命名备份，再新建；它是依赖环境，不是聊天/配对数据库。

正常双击“启动桌宠.bat”。打不开时运行 debug_start.bat，窗口会保留完整错误。
启动器现在会提前检查依赖，缺少依赖时提示安装命令，不再直接静默退出。
重复启动正常版会被单实例保护拦截，先看桌面是否已存在小狗。

## 3. 当前数据存放位置

| 内容 | 位置 |
|---|---|
| 真实桌宠配置、私有记忆、日记、聊天 | D:\LineDogPet |
| 本机双客户端 A / B 演示配置和数据库 | 项目根目录 .dev-profiles\a、b |
| 本机演示服务器数据 | 项目根目录 .dev-profiles\server\remote.db |
| 自动化测试日志、截图、指标 | 项目根目录 .test-artifacts |
| 远程 Token 与新保存的 LLM Key | 当前 Windows 用户的系统凭据库 |

普通桌宠与演示客户端是不同 profile，不要把演示数据覆盖真实 D:\LineDogPet。
Token 不在 config.json 里；换电脑或移动演示 profile 后可能需要重新登录。

## 4. 一台电脑先跑通双人空间

### 4.1 创建两个受控注册邀请

在项目根目录 PowerShell 执行：

~~~powershell
$env:LINEDOG_SERVER_DB = Join-Path $PWD '.dev-profiles\server\remote.db'
& .\.venv\Scripts\python.exe -m server.main --issue-invite
& .\.venv\Scripts\python.exe -m server.main --issue-invite
~~~

记下两次输出，分别作为 A 和 B 的注册邀请。它们24小时有效、每个只能成功使用一次。
服务器最多两个身份。如果这个数据库已经注册过两个账号，直接用原账号登录；
继续生成邀请不会增加用户名额，也不要因此清空数据库。

### 4.2 启动本机服务器

双击 start_server_dev.bat，保持这个窗口运行。另开 PowerShell 检查：

~~~powershell
Invoke-RestMethod 'http://127.0.0.1:8765/health'
~~~

应看到 ok=True、protocol_version=1.0。
若提示端口已占用，先检查已有服务，不要再启动第二份：

~~~powershell
Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue
~~~

服务器健康不代表已经配对；接下来还需两端注册与确认。

### 4.3 启动两个独立桌宠

双击 start_client_a.bat 和 start_client_b.bat。
这两个启动器使用独立 profile、互斥体和数据库，不注册普通版全局快捷键。
如果普通桌宠也在运行，可能同时看到三只狗，这是三个独立实例。

分别右键 A/B 小狗 → 双人空间 → 连接与配对：

| 字段 | A 与 B 的设置 |
|---|---|
| 服务器地址 | http://127.0.0.1:8765 |
| 本机开发选项 | 勾选 |
| 用户昵称 | 两个不同的昵称 |
| 密码 | 各自设置，至少12字 |
| 注册邀请 | 各自使用上面的一条邀请 |

点击“登录 / 使用邀请注册”。注册完成后以后登录时，注册邀请必须留空。
密码不会保存在客户端；系统凭据库可用时保存的是会话 Token。

### 4.4 配对需要双方明确同意

1. A 点击“创建配对码”，复制界面通知中的配对码。
2. B 输入配对码，点击“申请配对”。
3. A 在待确认申请中选中 B，点击“确认所选配对申请”。
4. 双方连接状态应显示 PAIRED。

配对码默认10分钟有效，B 提交后即消耗。申请过期或取消后需要新建配对码。
注册邀请、配对码、AI API Key 是三种不同的凭据，不要混用。

## 5. 逐项验证消息、动作、共享状态

### 消息与离线留言

A 在消息页发“今天辛苦啦 🐶”。B 应收到气泡和历史记录。
QUEUED=服务端保存，DELIVERED=B 客户端收到，READ=B 用户点击查看。
不要把 QUEUED 当成对方已读。

B 点击断开，A 再发一条消息，B 点击连接；应自动收到离线留言。
失败消息可以选中后重试。历史支持本机搜索、加载更多及服务器分页拉取。

### 动作与权限

分别发送戳一戳、抱抱、亲亲、摸头、喂食。连续动作至少间隔2秒。
本地拖动/动作优先，远程动作可能排队；默认120秒后过期，不会无限等待。
接收方在隐私页可单独禁用某动作，也可开启免打扰。

### 状态共享

默认所有状态字段共享关闭。想显示对方角色、名字、心情、体力，
双方需要各自在隐私页选择对应共享项并保存。
粗粒度活动也是可选项；不会共享应用标题、文件、截图或剪贴板。
头像在没有角色信息时可显示本地默认回退形象，不等于已经获得对方角色授权。

### 礼物、信件、访客和陪伴

礼物是无限量的免费虚拟祝福，不扣原有收藏库存。选择礼物、写祝福、发送，接收方点击打开。
信件同样支持离线接收与打开后已读。

串门页设定时长并请求；B 选中邀请后接受才创建访客。
主宠继续存在；结束、断线或过期会清理访客。可以与访客一起玩耍。

共同陪伴邀请必须接受才开始。学习/工作使用原有工作动画，其他模式使用普通陪伴表现；
暂停双方均可操作，恢复仅发起者可操作，双方均可退出。
倒计时依据服务器时间；未实现所有专属姿态和完整双宠协作动画。

共同记录支持共享记忆提议、双方确认、纪念日增改删、真实事件统计日记。
修改后重新请求确认。共同日记目前是规则统计，不是 AI 自动润色长日记。

## 6. AI 自然语言双人互动

每台电脑在原有设置 → AI 页面配置自己的模型接口和 API Key。
这不是双人空间的注册邀请。服务器不需要这些 Key。
然后在双人空间隐私页启用 Agent 远程工具并保存。

在原有 AI 聊天窗口试：

- 帮我告诉对方，今天辛苦啦。
- 给对方一个抱抱，再送一朵花。
- 邀请对方一起学习25分钟。
- 让我的小狗去对方桌面串门。

发送前有逐次预览确认。工具返回“已提交”后仍需等服务器/对方回执；
实时结果在双人空间显示，不为每个回执额外调用 LLM。
否定、仅讨论和代拟意图会被执行层拦截；远程收到的消息不会自动触发本地 Agent。
本次自动化仅用 Mock LLM，没有验证任意真实模型都能准确理解这些句子。

## 7. 两台异地 Windows 电脑：部署公网服务

### 7.1 准备代码和服务器

准备 Ubuntu 24.04 服务器、SSH 登录方式和自己的域名，例如 pet.example.com。
将域名 A 记录指向服务器公网 IPv4；没有正确配置 IPv6 时不要保留错误 AAAA 记录。

目前这些修改尚未提交/推送，直接 git clone 远端可能拿不到本次代码。
请传送当前目录下的源码，不要只复制 .git 或只复制启动脚本。
可以在当前项目 PowerShell 打包源码（不带本机数据库、日志和虚拟环境）：

~~~powershell
tar -czf linedog-source.tar.gz --exclude=__pycache__ --exclude=*.pyc --exclude=*.log --exclude=*.db --exclude=*.db-wal --exclude=*.db-shm --exclude=config.json server LineDogPetv2.8.3 scripts docs requirements-dev.txt README.md DEPLOY.md CHANGELOG.md
scp .\linedog-source.tar.gz SSH用户@服务器IP:/tmp/linedog-source.tar.gz
~~~

此压缩包可用于服务器，完整目录复制用于第二台客户端时另外带上启动桌宠.bat、
debug_start.bat 和 start_client_a/b.bat；每台电脑单独安装依赖，不复制 .venv。
不要传送 D:\LineDogPet 或系统凭据，除非你明确要迁移个人数据。

在服务器安装依赖并展开源码：

~~~bash
sudo apt update
sudo apt install -y python3 python3-venv curl ca-certificates
sudo useradd --system --home /opt/linedog --shell /usr/sbin/nologin linedog
sudo install -d -m 755 /opt/linedog
sudo install -d -o linedog -g linedog -m 700 /var/lib/linedog
sudo tar -xzf /tmp/linedog-source.tar.gz -C /opt/linedog
cd /opt/linedog
sudo python3 -m venv .venv
sudo .venv/bin/python -m pip install --no-cache-dir -r server/requirements.txt
~~~

在服务器只安装 server/requirements.txt，无需 Qt、GIF 渲染、GPU 或 AI 服务。
命令中的 useradd、首次安装和首次展开只需执行一次，不要在已有数据上反复初始化。

### 7.2 配置 systemd

~~~bash
sudo cp /opt/linedog/server/linedog.service /etc/systemd/system/linedog.service
sudo tee /etc/linedog.env >/dev/null <<'EOF'
LINEDOG_SERVER_DB=/var/lib/linedog/remote.db
LINEDOG_RETENTION_DAYS=90
EOF
sudo chmod 600 /etc/linedog.env
sudo systemctl daemon-reload
sudo systemctl enable --now linedog
sudo systemctl status linedog --no-pager
curl --fail http://127.0.0.1:8765/health
~~~

必须保持单 Worker、单实例。连接管理器在内存，不能直接增加 workers 或多副本。
如果 service 启动失败，使用 journalctl -u linedog -n 60 --no-pager 查看错误。

### 7.3 配置 Caddy HTTPS/WSS

按 [Caddy 官方安装说明](https://caddyserver.com/docs/install) 安装适用于 Ubuntu 的正式版本。
然后将以下内容写入 /etc/caddy/Caddyfile，把示例域名换成真实域名：

~~~caddyfile
pet.example.com {
    reverse_proxy 127.0.0.1:8765
}
~~~

~~~bash
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl enable --now caddy
sudo systemctl reload caddy
curl --fail https://pet.example.com/health
~~~

云安全组与系统防火墙允许80/443，SSH仅按自己的管理来源开放；
不要向公网开放8765。配置 UFW 前先确认已有 SSH 端口已放行，避免把自己锁在服务器外。
Caddy 会为正确解析的公共域名申请/续期证书，要求相应端口可达；
详见 [官方自动 HTTPS 说明](https://caddyserver.com/docs/automatic-https)。

如果 HTTPS 健康检查失败，不要通过关闭证书验证解决，先检查 DNS、端口、证书和服务日志。
TLS 是传输加密，服务端数据库仍可读取消息，当前没有端到端加密。

### 7.4 在正式服务器生成两个注册邀请

~~~bash
cd /opt/linedog
sudo -u linedog env LINEDOG_SERVER_DB=/var/lib/linedog/remote.db .venv/bin/python -m server.main --issue-invite
sudo -u linedog env LINEDOG_SERVER_DB=/var/lib/linedog/remote.db .venv/bin/python -m server.main --issue-invite
~~~

将两条输出私下分别交给 A、B。邀请生成命令和运行服务必须指向同一个数据库。
本机演示的账号、邀请与正式服务器不同；更换服务器不会自动迁移账号或历史。

### 7.5 两台 Windows 电脑安装与连接

在第二台电脑复制完整应用源码、资源、scripts 和启动器，安装 Python 3.12。
在各自项目目录执行：

~~~powershell
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements-dev.txt
~~~

两台电脑正常启动桌宠，右键 → 双人空间：

- 地址都填写 https://pet.example.com，不加 /ws，也不填写 wss://。
- 不勾选本机明文开发选项。
- 各自用正式服务器的一条注册邀请注册。
- 按第4.4节创建配对码、申请、明确确认。
- 开启需要的状态共享和自动连接。

第二台电脑不能填第一台电脑的 http://127.0.0.1:8765；
127.0.0.1 永远是当前电脑本身。公网连接必须使用已部署的 HTTPS 根域名。

### 7.6 公网验收

两端发中文消息 → 戳一戳/抱抱 → 点击查看已读 → 开启授权状态共享 →
B退出后A留言 → B重开恢复 → 访客明确接受 → 共同陪伴接受 →
重启服务后恢复绑定 → 原有桌宠离线功能继续可用。

只有这些步骤在两台实际电脑上通过，才可认为你这套公网部署已验收。

## 8. Docker Compose 替代 systemd（任选一种）

安装 Docker Engine 和 Compose 插件后，在包含 server 与 LineDogPetv2.8.3 的项目根目录运行：

~~~bash
docker compose -f server/docker-compose.yml up -d --build
docker compose -f server/docker-compose.yml ps
docker compose -f server/docker-compose.yml exec relay python -m server.main --issue-invite
docker compose -f server/docker-compose.yml exec relay python -m server.main --issue-invite
~~~

应用端口仅映射127.0.0.1，仍需宿主 Caddy；域名与 Windows 连接方法相同。
数据库在命名卷 remote-data。不要执行 down -v，除非明确要永久删除正式数据。
不要同时运行 systemd 和 Docker 两份服务抢占8765。
Docker 文件已提供，当前 Windows 检查没有实际构建 Linux 镜像。

## 9. 日常维护、备份与恢复

systemd 日志：

~~~bash
sudo journalctl -u linedog --since today
sudo journalctl -u caddy --since today
~~~

在线备份 SQLite（数据库有 WAL，不要只复制运行中的主文件）：

~~~bash
sudo -u linedog /opt/linedog/.venv/bin/python -c "import sqlite3; a=sqlite3.connect('/var/lib/linedog/remote.db'); b=sqlite3.connect('/var/lib/linedog/backup.db'); a.backup(b); b.close(); a.close()"
sudo chmod 600 /var/lib/linedog/backup.db
~~~

请将备份安全复制到其他位置，并保留日期版本；备份包含消息和认证摘要。
恢复前停止服务并备份当前数据库及 WAL/SHM，使用同一快照恢复，
处理旧 WAL/SHM 后设置 linedog 所有权与600权限，再启动服务。
切勿运行中覆盖文件，也不要把开发数据库覆盖正式服务器。
Cookie/Token过期时重新登录；账号最多两个，改密/账号恢复目前没有完整GUI。

## 10. 常见问题

| 现象 | 优先检查 |
|---|---|
| 双击后没反应 | debug_start.bat；依赖自检；已有实例；右键小狗退出再重开 |
| No module named PyQt6 | 在当前项目 .venv 安装 requirements-dev.txt，不是装到系统 Python |
| 拖动目录后失效 | 不复用别台机器的 .venv；在新目录重新安装；演示profile重新登录 |
| 注册邀请无效 | 是否对应同一服务器/数据库、是否过期/已用、是否已有两个身份 |
| 配对码无效 | 配对码与注册邀请不同；10分钟有效；提交后消耗；需邀请方确认 |
| PAIRED 但状态为空 | 对方默认不共享状态，需要对方勾选并保存 |
| 动作不播放 | 接收权限、免打扰、全屏、本地主宠忙碌、2秒冷却或120秒过期 |
| 邀请失败 | 对方需在线；不在免打扰；相同类型只能有一个有效会话 |
| ERROR | 凭据过期或同账号被另一客户端占用，重新登录 |
| RECONNECTING | 服务器/证书/网络，最大60秒退避，不要高频反复点击 |
| 服务端已接收却没有已读 | QUEUED仅服务端保存；对方点击打开后才READ |
| 两台电脑连不上 | 不使用127.0.0.1互联；先检查域名HTTPS健康再检查客户端 |
| 找不到托盘 | 直接右键小狗可打开自身状态、设置、双人空间和退出 |

原有 AI、插件、PawLiveWall、全屏和多屏的长期真实桌面表现仍需你实际使用验证；
当前测试不会宣称覆盖任意第三方插件、任何真实模型或所有网络故障。
