"""Bounded local benchmark; real PetApp, same environment, remote off/on."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from server.storage import Store
from app_probe import process_metrics
import httpx


def main():
    artifact=ROOT/".test-artifacts"
    artifact.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT,prefix=".test-artifacts-") as tmp:
        database=Path(tmp)/"server.db"
        store=Store(database)
        invites=[store.issue_invite(),store.issue_invite()]
        with socket.socket() as probe:
            probe.bind(("127.0.0.1",0))
            port=probe.getsockname()[1]
        site=str(ROOT/".venv"/"Lib/site-packages")
        bootstrap=f"import sys; sys.path.insert(0,{site!r}); import uvicorn; uvicorn.run('server.main:create_app',factory=True,host='127.0.0.1',port={port},access_log=False)"
        flags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0
        log=open(Path(tmp)/"server.log","w",encoding="utf-8")
        server=subprocess.Popen([sys._base_executable,"-c",bootstrap],cwd=ROOT,
            env={**os.environ,"LINEDOG_SERVER_DB":str(database)},stdout=log,stderr=log,creationflags=flags)
        try:
            base=f"http://127.0.0.1:{port}"
            for _ in range(100):
                try:
                    if httpx.get(base+"/health",trust_env=False,timeout=1).status_code==200:
                        break
                except httpx.HTTPError:
                    time.sleep(.1)
            users=[]
            for i,invite in enumerate(invites):
                response=httpx.post(base+"/auth/register",trust_env=False,json={"display_name":f"benchmark{i}","password":"temporary-test-password","invite":invite})
                response.raise_for_status()
                users.append(response.json())
            headers=[{"Authorization":"Bearer "+u["token"]} for u in users]
            code=httpx.post(base+"/pair/create",trust_env=False,headers=headers[0],json={}).json()["code"]
            req=httpx.post(base+"/pair/join",trust_env=False,headers=headers[1],json={"code":code}).json()
            rid=req["requests"][0]["id"]
            httpx.post(base+"/pair/confirm",trust_env=False,headers=headers[0],json={"request_id":rid}).raise_for_status()
            results=[]
            for mode in ("disabled","connected"):
                output=artifact/f"probe-{mode}.json"
                options={"output":str(output)}
                if mode=="connected":
                    options.update(url=base,token=users[0]["token"])
                before=process_metrics(server.pid)
                start=time.perf_counter()
                code="import sys,runpy; sys.path.insert(0,"+repr(site)+");runpy.run_path('tests/app_probe.py',run_name='__main__')"
                env={**os.environ,"LINEDOG_DATA_DIR":str(Path(tmp)/mode),"QT_QPA_PLATFORM":"offscreen"}
                child=subprocess.run([sys._base_executable,"-c",code],input=json.dumps(options),text=True,cwd=ROOT,env=env,
                    stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30,creationflags=flags)
                if child.returncode:
                    raise RuntimeError(child.stderr[-2000:])
                after=process_metrics(server.pid)
                result=json.loads(output.read_text())
                result["server_rss_mb"]=after["rss_mb"]
                result["server_threads"]=after["threads"]
                result["server_cpu_percent_one_core"]=round((after["cpu_seconds"]-before["cpu_seconds"])/(time.perf_counter()-start)*100,2)
                results.append(result)
            (artifact/"performance.json").write_text(json.dumps(results,indent=2),encoding="utf-8")
            print(json.dumps(results,indent=2))
        finally:
            server.terminate()
            server.wait(timeout=10)
            log.close()


if __name__=="__main__":
    main()
