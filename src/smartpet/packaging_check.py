"""Bounded packaging diagnostic. Only runs with an explicit isolated profile."""
import json
import os
from pathlib import Path
import sys
import traceback


def run():
    profile = os.environ.get("LINEDOG_DATA_DIR")
    if not profile:
        return 2
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtGui import QMovie, QPixmap
    from . import config
    from .app import PetApp
    from .credentials import CredentialVault
    from .focus import FocusModel
    from .pet import EAT

    target = Path(profile)
    target.mkdir(parents=True, exist_ok=True)
    # Disable optional OS integrations before constructing the isolated app.
    cfg = dict(config.DEFAULT_CONFIG)
    cfg.update(sound_on=False, hotkey_on=False, sense_enabled=False,
               app_notifications={"enabled": False})
    config.save_config(cfg)
    qapp = QApplication([])
    qapp.setQuitOnLastWindowClosed(False)
    pet_app = PetApp(qapp)
    report = {"ok": False, "frozen": bool(getattr(sys, "frozen", False)),
              "version": config.APP_VERSION, "errors": [], "project_root": config.PROJECT_ROOT}
    previous = sys.excepthook
    sys.excepthook = lambda kind, value, tb: report["errors"].append(str(value))

    def check():
        try:
            resource = Path(config.APP_DIR)
            code_resource = Path(__file__).parent
            for name in ("watch.ps1", "wechat_names.ps1"):
                assert (code_resource / "notifications" / name).is_file(), name
            for name in ("check-light.svg", "check-dark.svg"):
                assert (code_resource / "ui_assets" / name).is_file(), name
            assert config.app_icon_path(), "Missing application icon"
            assert not QPixmap(str(resource / "pets/bongo/idle.png")).isNull(), "Bongo image"
            gifs = list((resource / "pets/xiaobai").rglob("*.gif"))
            assert gifs and QMovie(str(gifs[0])).isValid(), "GIF plugin or animation missing"
            assert pet_app.pet.movie is not None and pet_app.pet.movie.isValid(), "Pet movie"
            assert "xiaojimao" in pet_app.assets.characters(), "Second pet assets"
            from .assets import ACTIONS,FIXED_GIFS
            for character in ('xiaobai','xiaojimao'):
                for action in ACTIONS:
                    path=Path(pet_app.assets.resolve_own(action,character))
                    assert path.is_file() and path.parent.parent.name==character, (character,action,path)
                    if action not in FIXED_GIFS:
                        assert Path(pet_app.assets.resolve(action,character)).parent.parent.name==character
            for action in ACTIONS:
                assert Path(pet_app.assets.resolve(action,'duo')).parent.parent.name=='shared'
            report['asset_roles']={c:len(list((resource/'pets'/c).rglob('*.gif'))) for c in ('xiaobai','xiaojimao','shared')}
            from .asset_gallery import AssetGallery
            gallery=AssetGallery(pet_app.assets,pet_app.cfg)
            gallery.show();qapp.processEvents()
            assert gallery.grid.count()==report['asset_roles']['xiaobai'], 'GIF library rows'
            assert gallery.movie and gallery.movie.isValid(), 'GIF library preview'
            gallery.close();qapp.processEvents()
            assert type(CredentialVault.backend()).__name__ == "WinVaultKeyring", "Credential backend"
            from .characters import CharacterManager,PromptBuilder
            manager=CharacterManager()
            assert not manager.errors, manager.errors
            assert len(manager.dialogues)==376 and len(manager.lore)==40
            assert '马尔济斯犬' in PromptBuilder(manager).character({'character':'xiaobai'},'你是谁')
            assert not (manager.root/'eval').exists() if getattr(sys,'frozen',False) else True
            report['character_knowledge']={'dialogues':len(manager.dialogues),'lore':len(manager.lore),'version':manager.manifest['version']}
            pet_app.focus.open()
            panel = pet_app.focus.window
            qapp.processEvents()
            assert panel.grab().save(str(target / "panel.png")), "Panel render"
            clock = [1000.0]
            pet_app.focus.model.clock = lambda: clock[0]
            pet_app.focus.start(1)
            for _ in range(60):
                clock[0] += 1
                pet_app.focus.tick()
            assert pet_app.focus.model.data["sessions"] == 1, "Focus reward"
            pet_app.life.use_item('snack','packaging-feed')
            pet_app.pet.feed()
            assert pet_app.pet.state == EAT, "Eating animation"
            with open(target / "config.json", encoding="utf-8") as fp:
                saved = json.load(fp)
            restored = FocusModel(saved,service=pet_app.life)
            assert restored.data["xp"] == 17, "Persisted growth"
            assert restored.data["feeds"] == 1, "Persisted feeding"
            from .life.validation import exercise_life
            report['life_snapshot']=exercise_life(pet_app,qapp,target/'v4')
            assert not report["errors"], "Qt callback errors"
            report.update(ok=True, gif_count=len(gifs),
                          checks=["Qt GUI", "GIF animations", "Bongo assets", "notification scripts",
                                  "theme assets", "Windows credentials", "focus reward", "feeding", "persistence",
                                  "life center", "task-linked focus", "forest dispatch", "chest claim", "shop", "inventory",
                                  "home placement", "A* movement", "furniture interaction", "outfits", "five maps"])
        except Exception:
            report["errors"].append(traceback.format_exc())
        finally:
            pet_app.quit_app()
            (target / "exe-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    QTimer.singleShot(500, check)
    qapp.exec()
    sys.excepthook = previous
    return 0 if report["ok"] else 1
