"""Shared native desktop UI tokens and lightweight, event-driven feedback."""
import math
from pathlib import Path
from PyQt6.QtCore import Qt,QObject,QEvent,QVariantAnimation,QEasingCurve,QRectF,QPointF
from PyQt6.QtGui import QColor,QPainter,QPainterPath
from PyQt6.QtWidgets import QWidget,QPushButton,QStackedWidget,QGraphicsOpacityEffect
from PyQt6 import sip


def theme_palette(base="#ff96bb",dark=False):
    accent=QColor(base)
    if not accent.isValid():
        accent=QColor("#ff96bb")
    def mix(a,b,t):
        a,b=QColor(a),QColor(b)
        return QColor(*[round(x*(1-t)+y*t) for x,y in zip(a.getRgb()[:3],b.getRgb()[:3])]).name()
    light=accent.redF()*.2126+accent.greenF()*.7152+accent.blueF()*.0722
    bg="#111722" if dark else "#f4f6f9"
    surface="#1b2432" if dark else "#ffffff"
    text="#edf2f8" if dark else "#202b3b"
    muted="#a5b2c5" if dark else "#5f7088"
    border="#303d50" if dark else "#e3e8ef"
    return dict(main=accent.name(),dark="#172333",darker="#172333",bg=bg,bg2=surface,
        input="#151e2b" if dark else "#ffffff",border=border,border2=border,
        hover=accent.lighter(108).name(),pressed=accent.darker(110).name(),
        disabled="#273141" if dark else "#edf0f4",disabled_t="#748197" if dark else "#a5afbd",
        flat=surface,flat_h="#253246" if dark else "#f0f4f8",flat_text=text,
        text=text,text2="#c9d3e2" if dark else "#47566d",tab_sel=text,tab_text=muted,hint=muted,
        slider_g="#334056" if dark else "#e5eaf1",slider_s=accent.name(),
        scroll="#435068" if dark else "#ccd5e1",scroll_h="#5b6d88" if dark else "#a7b5c8",
        selection=mix(accent.name(),surface,.75),group_t=text,
        accent_soft=mix(accent.name(),surface,.88),accent_ink="#172333" if light>.57 else "#ffffff",
        success="#74d3ad" if dark else "#237c60",success_bg="#17392f" if dark else "#eaf6ef")


def stylesheet(base,radius=12,dark=False,arrow=""):
    c=theme_palette(base,dark)
    r=max(0,min(20,int(radius)))
    check=(Path(__file__).with_name("ui_assets")/("check-dark.svg" if c["accent_ink"]!="#ffffff" else "check-light.svg")).as_posix()
    arrow_css=f'image:url("{arrow}");' if arrow else ""
    return f"""
QDialog, QWidget#root {{ background:{c['bg']}; }}
QWidget {{ font-family:'Microsoft YaHei UI','Segoe UI'; font-size:9pt; }}
QLabel {{ color:{c['text']}; background:transparent; }}
QLabel[role="title"] {{ font-size:21px; font-weight:700; color:{c['text']}; }}
QLabel[role="subtitle"], QLabel[role="muted"] {{ color:{c['hint']}; font-size:9pt; }}
QLabel[role="eyebrow"] {{ color:{c['hint']}; font-size:8pt; font-weight:600; }}
QLabel[role="section"] {{ color:{c['text']}; font-size:11pt; font-weight:600; }}
QLabel[role="success"] {{ color:{c['success']}; }}
QLabel[role="badge"] {{ color:{c['success']}; background:{c['success_bg']}; border-radius:10px; padding:5px 10px; font-size:8pt; }}
QFrame#uiCard {{ background:{c['bg2']}; border:1px solid {c['border']}; border-radius:{r+3}px; }}
QFrame#uiSidebar {{ background:{c['bg2']}; border:1px solid {c['border']}; border-radius:{r+3}px; }}
QWidget#uiPage, QWidget#uiPageContent {{ background:transparent; }}
QGroupBox {{ color:{c['text']}; background:{c['bg2']}; border:1px solid {c['border']};
 border-radius:{r+2}px; margin-top:15px; padding:14px; font-weight:600; }}
QGroupBox::title {{ left:14px; padding:0 6px; background:{c['bg2']}; }}
QPushButton {{ background:{c['bg2']}; color:{c['text']}; border:1px solid {c['border']};
 border-radius:{r}px; padding:8px 14px; font-weight:500; min-height:18px; }}
QPushButton:hover {{ background:{c['flat_h']}; border-color:{c['scroll']}; }}
QPushButton:pressed {{ background:{c['disabled']}; border-color:{c['scroll_h']}; padding-top:10px; padding-bottom:6px; }}
QPushButton:focus {{ border-color:{c['main']}; }}
QPushButton:disabled {{ background:{c['disabled']}; color:{c['disabled_t']}; border-color:{c['border']}; }}
QPushButton[variant="primary"] {{ background:{c['main']}; color:{c['accent_ink']}; border-color:{c['main']}; font-weight:600; }}
QPushButton[variant="primary"]:hover {{ background:{c['hover']}; border-color:{c['hover']}; }}
QPushButton[variant="primary"]:pressed {{ background:{c['pressed']}; border-color:{c['pressed']}; }}
QPushButton[variant="primary"]:disabled {{ background:{c['disabled']}; color:{c['disabled_t']}; border-color:{c['border']}; }}
QPushButton#flat, QPushButton[variant="ghost"] {{ background:transparent; color:{c['text2']}; border-color:transparent; }}
QPushButton#flat:hover, QPushButton[variant="ghost"]:hover {{ background:{c['flat_h']}; color:{c['text']}; }}
QPushButton[variant="nav"] {{ text-align:left; border-color:transparent; background:transparent; color:{c['hint']}; padding:12px 15px; }}
QPushButton[variant="nav"]:hover {{ background:{c['flat_h']}; color:{c['text']}; }}
QPushButton[variant="nav"]:checked {{ background:{c['accent_soft']}; color:{c['text']}; font-weight:600; border-color:transparent; }}
QComboBox, QLineEdit, QKeySequenceEdit, QTextEdit, QPlainTextEdit, QSpinBox {{
 background:{c['input']}; color:{c['text']}; border:1px solid {c['border2']}; border-radius:{max(0,r-2)}px;
 padding:7px 10px; selection-background-color:{c['selection']}; selection-color:{c['text']}; }}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover {{ border-color:{c['scroll_h']}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{ border-color:{c['main']}; }}
QLineEdit:disabled, QComboBox:disabled {{ color:{c['disabled_t']}; background:{c['disabled']}; }}
QComboBox::drop-down {{ border:none; width:27px; }}
QComboBox::down-arrow {{ {arrow_css} width:10px; height:8px; }}
QComboBox QAbstractItemView {{ background:{c['bg2']}; color:{c['text']}; border:1px solid {c['border']};
 selection-background-color:{c['selection']}; selection-color:{c['text']}; padding:5px; outline:0; }}
QCheckBox {{ color:{c['text']}; spacing:9px; background:transparent; }}
QCheckBox::indicator, QAbstractItemView::indicator {{ width:17px; height:17px; border:1px solid {c['scroll']}; border-radius:5px; background:{c['input']}; }}
QCheckBox::indicator:hover, QAbstractItemView::indicator:hover {{ border-color:{c['main']}; }}
QCheckBox::indicator:checked, QAbstractItemView::indicator:checked {{ border-color:{c['main']}; background:{c['main']}; image:url("{check}"); }}
QCheckBox:disabled {{ color:{c['disabled_t']}; }}
QTabWidget::pane {{ border:1px solid {c['border']}; border-radius:{r}px; background:{c['bg2']}; top:0px; }}
QTabBar {{ background:transparent; }}
QTabBar::tab {{ background:transparent; color:{c['hint']}; padding:10px 12px; margin:0 2px 7px 0;
 border:1px solid transparent; border-radius:{r}px; font-size:9pt; }}
QTabBar::tab:selected {{ background:{c['bg2']}; color:{c['text']}; border-color:{c['border']}; font-weight:600; }}
QTabBar::tab:!selected:hover {{ background:{c['flat_h']}; color:{c['text']}; }}
QProgressBar {{ border:none; background:{c['slider_g']}; border-radius:7px; min-height:14px;
 text-align:center; color:{c['text']}; font-size:8pt; }}
QProgressBar::chunk {{ background:{c['main']}; border-radius:7px; }}
QSlider::groove:horizontal {{ height:5px; background:{c['slider_g']}; border-radius:2px; }}
QSlider::sub-page:horizontal {{ background:{c['slider_s']}; border-radius:2px; }}
QSlider::handle:horizontal {{ width:16px; height:16px; margin:-6px 0; background:{c['bg2']}; border:2px solid {c['main']}; border-radius:9px; }}
QSlider::handle:horizontal:hover {{ background:{c['accent_soft']}; }}
QScrollArea {{ border:none; background:transparent; }}
QScrollArea > QWidget > QWidget {{ background:transparent; }}
QListWidget {{ background:transparent; color:{c['text']}; border:none; outline:0; }}
QListWidget::item {{ padding:10px; border-radius:{r}px; margin:3px 0; }}
QListWidget::item:hover {{ background:{c['flat_h']}; }}
QListWidget::item:selected {{ background:{c['selection']}; color:{c['text']}; }}
QScrollBar:vertical {{ background:transparent; width:8px; margin:2px; }}
QScrollBar::handle:vertical {{ background:{c['scroll']}; border-radius:3px; min-height:30px; }}
QScrollBar::handle:vertical:hover {{ background:{c['scroll_h']}; }}
QScrollBar:horizontal {{ background:transparent; height:8px; }}
QScrollBar::handle:horizontal {{ background:{c['scroll']}; border-radius:3px; min-width:30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background:transparent; width:0; height:0; }}
QToolTip {{ background:{c['text']}; color:{c['bg2']}; padding:6px 9px; border:none; }}
QMenu {{ background:{c['bg2']}; border:1px solid {c['border']}; border-radius:{r}px; padding:6px; }}
QMenu::item {{ padding:9px 24px; border-radius:{max(0,r-3)}px; color:{c['text']}; }}
QMenu::item:selected {{ background:{c['selection']}; color:{c['text']}; }}
QMenu::separator {{ height:1px; background:{c['border']}; margin:5px 8px; }}
QFrame#collSection {{ background:{c['bg2']}; border:1px solid {c['border']}; border-radius:{r+3}px; }}
QPushButton#collHeader {{ background:transparent; color:{c['text']}; border:none; padding:13px 15px; text-align:left; font-size:10pt; font-weight:600; }}
QPushButton#collHeader:hover {{ background:{c['flat_h']}; }}
QWidget#collBody {{ background:transparent; }}
QLabel#collRowLabel {{ color:{c['text2']}; }}
QLabel#collHint {{ color:{c['hint']}; font-size:8pt; }}
"""


class _ButtonInk(QWidget):
    def __init__(self,button):
        super().__init__(button)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAutoFillBackground(False)
        self.progress=1.0
        self.origin=QPointF()
        self.animation=QVariantAnimation(self)
        self.animation.setDuration(320)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.valueChanged.connect(self._frame)
        self.animation.finished.connect(self.hide)
        self.hide()

    def _frame(self,value):
        self.progress=float(value)
        self.update()

    def play(self,point):
        self.animation.stop()
        self.setGeometry(self.parentWidget().rect())
        self.origin=QPointF(point)
        self.progress=0
        self.show();self.raise_()
        self.animation.setStartValue(0.0);self.animation.setEndValue(1.0);self.animation.start()

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip=QPainterPath();clip.addRoundedRect(QRectF(self.rect()),10,10);p.setClipPath(clip)
        parent=self.parentWidget()
        colour=QColor("white" if parent.property("variant")=="primary" else parent.property("uiAccent") or "#8499b0")
        colour.setAlpha(round(65*(1-self.progress)))
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(colour)
        radius=math.hypot(self.width(),self.height())*self.progress
        p.drawEllipse(self.origin,radius,radius)


class _ButtonFeedback(QObject):
    def __init__(self,button):
        super().__init__(button)
        self.button=button;self.point=None
        self.ink=_ButtonInk(button)
        button.installEventFilter(self)
        button.pressed.connect(self.pressed)

    def pressed(self):
        self.ink.play(self.point or self.button.rect().center())
        self.point=None

    def eventFilter(self,watched,event):
        if event.type()==QEvent.Type.MouseButtonPress:
            self.point=event.position().toPoint()
        elif event.type()==QEvent.Type.EnabledChange:
            watched.setCursor(Qt.CursorShape.PointingHandCursor if watched.isEnabled() else Qt.CursorShape.ArrowCursor)
            if not watched.isEnabled():
                self.ink.animation.stop();self.ink.hide()
        return False


def install_interactions(root,accent):
    if sip.isdeleted(root):
        return
    for button in root.findChildren(QPushButton):
        button.setCursor(Qt.CursorShape.PointingHandCursor if button.isEnabled() else Qt.CursorShape.ArrowCursor)
        button.setProperty("uiAccent",accent)
        if not hasattr(button,"_ui_feedback"):
            button._ui_feedback=_ButtonFeedback(button)
    for child in root.findChildren(QWidget):
        if getattr(child,"_animated_switch",False):
            child.setProperty("uiAccent",accent)


class FadeStack(QStackedWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.effect=QGraphicsOpacityEffect(self);self.effect.setOpacity(1)
        self.setGraphicsEffect(self.effect)
        self.animation=QVariantAnimation(self);self.animation.setDuration(150)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.valueChanged.connect(self.effect.setOpacity)
        self.currentChanged.connect(self.fade)

    def fade(self,*_):
        self.animation.stop();self.animation.setStartValue(.65);self.animation.setEndValue(1.0);self.animation.start()
