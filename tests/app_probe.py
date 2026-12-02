"""Full PetApp startup and bounded idle performance probe, isolated profile only."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import statistics
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"LineDogPetv2.8.3"))
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication
from smartpet.app import PetApp


def process_metrics(pid=None):
    class Counters(ctypes.Structure):
        _fields_=[("cb",wintypes.DWORD),("PageFaultCount",wintypes.DWORD)]+[(key,ctypes.c_size_t) for key in
            ("PeakWorkingSetSize","WorkingSetSize","QuotaPeakPagedPoolUsage","QuotaPagedPoolUsage","QuotaPeakNonPagedPoolUsage","QuotaNonPagedPoolUsage","PagefileUsage","PeakPagefileUsage")]
    class ThreadEntry(ctypes.Structure):
        _fields_=[("size",wintypes.DWORD),("usage",wintypes.DWORD),("tid",wintypes.DWORD),("pid",wintypes.DWORD),("base",wintypes.LONG),("delta",wintypes.LONG),("flags",wintypes.DWORD)]
    pid=pid or os.getpid()
    k=ctypes.WinDLL("kernel32",use_last_error=True)
    k.OpenProcess.restype=wintypes.HANDLE
    k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    k.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=k.OpenProcess(0x410,False,pid)
    counters=Counters()
    counters.cb=ctypes.sizeof(counters)
    ps=ctypes.WinDLL("psapi")
    ps.GetProcessMemoryInfo.argtypes=[wintypes.HANDLE,ctypes.c_void_p,wintypes.DWORD]
    ps.GetProcessMemoryInfo(handle,ctypes.byref(counters),counters.cb)
    times=[wintypes.FILETIME() for _ in range(4)]
    k.GetProcessTimes.argtypes=[wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4
    k.GetProcessTimes(handle,*[ctypes.byref(x) for x in times])
    cpu=sum((x.dwHighDateTime<<32)+x.dwLowDateTime for x in times[2:])/1e7
    k.CloseHandle(handle)
    k.CreateToolhelp32Snapshot.restype=wintypes.HANDLE
    snapshot=k.CreateToolhelp32Snapshot(4,0)
    entry=ThreadEntry()
    entry.size=ctypes.sizeof(entry)
    k.Thread32First.argtypes=[wintypes.HANDLE,ctypes.POINTER(ThreadEntry)]
    k.Thread32Next.argtypes=[wintypes.HANDLE,ctypes.POINTER(ThreadEntry)]
    count=0
    ok=k.Thread32First(snapshot,ctypes.byref(entry))
    while ok:
        count+=entry.pid==pid
        ok=k.Thread32Next(snapshot,ctypes.byref(entry))
    k.CloseHandle(snapshot)
    return {"rss_mb":round(counters.WorkingSetSize/1024**2,2),"cpu_seconds":cpu,"threads":count}


def main():
    if not os.environ.get("LINEDOG_DATA_DIR"):
        raise RuntimeError("An isolated LINEDOG_DATA_DIR is required")
    options=json.loads(sys.stdin.read() or "{}")
    qapp=QApplication([])
    qapp.setQuitOnLastWindowClosed(False)
    app=PetApp(qapp)
    points=[]
    beats=[]
    state={}
    ticker=QTimer()
    ticker.setInterval(20)
    ticker.timeout.connect(lambda:beats.append(time.perf_counter()) if state else None)
    ticker.start()
    sampler=QTimer()
    sampler.setInterval(1000)
    sampler.timeout.connect(lambda:points.append(process_metrics()) if state else None)
    sampler.start()
    def begin():
        state.update(start=time.perf_counter(),metrics=process_metrics())
    def end():
        elapsed=time.perf_counter()-state["start"]
        final=process_metrics()
        gaps=[(b-a)*1000 for a,b in zip(beats,beats[1:])]
        result={"mode":"connected" if options.get("url") else "disabled",
            "sample_seconds":round(elapsed,3),"rss_mb":round(statistics.mean(x["rss_mb"] for x in points),2),
            "cpu_percent_one_core":round((final["cpu_seconds"]-state["metrics"]["cpu_seconds"])/elapsed*100,2),
            "threads":final["threads"],"gui_timer_gap_max_ms":round(max(gaps),2),
            "gui_timer_gap_p95_ms":round(sorted(gaps)[int(len(gaps)*.95)],2),
            "notification_status":app.notifications.status}
        Path(options["output"]).write_text(json.dumps(result,indent=2),encoding="utf-8")
        app.quit_app()
    QTimer.singleShot(3000,begin)
    QTimer.singleShot(13000,end)
    qapp.exec()


if __name__=="__main__":
    main()
