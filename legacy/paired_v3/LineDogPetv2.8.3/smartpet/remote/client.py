"""Qt native asynchronous HTTP and WebSocket, entirely driven by GUI event loop."""
import json
import random
import time
from PyQt6.QtCore import QObject, QTimer, QUrl, pyqtSignal
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkRequest
from PyQt6.QtWebSockets import QWebSocket
from .protocol import server_url, MAX_BYTES


class RemoteClient(QObject):
    packet = pyqtSignal(dict)
    changed = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg, self.token, self.url = cfg, "", ""
        self.state, self.attempt, self.active = "DISABLED", 0, False
        self.generation, self.last_rx, self.latency = 0, 0, 0
        self.http = QNetworkAccessManager(self)
        self.ws = QWebSocket(parent=self)
        self.ws.setMaxAllowedIncomingMessageSize(MAX_BYTES*8)
        self.ws.connected.connect(self._connected)
        self.ws.disconnected.connect(self._disconnected)
        self.ws.textMessageReceived.connect(self._receive)
        self.ws.errorOccurred.connect(self._socket_error)
        self.retry = QTimer(self)
        self.retry.setSingleShot(True)
        self.retry.timeout.connect(self._open)
        self.heartbeat = QTimer(self)
        self.heartbeat.setInterval(int(cfg.get("heartbeat_seconds",30)*1000))
        self.heartbeat.timeout.connect(self._heartbeat)

    def set_state(self, value):
        self.state = value
        self.changed.emit(value)

    def configure(self, url):
        self.url = server_url(url,self.cfg.get("allow_local",False))

    def request(self, path, data=None, callback=None):
        req = QNetworkRequest(QUrl(self.url+path))
        req.setTransferTimeout(15000)
        req.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                         QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        req.setRawHeader(b"Content-Type",b"application/json")
        if self.token:
            req.setRawHeader(b"Authorization",("Bearer "+self.token).encode())
        generation = self.generation
        reply = self.http.get(req) if data is None else self.http.post(req,json.dumps(data).encode())

        def done():
            try:
                raw = bytes(reply.readAll())
                result = json.loads(raw) if len(raw) < 131072 else {}
                status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) or 0
                if generation != self.generation:
                    return
                if not 200 <= status < 300:
                    if status == 401:
                        self.active = False
                        self.retry.stop()
                        self.set_state("ERROR")
                    self.error.emit(str(result.get("detail","网络请求失败")))
                    if callback:
                        callback({"error":str(result.get("detail","网络请求失败"))})
                elif callback:
                    callback(result)
            except (ValueError,TypeError):
                self.error.emit("服务器响应格式错误")
            finally:
                reply.deleteLater()
        reply.finished.connect(done)

    def connect_server(self, token):
        self.token, self.active, self.attempt = token, True, 0
        self._open()

    def _open(self):
        if not self.active:
            return
        self.set_state("CONNECTING")
        def checked(result):
            if not self.active:
                return
            if "user_id" in result:
                self._socket_open()
            else:
                self._schedule_retry()
        self.request("/pair/status",callback=checked)

    def _socket_open(self):
        request = QNetworkRequest(QUrl(self.url.replace("https://","wss://",1).replace("http://","ws://",1)+"/ws"))
        request.setRawHeader(b"Authorization",("Bearer "+self.token).encode())
        self.ws.open(request)

    def _socket_error(self, _):
        self.error.emit("远程连接失败，请检查地址、证书或网络")
        if self.active and not self.retry.isActive():
            self._schedule_retry()

    def _connected(self):
        self.attempt, self.last_rx = 0,time.monotonic()
        self.set_state("AUTHENTICATING")
        self.heartbeat.start()

    def _receive(self, text):
        if not self.active:
            return
        self.last_rx = time.monotonic()
        try:
            p = json.loads(text)
            if not isinstance(p,dict):
                return
            if p.get("type") == "heartbeat":
                self.latency = round((time.monotonic()-getattr(self,"sent_ping",self.last_rx))*1000)
            self.packet.emit(p)
        except ValueError:
            self.error.emit("远程协议错误")

    def _heartbeat(self):
        if time.monotonic()-self.last_rx > self.cfg.get("heartbeat_timeout",90):
            self.ws.abort()
            return
        self.sent_ping = time.monotonic()
        self.send({"type":"heartbeat"})

    def send(self, data):
        if self.state not in ("CONNECTED","PAIRED"):
            return False
        return self.ws.sendTextMessage(json.dumps(data,ensure_ascii=False)) > 0

    def _disconnected(self):
        self.heartbeat.stop()
        if int(self.ws.closeCode().value) in (4001,4009):
            self.active = False
            self.set_state("ERROR")
            self.error.emit("认证失效或身份已在另一客户端登录，请重新登录")
        elif self.active and self.cfg.get("auto_reconnect",True):
            self._schedule_retry()
        else:
            self.set_state("DISCONNECTED")

    def _schedule_retry(self):
        if self.retry.isActive():
            return
        if self.active and self.cfg.get("auto_reconnect",True):
            self.attempt += 1
            delay = min(self.cfg.get("max_backoff",60),2**min(self.attempt,6))
            self.retry.start(int(random.uniform(delay*.75,delay)*1000))
            self.set_state("RECONNECTING")
        else:
            self.set_state("DISCONNECTED")

    def disconnect_server(self):
        self.active = False
        self.generation += 1
        self.retry.stop()
        self.heartbeat.stop()
        self.ws.close()
        self.set_state("DISABLED")
