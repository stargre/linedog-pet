# 本地安装与运行

当前版本不需要部署服务器。安装和 QQ/微信应用提醒设置详见 [本机应用消息提醒教程](docs/APP_NOTIFICATIONS.md)。

```powershell
Set-Location "D:\deepseek-harness\items\LineDogPet"
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements-dev.txt
```

已有环境无需重复创建。双击 启动桌宠.bat；打不开时运行 debug_start.bat。
旧双人空间的实现、启动脚本和文档均已归档到 legacy/paired_v3，不再是当前运行方案。
