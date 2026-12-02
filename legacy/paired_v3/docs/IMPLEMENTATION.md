# V3.0 实施记录

## 基线与计划

仓库基线 `eed224b`，工作区干净。实际应用目录为 `LineDogPetv2.8.3`，版本号 2.9.0。
启动链：启动桌宠.bat → main.py → 智能桌宠.py（单实例）→ app.main → PetApp。
PetApp 管理主宠、陪玩宠、托盘、配置、SQLite、Agent、感知与本地 Mutex 联动。
Agent 使用 LLMWorker 的 Qt 信号返回 GUI 线程，多轮 ToolRegistry 同步执行本地工具。
AssetIndex 扫描 pets/{角色}/{动作}，提供真实资源及回退。PetWidget 支持限时 set_state、feed、is_free。
陪玩宠已有独立窗口，但共用 cfg；访客必须复制配置，不连接主宠的日记、Agent 或感知。
config.DATA_ROOT 为 D:\LineDogPet。chat_history.db、memory.db、diary.db 保持独立。
panels.py 的 SettingsDialog / ChatDialog 保留，远程使用独立窗口及设置入口。
插件可执行本地代码，不能作为网络事件入口。link.py 仅检测 PawLiveWall Mutex，不作改动。

核验问题：ToolRegistry 外层无条件成功、Schema 未验证、permission 未执行；聊天退出时才写盘；
get_environment 可读旧快照；剪贴板摘录进入感知上下文。新增远程功能必须隔绝这些路径。

1. 协议、权限与现有 Agent 安全修复。
2. SQLite 服务端、受控注册、轮换会话、双向确认配对、WebSocket。
3. Qt 异步客户端、独立历史、重连、消息与动作去重、白名单状态。
4. 双人 GUI、礼物、访客、共享计时与共同数据。
5. Agent 工具与预览授权、集成回归与部署文档。

详细验证结果见 TEST_REPORT.md；未验证项目不计作通过。禁止提交、推送或部署真实云资源。
