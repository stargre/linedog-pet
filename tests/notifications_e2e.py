"""Windows native notification sources -> original pet bubble, isolated profile."""
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"LineDogPetv2.8.3"))
from PyQt6.QtCore import QEventLoop,QTimer,QProcess,Qt
from PyQt6.QtGui import QPainter,QColor
from PyQt6.QtWidgets import QApplication,QWidget,QVBoxLayout,QLabel
from smartpet.app import PetApp


def wait(qapp,predicate,seconds=18):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        qapp.processEvents()
        if predicate():
            return
        loop=QEventLoop()
        QTimer.singleShot(30,loop.quit)
        loop.exec()
    raise AssertionError("Local notification pipeline timed out")


@unittest.skipUnless(os.name=="nt","Requires Windows")
class LocalNotificationsE2E(unittest.TestCase):
    def test_native_unread_title_produces_pet_bubble_without_remote(self):
        (ROOT/".test-artifacts").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/".test-artifacts",prefix="notification-e2e-") as temp:
            os.environ["LINEDOG_DATA_DIR"]=temp
            qapp=QApplication.instance() or QApplication([])
            qapp.setQuitOnLastWindowClosed(False)
            app=PetApp(qapp)
            window=QWidget()
            window.setWindowTitle("(0) Local notification test")
            window.resize(280,100)
            window.show()
            manager=app.notifications
            manager.cfg.update(enabled=True,preview=False,dnd=False,mute_fullscreen=False,
                apps=[{"name":"本机测试应用","processes":["python","pythonw"],"keywords":["本机测试应用"],"enabled":True}])
            try:
                wait(qapp,lambda:"监听中" in manager.status)
                window.setWindowTitle("(1) Local notification test")
                wait(qapp,lambda:len(manager.records)==1)
                self.assertTrue(app.pet.bubble.isVisible())

                self.assertIn("本机测试应用",app.pet.bubble.text())
                self.assertFalse(hasattr(manager,"popup"))
                self.assertEqual(manager.records[0]["app"],"本机测试应用")
                self.assertEqual(manager.records[0]["source"],"未读数量变化")
                self.assertFalse(hasattr(app,"remote"))
                manager.cfg["dnd"]=True
                window.setWindowTitle("(2) Local notification test")
                wait(qapp,lambda:manager.policy.counts.get("本机测试应用")==2)
                self.assertEqual(len(manager.records),1)
                manager.cfg["dnd"]=False
                window.hide()
                wait(qapp,lambda:not manager.policy.seen)
                # A second source for the same app respects its 5-second cooldown.
                ready=time.monotonic()+5.2
                wait(qapp,lambda:time.monotonic()>=ready,7)
                window.resize(250,110)
                window.setWindowTitle("消息通知")
                window.show()
                wait(qapp,lambda:len(manager.records)==2)
                self.assertEqual(manager.records[0]["source"],"应用提示窗")
                self.assertTrue(manager.attention.available)
                manager.policy.last.clear()
                import ctypes
                from ctypes import wintypes
                class FLASH(ctypes.Structure):
                    _fields_=[("size",wintypes.UINT),("hwnd",wintypes.HWND),("flags",wintypes.DWORD),("count",wintypes.UINT),("timeout",wintypes.DWORD)]
                flash=FLASH(ctypes.sizeof(FLASH),int(window.winId()),2,1,0)
                ctypes.windll.user32.FlashWindowEx(ctypes.byref(flash))
                wait(qapp,lambda:any(x["source"]=="任务栏消息提示" for x in manager.records))

                self.assertTrue(app.pet.bubble.isVisible())

                # Exercise real screen-region sampling with our own synthetic icon.
                # This is not evidence of compatibility with actual QQ messages.
                class TestIcon(QWidget):
                    color="black"
                    def paintEvent(self,event):
                        painter=QPainter(self)
                        painter.fillRect(self.rect(),QColor(self.color))
                icon=TestIcon(None,Qt.WindowType.Tool|Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint)
                icon.resize(40,40)
                screen=qapp.primaryScreen()
                origin=screen.availableGeometry().topLeft()
                icon.move(origin.x()+20,origin.y()+80)
                icon.show()
                icon.raise_()
                qapp.processEvents()
                manager.cfg.update(tray_app="本机测试应用",tray_pixels=True,tray_region={
                    "screen":screen.name(),"x":icon.x()+8,"y":icon.y()+8,"w":24,"h":24})
                manager.policy.last.clear()
                toggles=QTimer()
                def toggle():
                    icon.color="white" if icon.color=="black" else "black"
                    icon.update()
                toggles.timeout.connect(toggle)
                toggles.start(600)
                try:
                    wait(qapp,lambda:any(x["source"]=="选定图标闪烁" for x in manager.records),12)
                    self.assertTrue(app.pet.bubble.isVisible())
                    manager.cfg["dnd"]=True
                    manager.tray_pixels.tick()
                    self.assertIsNone(manager.tray_pixels.policy.last_key)
                finally:
                    toggles.stop()
                    icon.close()
                    manager.cfg["tray_pixels"]=False

                # A real native Qt notification subtree supplies the sender.
                window.hide()
                manager.cfg.update(dnd=False,apps=[{"name":"QQ","processes":["python","pythonw"],"keywords":["QQ"],"enabled":True}])
                manager.apply()
                wait(qapp,lambda:"QQ" in manager.running_apps)
                layout=QVBoxLayout(window)
                layout.addWidget(QLabel("测试好友"))
                layout.addWidget(QLabel("测试正文不会显示"))
                notice={"app":"QQ","source":"任务栏消息提示","text":"有新提示，去看看吧～"}
                self.assertTrue(manager.policy.accept(notice))
                manager.deliver(notice)
                window.show()
                wait(qapp,lambda:any(x.get("sender")=="测试好友" for x in manager.records))
                self.assertEqual(app.pet.bubble.text(),"QQ：测试好友给你发来了一条消息～")
                self.assertFalse(any("测试正文" in x["text"] for x in manager.records))
                self.assertNotIn("QQ",manager.pending)
            finally:
                manager.close()
                wait(qapp,lambda:manager.process.state()==QProcess.ProcessState.NotRunning,5)
                window.close()
                app.quit_app()
                app.pet.close()
                qapp.processEvents()
                app.memory.close()
                app.chat_db.close()
                if app.diary_db._con:
                    app.diary_db._con.close()
                    app.diary_db._con=None


if __name__=="__main__":
    unittest.main(verbosity=2)
