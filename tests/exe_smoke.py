"""Launch the actual GUI-subsystem EXE from an unrelated working directory."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    executable = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "artifacts/release/LineDogPet/LineDogPet.exe").resolve()
    from PyInstaller.archive.readers import CArchiveReader
    for entry in CArchiveReader(str(executable)).toc:
        name = entry.replace("\\", "/").lower()
        assert not name.endswith((".db", ".db-wal", ".db-shm", ".log")), name
        assert name.rsplit("/", 1)[-1] != "config.json", name
        assert "notification-runtime/" not in name, name
    internal = executable.parent / "_internal"
    assert internal.is_dir(), "The EXE must ship with its _internal folder"
    for path in internal.rglob("*"):
        if path.is_file():
            assert path.suffix.lower() not in (".db", ".db-wal", ".db-shm", ".log"), path
            assert path.name.lower() != "config.json", path
    with executable.open("rb") as fp:
        fp.seek(0x3C)
        pe_offset = struct.unpack("<I", fp.read(4))[0]
        fp.seek(pe_offset + 4 + 20 + 68)
        assert struct.unpack("<H", fp.read(2))[0] == 2, "EXE must use Windows GUI subsystem"
    artifacts = ROOT / "artifacts/tests"
    artifacts.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="exe-", dir=artifacts) as folder:
        # Preserve the normal TEMP/TMP environment. Changing those hid a real
        # single-file bootloader failure in the previous packaging check.
        env = dict(os.environ, LINEDOG_DATA_DIR=folder)
        env.pop("PYTHONPATH", None)
        env.pop("PYTHONHOME", None)
        env.pop("QT_QPA_PLATFORM", None)
        result = subprocess.run([str(executable), "--self-test"], cwd=folder, env=env, timeout=90)
        report_file = Path(folder) / "exe-report.json"
        if report_file.is_file():
            report = json.loads(report_file.read_text(encoding="utf-8"))
            print(json.dumps(report, ensure_ascii=False, indent=2))
            (artifacts / "exe-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            import shutil
            if (Path(folder) / "panel.png").is_file():
                shutil.copy2(Path(folder) / "panel.png", artifacts / "exe-panel.png")
            assert report["ok"] and report["frozen"], "Packaged app checks failed"
        else:
            raise AssertionError(f"No EXE test report; exit code {result.returncode}")
        assert result.returncode == 0, result.returncode
    print(f"Verified: {executable}")


if __name__ == "__main__":
    main()
