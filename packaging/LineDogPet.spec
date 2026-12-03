# -*- mode: python ; coding: utf-8 -*-
"""Windows GUI folder build, without boot-time temporary extraction."""
from pathlib import Path

root = Path(SPECPATH).parent
source = root / "src"
assets = root / "assets"
datas = []
for character in ("xiaobai", "xiaojimao", "shared", "bongo"):
    folder = assets / "pets" / character
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in (".gif", ".png", ".json"):
            datas.append((str(path), str(path.parent.relative_to(assets))))
for filename in ("logo.ico", "logo.png"):
    datas.append((str(assets / filename), "."))
for folder, pattern in (("smartpet/ui_assets", "*.svg"),
                        ("smartpet/notifications", "*.ps1")):
    datas.extend((str(p), folder) for p in sorted((source / folder).glob(pattern)))
for path in sorted((assets/'resources').rglob('*')):
    if path.is_file() and path.suffix.lower() in ('.json','.svg','.png','.wav'):
        datas.append((str(path),str(path.parent.relative_to(assets))))
kb=root/'linedog_character_kb'
for folder in ('profiles','knowledge','dialogues','behaviors'):
    for path in sorted((kb/folder).glob('*')):
        if path.suffix in ('.json','.jsonl'):
            datas.append((str(path),f'linedog_character_kb/{folder}'))
datas.append((str(kb/'manifest.json'),'linedog_character_kb'))

a = Analysis(
    [str(source / "launch.py")],
    pathex=[str(source)],
    binaries=[],
    datas=datas,
    hiddenimports=["keyring.backends.Windows"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="LineDogPet",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(assets / "logo.ico"),
)
bundle = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="LineDogPet")
