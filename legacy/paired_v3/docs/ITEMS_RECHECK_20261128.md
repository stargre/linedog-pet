# 当前 items 目录运行复测（2026-11-28）

项目：D:\deepseek-harness\items\LineDogPet。
未提交或推送代码；保留此前修改、真实用户配置及数据库。

## 启动问题

项目 .venv 存在，include-system-site-packages=false，但缺少 PyQt6。
源码目录 smartpet_crash.log 明确记录当前路径的 ModuleNotFoundError: No module named 'PyQt6'。
启动器优先选择此环境的 pythonw.exe，错误未显示在控制台，表现为双击无反应。
已在当前 .venv 安装 requirements-dev.txt，pip check 返回 No broken requirements found。
使用 Python 3.12.16、PyQt6 6.12.1 验证。

新增 scripts/check_client_env.bat，普通启动和 A/B 演示启动均先检查依赖；
新增 debug_start.bat 用于保留控制台错误；异常记录也会同时打印到可用的 stderr。
新的启动说明不再只提示安装 PyQt6/requests，而是要求安装完整依赖。

旧日志还存在动画回调访问已销毁 QLabel 的记录。核验代码后，
将 QMovie 设为 PetWidget 的子对象，并在回调前检查 Qt 对象生命周期；
新增销毁宠物后继续处理事件的回归检查，防止访客/额外宠物清理后动画继续回调。

## 实际执行与结果

所有自动化使用隔离 profile、临时服务端和 Mock LLM，不消费真实付费 API。

| 检查 | 命令 | 结果 |
|---|---|---|
| 单元、集成、安全与原有 Agent/记忆/感知回归 | .venv\Scripts\python.exe -m unittest discover -s tests -p test_*.py -v | 47项通过，12.353秒 |
| Qt 菜单、原有状态/设置窗口、退出路由、动画清理 | .venv\Scripts\python.exe tests/menu_smoke.py | 6项通过，0.978秒 |
| 真实双 Qt 客户端、Uvicorn 和 Mock LLM | .venv\Scripts\python.exe tests/remote_e2e.py | 1项完整流程通过，5.391秒 |
| 完整 PetApp 远程开关性能探针 | .venv\Scripts\python.exe tests/benchmark_remote.py | 两种模式正常退出 |
| 依赖 | .venv\Scripts\python.exe -m pip check | 通过 |
| 语法 | .venv\Scripts\python.exe -m compileall -q LineDogPetv2.8.3/smartpet server scripts tests | 通过 |
| 差异空白 | git diff --check | 通过 |

真实双端流程覆盖：受控身份、配对确认、Unicode 原文消息、送达回执、离线恢复、
喂食与重复事件去重、访客生成/销毁、共同学习与退出、Agent 远程工具预览确认、
否定与关闭权限拦截、恶意对方消息不触发工具、服务端关闭并重启后的退避恢复。

本机回环单次消息观察延迟28.31ms，服务重启恢复1840.48ms；不是公网延迟保证。

完整 PetApp 每种模式预热3秒、采样约10秒：

| 指标 | 关闭远程 | 已配对连接 |
|---|---:|---:|
| 客户端平均 Working Set | 105.59 MB | 105.09 MB |
| CPU（单核100%口径） | 6.56% | 4.53% |
| 原生线程 | 17 | 19 |
| 20ms GUI 定时器间隔 p95 | 33.73ms | 32.42ms |
| 最大定时器间隔 | 53.99ms | 50.78ms |
| 服务端 Working Set | 51.89 MB | 52.09 MB |
| 服务端 CPU | 0.11% | 1.01% |

GIF 随机选择、系统负载和短采样会影响数值；开启后更低不说明远程功能能降低资源占用。
原始数据在 .test-artifacts/performance.json，测试日志以 items- 开头。

## 实际普通桌宠启动

已从新目录启动普通桌宠；启动 stderr 为空，实际运行进程有一个可见窗口。
venv pythonw 启动器和 conda 基础解释器属于父子进程，不代表启动两只独立桌宠。
这项检查使用 Windows 实际桌面，自动化窗口测试另使用 Qt offscreen。
原有右键自身状态、设置、AI、双人空间与退出菜单均保留并通过窗口测试。

## 不可据此承诺“所有功能均正常”

- 未实际连接你的公网域名、证书和服务器；Ubuntu/systemd、Docker 未部署实测。
- 未生成并验证安装版 exe。
- 没有对真实付费 LLM 发请求，不保证任意模型的工具选择准确性。
- 需要人工验收鼠标体验、多屏、游戏全屏、系统托盘、PawLiveWall 和任意第三方插件。
- 没有数日稳定性、休眠唤醒、长时间网络抖动或完整高负载测试。
- 礼物为免费祝福；串门只包含基础访客和一起玩耍；非学习模式使用已有姿态；
  共同日记为事件统计，不包含完整 AI 润色和全部专属互动动画。

因此结论是：当前启动故障已修复，已覆盖的本机核心流程通过；上述未验收项仍需按教程实际验证。
完整教程见 PAIR_SPACE_DEPLOY.md。
