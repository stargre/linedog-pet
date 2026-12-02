# 本地安装与运行

当前版本不需要部署服务器。安装和 QQ/微信应用提醒设置详见 [本机应用消息提醒教程](docs/APP_NOTIFICATIONS.md)。

```powershell
Set-Location "D:\deepseek-harness\items\LineDogPet"
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements-dev.txt
```

已有环境无需重复创建。源码方式可双击 启动桌宠.bat；打不开时运行 debug_start.bat。

## Windows EXE

V4.0 本次产物为 `dist-v4\LineDogPet.exe`。保留旁边 `_internal` 文件夹。先退出旧桌宠再运行；本次开发没有自动升级正式存档。

不覆盖旧 EXE 的构建命令：`powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\build_exe.ps1 -SkipInstall -OutputDirectory dist-v4`。需要安装构建依赖时去掉 `-SkipInstall`。V4 无新增第三方运行依赖，音频使用既有 PyQt6 的 QtMultimedia。

V4 默认数据根目录沿用原程序，新增 `life.db` 和迁移前的 `focus_growth-v3-backup.json`。详见 [迁移说明](docs/DATA_MIGRATION.md)。构建缓存与产物限制在项目内；业务验证使用独立配置，不覆盖个人数据。

已打包时直接双击 `dist\LineDogPet.exe`。它是 GUI 程序，包含 Python、Qt 和内置小狗素材，运行时不需要另装 Python，也不会弹出启动命令行。**请保留旁边的 `_internal` 文件夹；移动程序时整个 `dist` 文件夹一起复制，也可以为 EXE 创建桌面快捷方式。**

自己构建：双击项目根目录的 `build_exe.bat`，或执行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

首次构建需要网络下载 `requirements-build.txt` 中的依赖。脚本随后使用 `LineDogPet.spec` 打包，再自动运行独立存档的 EXE 验证。已有构建依赖时可传 `-SkipInstall`。

构建仅收集程序、四组内置素材、图标、主题 SVG 和通知 PowerShell 脚本；不打包本机配置、密钥、数据库、运行日志或用户插件。`build/` 和 `dist/` 均由 Git 忽略；仓库保存可复现的构建配置，EXE 在本机生成。

EXE 与源码版本共用原有存档位置（默认 `D:\LineDogPet`），也共用单实例限制；切换前先从托盘退出旧桌宠，再启动 EXE。当前使用文件夹打包，直接读取旁边 `_internal` 内的运行文件，无需启动时解压到系统临时目录，修复原单文件版无法创建临时目录而打不开的问题。开机自启已有冻结程序路径支持；如旧设置指向 Python，使用 EXE 启动后在设置里重新关闭、开启一次自启即可。

验证命令（必须先构建）：

```powershell
& .\.venv\Scripts\python.exe tests\exe_smoke.py dist\LineDogPet.exe
```

此命令保留正常的 TEMP/TMP 环境，检查 Windows GUI 子系统与依赖目录，并从无源码的工作目录启动真实 EXE，验证 Qt、GIF、Bongo 素材、通知脚本、凭据库、专注奖励、喂食与存档。结果位于 `.test-artifacts/exe-report.json`，预览位于 `.test-artifacts/exe-panel.png`。诊断不会连接用户 AI 服务或改动正常使用的存档。

旧双人空间的实现、启动脚本和文档均已归档到 legacy/paired_v3，不再是当前运行方案。
