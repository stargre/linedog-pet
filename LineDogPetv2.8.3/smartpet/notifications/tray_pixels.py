"""Explicitly selected icon-only visual fallback. Images never leave memory."""
from collections import deque
import hashlib
import time
from PyQt6.QtCore import Qt,QTimer,QRect,pyqtSignal
from PyQt6.QtGui import QCursor,QPainter,QColor
from PyQt6.QtWidgets import QWidget,QApplication


class BlinkPolicy:
    def __init__(self):
        self.samples=deque(maxlen=24)
        self.last_key=None
        self.last_change=0
        self.alerted=False

    def update(self,key,now=None):
        now=time.monotonic() if now is None else now
        if key!=self.last_key:
            if now-self.last_change>4:
                self.samples.clear()
                self.alerted=False
            self.samples.append((now,key))
            self.last_key=key
            self.last_change=now
        recent=[k for t,k in self.samples if now-t<=6]
        # Require repeated alternation, not a badge/theme/hover changed once.
        if len(recent)>=5 and len(set(recent[-5:]))==2 and recent[-5]==recent[-3]==recent[-1] and recent[-4]==recent[-2] and not self.alerted:
            self.alerted=True
            return True
        return False


class IconSelector(QWidget):
    selected=pyqtSignal(dict)

    def __init__(self):
        super().__init__(None,Qt.WindowType.Tool|Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setGeometry(QApplication.primaryScreen().virtualGeometry())

    def paintEvent(self,event):
        painter=QPainter(self)
        painter.fillRect(self.rect(),QColor(0,0,0,60))
        painter.setPen(QColor("white"))
        painter.drawText(self.rect().adjusted(50,70,-50,-50),Qt.AlignmentFlag.AlignTop|Qt.AlignmentFlag.AlignHCenter,
            "点击常驻显示的 QQ 小图标中央，选取 24×24 小区域；Esc 取消。选好后将鼠标移开。")

    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Escape:
            self.close()

    def mousePressEvent(self,event):
        if event.button()!=Qt.MouseButton.LeftButton:
            self.close()
            return
        point=event.globalPosition().toPoint()
        screen=QApplication.screenAt(point)
        if screen:
            bounds=screen.geometry()
            if min(point.x()-bounds.left(),bounds.right()-point.x(),point.y()-bounds.top(),bounds.bottom()-point.y())<=160:
                rect=QRect(point.x()-12,point.y()-12,24,24).intersected(bounds)
                self.selected.emit({"screen":screen.name(),"x":rect.x(),"y":rect.y(),"w":rect.width(),"h":rect.height(),
                                    "geometry":[bounds.x(),bounds.y(),bounds.width(),bounds.height()],"dpr":screen.devicePixelRatio()})
                self.close()


class TrayPixelMonitor:
    def __init__(self,manager):
        self.manager=manager
        self.policy=BlinkPolicy()
        self.timer=QTimer(manager)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.selector=None

    def choose(self):
        if self.selector:
            self.selector.close()
        self.selector=IconSelector()
        self.selector.selected.connect(self.chosen)
        self.selector.show()
        self.selector.raise_()
        self.selector.activateWindow()

    def chosen(self,region):
        region["app"]=self.manager.cfg["tray_app"]
        self.manager.cfg["tray_region"]=region
        self.manager.cfg["tray_pixels"]=True
        self.policy=BlinkPolicy()
        self.manager.app.save()
        self.manager.last_result="图标位置已保存；请将鼠标移开，保持选定小图标可见"
        self.manager.result_changed.emit(self.manager.last_result)
        if self.manager.window:
            self.manager.window.pixel_box.setChecked(True)

    def tick(self):
        m=self.manager
        if m.closed or not m.cfg["enabled"] or not m.cfg["tray_pixels"] or m.cfg["dnd"] or (m.cfg["mute_fullscreen"] and getattr(m.app,"_fs",False)):
            self.policy=BlinkPolicy()
            return
        app=m.cfg.get("tray_app","QQ")
        if app not in m.running_apps or not any(a["name"]==app and a["enabled"] for a in m.collector_apps()):
            self.policy=BlinkPolicy()
            return
        region=m.cfg.get("tray_region",{})
        try:
            if region.get("app",app)!=app:
                return
            screen=next((s for s in QApplication.screens() if s.name()==region.get("screen")),None)
            rect=QRect(int(region["x"]),int(region["y"]),int(region["w"]),int(region["h"]))
            if not screen or not 8<=rect.width()<=32 or not 8<=rect.height()<=32 or not screen.geometry().contains(rect):
                return
            geo=screen.geometry()
            if region.get("geometry",[geo.x(),geo.y(),geo.width(),geo.height()])!=[geo.x(),geo.y(),geo.width(),geo.height()] or region.get("dpr",screen.devicePixelRatio())!=screen.devicePixelRatio():
                return
            if rect.adjusted(-3,-3,3,3).contains(QCursor.pos()):
                self.policy=BlinkPolicy()
                return
            # Windows QScreen offsets are relative to this screen, in logical pixels.
            pixmap=screen.grabWindow(0,rect.x()-geo.x(),rect.y()-geo.y(),rect.width(),rect.height())
            if pixmap.isNull():
                return
            image=pixmap.toImage().scaled(10,10)
            colors=bytes(v//32 for y in range(10) for x in range(10) for v in (image.pixelColor(x,y).red(),image.pixelColor(x,y).green(),image.pixelColor(x,y).blue()))
            if self.policy.update(hashlib.sha256(colors).hexdigest()):
                now=time.monotonic()
                notice={"app":app,"source":"选定图标闪烁","text":"有新提示，去看看吧～","key":"icon-blink"}
                if m.policy.accept(notice,now):
                    m.deliver(notice)
        except (KeyError,TypeError,ValueError,RuntimeError):
            return

    def close(self):
        self.timer.stop()
        if self.selector:
            self.selector.close()
