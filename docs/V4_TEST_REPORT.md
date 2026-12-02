# V4.0 实测报告 — 2026-12-02

## 最终结果

`test_all.bat` 最终串行执行返回 0：88 项测试通过，0 失败、0 跳过。实际 Windows 文件夹 EXE 构建及诊断也返回 0，报告 version=4.0.0 / frozen=true / ok=true / errors=[]。

| 测试组 | 数量 | 秒 |
|---|---:|---:|
| 单元与 Mock LLM | 73 | 6.430 |
| 原菜单与 Qt 回归 | 11 | 0.800 |
| 专注 GUI | 1 | 1.064 |
| 生活中心完整流程及重启 | 1 | 2.216 |
| 原通知原生合成窗口 E2E | 1 | 25.527 |
| 微信会话名合成窗口 E2E | 1 | 2.959 |

## 实际执行命令

```powershell
.	est_all.bat
.\.venv\Scripts\python.exe tests\life_gui.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_life.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scriptsuild_exe.ps1 -SkipInstall -OutputDirectory dist-v4
.\.venv\Scripts\python.exe tests\exe_smoke.py dist-v4\LineDogPet.exe
```

最后一项由构建脚本自动调用，保留正常 TEMP/TMP，从无源码的工作目录启动实际 EXE。测试只在项目 .test-artifacts 下使用隔离 profile。没有付费 LLM 请求，没有对正式存档进行迁移。

## 覆盖内容

- 倒计时、正计时、四轮番茄钟与长休息、暂停/继续、跳过休息、取消、跨午夜、时钟跳变与调度停顿、重启等待继续。
- 同一 session/event 奖励去重、25×1 分钟与25分钟基础资源一致；短时无奖励；购买重复请求、库存溢出回滚、负余额拒绝。
- 独立宠物档案、食品消耗、免费喂食分离、亲密度上限、家具冷却及无食物不发 XP。
- 任务创建/编辑/子任务、关联时长、不自动完成、任务奖励去重、删除后历史保留。
- 原存档迁移保留经验/等级/零食/亲密度/累计值/已有历史/未完成计时；迁移失败回滚和重试、不重复导入、不凭空发币或重发旧成就。
- 地图尺寸、障碍、不可达与越界目标、非法出生点恢复、家具越界/重叠/堵门拒绝、旋转/移动/收回与库存一致。
- 真实场景移动、到达床边互动、采集冷却、专注派遣暂停与恢复、固定宝箱快照和幂等领取。
- GUI 全流程创建任务→专注→森林派遣→领取宝箱→购买家具→布置→寻路互动→关闭和重启恢复；再次打开家园不空白。
- 五个地图资源均加载，并实际在森林、海边、雪山中移动；穿戴前后渲染像素不同；关闭场景定时器停止。
- Mock LLM 操作真实计时、任务、钱包与家园入口；购买需真实确认；否定和询价不扣款；伪造已专注时长、未解锁探索和禁用上下文查询均拒绝。
- EXE 实测包含 SVG、原 GIF、Bongo、通知脚本、Windows 凭据库、Qt 场景、上述生活业务和存档；分发不需要单文件临时解压。

## 本次发现并修复的问题

1. 原 LLM worker 的 Python 闭包清理回调，在跨测试事件循环时触发 Windows access violation。改为 QObject 接收槽与 Qt 原生 deleteLater 连接后，完整单元集稳定通过；测试 BAT 同时修正负数退出码漏报。
2. 原三方音频枚举写法不适用于 PyQt6；改为 QSoundEffect.Loop.Infinite.value，并以真实枚举和本地 WAV 内容验证。
3. 生活中心显式隐藏子页面导致家园重开空白；改为继承父窗口可见性，新增重开断言。
4. 部分地图符号在测试字体中显示方框；替换为明确中文标识。
5. 首次与构建并行运行原通知 E2E 时，图标闪烁环节超时。单独重跑以及最终串行全套均通过；没有将首次失败隐藏为通过，也未据此宣称真实 QQ/TIM/微信所有版本兼容。

## 性能实测

`tests/app_probe.py` 在独立 profile 下执行，通知关闭、家园关闭、Qt 离屏桌面空闲，预热后采样约 10 秒。这是当前机器的短时结果，不是长期内存或所有硬件保证。

- 采样 9.996 秒，平均 RSS 83.12 MB。
- 单核口径 CPU 3.6%，线程 16。
- 20ms GUI 节拍：p95 23.27 ms，最大 41.16 ms。

## 截图

以下为真实 Qt 运行截图，不是静态 UI 代替功能：

- [专注中心](../.test-artifacts/v4/focus.png)
- [待办任务](../.test-artifacts/v4/tasks.png)
- [商店](../.test-artifacts/v4/shop.png)
- [背包](../.test-artifacts/v4/inventory.png)
- [室内家园及装扮](../.test-artifacts/v4/home.png)
- [深色家园](../.test-artifacts/v4/home-dark.png)
- [家具布置预览](../.test-artifacts/v4/placement.png)
- [世界总览及宝箱结果](../.test-artifacts/v4/world.png)
- [森林采集](../.test-artifacts/v4/forest.png)
- [花园](../.test-artifacts/v4/garden.png)
- [海边漫游](../.test-artifacts/v4/beach.png)
- [雪山漫游](../.test-artifacts/v4/snow_mountain.png)
- [收藏与目标](../.test-artifacts/v4/collection.png)

## 限制与未实际验证范围

没有实际锁屏、休眠电脑，也没有长期驻留压力测试；使用可控时钟验证对应业务行为。未播放扬声器进行听感评审，音频 API 和 WAV 数据已经测试。新装扮仅在两种内置角色指定家园 idle 动画上可靠显示，桌面全部动作覆盖仍未完成。美术为程序化原型，未实现天气、复杂剧情或制造系统。历史列表有显示上限，未提供手工补录奖励。详见 LIFE_ARCHITECTURE.md。

源码、文档、资源和 EXE 产物均位于当前项目；没有自动提交和推送。原始构建/测试/性能 JSON 保存在 .test-artifacts，属于忽略的本地验证产物。
