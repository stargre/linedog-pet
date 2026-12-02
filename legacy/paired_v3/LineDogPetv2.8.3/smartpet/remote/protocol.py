"""Shared, packaging-safe protocol definitions. No Qt dependency."""
import json
import time
import uuid
from urllib.parse import urlsplit

VERSION = "1.0"
MAX_BYTES = 16384
ACTIONS = {"poke", "hug", "kiss", "pet", "feed", "letter"}
GIFTS = {"heart": "爱心", "flower": "鲜花", "cookie": "小饼干",
         "bone": "骨头", "star": "星星", "toy": "小玩具", "card": "祝福卡"}
STATE_FIELDS = {"pet_name", "character_id", "mood", "energy", "state", "activity"}
KINDS = {"message", "interaction", "gift", "pet_status", "visit_request",
         "visit_accept", "visit_reject", "visit_end", "shared_session_request",
         "shared_session_accept", "shared_session_reject", "shared_session_update",
         "shared_session_end", "ack"}


def event(kind, payload=None, action=None, origin="human", correlation_id=None):
    return {"protocol_version": VERSION, "event_id": str(uuid.uuid4()),
            "type": kind, "action": action, "payload": payload or {},
            "origin": origin, "created_at": time.time(),
            "expires_at": time.time() + 120 if kind == "interaction" else None,
            "correlation_id": correlation_id}


def validate(e):
    if not isinstance(e, dict) or len(json.dumps(e).encode()) > MAX_BYTES:
        raise ValueError("事件过大或格式错误")
    allowed = {"protocol_version", "event_id", "type", "action", "payload", "origin",
               "created_at", "expires_at", "correlation_id"}
    if set(e) - allowed or e.get("protocol_version") != VERSION:
        raise ValueError("协议版本或字段错误")
    uuid.UUID(e["event_id"])
    if e.get("correlation_id") is not None:
        uuid.UUID(e["correlation_id"])
    kind, p = e.get("type"), e.get("payload")
    if kind not in KINDS or not isinstance(p, dict):
        raise ValueError("未知事件")
    if e.get("origin") not in ("human", "agent"):
        raise ValueError("非法来源")
    for key in ("created_at", "expires_at"):
        val = e.get(key)
        if val is not None and (type(val) not in (int, float) or not 0 < val < 1e12):
            raise ValueError("非法时间")
    if e.get("expires_at") and e["expires_at"] <= time.time():
        raise ValueError("事件已过期")
    if kind == "interaction" and e.get("action") not in ACTIONS:
        raise ValueError("非法动作")
    if kind != "interaction" and e.get("action") is not None:
        raise ValueError("不允许 action")
    fields = {
        "message": {"text"}, "interaction": {"text"}, "gift": {"gift_id", "text"},
        "pet_status": {"revision", "state"},
        "visit_request": {"duration_seconds"}, "shared_session_request": {"duration_seconds", "mode"},
        "shared_session_update": {"session_id", "operation", "revision"},
        "ack": {"event_id", "status"},
    }.get(kind, {"session_id"})
    if set(p) - fields:
        raise ValueError("非法 payload 字段")
    if kind in ("message",) or e.get("action") == "letter":
        if not isinstance(p.get("text"), str) or not 1 <= len(p["text"]) <= 2000:
            raise ValueError("消息须为 1–2000 字")
    if "text" in p and (not isinstance(p["text"], str) or len(p["text"]) > 2000):
        raise ValueError("文本过长")
    if kind == "gift" and p.get("gift_id") not in GIFTS:
        raise ValueError("未知礼物")
    if kind == "pet_status":
        s = p.get("state")
        if type(p.get("revision")) is not int or not isinstance(s, dict) or set(s) - STATE_FIELDS:
            raise ValueError("状态字段非法")
        for k, v in s.items():
            if k in ("mood", "energy"):
                if type(v) not in (int, float) or not 0 <= v <= 100:
                    raise ValueError("状态数值越界")
            elif not isinstance(v, str) or len(v) > 80:
                raise ValueError("状态文本非法")
    if kind.endswith("_request"):
        d = p.get("duration_seconds", 300)
        if type(d) is not int or not 1 <= d <= 14400:
            raise ValueError("时长越界")
        if kind == "shared_session_request" and p.get("mode") not in ("study", "work", "rest", "sleep", "play"):
            raise ValueError("未知陪伴模式")
    if kind == "ack":
        uuid.UUID(p["event_id"])
        if p.get("status") not in ("DELIVERED", "READ", "EXECUTED", "REJECTED", "EXPIRED"):
            raise ValueError("非法回执")
    if "session_id" in p:
        uuid.UUID(p["session_id"])
    if kind == "shared_session_update":
        if p.get("operation") not in ("pause", "resume") or type(p.get("revision")) is not int:
            raise ValueError("非法会话操作")
    return e


def server_url(url, allow_local=False):
    p = urlsplit(url)
    if p.username or p.password or p.query or p.fragment or p.path not in ("", "/"):
        raise ValueError("请输入服务端根地址，不含凭据或路径")
    if p.scheme != "https" and not (allow_local and p.scheme == "http" and p.hostname in ("localhost", "127.0.0.1", "::1")):
        raise ValueError("需要 HTTPS；明文仅允许显式开启的本机测试")
    if not p.hostname:
        raise ValueError("地址不完整")
    return url.rstrip("/")
