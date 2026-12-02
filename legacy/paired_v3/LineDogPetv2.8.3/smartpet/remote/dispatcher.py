from collections import deque
import time
from PyQt6.QtCore import QObject, QTimer, QPropertyAnimation, QPoint
from PyQt6.QtWidgets import QLabel
from .action_mapper import RemoteActionMapper


class RemoteActionDispatcher(QObject):
    def __init__(self, manager):
        super().__init__(manager)
        self.manager, self.queue = manager, deque(maxlen=30)
        self.timer = QTimer(self)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        self.last = 0
        self.effects = []

    def submit(self, e):
        if len(self.queue) >= self.queue.maxlen:
            self.manager.ack(e,"REJECTED")
        else:
            self.queue.append(e)

    def tick(self):
        m, app = self.manager,self.manager.app
        if not self.queue or time.time()-self.last < 2:
            return
        e = self.queue[0]
        if e.get("expires_at") and e["expires_at"] < time.time():
            self.queue.popleft()
            m.ack(e,"EXPIRED")
            return
        if m.cfg.get("dnd") or e["action"] not in m.cfg["actions"]:
            self.queue.popleft()
            m.ack(e,"REJECTED")
            return
        if getattr(app,"_fs",False) or not app.pet.is_free():
            return
        self.queue.popleft()
        if not m.store.processed(e["event_id"]):
            m.ack(e,"EXECUTED")
            return
        action = e["action"]
        if action == "feed":
            app.feed()
        else:
            gif = RemoteActionMapper.animation(action,app.assets,app.cfg.get("character","xiaobai"))
            app.pet.set_state("happy" if action=="kiss" else gif,2600,gif_key=gif)
        app.pet.show_bubble(e.get("sender_name","对方")+"："+{"poke":"戳了戳你","hug":"抱抱你","kiss":"亲亲你","pet":"摸摸头","feed":"送来食物","letter":"寄来一封信"}[action])
        if action in ("hug","kiss"):
            heart=QLabel("♥",app.pet)
            heart.setStyleSheet("color:#ff6699;font-size:26px;background:transparent")
            heart.resize(36,36)
            heart.move(app.pet.width()//2,max(0,app.pet.height()//2))
            heart.show()
            animation=QPropertyAnimation(heart,b"pos",self)
            animation.setDuration(1600)
            animation.setStartValue(heart.pos())
            animation.setEndValue(QPoint(heart.x(),0))
            self.effects.append(animation)
            def done():
                heart.deleteLater()
                self.effects.remove(animation)
                animation.deleteLater()
            animation.finished.connect(done)
            animation.start()
        self.last = time.time()
        m.ack(e,"EXECUTED")

    def clear(self):
        self.queue.clear()
