"""Full QApplication regression for pet/tray menus and original dialogs.

Run separately: python tests/menu_smoke.py. Never touches the real pet profile.
"""
import os
from pathlib import Path
import sys
import tempfile
import traceback
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "LineDogPetv2.8.3"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ERRORS = []


def callback_error(kind, value, tb):
    ERRORS.append(str(value))
    traceback.print_exception(kind, value, tb)


sys.excepthook = callback_error
from PyQt6.QtCore import QTimer, QCoreApplication, QEvent, QEventLoop
from PyQt6 import sip
from PyQt6.QtWidgets import QApplication, QDialog
from smartpet.app import PetApp
from smartpet.panels import SettingsDialog


class MenuSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(dir=ROOT / ".test-artifacts", prefix="menus-")
        os.environ["LINEDOG_DATA_DIR"] = cls.tmp.name
        cls.qapp = QApplication.instance() or QApplication([])
        cls.qapp.setQuitOnLastWindowClosed(False)
        cls.app = PetApp(cls.qapp)

    @classmethod
    def tearDownClass(cls):
        cls.app.quit_app()
        cls.app.pet.close()
        cls.qapp.processEvents()
        cls.app.memory.close()
        cls.app.chat_db.close()
        if cls.app.diary_db._con is not None:
            cls.app.diary_db._con.close()
            cls.app.diary_db._con = None
        cls.tmp.cleanup()

    def test_pet_menu_keeps_core_entries_when_plugins_disabled(self):
        for enabled in (True, False):
            self.app.cfg["plugins_pet_menu"] = enabled
            menu = self.app._pet_plugin_menu()
            labels = [a.text() for a in menu.actions()]
            for label in ("自身状态…", "设置…", "AI 对话…", "应用消息提醒…", "喂食", "玩耍", "小狗日记…", "挠下巴", "退出桌宠"):
                self.assertIn(label, labels)
            self.assertNotIn("双人空间…", labels)
            self.assertFalse(hasattr(self.app,"remote"))
            menu.deleteLater()

    def test_status_action_opens_real_dialog(self):
        menu = self.app._pet_plugin_menu()
        next(a for a in menu.actions() if a.text() == "自身状态…").trigger()
        self.qapp.processEvents()
        self.assertTrue(self.app.status_dlg.isVisible())
        self.assertEqual(self.app._status_provider()[:2], (self.app.cfg["mood"], self.app.cfg["energy"]))
        self.app.status_dlg.close()
        menu.deleteLater()
        self.assertEqual(ERRORS, [])

    def test_settings_action_opens_original_settings(self):
        opened = []

        def inspect_and_close():
            dialog = QApplication.activeModalWidget()
            if not isinstance(dialog, SettingsDialog):
                return
            opened.append(dialog.tabs.count())
            dialog.reject()

        timer = QTimer()
        timer.setInterval(10)
        timer.timeout.connect(inspect_and_close)
        timer.start()
        menu = self.app._pet_plugin_menu()
        next(a for a in menu.actions() if a.text() == "设置…").trigger()
        timer.stop()
        menu.deleteLater()
        self.assertTrue(opened)
        self.assertGreaterEqual(opened[0], 3)
        self.assertEqual(ERRORS, [])

    def test_tray_still_exposes_original_panels(self):
        labels = [a.text() for a in self.app.tray.contextMenu().actions()]
        self.assertIn("设置…", labels)
        self.assertIn("状态面板…", labels)
        self.assertIn("应用消息提醒…", labels)

    def test_local_notification_bubble_and_do_not_disturb(self):
        from PyQt6.QtCore import Qt
        manager=self.app.notifications
        manager.cfg["enabled"]=True
        manager.cfg["dnd"]=False
        before=self.app.memory.stats()["episodes"]
        notice={"app":"测试应用","source":"测试","text":"<b>只显示纯文本</b>"}
        manager.deliver(notice)
        self.assertTrue(self.app.pet.bubble.isVisible())
        self.assertFalse(hasattr(manager,"popup"))
        self.assertEqual(self.app.pet.bubble.textFormat(),Qt.TextFormat.PlainText)
        self.assertEqual(self.app.pet.bubble.text(),"测试应用：<b>只显示纯文本</b>")
        self.assertEqual(self.app.memory.stats()["episodes"],before)
        count=len(manager.records)
        manager.cfg["dnd"]=True
        manager.deliver(notice)
        self.assertEqual(len(manager.records),count)
        manager.cfg["dnd"]=False
        manager.cfg["mute_fullscreen"]=True
        self.app._fs=True
        manager.deliver(notice)
        self.assertEqual(len(manager.records),count)
        self.app._fs=False
        manager.open()
        self.assertTrue(manager.window.isVisible())
        manager.window.close()
        self.app.pet.bubble.hide()

    def test_notification_explains_disabled_bubble(self):
        manager=self.app.notifications
        self.app.pet.bubble.hide()
        original=self.app.cfg.get("bubble_on",True)
        self.app.cfg["bubble_on"]=False
        try:
            manager.deliver({"app":"TIM","source":"测试","text":"有新消息"},test=True)
            self.assertFalse(self.app.pet.bubble.isVisible())
            self.assertIn("气泡已关闭",manager.last_result)
        finally:
            self.app.cfg["bubble_on"]=original

    def test_matching_local_wechat_name_replaces_generic_and_replay_is_ignored(self):
        manager=self.app.notifications
        original=dict(manager.cfg)
        try:
            manager.cfg.update(enabled=True,dnd=False,mute_fullscreen=False,sender=True,wechat_list_names=True)
            before=self.app.memory.stats()["episodes"]
            manager.sender_requests["fixture"]={"app":"微信","time":time.time()}
            manager.pending["微信"]=("fixture",{})
            manager.policy.last.pop("微信",None)
            manager.policy.last_named.pop("微信",None)
            reply={"request":"fixture","status":"recognized","sender":"测试联系人"}
            manager.read_name_replies([reply])
            self.assertEqual(self.app.pet.bubble.text(),"微信：收到「测试联系人」的新消息～")
            self.assertNotIn("微信",manager.pending)
            self.assertEqual(manager.records[0]["source"],"微信未读会话")
            count=len(manager.records)
            manager.read_name_replies([reply])
            self.assertEqual(len(manager.records),count)
            self.assertEqual(self.app.memory.stats()["episodes"],before)
            manager.sender_requests["muted"]={"app":"微信","time":time.time()}
            manager.cfg["dnd"]=True
            manager.read_name_replies([{"request":"muted","status":"recognized","sender":"静默测试"}])
            self.assertEqual(len(manager.records),count)
        finally:
            manager.cfg.update(original)

    def test_tim_added_to_existing_configuration(self):
        self.assertTrue(any(a["name"]=="TIM" and "TIM" in a["processes"] for a in self.app.notifications.cfg["apps"]))

    def test_qq_not_renamed_to_tim_without_explicit_compatibility(self):
        manager=self.app.notifications
        old=manager.cfg["tim_qq_alias"]
        try:
            manager.cfg["tim_qq_alias"]=False
            apps=manager.collector_apps()
            qq=next(a for a in apps if a["name"]=="QQ")
            self.assertTrue(qq["enabled"])
            self.assertIn("QQ",qq["processes"])
            manager.cfg["tim_qq_alias"]=True
            apps=manager.collector_apps()
            self.assertIn("QQ",next(a for a in apps if a["name"]=="TIM")["processes"])
        finally:
            manager.cfg["tim_qq_alias"]=old

    def test_exit_action_calls_application_shutdown(self):
        calls = []
        with mock.patch.object(self.app, "quit_app", new=lambda: calls.append(True)):
            menu = self.app._pet_plugin_menu()
            next(a for a in menu.actions() if a.text() == "退出桌宠").trigger()
            self.assertEqual(calls, [True])
            menu.deleteLater()

    def test_deleted_pet_releases_animation_callbacks(self):
        from smartpet.pet import PetWidget
        pet = PetWidget(self.app.assets, self.app.sound, dict(self.app.cfg))
        pet._play("idle")
        self.assertIs(pet.movie.parent(), pet)
        image = pet.image
        pet.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        loop = QEventLoop()
        QTimer.singleShot(120, loop.quit)
        loop.exec()
        self.assertTrue(sip.isdeleted(image))
        self.assertEqual(ERRORS, [])


if __name__ == "__main__":
    (ROOT / ".test-artifacts").mkdir(exist_ok=True)
    unittest.main(verbosity=2)
