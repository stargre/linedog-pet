# 客户端使用

完整操作见 [快速开始](QUICKSTART.md)，部署见 [服务端说明](SERVER_DEPLOY.md)。

双人空间入口：托盘、宠物右键、原有设置窗口底部按钮。
连接和配对页用于身份登录、受控注册、配对申请、明确确认、取消、解绑、断开和注销。
消息页用于纯文本、信件、动作、虚拟礼物、搜索、分页、重试与已读。
串门与陪伴页用于发送邀请、选择待确认邀请、接受/拒绝、暂停/恢复/结束与一起玩耍。
隐私页逐项控制动作、状态字段、通知、免打扰、Agent 与自动连接。
共同记录页用于共享提议、纪念日、双方确认与真实事件日记统计。

## Agent 工具

get_partner_status、send_partner_message、poke_partner、hug_partner、kiss_partner、
pet_partner、feed_partner、send_partner_gift、send_partner_letter、invite_partner_visit、
invite_shared_focus、get_shared_memories、get_interaction_history、get_anniversaries。

所有远程工具要求 remote 权限及用户启用开关。发送时会弹出原文预览并再次确认；
可拒绝。对方消息不触发本地 Agent，因此不会产生两个 Agent 无限自动回复。
需要查询实时状态时先连接；状态查询明确标识本地缓存和连接状态。

## 排错

- ERROR：凭据过期或另一台客户端抢占身份；重新登录。每身份只运行一个主连接。
- RECONNECTING：等待指数退避；确认服务器运行、地址与证书，最大间隔60秒。
- PENDING：尚未获得服务器确认。恢复连接后同一事件 ID 自动重发。
- FAILED：服务器拒绝；查看提示，修正权限/冷却/配对后手动选择重试。
- 没有动作：检查接收权限、免打扰、全屏、主宠是否正在拖动或执行本地动作。
- 状态为空：默认关闭所有状态共享，需在各自隐私页勾选并保存。
- 访客消失：会话结束、过期或断网会清理窗口，主宠正常运行。
- 日记中没有私有聊天：共同日记与原有本地日记独立，仅统计实际远程事件。
- 本机两个实例不能启动：用 start_client_a/b，不要复制普通启动器绕过保护。
- 非开发 profile 的快捷键和单实例仍保持原有行为。
