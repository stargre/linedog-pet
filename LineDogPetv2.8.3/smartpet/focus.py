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


class FocusModel:
    def __init__(self, cfg, clock=time.monotonic, now=datetime.now):
        self.cfg, self.clock, self.now = cfg, clock, now
        raw = cfg.get("focus_growth")
        raw = raw if isinstance(raw, dict) else {}
        self.data = {
            "xp": int(_number(raw.get("xp"))),
            "snacks": int(_number(raw.get("snacks", 3), 3)),
            "affection": int(_number(raw.get("affection"), maximum=100)),
            "feeds": int(_number(raw.get("feeds"))),
            "sessions": int(_number(raw.get("sessions"))),
            "total_seconds": int(_number(raw.get("total_seconds"))),
            "minutes": max(1, int(_number(raw.get("minutes", 25), 25, 180))),
            "history": [r for r in raw.get("history", []) if isinstance(r, dict)][-30:]
                if isinstance(raw.get("history"), list) else [],
            "phase": raw.get("phase") if raw.get("phase") in ("focus", "break") else "idle",
            "duration": max(60, int(_number(raw.get("duration", 1500), 1500, 10800))),
            "elapsed": _number(raw.get("elapsed"), maximum=10800),
            "paused": True,
        }
        self.data["elapsed"] = min(self.data["elapsed"], self.data["duration"])
        cfg["focus_growth"] = self.data
        self._last = self.clock()

    @property
    def running(self):
        return self.data["phase"] != "idle" and not self.data["paused"]

    @property
    def focusing(self):
        return self.running and self.data["phase"] == "focus"

    @property
    def remaining(self):
        return max(0, math.ceil(self.data["duration"] - self.data["elapsed"]))

    @property
    def level(self):
        return 1 + self.data["xp"] // 100

    def start(self, minutes=25, rest=False):
        if self.data["phase"] != "idle":
            return False
        minutes = max(1, min(180, int(minutes)))
        if not rest:
            self.data["minutes"] = minutes
        self.data.update(phase="break" if rest else "focus", duration=minutes * 60,
                         elapsed=0, paused=False)
        self._last = self.clock()
        return True

    def tick(self):
        current = self.clock()
        delta, self._last = current - self._last, current
        if not self.running:
            return None
        # Sleep, suspend or a blocked event loop must not mint unattended rewards.
        if delta > 10 or delta < 0:
            self.data["paused"] = True
            return {"kind": "interrupted"}
        self.data["elapsed"] = min(self.data["duration"], self.data["elapsed"] + delta)
        if self.remaining:
            return None
        phase = self.data["phase"]
        self.data.update(phase="idle", paused=True)
        if phase == "break":
            return {"kind": "rested"}
        minutes = self.data["duration"] // 60
        xp, snacks = minutes * 2, max(1, math.ceil(minutes / 25))
        self.data["xp"] += xp
        self.data["snacks"] += snacks
        self.data["sessions"] += 1
        self.data["total_seconds"] += self.data["duration"]
        record = {"time": self.now().isoformat(timespec="seconds"), "minutes": minutes,
                  "xp": xp, "snacks": snacks}
        self.data["history"] = (self.data["history"] + [record])[-30:]
        return dict(record, kind="completed")

    def pause(self):
        event = self.tick()
        if self.data["phase"] != "idle":
            self.data["paused"] = True
        return event

    def resume(self):
        if self.data["phase"] == "idle" or not self.data["paused"]:
            return False
        self._last = self.clock()
        self.data["paused"] = False
        return True

    def cancel(self):
        self.data.update(phase="idle", paused=True, elapsed=0)

    def feed(self):
        if self.data["snacks"] <= 0:
            return False
        self.data["snacks"] -= 1
        self.data["xp"] += 15
        self.data["affection"] = min(100, self.data["affection"] + 3)
        self.data["feeds"] += 1
        return True


from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from .pet import HAPPY, RELAX


class FocusController(QObject):
    changed = pyqtSignal()

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.model = FocusModel(app.cfg)
        self.window = None
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def open(self):
        from .focus_panel import FocusPanel
        from .panels import apply_theme
        if self.window is None:
            self.window = FocusPanel(self)
        apply_theme(self.window, self.app.cfg)
        self.window.refresh()
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def sync_companion(self):
        mode = "code" if self.model.focusing else self.app._comp_mode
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
            self.app._pet_say(f"一起完成 {event['minutes']} 分钟！经验 +{event['xp']}，零食 +{event['snacks']}，休息一下吧～")
        elif kind == "interrupted":
            self.app._pet_say("计时已暂停，回来后在专注面板继续吧～")
        else:
            self.app._pet_say("休息结束！准备好了再开始下一次吧～")

    def tick(self):
        self._event(self.model.tick())
        if self.model.focusing and not self.app._fs and not self.app.pet.sleeping:
            self.sync_companion()
        if self.window is not None and self.window.isVisible():
            self.changed.emit()

    def start(self, minutes, rest=False):
        if not self.model.start(minutes, rest):
            return
        self.app._sleep_level = 0
        self.app.pet.wake()
        self.sync_companion()
        if rest and not self.app._fs and self.app.pet.is_free():
            self.app.pet.set_state(RELAX, 3200)
        self.app._pet_say("伸伸懒腰，休息一下～" if rest else "我陪你一起专注，完成后有小零食！")
        self._save()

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
        self.model.cancel()
        self.sync_companion()
        self._save()

    def close(self):
        self._event(self.model.pause())
        self.timer.stop()
        if self.window is not None:
            self.window.close()
