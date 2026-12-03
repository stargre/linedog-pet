"""Real widgets + database restart + live home movement, all isolated."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
import _ctx
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFontDatabase
from smartpet.app import PetApp
from smartpet.life.validation import exercise_life
from smartpet import config,diary

ROOT=Path(__file__).resolve().parents[1]


class LifeGui(unittest.TestCase):
    def test_complete_flow_and_restart(self):
        artifacts=ROOT/'artifacts/tests/v4';artifacts.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/'artifacts/tests',prefix='life-gui-') as profile:
            os.environ['LINEDOG_DATA_DIR']=profile
            qapp=QApplication.instance() or QApplication([]);qapp.setQuitOnLastWindowClosed(False)
            for f in ('msyh.ttc','msyhbd.ttc','segoeui.ttf'):QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+f)
            errors=[];previous=sys.excepthook;sys.excepthook=lambda t,v,tb:errors.append(str(v))
            app=PetApp(qapp)
            try:
                snapshot=exercise_life(app,qapp,artifacts)
                app.cfg['dark_mode']=True;app.open_life('home');app._refresh_open_panel_themes();qapp.processEvents()
                self.assertTrue(app.life_center.home.isVisible())
                self.assertTrue(app.life_center.home.timer.isActive())
                app.life_center.grab().save(str(artifacts/'home-dark.png'));app.life_center.close()
            finally:
                app.quit_app();app.pet.close();app.chat_db.close();qapp.processEvents()
                if app.diary_db._con:app.diary_db._con.close();app.diary_db._con=None
                diary._db=None
            restarted=PetApp(qapp)
            try:
                self.assertEqual(restarted.life.balance(),snapshot['balance'])
                self.assertEqual(restarted.life.profile()['total_xp'],snapshot['xp'])
                self.assertEqual(restarted.life.quantity('snack'),snapshot['snacks'])
                restarted.open_life('home');qapp.processEvents()
                self.assertTrue(any(f['instance_id']==snapshot['bed_instance'] for f in restarted.life_center.home.manager.furniture()))
                self.assertEqual(restarted.life.profile()['equipped_outfits'],snapshot['equipped'])
                self.assertEqual(restarted.life.exploration_status()[0]['status'],'CLAIMED')
                self.assertEqual(errors,[])
            finally:
                restarted.quit_app();restarted.pet.close();restarted.chat_db.close();qapp.processEvents()
                if restarted.diary_db._con:restarted.diary_db._con.close();restarted.diary_db._con=None
                diary._db=None;sys.excepthook=previous


if __name__=='__main__':unittest.main(verbosity=2)
