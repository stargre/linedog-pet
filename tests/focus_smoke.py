"""Full Qt focus flow with an isolated profile and rendered panel captures."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import _ctx

from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QFontDatabase
from smartpet.app import PetApp
from smartpet.focus import FocusModel
from smartpet.pet import WORK
from smartpet import config

ROOT = Path(__file__).resolve().parents[1]


class FocusSmoke(unittest.TestCase):
    def test_full_flow(self):
        artifacts = ROOT / ".test-artifacts"
        artifacts.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=artifacts, prefix="focus-") as profile:
            os.environ["LINEDOG_DATA_DIR"] = profile
            qapp = QApplication.instance() or QApplication([])
            qapp.setQuitOnLastWindowClosed(False)
            # The Windows offscreen plugin does not discover installed fonts.
            for name in ("msyh.ttc", "msyhbd.ttc", "segoeui.ttf"):
                path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / name
                if path.exists():
                    QFontDatabase.addApplicationFont(str(path))
            app = PetApp(qapp)
            errors = []
            previous = sys.excepthook
            sys.excepthook = lambda kind, value, tb: errors.append(str(value))
            try:
                for menu in (app.tray.contextMenu(), app._pet_plugin_menu()):
                    self.assertIn("专注与成长…", [a.text() for a in menu.actions()])
                app.focus.open()
                panel = app.focus.window
                for dark, name in ((False, "light"), (True, "dark")):
                    app.cfg["dark_mode"] = dark
                    app._refresh_open_panel_themes()
                    qapp.processEvents()
                    self.assertTrue(panel.grab().save(str(artifacts / f"focus-{name}.png")))
                clock = [1000.0]
                app.focus.model.clock = lambda: clock[0]
                panel.minutes.setValue(1)
                self.assertEqual(panel.clock.text(), "01:00")
                panel.start.click()
                app._tick_sense()
                qapp.processEvents()
                self.assertEqual(app.pet.base_mode, "work")
                self.assertEqual(app.pet.state, WORK)
                with mock.patch("smartpet.app.winapi.get_idle_seconds", return_value=1200):
                    app._tick_sense()
                self.assertFalse(app.pet.sleeping)
                self.assertEqual(app.pet.base_mode, "work")
                self.assertFalse(panel.minutes.isEnabled())
                panel.close()
                self.assertTrue(app.focus.model.focusing)
                for _ in range(60):
                    clock[0] += 1
                    app.focus.tick()
                self.assertEqual(app.focus.model.data["sessions"], 1)
                self.assertEqual(app.focus.model.data["snacks"], 4)
                self.assertIn("完成 1 分钟", app.pet.bubble.text())
                app.focus.open()
                panel.feed.click()
                self.assertEqual(app.focus.model.data["xp"], 17)
                self.assertEqual(app.focus.model.data["snacks"], 3)
                self.assertIn("经验 +15", app.pet.bubble.text())
                with open(Path(profile) / "config.json", encoding="utf-8") as fp:
                    persisted = json.load(fp)
                self.assertEqual(persisted["focus_growth"]["xp"], 17)
                self.assertEqual(FocusModel(persisted).data["feeds"], 1)
                panel.rest.click()
                self.assertEqual(app.focus.model.data["phase"], "break")
                panel.start.click()
                self.assertTrue(app.focus.model.data["paused"])
                with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
                    panel.cancel.click()
                self.assertEqual(app.focus.model.data["phase"], "idle")
                self.assertEqual(app.focus.model.data["sessions"], 1)
                self.assertEqual(errors, [])
            finally:
                app.quit_app()
                app.pet.close()
                app.chat_db.close()
                if app.diary_db._con is not None:
                    app.diary_db._con.close()
                    app.diary_db._con = None
                qapp.processEvents()
                sys.excepthook = previous


if __name__ == "__main__":
    unittest.main()
