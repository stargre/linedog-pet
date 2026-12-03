import copy
import json
import os
from pathlib import Path
import time
import uuid
from collections import deque
from PyQt6.QtCore import QObject,QProcess,QProcessEnvironment,QTimer,pyqtSignal
from .model import PRESETS,clean_apps,NotificationPolicy,notification_sender

DEFAULTS={"enabled":True,"preview":False,"dnd":False,"mute_fullscreen":True,
          "apps":PRESETS,"tim_qq_alias":False,"tray_pixels":False,"tray_region":{},"tray_app":"QQ","sender":True,"wechat_list_names":False}


class NotificationManager(QObject):
    status_changed=pyqtSignal(str)
    result_changed=pyqtSignal(str)
    sender_status_changed=pyqtSignal(str)
    received=pyqtSignal(dict)

    def __init__(self,app):
        super().__init__(app)
        self.app=app
        self.cfg=app.cfg.setdefault("app_notifications",copy.deepcopy(DEFAULTS))
        for k,v in DEFAULTS.items():
            self.cfg.setdefault(k,copy.deepcopy(v))
        self.cfg["apps"]=clean_apps(self.cfg["apps"])
        if not self.cfg.get("tim_preset_added"):
            if not any("tim" in [p.lower() for p in a["processes"]] for a in self.cfg["apps"]):
                self.cfg["apps"].insert(0,copy.deepcopy(PRESETS[0]))
            self.cfg["tim_preset_added"]=True
        self.policy=NotificationPolicy()
        self.records=deque(maxlen=50)
        self.window=None
        self.status="尚未启动"
        self.last_result="尚未检测到新提醒"
        self.running_apps=set()
        self.pending={}
        self.sender_requests={}
        self.control_path=None
        self.sender_status="微信姓名：等待新来信（窗口需保持打开，可被其他窗口遮挡）"
        self.closed=False
        self.buffer=b""
        self.last_frame=time.monotonic()
        self.process=QProcess(self)
        self.process.readyReadStandardOutput.connect(self.read)
        self.process.readyReadStandardError.connect(self.drain_error)
        self.process.errorOccurred.connect(lambda _:self.set_status("监听进程无法启动，请检查 Windows PowerShell"))
        self.process.finished.connect(self.finished)
        self.retry=QTimer(self)
        self.retry.setSingleShot(True)
        self.retry.timeout.connect(self.start)
        self.watchdog=QTimer(self)
        self.watchdog.setInterval(5000)
        self.watchdog.timeout.connect(self.check)
        from .attention import AttentionSink
        self.attention=AttentionSink(self)
        from .tray_pixels import TrayPixelMonitor
        self.tray_pixels=TrayPixelMonitor(self)
        QTimer.singleShot(1000,self.start)

    def set_status(self,value):
        self.status=value
        self.status_changed.emit(value)

    def collector_apps(self):
        apps=copy.deepcopy(self.cfg["apps"])
        tim=next((a for a in apps if a["name"]=="TIM" and a["enabled"]),None)
        if tim and self.cfg["tim_qq_alias"]:
            tim["processes"]=list(dict.fromkeys(tim["processes"]+["QQ","QQNT"]))
            tim["keywords"]=list(dict.fromkeys(tim["keywords"]+["QQ"]))
            # TIM can use the QQ executable; assign that signal to one app only.
            for app in apps:
                if app is not tim:
                    app["processes"]=[p for p in app["processes"] if p.lower() not in ("qq","qqnt")]
                    if app["name"]=="QQ":
                        app["enabled"]=False
        return apps

    def start(self):
        if self.closed or not self.cfg["enabled"]:
            self.set_status("已关闭")
            return
        if os.name!="nt":
            self.set_status("仅支持 Windows")
            return
        if self.process.state()!=QProcess.ProcessState.NotRunning:
            return
        shell=Path(os.environ.get("SystemRoot","C:/Windows"))/"System32/WindowsPowerShell/v1.0/powershell.exe"
        self.policy=NotificationPolicy()
        self.buffer=b""
        self.last_frame=time.monotonic()
        self.set_status("正在启动监听…")
        self.process.setProgram(str(shell))
        from ..config import data_dir
        cache=Path(data_dir())/"notification-runtime"
        cache.mkdir(parents=True,exist_ok=True)
        self.clear_control()
        self.control_path=cache/("notify-control-"+uuid.uuid4().hex+".json")
        environment=QProcessEnvironment.systemEnvironment()
        environment.insert("TEMP",str(cache))
        environment.insert("TMP",str(cache))
        self.process.setProcessEnvironment(environment)
        self.process.setArguments(["-NoLogo","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(Path(__file__).with_name("watch.ps1"))])
        self.process.start()
        # QProcess buffers data sent while starting; no GUI-thread wait.
        apps=self.collector_apps()
        wechat_names=self.cfg["sender"] and self.cfg["wechat_list_names"] and not self.cfg["dnd"] and any(a["name"]=="微信" and a["enabled"] for a in apps)
        self.process.write((json.dumps({"apps":apps,"preview":self.cfg["preview"],"sender":self.cfg["sender"],"wechat_names":wechat_names,"control_file":str(self.control_path)},ensure_ascii=True)+"\n").encode())
        self.watchdog.start()

    def drain_error(self):
        # Do not copy notification contents or process diagnostics into chat/logs.
        self.process.readAllStandardError()
        self.set_status("系统通知采集异常；可关闭后重试，部分应用可能不兼容")

    def read(self):
        if self.closed:
            return
        self.buffer+=bytes(self.process.readAllStandardOutput())
        if len(self.buffer)>131072:
            self.buffer=b""
            self.process.kill()
            return
        while b"\n" in self.buffer:
            line,self.buffer=self.buffer.split(b"\n",1)
            try:
                snapshot=json.loads(line.decode("utf-8-sig"))
                if snapshot.get("type")!="snapshot":
                    continue
                self.last_frame=time.monotonic()
                running=snapshot.get("running",[])
                self.running_apps=set(running)
                self.set_status("监听中 · 已发现："+("、".join(running) if running else "暂无选中的应用")+"（仅表示采集运行，不代表已检测到来信）")
                self.read_name_replies(snapshot.get("name_replies",[]))
                for notice in self.policy.consume(snapshot,self.cfg["preview"],sender=self.cfg["sender"]):
                    self.deliver(notice)
            except (ValueError,TypeError,AttributeError):
                continue

    def deliver(self,notice,test=False,deferred=False):
        if self.closed:
            return
        app=notice["app"]
        if notice.get("sender"):
            self.pending.pop(app,None)
        if not test and (not self.cfg["enabled"] or self.cfg["dnd"] or
            (self.cfg["mute_fullscreen"] and getattr(self.app,"_fs",False))):
            reason="提醒关闭" if not self.cfg["enabled"] else "免打扰" if self.cfg["dnd"] else "全屏暂停"
            self.last_result="检测到 "+notice["app"]+"，未显示："+reason
            self.result_changed.emit(self.last_result)
            return
        wechat_name=app=="微信" and self.cfg["wechat_list_names"] and notice.get("source") in ("任务栏消息提示","选定图标闪烁","未读数量变化")
        if not test and not deferred and self.cfg["sender"] and not notice.get("sender") and (wechat_name or notice.get("source") in ("任务栏消息提示","选定图标闪烁")):
            token=uuid.uuid4().hex
            self.pending[app]=(token,notice)
            def flush():
                item=self.pending.get(app)
                if item and item[0]==token:
                    self.pending.pop(app,None)
                    self.deliver(item[1],deferred=True)
            if wechat_name and self.process.state()==QProcess.ProcessState.Running:
                now=time.time()
                self.sender_requests={k:v for k,v in self.sender_requests.items() if now-v["time"]<8}
                self.sender_requests[token]={"app":app,"time":now}
                if self.control_path:
                    try:
                        temp=self.control_path.with_suffix(".tmp")
                        temp.write_text(json.dumps({"command":"sender","app":app,"request":token,"time":now}),encoding="utf-8")
                        temp.replace(self.control_path)
                    except OSError:
                        self.sender_status="微信姓名：无法提交识别请求"
                        self.sender_status_changed.emit(self.sender_status)
            QTimer.singleShot(3000 if wechat_name else 1800,flush)
            return
        record={**notice,"time":time.strftime("%H:%M:%S")}
        self.records.appendleft(record)
        text=("【测试】" if test else "")+notice["app"]+"："+notice["text"]
        if not self.app.cfg.get("bubble_on",True):
            record["delivery"]="未显示：原有设置里的字幕/气泡已关闭"
            self.set_status(record["delivery"])
        elif not self.app.pet.isVisible():
            record["delivery"]="未显示：小狗当前隐藏"
            self.set_status(record["delivery"])
        else:
            self.app.pet.show_bubble(text,6000)
            record["delivery"]="已显示小狗气泡"
        self.received.emit(record)
        trace=os.environ.get("LINEDOG_NOTIFY_TEST_REPORT")
        if trace:
            try:
                # Explicit diagnostic session: metadata only, never message bodies.
                with open(trace,"a",encoding="utf-8") as output:
                    metadata={k:record.get(k) for k in ("time","app","source","delivery")}
                    metadata["sender_available"]=bool(record.get("sender"))
                    output.write(json.dumps(metadata,ensure_ascii=False)+"\n")
            except OSError:
                pass
        self.last_result=notice["app"]+" · "+record["delivery"]
        self.result_changed.emit(self.last_result)

    def read_name_replies(self,replies):
        messages={"window-hidden":"请保持微信窗口打开；最小化或关闭到托盘时无法读取名字",
                  "window-unavailable":"没有找到微信主窗口","layout-unsupported":"微信窗口布局不受支持",
                  "capture-failed":"微信没有提供可用的窗口画面","baseline-needed":"正在建立基线，请稍后再接收一条消息",
                  "no-new-unread":"没有找到新增未读会话；请保持未读，不要打开会话",
                  "ambiguous":"多条会话同时变化，无法可靠确定发送者",
                  "ocr-unavailable":"本地中文识别不可用","text-unavailable":"未能读清会话名称","disabled":"本地姓名识别已关闭"}
        for reply in replies[:10]:
            request=self.sender_requests.pop(reply.get("request"),None)
            if not request or time.time()-request["time"]>8 or not self.cfg["sender"] or not self.cfg["wechat_list_names"]:
                continue
            name=notification_sender("微信",[],reply.get("sender","")) if reply.get("status")=="recognized" else ""
            self.sender_status="微信姓名："+("已识别新增未读会话名称" if name else messages.get(reply.get("status"),"未能可靠识别姓名"))
            self.sender_status_changed.emit(self.sender_status)
            trace=os.environ.get("LINEDOG_NOTIFY_TEST_REPORT")
            if trace:
                try:
                    with open(trace,"a",encoding="utf-8") as output:
                        output.write(json.dumps({"time":time.strftime("%H:%M:%S"),"app":"微信","source":"姓名识别诊断",
                                                "name_status":reply.get("status"),"sender_available":bool(name)},ensure_ascii=False)+"\n")
                except OSError:
                    pass
            if name:
                notice={"app":"微信","source":"微信未读会话","sender":name,"text":"收到「"+name+"」的新消息～","key":reply["request"]}
                if self.policy.accept(notice):
                    self.deliver(notice)

    def finished(self,*_):
        self.running_apps.clear()
        if self.closed or not self.cfg["enabled"]:
            return
        self.set_status("监听已中断，5秒后重试")
        self.retry.start(5000)

    def clear_control(self):
        if self.control_path:
            for path in (self.control_path,self.control_path.with_suffix(".tmp")):
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass

    def check(self):
        if time.monotonic()-self.last_frame>25:
            self.set_status("采集超时，正在恢复；桌宠本身不受影响")
            self.process.kill()

    def apply(self):
        self.pending.clear()
        self.sender_requests.clear()
        self.running_apps.clear()
        self.cfg["apps"]=clean_apps(self.cfg["apps"])
        self.records.clear()
        if self.window:
            self.window.refresh()
        self.app.save()
        self.retry.stop()
        self.watchdog.stop()
        if self.process.state()!=QProcess.ProcessState.NotRunning:
            self.process.kill()
        else:
            self.start()
        if not self.cfg["enabled"]:
            self.set_status("已关闭")

    def open(self):
        if not self.window:
            self.window=NotificationPanel(self)
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def close(self):
        self.closed=True
        self.pending.clear()
        self.sender_requests.clear()
        self.attention.shutdown()
        self.tray_pixels.close()
        self.retry.stop()
        self.watchdog.stop()
        self.process.kill()
        self.clear_control()
        if self.window:
            self.window.close()


from .panel import NotificationPanel
