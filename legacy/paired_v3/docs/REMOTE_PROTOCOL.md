# 远程协议 1.0

HTTP 根地址为 https://域名，实时地址为 wss://域名/ws。
开发仅显式开启本机 http://localhost 或 127.0.0.1。Token 在 Authorization: Bearer 请求头，
不放 URL；Qt 正常验证 TLS，不忽略证书错误。

## HTTP 接口

| 方法 / 路径 | 请求与响应 |
|---|---|
| GET /health | 健康、协议版本 |
| POST /auth/register | display_name, password, invite；返回 Token |
| POST /auth/login | display_name, password |
| POST /auth/refresh、/auth/logout | Bearer；轮换 / 撤销当前凭据 |
| POST /pair/create | 返回一次性 code |
| POST /pair/join | code；创建待确认申请 |
| POST /pair/confirm、/pair/cancel | request_id |
| POST /pair/unbind | 当前配对结束 |
| GET /pair/status、/partner/status | 当前绑定、授权状态、待确认申请、会话、服务器时间 |
| POST /preferences | actions、sharing、dnd；完整替换权限 |
| GET /events/history | before(seq)、limit(最多100)，倒序分页 |
| GET /messages/history | 仅文本消息 / 信件，同上分页 |
| POST /history/clear | 删除自己在当前配对发送的服务端正文 |
| GET /shared | 共享内容与规则聚合日记 |
| POST /shared | create / edit / approve / delete；对方确认后才成为共享事实 |

除健康与注册/登录外，所有接口须认证，查询与修改绑定当前 pair。注册本身须一次性邀请。

## 客户端事件

```json
{
  "protocol_version": "1.0",
  "event_id": "550e8400-e29b-41d4-a716-446655440000",
  "type": "interaction",
  "action": "hug",
  "payload": {},
  "origin": "human",
  "created_at": 1795789800.0,
  "expires_at": 1795789920.0,
  "correlation_id": null
}
```

时间使用 UTC Unix 秒；客户端与服务器共享校验器。event_id / correlation_id 为 UUID。
服务端拒绝额外字段、未知事件、非白名单动作、错误数据类型、超长文本与过期事件。
action 仅 interaction 可用：poke、hug、kiss、pet、feed、letter。
消息 / 信件正文为 payload.text，1–2000 字，原文保存，GUI 强制纯文本。
gift.payload 为 gift_id（heart/flower/cookie/bone/star/toy/card）和可选 text。
状态 payload 为 revision 整数、state 对象，经发送者服务端共享白名单过滤后完整替换。
互动、礼物和文本不会变成本地函数名、命令或 Agent 用户输入。

visit_request、shared_session_request 用 duration_seconds（1–14400）；
共同陪伴另有 mode=study/work/rest/sleep/play。客户端串门入口最多 3600 秒。
accept/reject/end 用 session_id；shared_session_update 另需 operation=pause/resume 和 revision。
仅目标接收者可接受/拒绝。双方可暂停、结束；仅发起者可恢复。
会话权威期限来自服务器，待确认邀请 120 秒过期。

## 服务端信封及回执

服务端推送：

- snapshot：payload 含当前身份、绑定、对方授权状态、服务器时间与会话。
- event：payload 为校验过的原事件，附加可信 sender_id、recipient_id、pair_id、sender_name、server_time。
- receipt：event_id 与状态。QUEUED 只表示事务已保存。
- error：event_id 与安全错误提示。
- heartbeat：服务器时间。

客户端确认事件发送 ack，payload={event_id,status}；
DELIVERED=接收端已持久化，READ=用户主动打开，
EXECUTED=接收方本地完成动作，REJECTED=接收方设置或队列拒绝，EXPIRED=过期。
状态不从 READ/EXECUTED 回退到 DELIVERED。
发送方本地另有 PENDING（离线队列）/ FAILED（服务器拒绝或需人工重试）。

客户端持久化未确认事件并复用 ID 重发；服务端 id 唯一，接收端去重。
重连重放当前配对未送达事件，历史配对事件不重放。
临时动作在客户端默认 120 秒有效，本地忙碌时最多排队 30 个。
服务器每用户每分钟最多 60 个业务事件，互动 2 秒冷却，喂食受每日互动上限约束，
最大未送达队列 1000；WS 部署配置最大帧 16384 字节。

schema 与客户端打包：协议置于 smartpet.remote，普通启动、PyInstaller 收集 smartpet 时可导入；
Docker 复制相同协议文件，无 Qt 依赖。尚未实测生成 Windows exe。
