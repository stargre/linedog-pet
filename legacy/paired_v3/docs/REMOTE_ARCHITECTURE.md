# V3.0 架构与数据

```mermaid
flowchart LR
  A[Windows A: PetApp / 本地 Agent] --> RA[RemoteManager / Qt 异步网络]
  RA <-->|HTTPS + WSS| S[FastAPI 单进程]
  S <--> DB[(独立 SQLite WAL)]
  S <-->|HTTPS + WSS| RB[RemoteManager / Qt 异步网络]
  RB --> B[Windows B: PetApp / 本地 Agent]
```

## 客户端

remote/protocol.py 是共享契约，纯标准库；服务端和打包客户端使用同一份文件。
client.py 使用 QNetworkAccessManager、QWebSocket、QTimer 和信号，不同步等待远程网络。
manager.py 管理配对快照、白名单状态、历史、访客与陪伴生命周期。
dispatcher.py 在 GUI 线程调度有限动作，尊重主宠 is_free、全屏和免打扰；
action_mapper.py 经 AssetIndex 查找实际 GIF，回退使用现有素材。
panels.py 为独立双人空间，沿用原有主题、显示真实动作与消息状态。
tools.py 把远程能力加入原有 ToolRegistry；发送逐次确认，返回异步提交状态与事件 ID。
auth.py 仅使用系统凭据库；不可用时远程 Token 仅在内存，绝不回退 JSON 明文。

状态可为 DISABLED、DISCONNECTED、CONNECTING、AUTHENTICATING、CONNECTED、PAIRED、
RECONNECTING、ERROR。心跳默认 30 秒、超时 90 秒、指数退避带随机抖动，最大 60 秒。
认证错误停止重试；手动断开停止重连。重新连接恢复当前绑定和未送达事件。

所有本地 SQLite 与宠物状态修改均在 GUI 线程。客户端无常驻自建网络线程；
Qt、渲染及系统可另行创建内部线程。访客使用配置副本，仅创建 PetWidget，不创建 Agent、
记忆、感知、托盘或全局快捷键；也不接入主宠日记钩子。

## 服务端

server/main.py 包含认证、配对、权限、事件处理与 HTTP/WS 接口，
storage.py 为独立 SQLite 存储。小型功能集中实现，避免大量空模块。
连接管理器在内存中，每个用户只有一个主连接。必须单 Worker；不得多副本共享此数据库。
业务身份全部来自服务端认证凭据，不接受请求中的 sender_id / pair_id。

受控注册使用一次性高强度随机邀请，最多两个用户。密码用带独立盐的 scrypt，
会话 Token 使用 32 字节随机值，数据库仅存 SHA-256 摘要，7 天过期，可轮换和撤销。
配对码 10 分钟有效；B 提交、A 确认；事务与 members.user_id 主键防止并发多配对。
解绑立即删除当前成员关系、结束会话、清除状态，旧 pair 数据不转移至新 pair。

## 数据表

| 表 | 用途 / 关键约束 |
|---|---|
| users | 身份、昵称、密码摘要、创建时间 |
| registrations | 一次性注册邀请摘要、过期与使用状态 |
| sessions | Token 摘要主键、身份、有效期 |
| pairs / members | 配对及当前成员；每个用户最多一个成员关系 |
| pairing_invites / pairing_requests | 一次性配对邀请与待确认申请 |
| preferences | 每用户互动权限、共享字段白名单、免打扰 |
| events | 事件持久化；id 唯一；seq 用于分页 |
| event_ids | 删除内容后保留无正文的幂等标识，拒绝旧 ID 重放 |
| event_receipts | 接收者回执，每事件每身份唯一 |
| pet_states | 每用户最新 revision 及过滤后的状态 |
| gifts | 免费虚拟礼物及幂等打开状态 |
| shared_sessions | 访客 / 共同陪伴，期限、状态、revision |
| shared_items | 提议记忆和纪念日、来源、双方确认状态 |
| shared_audit | 共同数据操作的身份与时间来源 |

messages 复用 events 的 message / letter 记录，避免重复正文；
共享日记按真实事件日期与类型聚合，不调用 LLM、不编造经历。
数据库为 Schema v1，初始化与版本标识幂等；拒绝打开未来版本数据库。
新版本迁移需要新增版本步骤；目前没有旧远程数据库需要转换。
服务端只保留共享数据，没有私有 AI 记忆、LLM Key、应用标题、剪贴板或截图。

本机新增 remote_history.db：按服务器+身份命名空间、pair_id 隔离历史和待发送事件。
effects 表保留已认领动作 ID，清空正文历史也不会重复喂食。
会先持久化认领再改宠物属性，因此崩溃窗口可能少播放一次动画，不承诺严格 Exactly-once。
原有 chat_history.db、memory.db、diary.db 不混入远程双方聊天。

## 保留与删除

消息/事件默认保留 90 天，可用 LINEDOG_RETENTION_DAYS 修改服务端保留期；
客户端 remote.retention_days 控制本机正文历史。清理在快照或客户端定时维护时进行。
服务端删除接口只删除当前用户自己发送的正文；无权抹除对方本机副本。
幂等标识、配对、共享记录和审计不会随消息正文自动清理；管理员可按备份/销毁策略处理。

## 已知功能范围

这是单服务器、两身份的一对一实现，没有公开社交、文件传输、远程执行或支付。
礼物为无限量祝福物品，不转移原有收藏库存。串门有真实窗口与一起玩耍，
未实现全部双宠协作动作。共同陪伴按服务器期限计时；学习/工作使用工作姿态，
其余模式没有新增专属 GIF。共享日记目前是事件统计，未生成 AI 润色长日记。
音效沿用本地主宠开关；没有新增远程专属音效或自定义素材上传。
Agent 提交后立即返回 Pending 状态，后续回执在双人窗口更新；
不会为每个回执额外唤醒 LLM 重新生成一句回复。读取共享记录工具返回已确认缓存，并异步刷新。
