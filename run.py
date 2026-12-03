"""Portable source launcher. Uses only the Python standard library to bootstrap."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT=Path(__file__).resolve().parent
IMPORT_CHECK='import PyQt6.QtWidgets, PyQt6.QtMultimedia, requests, jsonschema, keyring'


def environment_python(root=ROOT):
    return root/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')


def check_layout(root=ROOT):
    required=('src/launch.py','src/smartpet/__main__.py','assets/pets/xiaobai',
              'assets/pets/xiaojimao','assets/pets/shared','assets/resources/catalogs/items.json',
              'linedog_character_kb/manifest.json','requirements/runtime.txt')
    missing=[p for p in required if not (root/p).exists()]
    for role in ('xiaobai','xiaojimao','shared'):
        folder=root/'assets/pets'/role
        if folder.exists() and not any(folder.rglob('*.gif')):missing.append(str(folder.relative_to(root))+'/*.gif')
    if missing:raise RuntimeError('Incomplete project download: '+', '.join(missing))


def ready(python):
    return python.is_file() and subprocess.run([str(python),'-c',IMPORT_CHECK],
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0


def setup(root=ROOT):
    python=environment_python(root)
    if not python.exists():
        print('[Setup] Creating project environment...',flush=True)
        venv.EnvBuilder(with_pip=True).create(root/'.venv')
    if not ready(python):
        print('[Setup] Installing runtime dependencies (first launch needs Internet)...',flush=True)
        install_temp=root/'artifacts/temp/setup'
        install_temp.mkdir(parents=True,exist_ok=True)
        install_env=dict(os.environ,TEMP=str(install_temp),TMP=str(install_temp))
        subprocess.run([str(python),'-m','pip','--disable-pip-version-check','--keyring-provider','disabled',
                        'install','--progress-bar','off','--no-cache-dir','--retries','2','--timeout','30','-r',str(root/'requirements/runtime.txt')],check=True,env=install_env)
    if not ready(python):raise RuntimeError('Environment validation failed. Run setup.bat again.')
    return python


def main(argv=None):
    parser=argparse.ArgumentParser(description='LineDogPet source launcher (Python 3.12 recommended)')
    parser.add_argument('--setup-only',action='store_true',help='Prepare dependencies without starting the pet')
    parser.add_argument('--check',action='store_true',help='Read-only installation and resource check')
    args,extra=parser.parse_known_args(argv)
    try:
        check_layout()
        if args.check:
            if not ready(environment_python()):raise RuntimeError('Run setup.bat or python run.py --setup-only first')
            print('[OK] Environment, entry point and resources are ready.');return 0
        if sys.version_info<(3,10):raise RuntimeError('Install Python 3.12 (64-bit), then retry.')
        python=setup()
        if args.setup_only:print('[OK] Ready. Double-click start.bat.');return 0
        return subprocess.call([str(python),str(ROOT/'src/launch.py'),*extra],cwd=ROOT)
    except (OSError,RuntimeError,subprocess.CalledProcessError) as exc:
        print('[ERROR] '+str(exc),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
