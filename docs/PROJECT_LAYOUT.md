# 目录重构与即用安装

本次保留此前 GIF 分类、人格与 V4.0 功能修改，在现有未提交工作区上整理，没有重置或提交代码。源目录改名、资源移动后，功能和业务模块保持原实现。

## 新目录职责

- src/smartpet：AI、FSM、界面、计时、家园、任务和原生提醒等 Python 代码；src/launch.py 为统一程序入口。
- assets/pets：三类 GIF 和 Bongo 素材；assets/resources：地图、家具、商品、音频与规则；assets/logo.*：图标。
- linedog_character_kb：原始角色卡/语料/验收资料，原目录与内容保留。
- requirements：runtime.in 为维护范围，runtime.txt 为已验证 Windows/Python 3.12 的依赖快照，dev/build 分层引用。
- packaging/LineDogPet.spec 与 scripts/build_exe.ps1：构建配置与执行脚本。
- artifacts/build、release、tests、temp、profiles、logs、archive：生成文件按用途归档，全部忽略提交。archive/before-layout.zip 为整理前完整备份，包含当时旧目录和文档/测试/脚本；working-tree.patch 保留整理前跟踪文件差异。
- data/legacy：原版本目录内的配置、数据库、插件与运行缓存原件；data/profile：系统用户目录不可写时的稳定回退存档。两者都不提交。
- docs/archive 与 legacy：过往说明和退役实现，不是当前入口。

根目录只保留项目说明、许可证、启动/安装/构建/测试入口和上述职责目录。.venv 是本机环境，不分发、不移动到源码中。

## 路径对应

| 旧路径 | 新路径 |
| --- | --- |
| LineDogPetv2.8.3/smartpet | src/smartpet |
| LineDogPetv2.8.3/智能桌宠.py | src/smartpet/__main__.py，经 src/launch.py 启动 |
| LineDogPetv2.8.3/pets | assets/pets |
| LineDogPetv2.8.3/resources | assets/resources |
| LineDogPetv2.8.3/config.json 与 *.db | 本机 data/legacy 原件，新运行位置按存档解析选择 |
| LineDogPet.spec | packaging/LineDogPet.spec |
| requirements-dev/build.txt | requirements/dev/build.txt |
| dist、dist-v4、dist-persona、dist-characters | artifacts/archive 内同名旧构建 |
| 最新 EXE | artifacts/release/LineDogPet/LineDogPet.exe |
| build | artifacts/build |
| .test-artifacts | artifacts/tests |
| pip-*、ldp_agent_*、临时测试目录 | artifacts/temp |

历史评测报告保留当时路径作为执行记录；开发与运行请使用本表的新路径。源文件引入资源统一经 config.APP_DIR，在源码模式指向 assets，在冻结模式指向 _internal。主题 SVG 和本地通知脚本仍与 Python 包放置，按 __file__ 定位；知识库在源码根目录或冻结资源根目录定位。

## 首次启动

完整下载项目 + Python 3.12（64 位）后，双击 start.bat。它选择项目环境/系统 Python，运行标准库 bootstrap 创建 .venv，安装运行依赖，校验所有入口和资源，然后通过 pythonw 启动应用。后续不重复安装已具备的依赖。setup.bat 仅准备环境，debug_start.bat 保留控制台错误。所有命令使用相对项目根的绝对路径，不依赖用户当前工作目录或固定盘符。

安装进度关闭 pip 的动态重绘，临时安装文件放 artifacts/temp/setup。网络失败保留可重试环境，不隐瞒错误；首次需要下载 Qt 等依赖，不能在没有依赖缓存且断网的机器上完成安装。

## 原存档与密钥

重构前桌宠已由用户正常退出。旧源码目录内数据没有删除，先保留完整 ZIP，再移动到 data/legacy。新程序首次迁移只复制目标缺失项：配置、日记、聊天、记忆、生活、历史数据库和插件数据。SQLite 使用只读 backup 包含已提交 WAL，关闭连接后原子替换迁移临时文件，不搬旧 WAL/SHM。

目标已存在的同名数据库不覆盖或自动合并，原数据可回查。默认优先已有 D 盘存档，否则依次尝试 APPDATA、LOCALAPPDATA、项目/EXE 同级 data/profile；明确 LINEDOG_DATA_DIR 时严格隔离，不读取其它存档或旧密钥。

目录不可写而回退时，可继续从旧 APPDATA 身份读取 Windows 凭据；配置仍不写明文 API 密钥。原开机启动项随新入口启动后的原配置同步逻辑更新。

## 验证方式

- run.py --check：检查项目结构、运行依赖、入口和素材。
- test_installation.py：首次环境创建、依赖安装命令、目录独立性、不可写目录回退、凭据隔离、WAL 数据迁移及目标不覆盖。
- test_all.bat：原单元、菜单、专注/生活/GIF 图库 GUI 与两项 Windows 原生提醒 E2E。
- build_exe.ps1：完整重新打包，默认先归档旧有效 bundle，避免旧 GIF 与新 GIF 合并；随后运行真实 EXE 自检，使用正常 TEMP/TMP 和隔离存档。
- 全新副本：无 .venv、无开发数据，复制到带中文和空格的路径，联网安装并从无关目录运行检查和实际 GUI 自检。结果记录在本机 artifacts/tests，不能用已有虚拟环境的通过冒充新环境安装。

本次没有进行额外付费人格评测；角色行为实现没有因目录整理而改写。

项目内 artifacts/release 下的 EXE 会通过项目标记识别仓库根目录，源码和 EXE 在本机数据目录回退时共用根目录 data/profile；单独复制出去的发布文件夹则使用自己的 data/profile。正常可写的 Windows 用户目录仍优先，复制分发不会携带开发者的私人存档。

## 本次最终实测结果

- 完整 test_all.bat：107 项通过（91 单元、11 菜单、专注 GUI、生活 GUI、GIF 图库 GUI、两项原生通知 E2E）。
- 实际 EXE：ok=true、frozen=true、errors=[]，确认项目根识别正确；495 张 GIF 的三类数量为 243/137/115。
- 全新副本起初没有 .venv 和用户数据，位于含中文和空格的路径，从无关工作目录执行 run.py --setup-only，实际在线安装全部依赖并返回 0；再经 run.py --check 和实际源码 GUI 自检通过。环境 include-system-site-packages=false，没有借用开发者环境。Qt 下载约 78 MB，首次安装受网络速度影响。
- 初次全新源码自检发现诊断脚本仍把通知脚本当成素材；已改为按 Python 包路径检查，最终源码和 EXE 都通过。最初的诊断失败日志保留，没有将它冒充首次全绿。
- 整理前后 5 个旧数据库都通过 SQLite quick_check，逐表记录数一致；原配置字节与备份一致。45 个 GIF 迁移的哈希再次核对。
- 运行摘要在 artifacts/tests/layout-summary.json，最终回归/构建日志为 layout-delivery-all.log、layout-delivery-build.log，首次安装为 bootstrap-final.log，最终新副本 GUI 为 fresh-gui-delivery.log。本机缓存和日志不提交。
- 未调用额外付费 AI，没有自动提交或推送。
