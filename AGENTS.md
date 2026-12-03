# 项目协作约定

- 最新 V4.0 开发要求：不得自动提交或推送 GitHub；完成后保留工作区修改供用户审阅。此要求覆盖早先自动推送约定。
- 如果推送失败，保留本地提交并明确报告，禁止强制推送覆盖远端历史。
- 配置、API 密钥、聊天数据库、个人数据与运行日志不得提交。
- 当前程序入口为 `src/smartpet/__main__.py`（源码 BAT 经根目录 `run.py` 与 `src/launch.py` 转入），`legacy/paired_v3` 为归档实现。
- Windows EXE 通过 `build_exe.bat` 或 `scripts/build_exe.ps1` 构建；产物 `artifacts/release/LineDogPet/LineDogPet.exe` 与同目录 `_internal` 必须一起保留，不提交 Git。打包修改后应运行 `tests/exe_smoke.py`，保留正常 TEMP/TMP 环境验证实际 EXE，不能通过临时目录覆盖掩盖启动故障。
