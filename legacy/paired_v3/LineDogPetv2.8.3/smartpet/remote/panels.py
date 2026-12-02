"""Independent pair space. All untrusted content is displayed as plain text."""
import json
import time
from datetime import date
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QPixmap
from PyQt6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLineEdit,
    QPushButton,QLabel,QTabWidget,QWidget,QListWidget,QListWidgetItem,QComboBox,
    QCheckBox,QSpinBox,QMessageBox,QInputDialog,QScrollArea)
from .protocol import ACTIONS, STATE_FIELDS, GIFTS


class PairPanel(QDialog):
    def __init__(self, manager):
        super().__init__()
        self.m, self.offset = manager,0
        self.setWindowTitle("LineDogPet · 双人空间")
        self.resize(680,760)
        self.setFont(QFont("Microsoft YaHei",10))
        from ..panels import apply_theme
        apply_theme(self,manager.app.cfg)
        layout = QVBoxLayout(self)
        portraits=QHBoxLayout()
        self.portraits=[QLabel(),QLabel()]
        self.portrait_chars=None
        for portrait in self.portraits:
            portrait.setFixedSize(76,76)
            portraits.addWidget(portrait)
        portraits.addStretch()
        layout.addLayout(portraits)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        self.notice = QLabel("先配置服务器地址并登录；新身份需要管理员提供一次性注册邀请。")
        self.notice.setWordWrap(True)
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.notice)
        manager.notice.connect(self.notice.setText)
        manager.updated.connect(self.refresh)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        account = QWidget()
        form = QFormLayout(account)
        self.url = QLineEdit(manager.cfg["url"])
        form.addRow("服务器 HTTPS 地址",self.url)
        self.local = QCheckBox("本机开发：允许 http://127.0.0.1")
        self.local.setChecked(manager.cfg["allow_local"])
        form.addRow(self.local)
        self.name,self.password,self.invite = QLineEdit(),QLineEdit(),QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.invite.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("用户昵称",self.name)
        form.addRow("密码（至少12字）",self.password)
        form.addRow("注册邀请（登录时留空）",self.invite)
        self.button(form,"登录 / 使用邀请注册",self.login)
        self.button(form,"连接 / 恢复连接",self.connect)
        self.button(form,"断开连接",manager.client.disconnect_server)
        self.button(form,"注销并删除本机凭据",manager.logout)
        self.auto = QCheckBox("启动后自动连接")
        self.auto.setChecked(manager.cfg["auto_connect"])
        form.addRow(self.auto)
        self.reconnect_box = QCheckBox("断线自动重连")
        self.reconnect_box.setChecked(manager.cfg["auto_reconnect"])
        form.addRow(self.reconnect_box)
        self.button(form,"创建配对码",lambda:manager.pair_operation("create"))
        self.code = QLineEdit()
        form.addRow("对方的配对码",self.code)
        self.button(form,"申请配对",lambda:manager.pair_operation("join",{"code":self.code.text().strip()}))
        self.requests = QListWidget()
        form.addRow("待确认申请",self.requests)
        self.button(form,"确认所选配对申请",lambda:self.pair_request("confirm"))
        self.button(form,"取消所选配对申请",lambda:self.pair_request("cancel"))
        self.button(form,"解除绑定",self.unbind)
        tabs.addTab(account,"连接与配对")
        chat = QWidget()
        box = QVBoxLayout(chat)
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索本机历史")
        self.search.textChanged.connect(self.refresh_history)
        box.addWidget(self.search)
        self.messages = QListWidget()
        box.addWidget(self.messages)
        self.input = QLineEdit()
        self.input.setMaxLength(2000)
        self.input.setPlaceholderText("消息或信件内容（保持原文）")
        box.addWidget(self.input)
        self.button(box,"发送消息",lambda:self.send("message",{"text":self.input.text()}))
        self.button(box,"写信",lambda:self.send("interaction",{"text":self.input.text()},"letter"))
        row = QHBoxLayout()
        for action,label in (("poke","戳一戳"),("hug","抱抱"),("kiss","亲亲"),("pet","摸头"),("feed","喂食")):
            b=QPushButton(label)
            b.clicked.connect(lambda _,a=action:self.send("interaction",{},a))
            row.addWidget(b)
        box.addLayout(row)
        self.gift = QComboBox()
        for key,label in GIFTS.items():
            self.gift.addItem(label,key)
        box.addWidget(self.gift)
        self.button(box,"送虚拟礼物（无限量祝福物品）",lambda:self.send("gift",{"gift_id":self.gift.currentData(),"text":self.input.text()}))
        self.button(box,"查看 / 打开所选消息、信件或礼物并发送已读",self.read)
        self.button(box,"重试所选发送失败事件",self.retry)
        self.button(box,"加载更多本机历史",self.more)
        self.button(box,"加载服务器最近历史",self.server_history)
        self.button(box,"清空本机双人历史",self.clear)
        self.button(box,"删除服务端自己发送的历史",self.clear_server)
        tabs.addTab(chat,"消息与互动")
        companion = QWidget()
        box = QVBoxLayout(companion)
        self.duration = QSpinBox()
        self.duration.setRange(1,14400)
        self.duration.setValue(1500)
        box.addWidget(QLabel("邀请时长（秒）；实时邀请需要对方在线并确认"))
        box.addWidget(self.duration)
        self.mode = QComboBox()
        for key,label in (("study","学习"),("work","工作"),("rest","休息"),("sleep","睡觉"),("play","玩耍")):
            self.mode.addItem(label,key)
        box.addWidget(self.mode)
        self.button(box,"请求串门",lambda:self.send("visit_request",{"duration_seconds":min(3600,self.duration.value())}))
        self.button(box,"邀请共同陪伴",lambda:self.send("shared_session_request",{"duration_seconds":self.duration.value(),"mode":self.mode.currentData()}))
        self.sessions_list = QListWidget()
        box.addWidget(self.sessions_list)
        for op,label in (("accept","接受邀请"),("reject","拒绝邀请"),("pause","暂停共同陪伴"),("resume","恢复共同陪伴（发起者）"),("end","结束 / 取消会话")):
            self.button(box,label,lambda _,op=op:self.session_operation(op))
        self.button(box,"与访客一起玩耍",self.play_visitor)
        tabs.addTab(companion,"串门与陪伴")
        privacy = QWidget()
        form = QFormLayout(privacy)
        self.pet_name = QLineEdit(manager.cfg["pet_name"])
        form.addRow("我的宠物名称",self.pet_name)
        self.dnd = QCheckBox("免打扰：拒绝动作及实时邀请")
        self.dnd.setChecked(manager.cfg["dnd"])
        form.addRow(self.dnd)
        self.agent = QCheckBox("启用 Agent 远程工具（发送前逐次预览确认）")
        self.agent.setChecked(manager.cfg["agent_tools"])
        form.addRow(self.agent)
        self.notify = QCheckBox("显示远程消息通知")
        self.notify.setChecked(manager.cfg["notifications"])
        form.addRow(self.notify)
        self.action_boxes,self.share_boxes = {},{}
        for field in sorted(ACTIONS):
            b=QCheckBox("允许接收 "+{"poke":"戳一戳","hug":"抱抱","kiss":"亲亲","pet":"摸摸头","feed":"喂食","letter":"信件"}[field])
            b.setChecked(field in manager.cfg["actions"])
            self.action_boxes[field]=b
            form.addRow(b)
        for field in sorted(STATE_FIELDS):
            b=QCheckBox("共享 "+{"pet_name":"宠物名称","character_id":"角色","mood":"心情","energy":"体力","state":"宠物状态","activity":"粗粒度活动（默认关闭）"}[field])
            b.setChecked(field in manager.cfg["sharing"])
            self.share_boxes[field]=b
            form.addRow(b)
        self.button(form,"保存设置和隐私权限",self.save)
        form.addRow(QLabel("TLS 保护传输，服务器可读取消息；未实现端到端加密。"))
        tabs.addTab(privacy,"隐私与设置")
        shared = QWidget()
        box = QVBoxLayout(shared)
        self.shared_list = QListWidget()
        box.addWidget(self.shared_list)
        self.button(box,"刷新共享记忆 / 共同日记 / 纪念日",self.load_shared)
        self.button(box,"提议共享记忆",lambda:self.add_shared("memory"))
        self.button(box,"新增纪念日",lambda:self.add_shared("anniversary"))
        self.button(box,"修改所选共同记录（重新请求对方确认）",self.edit_shared)
        self.button(box,"同意所选共享内容",lambda:self.shared_op("approve"))
        self.button(box,"删除所选共享内容",lambda:self.shared_op("delete"))
        tabs.addTab(shared,"共同记录")
        for index in range(tabs.count()):
            page=tabs.widget(index)
            label=tabs.tabText(index)
            tabs.removeTab(index)
            scroll=QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            tabs.insertTab(index,scroll,label)
        tabs.setCurrentIndex(0)
        self.clock=QTimer(self)
        self.clock.setInterval(1000)
        self.clock.timeout.connect(self.refresh_sessions)
        self.clock.start()
        self.refresh()

    def button(self, layout,label,callback):
        b=QPushButton(label)
        b.clicked.connect(callback)
        if isinstance(layout,QFormLayout):
            layout.addRow(b)
        else:
            layout.addWidget(b)
        return b

    def save(self):
        m=self.m
        if self.url.text().rstrip("/") != m.client.url:
            m.client.disconnect_server()
            m.client.token=""
            m.snapshot={}
            m.cleanup()
        m.cfg.update(url=self.url.text().strip(),allow_local=self.local.isChecked(),
            auto_connect=self.auto.isChecked(),auto_reconnect=self.reconnect_box.isChecked(),
            dnd=self.dnd.isChecked(),agent_tools=self.agent.isChecked(),
            notifications=self.notify.isChecked(),pet_name=self.pet_name.text()[:80],
            actions=[k for k,b in self.action_boxes.items() if b.isChecked()],
            sharing=[k for k,b in self.share_boxes.items() if b.isChecked()])
        m.app.save()
        m.preferences()
        self.notice.setText("设置已保存")

    def login(self):
        self.save()
        self.m.login(self.name.text().strip(),self.password.text(),self.invite.text())
        self.password.clear()
        self.invite.clear()

    def connect(self):
        self.save()
        self.m.reconnect()

    def send(self, kind,payload,action=None):
        result=self.m.send(kind,payload,action)
        self.notice.setText(json.dumps(result,ensure_ascii=False))
        if result.get("ok") and kind=="message":
            self.input.clear()

    def pair_request(self, op):
        item=self.requests.currentItem()
        if item:
            self.m.pair_operation(op,{"request_id":item.data(Qt.ItemDataRole.UserRole)})

    def unbind(self):
        if QMessageBox.question(self,"解除绑定","停止远程通信并结束所有会话？旧历史不会转移给新伙伴。")==QMessageBox.StandardButton.Yes:
            self.m.pair_operation("unbind")

    def refresh(self):
        m=self.m
        if m.closed:
            return
        partner=m.snapshot.get("partner",{})
        chars=(m.app.cfg.get("character","xiaobai"),partner.get("state",{}).get("character_id","xiaobai"))
        if chars != self.portrait_chars:
            self.portrait_chars=chars
            for portrait,char in zip(self.portraits,chars):
                portrait.setPixmap(QPixmap(m.app.assets.resolve("idle",char)).scaled(72,72,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        days=int((time.time()+m.offset-(m.snapshot.get("pair") or {}).get("created",time.time()))/86400)+1
        self.status.setText(f"{m.client.state} · 延迟 {m.client.latency} ms · 对方 {partner.get('display_name','未绑定')} · 在线 {partner.get('online',False)}\n共享状态 {json.dumps(partner.get('state',{}),ensure_ascii=False)} · 相伴 {days if m.pair_id else 0} 天")
        unread=m.store.c.execute("SELECT count(*) FROM history WHERE namespace=? AND pair_id=? AND direction='in' AND seen=0 AND json_extract(data,'$.type') IN ('message','gift','interaction')",
            (m.store.namespace,m.pair_id)).fetchone()[0]
        self.status.setText(self.status.text()+f" · 未读 {unread}")
        self.requests.clear()
        for req in m.snapshot.get("requests",[]):
            i=QListWidgetItem("申请："+req["applicant"])
            i.setData(Qt.ItemDataRole.UserRole,req["id"])
            self.requests.addItem(i)
        self.refresh_history()
        self.refresh_sessions()

    def refresh_history(self):
        selected=self.messages.currentRow()
        self.messages.clear()
        unread=0
        for row in reversed(self.m.store.history(self.m.pair_id,self.search.text(),50+self.offset)):
            e=json.loads(row["data"])
            if e["type"]=="pet_status":
                continue
            if row["direction"]=="in" and not row["seen"]:
                unread+=1
            content=e["payload"].get("text") or e.get("action") or e["payload"].get("gift_id") or e["type"]
            if row["direction"]=="in" and not row["seen"] and (e.get("action")=="letter" or e["type"]=="gift"):
                content="未打开的信件 / 礼物"
            i=QListWidgetItem(f"{'我' if row['direction']=='out' else e.get('sender_name','对方')} [{e.get('origin','human')}]：{content} [{row['status']}]")
            i.setData(Qt.ItemDataRole.UserRole,row)
            self.messages.addItem(i)
        self.messages.setToolTip(f"当前页未读 {unread} 条")
        if selected>=0:
            self.messages.setCurrentRow(selected)

    def read(self):
        item=self.messages.currentItem()
        if not item:
            return
        row=item.data(Qt.ItemDataRole.UserRole)
        e=json.loads(row["data"])
        dialog=QMessageBox(self)
        dialog.setWindowTitle("双人消息")
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(e["payload"].get("text") or GIFTS.get(e["payload"].get("gift_id"),e.get("action") or e["type"]))
        dialog.exec()
        if row["direction"]=="in":
            with self.m.store.c:
                self.m.store.c.execute("UPDATE history SET seen=1 WHERE namespace=? AND id=?", (self.m.store.namespace,e["event_id"]))
            self.m.ack(e,"READ")
            self.refresh_history()

    def retry(self):
        item=self.messages.currentItem()
        if item:
            row=item.data(Qt.ItemDataRole.UserRole)
            if row["direction"]=="out" and row["status"] in ("FAILED","PENDING"):
                self.m.store.mark(row["id"],"PENDING")
                self.m.retry_pending()

    def more(self):
        self.offset+=50
        self.refresh_history()

    def server_history(self):
        def loaded(d):
            for e in d.get("items",[]):
                e.pop("seq",None)
                status=e.pop("status","QUEUED")
                self.m.store.add(e,"out" if e.get("sender_id")==self.m.snapshot.get("user_id") else "in",status)
            self.refresh_history()
        self.m.client.request("/events/history?before="+str(getattr(self,"before",2147483647)),callback=lambda d:(setattr(self,"before",min([x.get("seq",2147483647) for x in d.get("items",[])] or [2147483647])),loaded(d)))

    def clear(self):
        if QMessageBox.question(self,"清空本机历史","仅删除本机副本，不删除服务端及对方已保存的副本。继续？")==QMessageBox.StandardButton.Yes:
            self.m.store.clear(self.m.pair_id)
            self.refresh_history()

    def clear_server(self):
        if QMessageBox.question(self,"删除服务端历史","删除服务端由你发送的事件；对方本机副本仍会保留。继续？")==QMessageBox.StandardButton.Yes:
            self.m.client.request("/history/clear",{},lambda _:self.notice.setText("服务端删除请求已处理"))

    def refresh_sessions(self):
        selected=self.sessions_list.currentRow()
        self.sessions_list.clear()
        for s in self.m.snapshot.get("sessions",[]):
            left=max(0,int(s["deadline"]-time.time()-self.m.offset))
            i=QListWidgetItem(f"{s['kind']} · {s['status']} · 剩余 {int(s['remaining']) if s['status']=='paused' else left} 秒")
            i.setData(Qt.ItemDataRole.UserRole,s)
            self.sessions_list.addItem(i)
        if selected>=0:
            self.sessions_list.setCurrentRow(selected)

    def session_operation(self, op):
        item=self.sessions_list.currentItem()
        if item:
            s=item.data(Qt.ItemDataRole.UserRole)
            prefix="visit" if s["kind"]=="visit_request" else "shared_session"
            self.send(prefix+("_update" if op in ("pause","resume") else "_"+op),
                {"session_id":s["id"],**({"operation":op,"revision":s["revision"]} if op in ("pause","resume") else {})})

    def play_visitor(self):
        if self.m.visitor:
            self.m.visitor.play_with()
            self.m.app.pet.play_with()

    def load_shared(self):
        def loaded(d):
            self.shared_list.clear()
            for x in d.get("items",[]):
                label=x["kind"]+"："+x["text"]+("（双方确认）" if x["approved"] else "（待对方确认）")
                if x["kind"]=="anniversary":
                    label+=f" · {x['day']} · 距离 {(date.fromisoformat(x['day'])-date.today()).days} 天"
                i=QListWidgetItem(label)
                i.setData(Qt.ItemDataRole.UserRole,x["id"])
                self.shared_list.addItem(i)
            for x in d.get("diary",[]):
                self.shared_list.addItem(f"{x['day']}：{x['kind']} 共 {x['count']} 次（真实事件统计）")
        self.m.client.request("/shared",callback=loaded)

    def add_shared(self,kind):
        text,ok=QInputDialog.getText(self,"共同记录","内容")
        if not ok or not text:
            return
        day=""
        if kind=="anniversary":
            day,ok=QInputDialog.getText(self,"纪念日","日期 YYYY-MM-DD")
            if not ok:
                return
        self.m.client.request("/shared",{"operation":"create","kind":kind,"text":text,"day":day},lambda _:self.load_shared())

    def shared_op(self,op):
        i=self.shared_list.currentItem()
        if i and i.data(Qt.ItemDataRole.UserRole):
            self.m.client.request("/shared",{"operation":op,"id":i.data(Qt.ItemDataRole.UserRole)},lambda _:self.load_shared())

    def edit_shared(self):
        i=self.shared_list.currentItem()
        if not i or not i.data(Qt.ItemDataRole.UserRole):
            return
        text,ok=QInputDialog.getText(self,"修改共同记录","新内容")
        if not ok:
            return
        day,ok=QInputDialog.getText(self,"日期","纪念日输入 YYYY-MM-DD；记忆留空")
        if ok:
            self.m.client.request("/shared",{"operation":"edit","id":i.data(Qt.ItemDataRole.UserRole),"text":text,"day":day},lambda _:self.load_shared())
