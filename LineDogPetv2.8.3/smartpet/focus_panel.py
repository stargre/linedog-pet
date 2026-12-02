"""Focus and pet growth panel, sharing the app's native theme."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QSpinBox, QFrame, QProgressBar, QListWidget, QMessageBox)
from .panels import apply_theme


def label(text, role=None):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setWordWrap(True)
    if role:
        w.setProperty("role", role)
    return w


class FocusPanel(QDialog):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setObjectName("root")
        self.setWindowTitle("小狗 · 专注与成长")
        self.setMinimumWidth(450)
        self.resize(480, 690)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(14)
        root.addWidget(label("一起专注，一起长大", "title"))
        root.addWidget(label("你认真做事，小狗在身边安静陪伴。", "subtitle"))

        card = QFrame()
        card.setObjectName("uiCard")
        box = QVBoxLayout(card)
        box.setContentsMargins(20, 18, 20, 18)
        box.setSpacing(12)
        self.state = label("准备开始", "section")
        box.addWidget(self.state)
        self.clock = label("25:00")
        self.clock.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.clock.setStyleSheet("font-size:52px; font-weight:700;")
        box.addWidget(self.clock)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        box.addWidget(self.progress)
        settings = QHBoxLayout()
        settings.addWidget(label("专注时长"))
        self.minutes = QSpinBox()
        self.minutes.setRange(1, 180)
        self.minutes.setSuffix(" 分钟")
        self.minutes.setValue(controller.model.data["minutes"])
        settings.addWidget(self.minutes)
        box.addLayout(settings)
        buttons = QHBoxLayout()
        self.start = QPushButton("开始专注")
        self.start.setProperty("variant", "primary")
        self.start.clicked.connect(self.primary)
        self.cancel = QPushButton("结束本次")
        self.cancel.clicked.connect(self.cancel_session)
        self.rest = QPushButton("休息 5 分钟")
        self.rest.clicked.connect(lambda: controller.start(5, rest=True))
        for button in (self.start, self.cancel, self.rest):
            buttons.addWidget(button)
        box.addLayout(buttons)
        box.addWidget(label("暂停不计时；提前结束没有奖励。关闭面板仍会计时，退出程序或电脑休眠后需手动继续。", "muted"))
        root.addWidget(card)

        card = QFrame()
        card.setObjectName("uiCard")
        box = QVBoxLayout(card)
        box.setContentsMargins(20, 16, 20, 16)
        self.growth = label("", "section")
        box.addWidget(self.growth)
        self.xp = QProgressBar()
        self.xp.setRange(0, 100)
        box.addWidget(self.xp)
        self.stats = label("")
        box.addWidget(self.stats)
        self.feed = QPushButton("喂一份零食 · 成长 +15")
        self.feed.clicked.connect(self.feed_snack)
        box.addWidget(self.feed)
        box.addWidget(label("每专注 1 分钟：2 经验；每完成 25 分钟：1 份零食（不足 25 分钟按 1 份）。每 100 经验升一级。初次赠送 3 份零食。", "muted"))
        root.addWidget(card)
        root.addWidget(label("最近完成", "section"))
        self.history = QListWidget()
        self.history.setMinimumHeight(85)
        root.addWidget(self.history, 1)
        controller.changed.connect(self.refresh)
        apply_theme(self, controller.app.cfg)
        self._history_key = None
        self.refresh()

    def primary(self):
        if self.controller.model.data["phase"] == "idle":
            self.controller.start(self.minutes.value())
        else:
            self.controller.toggle_pause()

    def cancel_session(self):
        answer = QMessageBox.question(self, "结束本次", "结束本次计时？未完成的专注不会获得奖励。")
        if answer == QMessageBox.StandardButton.Yes:
            self.controller.cancel()

    def feed_snack(self):
        if self.controller.model.data["snacks"] > 0:
            self.controller.app.feed()

    def refresh(self):
        model = self.controller.model
        data = model.data
        idle = data["phase"] == "idle"
        seconds = self.minutes.value() * 60 if idle else model.remaining
        self.clock.setText(f"{seconds // 60:02d}:{seconds % 60:02d}")
        self.state.setText("准备开始 · 小狗陪着你" if idle else
                           ("专注" if data["phase"] == "focus" else "休息") +
                           ("已暂停 · 点击继续" if data["paused"] else "进行中"))
        self.progress.setValue(0 if idle else round(data["elapsed"] / data["duration"] * 1000))
        self.start.setText("开始专注" if idle else "继续" if data["paused"] else "暂停")
        self.cancel.setEnabled(not idle)
        self.rest.setEnabled(idle)
        self.minutes.setEnabled(idle)
        self.growth.setText(f"小狗 Lv.{model.level}  ·  零食 {data['snacks']} 份")
        self.xp.setValue(data["xp"] % 100)
        self.xp.setFormat(f"{data['xp'] % 100} / 100 经验")
        self.stats.setText(f"累计专注 {data['total_seconds'] // 60} 分钟 · 完成 {data['sessions']} 次\n"
                           f"亲密度 {data['affection']} / 100 · 喂养 {data['feeds']} 次")
        self.feed.setEnabled(data["snacks"] > 0)
        self.feed.setText("喂一份零食 · 成长 +15" if data["snacks"] else "零食用完啦，完成专注补充")
        key = repr(data["history"])
        if key != self._history_key:
            self._history_key = key
            self.history.clear()
            for item in reversed(data["history"]):
                self.history.addItem(f"{str(item.get('time', ''))[:16].replace('T', ' ')}  ·  "
                                     f"{item.get('minutes', 0)} 分钟  ·  +{item.get('xp', 0)} 经验 / +{item.get('snacks', 0)} 零食")
            if not data["history"]:
                self.history.addItem("第一段专注，等你和小狗一起完成。")
        if not hasattr(self, "_minutes_connected"):
            self.minutes.valueChanged.connect(self.refresh)
            self._minutes_connected = True
