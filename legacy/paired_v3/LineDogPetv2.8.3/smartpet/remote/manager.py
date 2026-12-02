import copy
import hashlib
import json
import os
from pathlib import Path
import time
from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from .auth import CredentialVault
from .client import RemoteClient
from .dispatcher import RemoteActionDispatcher
from .protocol import event, validate, ACTIONS, STATE_FIELDS
from .storage import RemoteStore

DEFAULTS = {"url":"", "auto_connect":False,"auto_reconnect":True,"allow_local":False,
            "actions":sorted(ACTIONS),"sharing":[],"dnd":False,"agent_tools":False,
            "heartbeat_seconds":30,"heartbeat_timeout":90,"max_backoff":60,
            "notifications":True, "pet_name":"小狗","retention_days":90}


class RemoteManager(QObject):
    updated = pyqtSignal()
    notice = pyqtSignal(str)

    def __init__(self, app, data_dir):
        super().__init__(app if isinstance(app,QObject) else None)
        self.app = app
        self.closed = False
        self.cfg = app.cfg.setdefault("remote",copy.deepcopy(DEFAULTS))
        for k,v in DEFAULTS.items():
            self.cfg.setdefault(k,copy.deepcopy(v))
        self.client = RemoteClient(self.cfg,self)
        self.client.packet.connect(self.receive)
        self.client.error.connect(self.notice)
        self.client.changed.connect(self.connection_changed)
        self.store = RemoteStore(str(Path(data_dir)/"remote_history.db"))
        self.profile = os.path.abspath(data_dir)
        self.snapshot, self.window, self.visitor = {}, None, None
        self.focus_id, self.previous_mode = None,None
        self.offset, self.last_state, self.revision = 0,None,int(time.time()*1000)
        self.preferences_sent = False
        self.anniversary_day = None
        self.dispatcher = RemoteActionDispatcher(self)
        self.timer = QTimer(self)
        self.timer.setInterval(2000)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.client.changed.connect(lambda _: self.updated.emit())
        if self.cfg["auto_connect"] and self.cfg["url"]:
            QTimer.singleShot(0,self.reconnect)

    def configure(self):
        previous=self.client.url
        self.client.configure(self.cfg["url"])
        if previous and previous != self.client.url:
            self.client.disconnect_server()
            self.client.token=""
            self.snapshot={}
            self.store.namespace=""
            self.cleanup()
        return CredentialVault(self.profile,self.client.url)

    def reconnect(self):
        try:
            vault = self.configure()
            token = self.client.token or vault.read()
            if token:
                self.client.connect_server(token)
            else:
                self.notice.emit("请先登录")
        except ValueError as e:
            self.notice.emit(str(e))

    def login(self, name, password, invite=""):
        try:
            vault = self.configure()
        except ValueError as e:
            self.notice.emit(str(e))
            return
        self.client.disconnect_server()
        def logged(d):
            if "token" not in d:
                return
            if not vault.write(d["token"]):
                self.notice.emit("系统凭据库不可用：本次凭据仅保留在内存，重启需重新登录")
            self.client.connect_server(d["token"])
        self.client.request("/auth/register" if invite else "/auth/login",
            {"display_name":name,"password":password,**({"invite":invite} if invite else {})},logged)

    def logout(self):
        vault = self.configure()
        def finished(_):
            self.client.disconnect_server()
            self.client.token = ""
            vault.write("")
            self.snapshot = {}
            self.cleanup()
            self.updated.emit()
        self.client.request("/auth/logout",{},finished)

    def pair_operation(self, op, data=None):
        if not self.client.token:
            self.notice.emit("请先登录")
            return
        self.client.request("/pair/"+op,data or {},lambda d:self.notice.emit(
            "配对码："+d["code"]+"（10分钟内有效）" if "code" in d else ("申请已提交，等待邀请方确认" if op=="join" else "操作完成") if "error" not in d else d["error"]))

    @property
    def pair_id(self):
        return (self.snapshot.get("pair") or {}).get("id","")

    def send(self, kind, payload=None, action=None, origin="human"):
        if not self.pair_id:
            return {"ok":False,"error":"请先登录并绑定"}
        try:
            e = validate(event(kind,payload,action,origin))
        except (ValueError,KeyError,TypeError) as ex:
            return {"ok":False,"error":str(ex)}
        stored = {**e,"pair_id":self.pair_id}
        self.store.add(stored,"out","PENDING")
        submitted = self.client.send(e)
        self.updated.emit()
        return {"ok":True,"event_id":e["event_id"],"status":"SUBMITTED" if submitted else "PENDING",
                "detail":"等待服务器确认；未代表对方收到或执行"}

    def ack(self, e, status):
        if not self.pair_id or e.get("pair_id") != self.pair_id:
            return
        self.client.send(event("ack",{"event_id":e["event_id"],"status":status}))
        self.store.mark(e["event_id"],status)

    def receive(self, p):
        if self.closed:
            return
        kind = p.get("type")
        if kind == "snapshot":
            old_pair = self.pair_id
            self.snapshot = p["payload"]
            self.offset = self.snapshot["server_time"]-time.time()
            self.store.namespace = hashlib.sha256((self.client.url+"|"+self.snapshot["user_id"]).encode()).hexdigest()
            if old_pair != self.pair_id:
                self.cleanup()
                self.dispatcher.clear()
                self.last_state = None
            self.client.set_state("PAIRED" if self.pair_id else "CONNECTED")
            if not self.preferences_sent:
                self.preferences_sent = True
                self.preferences()
            self.retry_pending()
            self.sessions()
        elif kind in ("receipt","error"):
            if p.get("event_id"):
                self.store.mark(p["event_id"],p.get("status","FAILED"))
            if kind == "error":
                self.notice.emit(p.get("message","远程操作失败"))
        elif kind == "event":
            e = p["payload"]
            if e.get("pair_id") != self.pair_id:
                return
            # Validate the client-origin subset with the very same contract.
            trusted = {"sender_id","recipient_id","pair_id","sender_name","server_time"}
            try:
                validate({k:v for k,v in e.items() if k not in trusted})
            except (ValueError,TypeError,KeyError):
                self.ack(e,"EXPIRED")
                return
            fresh = self.store.add(e,"in","DELIVERED")
            row = self.store.c.execute("SELECT status FROM history WHERE namespace=? AND id=?", (self.store.namespace,e["event_id"])).fetchone()
            self.ack(e,row[0] if row and row[0] in ("READ","EXECUTED","REJECTED","EXPIRED") else "DELIVERED")
            if fresh:
                if e["type"]=="interaction" and e.get("action")!="letter":
                    self.dispatcher.submit(e)
                elif e["type"]=="message":
                    if self.cfg["notifications"] and not self.cfg["dnd"]:
                        self.app.pet.show_bubble(e["sender_name"]+"："+e["payload"]["text"])
                elif e["type"]=="pet_status":
                    partner = self.snapshot.get("partner",{})
                    if e["payload"]["revision"] > partner.get("revision",0):
                        partner.update(state=e["payload"]["state"],revision=e["payload"]["revision"])
                elif e["type"].endswith("_request"):
                    self.notice.emit("收到邀请，请在双人空间中接受或拒绝")
        self.updated.emit()

    def preferences(self):
        if self.client.state in ("CONNECTED","PAIRED"):
            self.client.request("/preferences",{k:self.cfg[k] for k in ("actions","sharing","dnd")})

    def retry_pending(self):
        if self.client.state != "PAIRED":
            return
        for e in self.store.pending(self.pair_id):
            e.pop("pair_id",None)
            self.client.send(e)

    def connection_changed(self, state):
        if state in ("DISABLED","DISCONNECTED","RECONNECTING","ERROR"):
            self.preferences_sent = False
        if state not in ("CONNECTED","PAIRED","AUTHENTICATING","CONNECTING"):
            self.cleanup()
            self.dispatcher.clear()

    def tick(self):
        self.sessions()
        with self.store.c:
            self.store.c.execute("DELETE FROM history WHERE created<? AND status NOT IN ('PENDING','QUEUED')",
                (time.time()-max(1,int(self.cfg["retention_days"]))*86400,))
        if self.client.state != "PAIRED":
            return
        state = {"pet_name":self.cfg["pet_name"],"character_id":self.app.cfg.get("character","xiaobai"),
                 "mood":self.app.cfg.get("mood",80),"energy":self.app.cfg.get("energy",80),
                 "state":self.app.pet.state}
        state["activity"]={"code":"working","browser":"relaxing"}.get(getattr(self.app,"_comp_mode",None),"idle")
        state = {k:v for k,v in state.items() if k in self.cfg["sharing"]}
        if state != self.last_state:
            self.revision = max(self.revision+1,int(time.time()*1000))
            self.send("pet_status",{"state":state,"revision":self.revision})
            self.last_state = state
        today=time.strftime("%Y-%m-%d")
        if self.anniversary_day != today:
            self.anniversary_day=today
            def checked(d):
                self.shared_cache=d
                for x in d.get("items",[]):
                    if x["approved"] and x["kind"]=="anniversary" and x["day"][5:]==today[5:]:
                        self.notice.emit("今天是共同纪念日："+x["text"])
            self.client.request("/shared",callback=checked)

    def sessions(self):
        now = time.time()+self.offset
        active = [s for s in self.snapshot.get("sessions",[]) if s["status"] in ("active","paused") and s["deadline"]>now]
        visit = next((s for s in active if s["kind"]=="visit_request" and s["target"]==self.snapshot.get("user_id")),None)
        if visit and not self.visitor and self.client.state=="PAIRED":
            from ..pet import PetWidget
            cfg = copy.deepcopy(self.app.cfg)
            char = self.snapshot.get("partner",{}).get("state",{}).get("character_id","xiaobai")
            cfg.update(character=char if self.app.assets.has_character(char) else "xiaobai",
                       sound_on=False,follow_mode="off",roam_enabled=False)
            self.visitor = PetWidget(self.app.assets,self.app.sound,cfg)
            self.visitor.move(self.app.pet.x()+self.app.pet.width()+15,self.app.pet.y())
            self.visitor.show()
            self.visitor.show_bubble("访客："+self.snapshot.get("partner",{}).get("display_name","对方"))
        elif not visit:
            self.close_visitor()
        focus = next((s for s in active if s["kind"]=="shared_session_request"),None)
        if focus and focus["status"]=="active" and self.focus_id != focus["id"]:
            self.previous_mode = self.app.pet.base_mode
            self.focus_id = focus["id"]
            self.app.pet.set_companion("code" if focus["mode"] in ("study","work") else None)
        elif (not focus or focus["status"]=="paused") and self.focus_id:
            self.app.pet.base_mode = self.previous_mode or "idle"
            self.app.pet._back_to_base()
            self.focus_id = None

    def close_visitor(self):
        if self.visitor:
            self.visitor.close()
            self.visitor.deleteLater()
            self.visitor = None

    def cleanup(self):
        self.close_visitor()
        if self.focus_id:
            self.app.pet.base_mode = self.previous_mode or "idle"
            self.app.pet._back_to_base()
            self.focus_id = None

    def open(self):
        if not self.window:
            from .panels import PairPanel
            self.window = PairPanel(self)
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.updated.disconnect()
        except TypeError:
            pass
        self.client.disconnect_server()
        self.cleanup()
        self.timer.stop()
        self.dispatcher.timer.stop()
        if self.window:
            self.window.clock.stop()
            self.window.close()
        self.store.close()
