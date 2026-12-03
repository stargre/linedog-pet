# 安装、启动与分发

## 普通用户：源码运行

需要 Windows 和 Python 3.12（64 位），推荐从 python.org 安装并启用 Python Launcher。下载整个项目 ZIP 后解压到任意可写目录，可包含空格和中文，不需要放到 D 盘或开发者的固定路径。

双击 start.bat：检测 Python → 创建项目 .venv → 安装 requirements/runtime.txt → 检查 Qt/网络/Schema/凭据库 → 无控制台启动 src/launch.py。首次需要网络下载依赖，以后直接启动。启动桌宠.bat 是兼容入口。

命令行等价操作：

```powershell
python run.py --setup-only
python run.py --check
python run.py
```

setup.bat 只准备环境，不启动；debug_start.bat 保留控制台错误。缺少 Python 时会明确提示安装 Python 3.12，缺少源码/素材时会提示缺少哪些目录。网络安装失败保留环境，可再次执行 setup.bat 重试。AI 不开启也能使用宠物、专注和家园。

requirements/runtime.txt 固定了 Windows / Python 3.12 验证使用的直接及传递依赖；runtime.in 是维护用兼容范围。dev.txt 和 build.txt 分别服务于开发和 PyInstaller，普通用户不必安装构建依赖。

## 普通用户：EXE 运行

获得完整发布文件夹后，双击 LineDogPet.exe，不需要 Python。必须同时保留 _internal 文件夹，复制或压缩分发整个文件夹。不能只发送一个 EXE。

本机最新构建位于 artifacts/release/LineDogPet。旧版构建归档于 artifacts/archive，避免误启动过期 EXE。GitHub 源码 ZIP 不包含本机的构建产物。

## 开发者构建

先执行 setup.bat，再双击 build_exe.bat。命令行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/build_exe.ps1
```

已有构建环境可加 -SkipInstall。输出默认为 artifacts/release/LineDogPet，构建中间文件位于 artifacts/build。脚本把完整新分发目录放到输出位置；如已有有效的旧分发目录，会先整体归档，而不是把旧素材与新素材合并。请先退出正在使用该分发目录的程序。

spec 位于 packaging/LineDogPet.spec。只收集 src、assets 和角色运行所需知识资料，不打包用户配置、数据库、密钥、日志、测试集或旧服务器。

构建自动调用 tests/exe_smoke.py，从无关目录、正常 TEMP/TMP 环境启动真实 GUI EXE，检查角色/GIF 图库、Qt、凭据后端、任务、计时、奖励、家园与探索。报告在 artifacts/tests/exe-report.json。

```powershell
.venv\Scripts\python.exe tests/exe_smoke.py artifacts/release/LineDogPet/LineDogPet.exe
```

## 数据与迁移

新安装优先使用 %APPDATA%\LineDogPet，其次 %LOCALAPPDATA%\LineDogPet；两处都不可写时使用 EXE/项目同级 data/profile。已有 D:\LineDogPet 存档继续保留该位置。可通过 LINEDOG_DATA_DIR 指定独立存档，设置后不会读取其它配置或凭据回退。

本机重构前的数据完整保留在 data/legacy，首次启动只补充复制目标缺失的文件，SQLite 使用 backup API 包含已提交 WAL，不复制旧 WAL/SHM。已存在的目标存档不会覆盖或自动合并。旧凭据读取保留兼容，不把 API 密钥写入 JSON。完整整理前备份在 artifacts/archive/before-layout.zip。

迁移后自启命令使用新的 src/launch.py；需使用新入口启动一次，让原有自启配置同步。这里不修改 Windows 安全设置或强行替用户启用自启。

当前功能不需要远程服务器或双人 WebSocket。旧文档的版本号目录和 dist-* 路径属于历史记录，新路径见 docs/PROJECT_LAYOUT.md。

项目内 artifacts/release 下的 EXE 会通过项目标记识别仓库根目录，源码和 EXE 在本机数据目录回退时共用根目录 data/profile；单独复制出去的发布文件夹则使用自己的 data/profile。正常可写的 Windows 用户目录仍优先，复制分发不会携带开发者的私人存档。
