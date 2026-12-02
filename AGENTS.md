# 项目协作约定

- 用户要求：每次完成代码修改后，运行适当验证，再提交并推送到 `origin`（https://github.com/stargre/linedog-pet.git）。当前使用 `main` 分支。
- 如果推送失败，保留本地提交并明确报告，禁止强制推送覆盖远端历史。
- 配置、API 密钥、聊天数据库、个人数据与运行日志不得提交。
- 当前程序入口为 `LineDogPetv2.8.3/智能桌宠.py`（源码 BAT 经 `main.py` 转入），`legacy/paired_v3` 为归档实现。
- Windows EXE 通过 `build_exe.bat` 或 `scripts/build_exe.ps1` 构建；产物 `dist/LineDogPet.exe` 与 `dist/_internal` 必须一起保留，不提交 Git。打包修改后应运行 `tests/exe_smoke.py`，保留正常 TEMP/TMP 环境验证实际 EXE，不能通过临时目录覆盖掩盖启动故障。
