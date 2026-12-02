"""Real clipped native capture and Windows Chinese OCR; synthetic content only."""
import json
import os
from pathlib import Path
import sys
import subprocess
import threading
import tempfile
import time
import unittest
ROOT=Path(__file__).resolve().parents[1]
from PyQt6.QtCore import QEventLoop,QTimer,QProcess,QProcessEnvironment,Qt
from PyQt6.QtGui import QPainter,QColor,QFont
from PyQt6.QtWidgets import QApplication,QWidget


def wait(app,predicate,seconds=15):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        app.processEvents()
        if predicate():
            return
        loop=QEventLoop();QTimer.singleShot(25,loop.quit);loop.exec()
    raise AssertionError("Native sender recognition timed out")


class MockWechat(QWidget):
    unread=False
    two=False
    def paintEvent(self,event):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor("white"))
        p.fillRect(60,0,160,self.height(),QColor("#e6e7e8"))
        p.setFont(QFont("Microsoft YaHei",11))
        for index,name in enumerate(("测试甲","测试乙")):
            y=80+index*65
            p.fillRect(73,y+13,36,36,QColor("#aaaaaa"))
            p.setPen(QColor("#222222"));p.drawText(117,y+27,name)
            p.drawText(117,y+49,"左侧正文不识别")
            if self.unread and (index==0 or self.two):
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor("#fa3838"));p.drawEllipse(104,y+6,14,14)
        p.setPen(QColor("black"));p.drawText(300,120,"右侧聊天正文绝不能识别")
        # A red nickname emoji starts at the name column, outside badge detection.
        p.fillRect(119,216,12,12,QColor("#fa3838"))


@unittest.skipUnless(os.name=="nt","Windows only")
class WechatNamesE2E(unittest.TestCase):
    def test_background_unread_name_and_ambiguous_changes(self):
        qapp=QApplication.instance() or QApplication([])
        qapp.setQuitOnLastWindowClosed(False)
        widget=MockWechat();widget.resize(850,660);widget.show()
        qapp.processEvents()
        with tempfile.TemporaryDirectory(dir=ROOT/".test-artifacts",prefix="wechat-ocr-") as folder:
            runner=Path(folder)/"runner.ps1"
            source=ROOT/"LineDogPetv2.8.3/smartpet/notifications/wechat_names.ps1"
            runner.write_text("param([long]$handle)\n$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=New-Object Text.UTF8Encoding($false)\n[Console]::InputEncoding=New-Object Text.UTF8Encoding($false)\n$config=@{wechat_names=$true}\n. '"+str(source)+"'\n"+r'''
$windows=@(@{process='Weixin';title='微信';handle=[IntPtr]$handle})
Update-WechatNames $windows
[Console]::WriteLine((@{stage='baseline';count=$script:WechatFrame.Rows.Count;state=$script:WechatFrame.State} | ConvertTo-Json -Compress))
[Console]::Out.Flush()
while($line=[Console]::ReadLine()){
 $request=$line | ConvertFrom-Json
 Update-WechatNames $windows
 [Console]::WriteLine(((Get-WechatNameReply $request) | ConvertTo-Json -Compress))
 [Console]::Out.Flush()
}
''',encoding="utf-8-sig")
            env=os.environ.copy();env["TEMP"]=env["TMP"]=folder
            frames=[];errors=[]
            proc=subprocess.Popen([str(Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"),
                       "-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(runner),str(int(widget.winId()))],
                       stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding="utf-8",env=env)
            def read():
                for line in proc.stdout:
                    frames.append(json.loads(line))
            output_reader=threading.Thread(target=read,daemon=True);output_reader.start()
            error_reader=threading.Thread(target=lambda:errors.extend(proc.stderr.readlines()),daemon=True);error_reader.start()
            cover=QWidget();cover.resize(850,660);cover.move(widget.pos());cover.setStyleSheet("background: blue")
            try:
                wait(qapp,lambda:bool(frames))
                self.assertEqual(frames[0]["state"],"ready")
                self.assertEqual(frames[0]["count"],0)
                ready=time.monotonic()+.6;wait(qapp,lambda:time.monotonic()>ready)
                when=time.time();widget.unread=True;widget.repaint();qapp.processEvents()
                cover.show();cover.raise_();qapp.processEvents()
                proc.stdin.write(json.dumps({"request":"one","time":when})+"\n");proc.stdin.flush()
                try:
                    wait(qapp,lambda:len(frames)>1 or proc.poll() is not None)
                except AssertionError:
                    self.fail(''.join(errors))
                self.assertGreater(len(frames),1,''.join(errors))
                self.assertEqual(frames[-1].get("status"),"recognized",str(frames)+''.join(errors))
                self.assertEqual(frames[-1]["sender"],"测试甲")
                self.assertNotIn("正文",str(frames))
                ready=time.monotonic()+.6;wait(qapp,lambda:time.monotonic()>ready)
                # Both badge signatures change at once: refuse arbitrary attribution.
                when=time.time();widget.two=True;widget.update();qapp.processEvents()
                # Compare to the original frame so both newly unread rows differ.
                proc.stdin.write(json.dumps({"request":"two","time":when-1})+"\n");proc.stdin.flush()
                wait(qapp,lambda:len(frames)>2)
                self.assertEqual(frames[-1]["status"],"ambiguous")
                self.assertEqual(frames[-1]["sender"],"")
            finally:
                cover.close();widget.close();proc.kill();proc.wait(timeout=3)
                output_reader.join(timeout=1);error_reader.join(timeout=1)
                proc.stdin.close();proc.stdout.close();proc.stderr.close()


if __name__=="__main__":
    unittest.main(verbosity=2)
