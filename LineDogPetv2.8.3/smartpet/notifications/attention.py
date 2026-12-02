"""Desktop Shell attention messages; no injection, keyboard or chat access."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
from PyQt6.QtCore import Qt,QTimer
from PyQt6.QtWidgets import QWidget


class AttentionSink(QWidget):
    def __init__(self,manager):
        super().__init__(None,Qt.WindowType.Tool)
        self.manager=manager
        self.available=False
        self.last_attention={}
        if os.name!="nt":
            return
        self.user=ctypes.WinDLL("user32",use_last_error=True)
        self.user.RegisterWindowMessageW.argtypes=[wintypes.LPCWSTR]
        self.user.RegisterWindowMessageW.restype=wintypes.UINT
        self.user.RegisterShellHookWindow.argtypes=[wintypes.HWND]
        self.user.DeregisterShellHookWindow.argtypes=[wintypes.HWND]
        self.message=self.user.RegisterWindowMessageW("SHELLHOOK")
        self.handle=int(self.winId())
        self.available=bool(self.user.RegisterShellHookWindow(self.handle))

    def nativeEvent(self,event_type,message):
        try:
            msg=wintypes.MSG.from_address(int(message))
            if self.available and msg.message==self.message and int(msg.wParam)==0x8006:
                hwnd=int(msg.lParam)
                QTimer.singleShot(0,lambda:self.attention(hwnd))
        except Exception:
            pass
        return False,0

    def attention(self,hwnd):
        m=self.manager
        if m.closed or not m.cfg["enabled"]:
            return
        pid=wintypes.DWORD()
        self.user.GetWindowThreadProcessId(wintypes.HWND(hwnd),ctypes.byref(pid))
        kernel=ctypes.WinDLL("kernel32",use_last_error=True)
        kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
        kernel.OpenProcess.restype=wintypes.HANDLE
        kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
        kernel.CloseHandle.argtypes=[wintypes.HANDLE]
        handle=kernel.OpenProcess(0x1000,False,pid.value)
        if not handle:
            return
        try:
            buffer=ctypes.create_unicode_buffer(32768)
            size=wintypes.DWORD(len(buffer))
            if not kernel.QueryFullProcessImageNameW(handle,0,buffer,ctypes.byref(size)):
                return
            name=Path(buffer.value).stem.lower()
        finally:
            kernel.CloseHandle(handle)
        app=next((a for a in m.collector_apps() if a["enabled"] and name in [p.lower() for p in a["processes"]]),None)
        if app:
            import time
            now=time.monotonic()
            # Merge a continuous flashing burst instead of alerting on each blink.
            previous=self.last_attention.get(hwnd,-100)
            self.last_attention={h:t for h,t in self.last_attention.items() if now-t<300}
            self.last_attention[hwnd]=now
            if now-previous<8:
                return
            notice={"app":app["name"],"source":"任务栏消息提示","text":"有新提示，去看看吧～","key":"attention:"+str(hwnd)}
            if m.policy.accept(notice,now):
                m.deliver(notice)

    def shutdown(self):
        if self.available:
            self.user.DeregisterShellHookWindow(self.handle)
            self.available=False
        self.close()
