# V3.0 实测报告

日期：2026-11-27。测试只使用本机服务、隔离 profile、临时数据库与 Mock LLM。
没有消费真实 LLM，没有提交、推送、部署云资源，也没有将测试写入真实 D:\LineDogPet。

## 自动化与原有功能回归

命令：

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_*.py' -v
& .\.venv\Scripts\python.exe tests\remote_e2e.py
& .\.venv\Scripts\python.exe tests\benchmark_remote.py
& .\.venv\Scripts\python.exe -m compileall -q server LineDogPetv2.8.3/smartpet tests
git diff --check
```

最终测试数量和耗时见本文末尾“最终执行结果”。原有 Agent、MemoryStore、PerceptionBus 测试已通过。
新增测试覆盖：

- 一次性受控注册、无效/过期/轮换/注销 Token、第三身份注册拒绝。
- 错误、过期、重复配对码、待确认、申请者不能自行确认、取消、并发确认、解绑。
- 真实 WebSocket 中文/Emoji 消息，原文保存，QUEUED/DELIVERED/READ 分离。
- B 离线后自动恢复消息、事件幂等、服务端重新创建后持久数据恢复。
- 伪造 sender_id/pair_id、越权 ack、未知动作、任意命令字段、超长文本安全拒绝。
- 动作关闭、免打扰、字段白名单、撤销字段后的缓存清除、旧 revision 拒绝。
- 免费礼物去重、共享记忆双向确认、纪念日修改重新确认、操作审计。
- 访客/陪伴邀请明确接受、暂停/恢复权限、结束、共同状态。
- 删除正文后旧事件 ID 仍不可重放；消息历史过滤；限流。
- 本机动作认领去重、账号命名空间隔离、严格 Schema、真实权限及 handler 错误反馈。
- 关闭记忆/感知后工具不可绕过；新 API Key 不写入 JSON。
- 退避上限与手动关闭停止重连。

## 真实 Qt 双客户端及 Mock LLM

独立 QApplication 测试使用真实 PetWidget、QNetworkAccessManager、QWebSocket 和 Uvicorn。
实测流程：注册 → 配对 → 消息 → 回执 → 喂食与重复事件去重 → 接受串门并生成真实窗口 →
退出串门销毁窗口 → 接受共同学习 → 结束恢复 → 离线留言 → 重连恢复 →
原有 Agent 经 Mock LLM 调远程工具 → 杀掉并重启服务端 → 自动退避恢复绑定。

Mock LLM 验证了发送指定文本、抱抱+鲜花、邀请学习25分钟；
确认框在自动化中模拟用户点击 Yes。还验证了否定句被执行层拒绝、
关闭远程工具权限后调用失败，包含恶意指令的对方消息不会触发本地 LLM。
没有测试真实模型的意图理解准确率。

测试捕获过退出时晚到信号访问已关闭数据库的问题，已修复并重跑，
端到端脚本也收集 Qt 异常，任何未处理的 Qt 回调异常都算失败。

本机消息观察延迟 **39.74 ms**，服务器重启后自动恢复 **1969.35 ms**，
均为单次 loopback 观测，不代表公网延迟或吞吐性能。
截图在运行生成的 .test-artifacts/pair-space.png，指标在 qt-e2e-metrics.json。

## 完整 PetApp 启动与性能

benchmark_remote.py 在同一 Windows / Python / Qt 环境，分别创建全新隔离 profile，
各预热3秒、采样约10秒；关闭远程与已配对连接使用相同程序。
通过 Win32 API 读取 Working Set、CPU 累计时间、进程线程数；
GUI 用20ms QTimer 的间隔检查事件循环响应。

| 指标 | 远程关闭 | 远程已配对连接 |
|---|---:|---:|
| 客户端平均 Working Set | 102.86 MB | 103.41 MB |
| 客户端 CPU（单核100%口径） | 5.62% | 7.65% |
| 客户端原生线程 | 17 | 19 |
| GUI 定时器间隔 p95 | 31.63 ms | 31.12 ms |
| GUI 定时器最大间隔 | 45.05 ms | 45.25 ms |
| 服务端 Working Set | 51.66 MB | 51.93 MB |
| 服务端 CPU（单核100%口径） | 0.00% | 1.02% |
| 服务端原生线程 | 6 | 6 |

原始数据：.test-artifacts/performance.json，脚本可重复运行。
这只是短时空闲采样；GIF 随机选择、系统负载和缓存会影响结果，不作长期资源增量保证。
Qt 使用 offscreen 平台，成功创建真实窗口对象、加载 GIF、截图和验证销毁，
但不能代替真实 Windows 桌面合成、鼠标拖动、多屏、游戏全屏和长期挂起恢复的人工验收。
既有 Windows 动态库/桌面感知仍在完整 PetApp 中初始化，未为测试替换原有实现。

## 仍需人工/目标环境验收

- 两台不同网络的 Windows 电脑经正式 HTTPS/WSS 连接、证书与代理。
- Ubuntu systemd、Docker Compose、Caddy ACME、备份恢复流程的实际部署。
- 打包 exe 后的资源和依赖收集。
- 桌面透明效果、鼠标交互、游戏全屏、全局快捷键、多屏、插件与 PawLiveWall 的长时视觉回归。
- 网络长时间抖动、休眠唤醒、数日稳定性、复杂并发故障及高负载容量。

未实现/当前范围：E2EE、附件/自定义 GIF 网络传输、复杂账号恢复、
按时段免打扰、付费/消耗库存礼物、完整双宠协作动画、AI 润色共同日记。
共享计时采用服务器期限恢复，暂停/恢复/结束已测；客户端的每种姿态和庆祝效果仍以现有素材为限。
当前部分扩展是基础可用版本，不能将上述未完成项视为完整功能。

## 最终执行结果

单元/集成：47 项通过（11.761 秒）；包含原有27项测试及新增20项。
真实 Qt 双客户端 + Mock LLM：1 项完整流程通过（4.584 秒）。
完整 PetApp 性能探针两次均正常退出，已配对连接模式达到 PAIRED。
语法编译及 git diff --check 均通过。

依赖环境：Python 3.12，PyQt6 6.12.1，FastAPI 0.165.0，Uvicorn 0.54.0，
websockets 17.4，httpx 0.29.0，jsonschema 4.26.0，keyring 25.7.0。
当前 Starlette 对 TestClient 使用 httpx 发出弃用提示，测试仍通过；
真实网络端到端测试独立于 TestClient，后续升级需跟随其测试依赖调整。
