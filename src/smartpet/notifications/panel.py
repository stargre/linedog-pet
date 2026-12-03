"""Card-based local notification preferences. Collection stays in manager.py."""
import copy
from PyQt6.QtCore import Qt,QSize,QRectF,QEvent,QTimer
from PyQt6.QtGui import QColor,QPainter,QPen,QPainterPath,QFont,QIcon,QPixmap
from PyQt6.QtWidgets import (QDialog,QWidget,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,
    QLabel,QPushButton,QComboBox,QListWidget,QListWidgetItem,QInputDialog,QScrollArea,
    QButtonGroup,QStyledItemDelegate,QStyle,QApplication)
from ..panels import ToggleSwitch,apply_theme
from ..ui import theme_palette,FadeStack,install_interactions
from .model import clean_apps


def label(text,role=None):
    widget=QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    if role:
        widget.setProperty("role",role)
    return widget


def nav_icon(index,colour):
    image=QPixmap(20,20);image.fill(Qt.GlobalColor.transparent)
    p=QPainter(image);p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(colour),1.6));p.setBrush(Qt.BrushStyle.NoBrush)
    if index==0:
        for x,y in ((3,3),(12,3),(3,12),(12,12)):
            p.drawRoundedRect(QRectF(x,y,5,5),1.3,1.3)
    elif index==1:
        p.drawRoundedRect(QRectF(3,3,10,10),2,2);p.drawRoundedRect(QRectF(8,8,10,10),2,2)
    elif index==2:
        for y,x in ((5,7),(10,13),(15,6)):
            p.drawLine(3,y,17,y);p.drawEllipse(QRectF(x-2,y-2,4,4))
    elif index==3:
        path=QPainterPath();path.moveTo(2,11);path.lineTo(6,11);path.lineTo(9,4)
        path.lineTo(12,16);path.lineTo(15,9);path.lineTo(18,9);p.drawPath(path)
    else:
        p.drawEllipse(QRectF(3,3,14,14));p.drawLine(10,6,10,11);p.drawLine(10,11,14,12)
    p.end();return QIcon(image)


class AppDelegate(QStyledItemDelegate):
    def __init__(self,cfg,parent):
        super().__init__(parent);self.cfg=cfg

    def paint(self,painter,option,index):
        c=theme_palette(self.cfg.get("theme_color"),self.cfg.get("dark_mode",False))
        app=index.data(Qt.ItemDataRole.UserRole) or {}
        checked=index.data(Qt.ItemDataRole.CheckStateRole)==Qt.CheckState.Checked.value
        hover=bool(option.state&QStyle.StateFlag.State_MouseOver)
        focus=bool(option.state&QStyle.StateFlag.State_HasFocus)
        p=painter;p.save();p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r=QRectF(option.rect).adjusted(1,3,-1,-3)
        p.setBrush(QColor(c["accent_soft"] if checked else c["flat_h"] if hover else c["bg2"]))
        p.setPen(QPen(QColor(c["main"] if checked or focus else c["border"]),1.4 if focus else 1))
        p.drawRoundedRect(r,11,11)
        badge=QRectF(r.left()+14,r.top()+14,34,34)
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(c["flat_h"]));p.drawRoundedRect(badge,10,10)
        font=QFont("Microsoft YaHei UI",10);font.setBold(True);p.setFont(font);p.setPen(QColor(c["text2"]))
        name=app.get("name","")
        p.drawText(badge,Qt.AlignmentFlag.AlignCenter,name[:1])
        p.setPen(QColor(c["text"]));p.drawText(QRectF(r.left()+62,r.top()+11,r.width()-112,23),Qt.AlignmentFlag.AlignVCenter,name)
        font.setBold(False);font.setPointSize(8);p.setFont(font);p.setPen(QColor(c["hint"]))
        p.drawText(QRectF(r.left()+62,r.top()+34,r.width()-112,18),Qt.AlignmentFlag.AlignVCenter," · ".join(app.get("processes",[])))
        check=QRectF(r.right()-35,r.top()+23,18,18)
        p.setPen(QPen(QColor(c["main"] if checked else c["scroll"]),1));p.setBrush(QColor(c["main"] if checked else c["input"]))
        p.drawRoundedRect(check,5,5)
        if checked:
            p.setPen(QPen(QColor(c["accent_ink"]),1.9,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
            path=QPainterPath();path.moveTo(check.left()+4,check.top()+9);path.lineTo(check.left()+7.5,check.top()+12.5);path.lineTo(check.left()+14,check.top()+5.5);p.drawPath(path)
        p.restore()

    def sizeHint(self,option,index):
        return QSize(200,70)

    def editorEvent(self,event,model,option,index):
        click=event.type()==QEvent.Type.MouseButtonRelease and event.button()==Qt.MouseButton.LeftButton
        key=event.type()==QEvent.Type.KeyPress and event.key()==Qt.Key.Key_Space
        if click or key:
            checked=index.data(Qt.ItemDataRole.CheckStateRole)==Qt.CheckState.Checked.value
            return model.setData(index,Qt.CheckState.Unchecked if checked else Qt.CheckState.Checked,Qt.ItemDataRole.CheckStateRole)
        return super().editorEvent(event,model,option,index)


class NotificationPanel(QDialog):
    def __init__(self,m):
        super().__init__()
        self.m=m;self._loading=True;self._dirty=False
        self.setObjectName("root")
        self.setWindowTitle("小狗 · 应用消息提醒")
        self.setMinimumSize(720,530)
        screen=QApplication.primaryScreen().availableGeometry()
        self.resize(min(960,screen.width()-50),min(730,screen.height()-60))
        root=QVBoxLayout(self);root.setContentsMargins(22,20,22,16);root.setSpacing(16)
        body=QHBoxLayout();body.setSpacing(22);root.addLayout(body,1)
        side=QFrame();side.setObjectName("uiSidebar");side.setFixedWidth(174)
        sidebar=QVBoxLayout(side);sidebar.setContentsMargins(15,22,15,18);sidebar.setSpacing(7)
        sidebar.addWidget(label("LINE DOG PET","eyebrow"))
        sidebar.addWidget(label("消息中心","title"))
        sidebar.addWidget(label("让小狗替你留意消息。","muted"));sidebar.addSpacing(24)
        self.navigation=QButtonGroup(self)
        self.stack=FadeStack()
        c=theme_palette(m.app.cfg.get("theme_color"),m.app.cfg.get("dark_mode",False))
        for i,text in enumerate(("概览","关注的应用","提醒偏好","兼容与检测","最近提醒")):
            button=QPushButton(text);button.setCheckable(True);button.setProperty("variant","nav")
            button.setIcon(nav_icon(i,c["hint"]));button.setIconSize(QSize(18,18))
            self.navigation.addButton(button,i);sidebar.addWidget(button)
        sidebar.addStretch(1)
        sidebar.addWidget(label("本机运行","eyebrow"))
        sidebar.addWidget(label("提醒以小狗气泡显示。","muted"))
        body.addWidget(side);body.addWidget(self.stack,1)
        self.navigation.idClicked.connect(self.stack.setCurrentIndex)
        self.stack.currentChanged.connect(lambda i:self.navigation.button(i).setChecked(True))

        # Overview.
        page=self.page("消息提醒","一声轻轻的提醒，不打断你正在做的事。")
        tiles=QHBoxLayout();tiles.setSpacing(14)
        card,box=self.card("提醒状态")
        self.connection=label("正在连接…","section");box.addWidget(self.connection)
        self.run_badge=label("本机提醒","badge");box.addWidget(self.run_badge,0,Qt.AlignmentFlag.AlignLeft)
        box.addWidget(label("收到提醒后，小狗会说一句短句。","muted"));tiles.addWidget(card,1)
        card,box=self.card("正在关注")
        self.app_count=label("0 个应用","title");box.addWidget(self.app_count)
        self.app_summary=label("","muted");box.addWidget(self.app_summary);tiles.addWidget(card,1)
        page.addLayout(tiles)
        card,box=self.card("最近一次提醒")
        self.last_notice=label("还没有新的提醒","section");box.addWidget(self.last_notice)
        self.result=label(m.last_result,"muted");box.addWidget(self.result)
        m.result_changed.connect(self.result.setText)
        page.addWidget(card)
        card,box=self.card("快捷控制")
        self.enabled=self.switch(box,"启用消息提醒","由小狗的原有气泡显示提醒。",m.cfg["enabled"])
        self.dnd=self.switch(box,"免打扰","暂停所有应用提醒。",m.cfg["dnd"])
        page.addWidget(card);page.addStretch(1)

        # App selection.
        page=self.page("关注的应用","选择你希望小狗留意的应用，调整后保存更改。")
        card,box=self.card("应用列表")
        self.apps=QListWidget();self.apps.setMouseTracking(True)
        self.apps.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        self.apps.setMinimumHeight(290);self.apps.setMaximumHeight(380)
        self.apps.setItemDelegate(AppDelegate(m.app.cfg,self.apps))
        self.apps.itemChanged.connect(self.changed)
        box.addWidget(self.apps)
        row=QHBoxLayout();add=QPushButton("＋ 添加应用");add.clicked.connect(self.add)
        remove=QPushButton("移除选中项");remove.setProperty("variant","ghost");remove.clicked.connect(self.remove)
        row.addWidget(add);row.addWidget(remove);row.addStretch(1);box.addLayout(row)
        page.addWidget(card);page.addWidget(label("应用需要在电脑上运行。选中应用不代表所有版本都能提供消息信息。","muted"));page.addStretch(1)

        # Notification preferences.
        page=self.page("提醒偏好","控制显示哪些信息，以及什么时候安静下来。")
        card,box=self.card("气泡里的信息")
        self.sender=self.switch(box,"显示发送者／会话名称","可用时显示名称，无法确定时保留普通提醒。",m.cfg["sender"])
        self.wechat_names=self.switch(box,"微信本地名称识别","只识别未读会话名称；微信窗口需保持打开，可被遮挡。",m.cfg["wechat_list_names"])
        self.preview=self.switch(box,"显示通知正文预览","开启后可能在小狗气泡中显示通知文字。",m.cfg["preview"])
        page.addWidget(card)
        card,box=self.card("安静的时机")
        self.fullscreen=self.switch(box,"全屏时暂停提醒","游戏、视频等全屏场景中保持安静。",m.cfg["mute_fullscreen"])
        page.addWidget(card)
        page.addWidget(label("通知仅在本机处理，不交给 AI；最近提醒在关闭软件后清空。","muted"));page.addStretch(1)

        # Compatibility and diagnostics.
        page=self.page("兼容与检测","遇到漏报或姓名缺失时，在这里查看和调整。")
        card,box=self.card("微信姓名识别")
        self.sender_result=label(m.sender_status,"muted");box.addWidget(self.sender_result)
        m.sender_status_changed.connect(self.sender_result.setText);page.addWidget(card)
        card,box=self.card("仅有托盘闪动时")
        self.pixel_box=self.switch(box,"选定图标闪动检测","保持图标常驻可见，仅在内存比较该小区域。",m.cfg["tray_pixels"])
        self.pixel_app=QComboBox();self.pixel_app.setAccessibleName("图标所属应用")
        self.pixel_app.addItems([a["name"] for a in m.cfg["apps"]]);self.pixel_app.setCurrentText(m.cfg["tray_app"])
        self.pixel_app.currentIndexChanged.connect(self.changed)
        row=QHBoxLayout();row.addWidget(label("图标所属应用","muted"));row.addWidget(self.pixel_app,1);box.addLayout(row)
        choose=QPushButton("选择图标位置");choose.clicked.connect(self.choose_icon);box.addWidget(choose)
        page.addWidget(card)
        card,box=self.card("TIM 兼容")
        self.tim_alias=self.switch(box,"将 QQ.exe 识别为 TIM","普通 QQ 保持关闭，仅在实际 TIM 使用 QQ.exe 时开启。",m.cfg["tim_qq_alias"])
        page.addWidget(card)
        card,box=self.card("采集状态")
        self.status=label(m.status,"muted");box.addWidget(self.status)
        box.addWidget(label("任务栏提示检测："+("可用" if m.attention.available else "此系统不可用"),"muted"))
        page.addWidget(card);page.addStretch(1)
        m.status_changed.connect(self.update_status)

        # Recent activity.
        page=self.page("最近提醒","最多保留 50 条，关闭软件后自动清空。")
        self.empty=label("还没有提醒记录\n收到新提醒后，会在这里看到展示结果。","muted")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter);self.empty.setMinimumHeight(180)
        page.addWidget(self.empty)
        self.recent=QListWidget();self.recent.setMinimumHeight(300);page.addWidget(self.recent)
        clear=QPushButton("清空记录");clear.setProperty("variant","ghost")
        clear.clicked.connect(self.clear_records);page.addWidget(clear,0,Qt.AlignmentFlag.AlignLeft)
        page.addStretch(1)
        m.received.connect(lambda _:self.refresh())

        footer=QHBoxLayout();footer.setSpacing(10)
        self.feedback=label("更改后点击保存，即可应用。","muted");footer.addWidget(self.feedback,1)
        test=QPushButton("预览气泡");test.setToolTip("在小狗旁显示示例短句，不代表真实来信检测已通过。")
        test.clicked.connect(self.preview_bubble);footer.addWidget(test)
        self.save_button=QPushButton("保存更改");self.save_button.setProperty("variant","primary")
        self.save_button.clicked.connect(self.save);footer.addWidget(self.save_button)
        root.addLayout(footer)
        self.notice_timer=QTimer(self);self.notice_timer.setSingleShot(True)
        self.notice_timer.timeout.connect(self.reset_feedback)
        self.reload_apps();self.refresh();self.update_status(m.status)
        self._loading=False;self.save_button.setEnabled(False)
        self.stack.setCurrentIndex(0);self.navigation.button(0).setChecked(True)
        apply_theme(self,m.app.cfg)

    def page(self,title,description):
        scroll=QScrollArea();scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content=QWidget();content.setObjectName("uiPageContent")
        layout=QVBoxLayout(content);layout.setContentsMargins(0,2,4,8);layout.setSpacing(16)
        header=QVBoxLayout();header.setSpacing(7);header.addWidget(label(title,"title"));header.addWidget(label(description,"subtitle"))
        layout.addLayout(header);layout.addSpacing(2)
        scroll.setWidget(content);self.stack.addWidget(scroll)
        return layout

    def card(self,title):
        card=QFrame();card.setObjectName("uiCard")
        box=QVBoxLayout(card);box.setContentsMargins(20,18,20,18);box.setSpacing(12)
        box.addWidget(label(title,"eyebrow"))
        return card,box

    def switch(self,box,title,description,value):
        row=QHBoxLayout();row.setSpacing(18)
        texts=QVBoxLayout();texts.setSpacing(4)
        texts.addWidget(label(title));texts.addWidget(label(description,"muted"));row.addLayout(texts,1)
        switch=ToggleSwitch();switch.setAccessibleName(title);switch.setChecked(value)
        switch.toggled.connect(self.changed);row.addWidget(switch,0,Qt.AlignmentFlag.AlignVCenter)
        box.addLayout(row);return switch

    def update_status(self,value):
        self.status.setText(value)
        state="已暂停" if not self.m.cfg["enabled"] or self.m.cfg["dnd"] else "正在监听" if value.startswith("监听中") else "正在连接" if "启动" in value or "重试" in value else "查看采集状态"
        self.connection.setText(state)
        self.run_badge.setText("本机提醒" if self.m.cfg["enabled"] else "提醒已关闭")

    def changed(self,*_):
        if self._loading:
            return
        self._dirty=True;self.save_button.setEnabled(True)
        self.notice_timer.stop();self.feedback.setText("有未保存的更改");self.feedback_role("muted");self.update_app_summary()

    def reset_feedback(self):
        self.feedback_role("muted")
        self.feedback.setText("有未保存的更改" if self._dirty else "所有更改已保存")

    def feedback_role(self,role):
        self.feedback.setProperty("role",role)
        self.feedback.style().unpolish(self.feedback);self.feedback.style().polish(self.feedback)

    def flash(self,text,success=True):
        self.feedback_role("success" if success else "muted")
        self.feedback.setText(text);self.notice_timer.start(3500)

    def reload_apps(self):
        loading=self._loading;self._loading=True;self.apps.clear()
        for app in self.m.cfg["apps"]:
            self.add_item(app)
        self._loading=loading;self.update_app_summary()

    def add_item(self,app):
        item=QListWidgetItem(app["name"]+" · "+", ".join(app["processes"]))
        item.setData(Qt.ItemDataRole.UserRole,copy.deepcopy(app))
        item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Checked if app["enabled"] else Qt.CheckState.Unchecked)
        self.apps.addItem(item)

    def update_app_summary(self):
        names=[self.apps.item(i).data(Qt.ItemDataRole.UserRole)["name"] for i in range(self.apps.count()) if self.apps.item(i).checkState()==Qt.CheckState.Checked]
        self.app_count.setText(str(len(names))+" 个应用")
        self.app_summary.setText(" · ".join(names) if names else "暂未选择应用")

    def add(self):
        name,ok=QInputDialog.getText(self,"添加应用","应用名称")
        if not ok or not name.strip():return
        exe,ok=QInputDialog.getText(self,"进程名称","任务管理器中的进程名，例如 Telegram.exe；多个用英文逗号分隔。")
        if not ok:return
        apps=clean_apps([{"name":name,"processes":exe.split(","),"keywords":[name],"enabled":True}])
        if apps and self.apps.count()<20:
            self.add_item(apps[0]);self.pixel_app.addItem(apps[0]["name"]);self.changed()
        else:self.flash("未添加：请检查名称、进程名或应用数量。",False)

    def remove(self):
        index=self.apps.currentRow()
        if index<0:self.flash("先选中一个应用，再移除。",False);return
        name=self.apps.item(index).data(Qt.ItemDataRole.UserRole)["name"]
        self.apps.takeItem(index)
        combo=self.pixel_app.findText(name)
        if combo>=0:self.pixel_app.removeItem(combo)
        self.changed()

    def save(self):
        self.m.cfg["tray_app"]=self.pixel_app.currentText()
        self.m.cfg["tray_pixels"]=self.pixel_box.isChecked()
        self.m.cfg["tim_qq_alias"]=self.tim_alias.isChecked()
        for box,key in ((self.enabled,"enabled"),(self.sender,"sender"),(self.wechat_names,"wechat_list_names"),(self.preview,"preview"),(self.dnd,"dnd"),(self.fullscreen,"mute_fullscreen")):
            self.m.cfg[key]=box.isChecked()
        apps=[]
        for i in range(self.apps.count()):
            item=self.apps.item(i);app=item.data(Qt.ItemDataRole.UserRole)
            app["enabled"]=item.checkState()==Qt.CheckState.Checked;apps.append(app)
        self.m.cfg["apps"]=apps;self.m.apply()
        self._dirty=False;self.save_button.setEnabled(False)
        self.flash("已保存，正在应用新的提醒设置。")

    def choose_icon(self):
        self.m.cfg["tray_app"]=self.pixel_app.currentText();self.m.tray_pixels.choose()

    def preview_bubble(self):
        self.m.deliver({"app":"应用提醒","source":"手动测试","text":"这是一条示例消息，我会这样提醒你～"},test=True)
        shown="已显示小狗气泡" in self.m.last_result
        self.flash("示例气泡已显示在小狗旁。" if shown else self.m.last_result,shown)

    def refresh_theme(self):
        apply_theme(self,self.m.app.cfg)
        c=theme_palette(self.m.app.cfg.get("theme_color"),self.m.app.cfg.get("dark_mode",False))
        for index in range(5):
            self.navigation.button(index).setIcon(nav_icon(index,c["hint"]))
        self.apps.viewport().update()

    def clear_records(self):
        self.m.records.clear();self.refresh();self.flash("提醒记录已清空。")

    def refresh(self):
        self.recent.clear()
        for notice in self.m.records:
            text=notice["app"]+"  ·  "+notice["time"]+"\n"+notice["text"]+"\n"+notice.get("delivery","处理中")+"  /  "+notice["source"]
            self.recent.addItem(QListWidgetItem(text))
        self.empty.setVisible(not self.m.records);self.recent.setVisible(bool(self.m.records))
        if self.m.records:
            notice=self.m.records[0];self.last_notice.setText(notice["app"]+"："+notice["text"])
        else:self.last_notice.setText("还没有新的提醒")
