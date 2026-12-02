# -*- mode: python ; coding: utf-8 -*-
"""Windows GUI folder build, without boot-time temporary extraction."""
from pathlib import Path

root = Path(SPECPATH)
source = root / "LineDogPetv2.8.3"
datas = []
for character in ("xiaobai", "xiaojimao", "shared", "bongo"):
    folder = source / "pets" / character
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in (".gif", ".png", ".json"):
            datas.append((str(path), str(path.parent.relative_to(source))))
for filename in ("logo.ico", "logo.png"):
    datas.append((str(source / filename), "."))
for folder, pattern in (("smartpet/ui_assets", "*.svg"),
                        ("smartpet/notifications", "*.ps1")):
    datas.extend((str(p), folder) for p in sorted((source / folder).glob(pattern)))
for path in sorted((source/'resources').rglob('*')):
    if path.is_file() and path.suffix.lower() in ('.json','.svg','.png','.wav'):
        datas.append((str(path),str(path.parent.relative_to(source))))
kb=root/'linedog_character_kb'
for folder in ('profiles','knowledge','dialogues','behaviors'):
    for path in sorted((kb/folder).glob('*')):
        if path.suffix in ('.json','.jsonl'):
            datas.append((str(path),f'linedog_character_kb/{folder}'))
datas.append((str(kb/'manifest.json'),'linedog_character_kb'))

a = Analysis(
    [str(source / "智能桌宠.py")],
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
    icon=str(source / "logo.ico"),
)
bundle = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="LineDogPet")
