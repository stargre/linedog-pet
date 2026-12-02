"""Private two-person relay. Run from repository root with ONE uvicorn worker."""
import asyncio
from collections import defaultdict, deque
from contextlib import asynccontextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sys
import time
import uuid

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from .storage import Store, digest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "LineDogPetv2.8.3"))
from smartpet.remote.protocol import validate, MAX_BYTES, ACTIONS, STATE_FIELDS


def fail(message, code=400):
    raise HTTPException(code, message)


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + ":" + hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()


def new_id():
    return str(uuid.uuid4())


class ConnectionManager:
    def __init__(self):
        self.sockets = {}
        self.locks = defaultdict(asyncio.Lock)

    async def send(self, uid, packet):
        ws = self.sockets.get(uid)
        if ws:
            try:
                async with self.locks[uid]:
                    await asyncio.wait_for(ws.send_json(packet), 5)
                return True
            except (RuntimeError, OSError, asyncio.TimeoutError, WebSocketDisconnect):
                if self.sockets.get(uid) is ws:
                    self.sockets.pop(uid, None)
        return False


def create_app(db_path=None):
    store = Store(db_path or os.getenv("LINEDOG_SERVER_DB", "server_data/remote.db"))
    manager = ConnectionManager()
    limits = defaultdict(deque)

    def rate(key, maximum=60, seconds=60):
        now = time.time()
        q = limits[key]
        while q and q[0] < now-seconds:
            q.popleft()
        if len(q) >= maximum:
            fail("请求过于频繁", 429)
        q.append(now)

    def identity(token):
        with store.db() as c:
            row = c.execute("SELECT user_id FROM sessions WHERE token=? AND expires>?", (digest(token), time.time())).fetchone()
        if not row:
            fail("认证无效或已过期", 401)
        return row[0]

    def user(request):
        value = request.headers.get("authorization", "")
        return identity(value[7:] if value.startswith("Bearer ") else "")

    def pair(c, uid):
        row = c.execute("SELECT p.* FROM pairs p JOIN members m ON p.id=m.pair_id WHERE m.user_id=? AND p.active=1", (uid,)).fetchone()
        if not row:
            fail("尚未绑定", 409)
        other = c.execute("SELECT user_id FROM members WHERE pair_id=? AND user_id!=?", (row["id"], uid)).fetchone()
        return dict(row), other[0]

    def prefs(c, uid):
        row = c.execute("SELECT data FROM preferences WHERE user_id=?", (uid,)).fetchone()
        return json.loads(row[0]) if row else {"actions": sorted(ACTIONS), "dnd": False, "sharing": []}

    def snapshot(uid):
        with store.db() as c:
            c.execute("UPDATE shared_sessions SET status='ended',revision=revision+1 WHERE deadline<=? AND status IN ('pending','active','paused')", (time.time(),))
            cutoff=time.time()-max(1,int(os.getenv("LINEDOG_RETENTION_DAYS","90")))*86400
            c.execute("DELETE FROM gifts WHERE event_id IN (SELECT id FROM events WHERE created<?)", (cutoff,))
            c.execute("DELETE FROM event_receipts WHERE event_id IN (SELECT id FROM events WHERE created<?)", (cutoff,))
            c.execute("DELETE FROM events WHERE created<?", (cutoff,))
            member = c.execute("SELECT pair_id FROM members WHERE user_id=?", (uid,)).fetchone()
            requests = [dict(x) for x in c.execute("SELECT id,owner,applicant,expires FROM pairing_requests WHERE (owner=? OR applicant=?) AND status='pending' AND expires>?", (uid,uid,time.time()))]
            result = {"user_id": uid, "pair": None, "requests": requests, "server_time": time.time()}
            if member:
                p, other = pair(c, uid)
                state = c.execute("SELECT revision,data FROM pet_states WHERE user_id=?", (other,)).fetchone()
                result.update(pair=p, partner={"user_id": other,
                    "display_name": c.execute("SELECT name FROM users WHERE id=?", (other,)).fetchone()[0],
                    "online": other in manager.sockets,
                    "state": json.loads(state["data"]) if state else {},
                    "revision": state["revision"] if state else 0})
                result["sessions"] = [dict(x) for x in c.execute("SELECT * FROM shared_sessions WHERE pair_id=? AND status IN ('pending','active','paused')", (p["id"],))]
            return result

    async def notify_pair(uid):
        snap = snapshot(uid)
        await manager.send(uid, {"type": "snapshot", "payload": snap})
        if snap["pair"]:
            other = snap["partner"]["user_id"]
            await manager.send(other, {"type": "snapshot", "payload": snapshot(other)})

    @asynccontextmanager
    async def lifespan(app):
        yield
        for ws in list(manager.sockets.values()):
            await ws.close(code=1001)

    app = FastAPI(title="LineDogPet private relay", lifespan=lifespan)
    app.state.store, app.state.manager = store, manager

    @app.middleware("http")
    async def size_limit(request, call_next):
        try:
            length = int(request.headers.get("content-length", "0"))
        except ValueError:
            return JSONResponse({"detail": "Content-Length 无效"}, status_code=400)
        if length > MAX_BYTES:
            return JSONResponse({"detail": "请求过大"}, status_code=413)
        return await call_next(request)

    async def body(request, allowed):
        raw = await request.body()
        if len(raw) > MAX_BYTES:
            fail("请求过大", 413)
        try:
            value = json.loads(raw or b"{}")
        except ValueError:
            fail("JSON 无效")
        if not isinstance(value, dict) or set(value)-set(allowed):
            fail("未知字段")
        return value

    @app.get("/health")
    def health():
        return {"ok": True, "protocol_version": "1.0", "workers": 1}

    @app.post("/auth/{operation}")
    async def auth(operation: str, request: Request):
        rate(("auth", request.client.host), 20)
        data = await body(request, {"display_name", "password", "invite"})
        if operation in ("refresh", "logout"):
            uid = user(request)
            with store.db() as c:
                c.execute("DELETE FROM sessions WHERE token=?", (digest(request.headers["authorization"][7:]),))
                token = secrets.token_urlsafe(32)
                if operation == "refresh":
                    c.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token),uid,time.time()+604800))
            ws = manager.sockets.get(uid)
            if ws:
                await ws.close(code=4001)
            return {"ok": True, **({"token":token, "user_id": uid} if operation == "refresh" else {})}
        if operation not in ("register", "login"):
            fail("未知操作", 404)
        name, password = data.get("display_name"), data.get("password")
        if not isinstance(name, str) or not 1 <= len(name) <= 40 or not isinstance(password, str) or not 12 <= len(password) <= 256:
            fail("昵称 1–40 字；密码 12–256 字")
        if operation == "register":
            ph = await run_in_threadpool(password_hash, password)
            with store.db() as c:
                inv = c.execute("SELECT * FROM registrations WHERE code=? AND used=0 AND expires>?", (digest(str(data.get("invite",""))),time.time())).fetchone()
                if not inv or c.execute("SELECT count(*) FROM users").fetchone()[0] >= 2:
                    fail("注册邀请无效或私有服务器已满", 403)
                if c.execute("SELECT 1 FROM users WHERE name=?", (name,)).fetchone():
                    fail("昵称已使用", 409)
                uid = new_id()
                c.execute("INSERT INTO users VALUES(?,?,?,?)", (uid,name,ph,time.time()))
                c.execute("UPDATE registrations SET used=1 WHERE code=?", (inv["code"],))
        else:
            with store.db() as c:
                row = c.execute("SELECT * FROM users WHERE name=?", (name,)).fetchone()
            ph = await run_in_threadpool(password_hash, password, row["password"].split(":")[0] if row else None)
            if not row or not hmac.compare_digest(ph, row["password"]):
                fail("身份或密码错误", 401)
            uid = row["id"]
        token = secrets.token_urlsafe(32)
        with store.db() as c:
            c.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
            c.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token), uid,time.time()+604800))
        return {"token": token, "user_id": uid, "expires_in": 604800}

    @app.get("/pair/status")
    @app.get("/partner/status")
    def status(request: Request):
        return snapshot(user(request))

    @app.post("/pair/{operation}")
    async def pairing(operation: str, request: Request):
        uid = user(request)
        rate(("pair",uid), 10)
        data = await body(request, {"code","request_id"})
        other = None
        with store.db() as c:
            if operation == "create":
                if c.execute("SELECT 1 FROM members WHERE user_id=?", (uid,)).fetchone():
                    fail("请先解除当前绑定", 409)
                c.execute("DELETE FROM pairing_invites WHERE owner=?", (uid,))
                code = secrets.token_urlsafe(9)
                c.execute("INSERT INTO pairing_invites(code,owner,expires) VALUES(?,?,?)", (digest(code),uid,time.time()+600))
                return {"code": code, "expires_in":600}
            if operation == "join":
                row = c.execute("SELECT * FROM pairing_invites WHERE code=? AND used=0 AND expires>?", (digest(str(data.get("code",""))),time.time())).fetchone()
                if not row or row["owner"] == uid:
                    fail("配对码错误、已使用或已过期")
                other = row["owner"]
                if c.execute("SELECT 1 FROM members WHERE user_id IN (?,?)", (uid,other)).fetchone():
                    fail("已有绑定",409)
                rid = new_id()
                c.execute("UPDATE pairing_invites SET used=1 WHERE code=?", (row["code"],))
                c.execute("INSERT INTO pairing_requests VALUES(?,?,?,?,?)", (rid,other,uid,time.time()+600,"pending"))
            elif operation in ("confirm","cancel"):
                row = c.execute("SELECT * FROM pairing_requests WHERE id=? AND status='pending' AND expires>?", (data.get("request_id"),time.time())).fetchone()
                if not row or uid not in (row["owner"],row["applicant"]):
                    fail("申请无效",403)
                if operation == "confirm" and uid != row["owner"]:
                    fail("仅邀请创建者可确认",403)
                other = row["applicant"] if uid == row["owner"] else row["owner"]
                if operation == "confirm":
                    if c.execute("SELECT 1 FROM members WHERE user_id IN (?,?)", (uid,other)).fetchone():
                        fail("已有绑定",409)
                    pid = new_id()
                    c.execute("INSERT INTO pairs VALUES(?,?,1)", (pid,time.time()))
                    c.executemany("INSERT INTO members VALUES(?,?)", [(uid,pid),(other,pid)])
                    c.execute("DELETE FROM pet_states WHERE user_id IN (?,?)", (uid,other))
                c.execute("UPDATE pairing_requests SET status=? WHERE id=?", ("confirmed" if operation=="confirm" else "cancelled",row["id"]))
            elif operation == "unbind":
                p, other = pair(c, uid)
                c.execute("UPDATE pairs SET active=0 WHERE id=?", (p["id"],))
                c.execute("DELETE FROM members WHERE pair_id=?", (p["id"],))
                c.execute("DELETE FROM pet_states WHERE user_id IN (?,?)", (uid,other))
                c.execute("UPDATE shared_sessions SET status='ended' WHERE pair_id=?", (p["id"],))
            else:
                fail("未知操作",404)
        await notify_pair(uid)
        if other:
            await manager.send(other, {"type":"snapshot","payload":snapshot(other)})
        return snapshot(uid)

    @app.post("/preferences")
    async def preferences(request: Request):
        uid = user(request)
        d = await body(request, {"actions","sharing","dnd"})
        if (not isinstance(d.get("actions"),list) or not all(isinstance(x,str) for x in d["actions"]) or set(d["actions"])-ACTIONS
            or not isinstance(d.get("sharing"),list) or not all(isinstance(x,str) for x in d["sharing"]) or set(d["sharing"])-STATE_FIELDS
            or type(d.get("dnd")) is not bool):
            fail("隐私设置非法")
        with store.db() as c:
            c.execute("INSERT OR REPLACE INTO preferences VALUES(?,?)", (uid,json.dumps(d)))
            s = c.execute("SELECT * FROM pet_states WHERE user_id=?", (uid,)).fetchone()
            if s:
                filtered = {k:v for k,v in json.loads(s["data"]).items() if k in d["sharing"]}
                c.execute("UPDATE pet_states SET data=? WHERE user_id=?", (json.dumps(filtered),uid))
        await notify_pair(uid)
        return {"ok":True}

    @app.get("/events/history")
    @app.get("/messages/history")
    def history(request: Request, before: int=2147483647, limit: int=50):
        uid = user(request)
        with store.db() as c:
            p, _ = pair(c,uid)
            message_filter = " AND (kind='message' OR (kind='interaction' AND json_extract(data,'$.action')='letter'))" if request.url.path.startswith("/messages") else ""
            rows = c.execute("SELECT * FROM events WHERE pair_id=? AND seq<?"+message_filter+" ORDER BY seq DESC LIMIT ?", (p["id"],before,min(100,max(1,limit)))).fetchall()
        return {"items":[{**json.loads(x["data"]), "seq":x["seq"],"status":x["status"]} for x in rows]}

    @app.post("/history/clear")
    async def clear_history(request: Request):
        uid = user(request)
        with store.db() as c:
            p, _ = pair(c,uid)
            # Delete only own sent events. Recipient's saved local copy is unaffected.
            c.execute("DELETE FROM gifts WHERE event_id IN (SELECT id FROM events WHERE pair_id=? AND sender=?)", (p["id"],uid))
            c.execute("DELETE FROM events WHERE pair_id=? AND sender=?", (p["id"],uid))
        return {"ok":True}

    @app.get("/shared")
    def shared(request: Request):
        uid = user(request)
        with store.db() as c:
            p,_ = pair(c,uid)
            items = [dict(x) for x in c.execute("SELECT * FROM shared_items WHERE pair_id=?", (p["id"],))]
            diary = [dict(x) for x in c.execute("SELECT date(created,'unixepoch') day,kind,count(*) count FROM events WHERE pair_id=? GROUP BY day,kind", (p["id"],))]
        return {"items":items,"diary":diary}

    @app.post("/shared")
    async def change_shared(request: Request):
        uid = user(request)
        d = await body(request, {"operation","id","kind","text","day"})
        with store.db() as c:
            p,_ = pair(c,uid)
            if d.get("operation") == "create":
                if d.get("kind") not in ("memory","anniversary") or not isinstance(d.get("text"),str) or not 1 <= len(d["text"]) <= 1000:
                    fail("共享内容错误")
                if d.get("kind") == "anniversary":
                    from datetime import date
                    try:
                        date.fromisoformat(d.get("day",""))
                    except ValueError:
                        fail("日期须为 YYYY-MM-DD")
                item_id=new_id()
                c.execute("INSERT INTO shared_items VALUES(?,?,?,?,?,?,0,?)", (item_id,p["id"],d["kind"],d["text"],d.get("day",""),uid,time.time()))
            else:
                row = c.execute("SELECT * FROM shared_items WHERE id=? AND pair_id=?", (d.get("id"),p["id"])).fetchone()
                if not row:
                    fail("内容不存在",404)
                item_id=row["id"]
                if d.get("operation") == "approve" and row["author"] != uid:
                    c.execute("UPDATE shared_items SET approved=1,updated=? WHERE id=?", (time.time(),row["id"]))
                elif d.get("operation") == "delete":
                    c.execute("DELETE FROM shared_items WHERE id=?", (row["id"],))
                elif d.get("operation") == "edit":
                    from datetime import date
                    if not isinstance(d.get("text"),str) or not 1<=len(d["text"])<=1000:
                        fail("内容错误")
                    if row["kind"]=="anniversary":
                        try:
                            date.fromisoformat(d.get("day",""))
                        except ValueError:
                            fail("日期格式错误")
                    c.execute("UPDATE shared_items SET text=?,day=?,author=?,approved=0,updated=? WHERE id=?", (d["text"],d.get("day",row["day"]),uid,time.time(),row["id"]))
                else:
                    fail("操作无效",403)
            c.execute("INSERT INTO shared_audit VALUES(?,?,?,?,?,?)", (new_id(),item_id,p["id"],uid,d["operation"],time.time()))
        return {"ok":True}

    def process(uid, e):
        validate(e)
        rate(("event",uid),60)
        with store.db() as c:
            p, other = pair(c,uid)
            existing = c.execute("SELECT * FROM events WHERE id=?", (e["event_id"],)).fetchone()
            if existing:
                if existing["sender"] != uid or existing["pair_id"] != p["id"]:
                    fail("事件 ID 冲突",409)
                return json.loads(existing["data"]), existing["status"], None
            if c.execute("SELECT 1 FROM event_ids WHERE id=?", (e["event_id"],)).fetchone():
                fail("事件已处理并删除，不可重放",409)
            kind, payload = e["type"], e["payload"]
            pref = prefs(c,other)
            if kind == "ack":
                original = c.execute("SELECT * FROM events WHERE id=? AND pair_id=? AND recipient=?", (payload["event_id"],p["id"],uid)).fetchone()
                if not original:
                    fail("不可确认他人事件",403)
                order = {"QUEUED":0,"DELIVERED":1,"READ":2,"EXECUTED":2,"REJECTED":2,"EXPIRED":2}
                receipt = payload["status"]
                if order[receipt] >= order.get(original["status"],0):
                    c.execute("UPDATE events SET status=? WHERE id=?", (receipt,original["id"]))
                    c.execute("INSERT OR REPLACE INTO event_receipts VALUES(?,?,?,?)", (original["id"],uid,receipt,time.time()))
                    if receipt == "READ":
                        c.execute("UPDATE gifts SET opened=1 WHERE event_id=?", (original["id"],))
                return e,"QUEUED",{"type":"receipt","event_id":original["id"],"status":receipt,"recipient":original["sender"]}
            if kind == "interaction":
                if e["action"] not in pref["actions"] or pref["dnd"]:
                    fail("对方关闭此互动或处于免打扰",403)
                last = c.execute("SELECT created FROM events WHERE sender=? AND kind='interaction' ORDER BY seq DESC LIMIT 1", (uid,)).fetchone()
                if last and time.time()-last[0] < 2:
                    fail("互动冷却中",429)
                if e["action"] == "feed" and c.execute("SELECT count(*) FROM events WHERE sender=? AND kind='interaction' AND created>?", (uid,time.time()-86400)).fetchone()[0] >= 30:
                    fail("今日互动上限",429)
            queued = c.execute("SELECT count(*) FROM events WHERE recipient=? AND status='QUEUED'", (other,)).fetchone()[0]
            if queued >= 1000:
                fail("离线队列已满",429)
            if kind == "pet_status":
                st = {k:v for k,v in payload["state"].items() if k in prefs(c,uid)["sharing"]}
                old = c.execute("SELECT revision FROM pet_states WHERE user_id=?", (uid,)).fetchone()
                if old and old[0] >= payload["revision"]:
                    fail("旧状态版本",409)
                c.execute("INSERT OR REPLACE INTO pet_states VALUES(?,?,?)", (uid,payload["revision"],json.dumps(st)))
                e = {**e,"payload":{**payload,"state":st}}
            if kind == "gift":
                c.execute("INSERT INTO gifts VALUES(?,?,?,0)", (e["event_id"],other,payload["gift_id"]))
            if kind in ("visit_request","shared_session_request"):
                if pref["dnd"] or other not in manager.sockets:
                    fail("对方离线或免打扰，无法发起实时邀请",409)
                if c.execute("SELECT 1 FROM shared_sessions WHERE pair_id=? AND kind=? AND status IN ('pending','active','paused') AND deadline>?", (p["id"],kind,time.time())).fetchone():
                    fail("已有进行中的邀请",409)
                sid = e["event_id"]
                duration = payload.get("duration_seconds",300)
                c.execute("INSERT INTO shared_sessions VALUES(?,?,?,?,?,?,?,?,?,0,?)", (sid,p["id"],uid,other,kind,"pending",time.time()+120,duration,duration,payload.get("mode","play")))
            elif kind.startswith(("visit_","shared_session_")):
                s = c.execute("SELECT * FROM shared_sessions WHERE id=? AND pair_id=?", (payload.get("session_id"),p["id"])).fetchone()
                if not s or s["deadline"] <= time.time() or s["status"] == "ended":
                    fail("会话不存在或已结束",409)
                if kind.endswith(("_accept","_reject")):
                    if uid != s["target"] or s["status"] != "pending":
                        fail("仅接收方可以处理待确认邀请",403)
                    status = "active" if kind.endswith("_accept") else "ended"
                    c.execute("UPDATE shared_sessions SET status=?,deadline=?,revision=revision+1 WHERE id=?", (status,time.time()+s["duration"],s["id"]))
                elif kind.endswith("_end"):
                    c.execute("UPDATE shared_sessions SET status='ended',revision=revision+1 WHERE id=?", (s["id"],))
                elif kind.endswith("_update"):
                    # Either participant may pause or leave; only initiator may resume.
                    op = payload["operation"]
                    if payload["revision"] != s["revision"] or (op=="resume" and uid != s["owner"]):
                        fail("版本冲突或无恢复权限",409)
                    if op=="pause" and s["status"]=="active":
                        c.execute("UPDATE shared_sessions SET status='paused',remaining=?,deadline=?,revision=revision+1 WHERE id=?", (max(0,s["deadline"]-time.time()),time.time()+86400,s["id"]))
                    elif op=="resume" and s["status"]=="paused":
                        c.execute("UPDATE shared_sessions SET status='active',deadline=?,revision=revision+1 WHERE id=?", (time.time()+s["remaining"],s["id"]))
                    else:
                        fail("会话状态不匹配",409)
            packet = {**e,"sender_id":uid,"recipient_id":other,"pair_id":p["id"],
                      "sender_name":c.execute("SELECT name FROM users WHERE id=?", (uid,)).fetchone()[0],
                      "server_time":time.time()}
            c.execute("INSERT INTO events(id,pair_id,sender,recipient,kind,data,status,created) VALUES(?,?,?,?,?,?,?,?)",
                      (e["event_id"],p["id"],uid,other,kind,json.dumps(packet,ensure_ascii=False),"QUEUED",time.time()))
            c.execute("INSERT INTO event_ids VALUES(?,?,?)", (e["event_id"],uid,p["id"]))
            return packet,"QUEUED",None

    @app.websocket("/ws")
    async def websocket(ws: WebSocket):
        token = ws.headers.get("authorization","").removeprefix("Bearer ")
        try:
            uid = identity(token)
        except HTTPException:
            await ws.close(code=4001)
            return
        await ws.accept()
        old = manager.sockets.get(uid)
        if old:
            await old.close(code=4009)
        manager.sockets[uid] = ws
        try:
            await notify_pair(uid)
            with store.db() as c:
                # Restrict replay to the CURRENT pair, never a previous partner.
                rows = c.execute("SELECT e.* FROM events e JOIN members m ON e.pair_id=m.pair_id WHERE m.user_id=? AND e.recipient=? AND e.status='QUEUED' ORDER BY seq", (uid,uid)).fetchall()
            for row in rows:
                packet = json.loads(row["data"])
                if packet.get("expires_at") and packet["expires_at"] < time.time():
                    with store.db() as c:
                        c.execute("UPDATE events SET status='EXPIRED' WHERE id=?", (row["id"],))
                    continue
                await manager.send(uid,{"type":"event","payload":packet})
            while manager.sockets.get(uid) is ws:
                raw = await asyncio.wait_for(ws.receive_text(),90)
                identity(token)  # expiry/revocation checked on every frame
                if len(raw.encode()) > MAX_BYTES:
                    await ws.close(code=1009)
                    break
                eid = None
                try:
                    e = json.loads(raw)
                    if e == {"type":"heartbeat"}:
                        await manager.send(uid,{"type":"heartbeat","server_time":time.time()})
                        await notify_pair(uid)
                        continue
                    eid = e.get("event_id") if isinstance(e,dict) else None
                    packet, status, receipt = process(uid,e)
                    await manager.send(uid,{"type":"receipt","event_id":eid,"status":status})
                    if receipt:
                        await manager.send(receipt.pop("recipient"),receipt)
                    elif packet.get("recipient_id"):
                        await manager.send(packet["recipient_id"],{"type":"event","payload":packet})
                    if e.get("type","").startswith(("visit_","shared_session_")):
                        await notify_pair(uid)
                except (ValueError, KeyError, TypeError, HTTPException) as ex:
                    message = ex.detail if isinstance(ex,HTTPException) else "事件格式错误或已过期"
                    await manager.send(uid,{"type":"error","event_id":eid,"message":message})
        except (WebSocketDisconnect, asyncio.TimeoutError, RuntimeError, HTTPException):
            pass
        finally:
            if manager.sockets.get(uid) is ws:
                manager.sockets.pop(uid,None)
                await notify_pair(uid)
            try:
                await ws.close()
            except RuntimeError:
                pass

    return app


# Factory use prevents importing tests from creating a production database.
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--issue-invite", action="store_true")
    args = parser.parse_args()
    if args.issue_invite:
        print(Store(os.getenv("LINEDOG_SERVER_DB","server_data/remote.db")).issue_invite())
