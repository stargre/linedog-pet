"""Local focus sessions and growth. No network, keyboard or app monitoring."""
import math
import time
from datetime import datetime


def _number(value, default=0, maximum=10**9):
    try:
        value = float(value)
        return max(0, min(maximum, value)) if math.isfinite(value) else default
    except (TypeError, ValueError, OverflowError):
        return default


from .life.timer import FocusModel


from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from .pet import HAPPY, RELAX


class FocusController(QObject):
    changed = pyqtSignal()

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.model = FocusModel(app.cfg, service=app.life)
        self.window = None
        self.floating = None
        self._last_distraction = 0
        self._next_task_reminder = 0
        self._reminded_tasks = set()
        from .life.audio import NoisePlayer
        self.noise = NoisePlayer(self,app.life.resources)
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def open(self):
        self.app.open_life('focus')

    def show_floating(self,on):
        if self.floating is None:
            from PyQt6.QtWidgets import QWidget,QHBoxLayout,QLabel,QPushButton
            from PyQt6.QtCore import Qt
            self.floating=QWidget(flags=Qt.WindowType.Tool|Qt.WindowType.WindowStaysOnTopHint)
            self.floating.setWindowTitle('小狗专注计时');row=QHBoxLayout(self.floating)
            self.floating_text=QLabel('准备开始');row.addWidget(self.floating_text)
            button=QPushButton('暂停 / 继续');button.clicked.connect(self.toggle_pause);row.addWidget(button)
        self.floating.setVisible(on)

    def set_noise(self,name):self.noise.select(name)

    def set_volume(self,value):self.noise.set_volume(value)

    def sync_companion(self):
        scene=next((s for s in self.app.life.db.get('scenes',[]) if s['scene_id']==self.model.data['scene_id']),{})
        mode = ("code" if scene.get('behavior','work')=='work' else None) if self.model.focusing else self.app._comp_mode
        self.app.pet.set_companion(mode)

    def _save(self):
        self.app.save()
        self.changed.emit()

    def _event(self, event):
        if not event:
            return
        self.sync_companion()
        self._save()
        kind = event["kind"]
        if kind == "completed":
            self.app.pet.sleeping = False
            if not self.app._fs and self.app.pet.is_free():
                self.app.pet.set_state(HAPPY, 2400)
            lead={'xiaobai':'嘿嘿，这轮完成啦！','xiaojimao':'这一轮完成了，慢慢休息吧。','duo':'小白：完成啦！小鸡毛：休息一下吧。'}.get(self.app.cfg.get('character'),'专注完成。')
            self.app._pet_say(lead+f" 完成 {event['minutes']:g} 分钟，爪爪币 +{event['coin']}，经验 +{event['xp']}，零食 +{event['snacks']}～",force=True)
        elif kind == "interrupted":
            self.app._pet_say("计时已暂停，回来后在专注面板继续吧～")
        elif kind == 'rested':
            self.app._pet_say("这组番茄钟全部完成啦！一起伸伸懒腰～" if self.model.data['mode']=='pomodoro' and self.model.data['phase']=='idle' else "休息结束！准备好了再开始下一次吧～",force=True)

    def tick(self):
        if self.model.data['pet_id'] and self.model.data['pet_id']!=self.app.life.pet_id and self.model.running:
            self._event(self.model.pause())
        self._event(self.model.tick())
        if time.monotonic()>self._next_task_reminder:
            self._next_task_reminder=time.monotonic()+60
            due=[t for t in self.app.life.list_tasks(scope='overdue') if t['task_id'] not in self._reminded_tasks]
            if due:
                self._reminded_tasks.update(t['task_id'] for t in due)
                self.app._pet_say('待办到期提醒：'+'、'.join(t['title'][:20] for t in due[:3]),force=True)
        if self.floating and self.floating.isVisible():
            seconds=int(self.model.data['elapsed']) if self.model.data['mode']=='stopwatch' else self.model.remaining
            self.floating_text.setText(f"{seconds//60:02d}:{seconds%60:02d} · {self.model.data['phase']}")
        if self.model.focusing and self.app.cfg.get('focus_distraction',False) and time.monotonic()-self._last_distraction>180:
            if self.app.perception.snapshot().app_category in ('game','media'):
                self.app._pet_say('要不要回到刚才的专注任务？',force=True);self._last_distraction=time.monotonic()
        if self.model.focusing and not self.app._fs and not self.app.pet.sleeping:
            self.sync_companion()
        if self.window is not None and self.window.isVisible():
            self.changed.emit()

    def start(self, minutes, rest=False, **options):
        if not self.model.start(minutes, rest, **options):
            return
        self.app._sleep_level = 0
        self.app.pet.wake()
        self.sync_companion()
        if rest and not self.app._fs and self.app.pet.is_free():
            self.app.pet.set_state(RELAX, 3200)
        self.app._pet_say("伸伸懒腰，休息一下～" if rest else "我陪你一起专注，完成后有小零食！")
        self._save()
        return True

    def toggle_pause(self):
        if self.model.running:
            self._event(self.model.pause())
        else:
            if self.model.resume():
                self.app._sleep_level = 0
                self.app.pet.wake()
        self.sync_companion()
        self._save()

    def cancel(self):
        self._event(self.model.cancel())
        self.sync_companion()
        self._save()

    def close(self):
        self._event(self.model.pause())
        self.timer.stop()
        self.noise.select('off')
        if self.floating:self.floating.close()
        if self.window is not None:
            self.window.close()
