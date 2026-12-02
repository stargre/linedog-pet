"""Protocol, authorization, persistence and real WebSocket contract tests."""
import concurrent.futures
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"LineDogPetv2.8.3"))
from fastapi.testclient import TestClient
from server.main import create_app
from smartpet.remote.protocol import event,validate,server_url,STATE_FIELDS
from smartpet.remote.storage import RemoteStore


def until(ws, kind, limit=20):
    for _ in range(limit):
        value=ws.receive_json()
        if value["type"]==kind:
            return value
    raise AssertionError("Expected packet "+kind)


class RemoteTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.app=create_app(Path(self.tmp.name)/"remote.db")
        self.client=TestClient(self.app)
        self.client.__enter__()
        self.a=self.register("甲")
        self.b=self.register("乙")

    def tearDown(self):
        self.client.__exit__(None,None,None)
        self.tmp.cleanup()

    def register(self,name):
        invitation=self.app.state.store.issue_invite()
        response=self.client.post("/auth/register",json={"display_name":name,"password":"test-password-12345","invite":invitation})
        self.assertEqual(response.status_code,200)
        return response.json()

    def headers(self,who):
        return {"Authorization":"Bearer "+who["token"]}

    def post(self,who,path,body=None):
        return self.client.post(path,headers=self.headers(who),json=body or {})

    def get(self,who,path):
        return self.client.get(path,headers=self.headers(who))

    def bind(self):
        code=self.post(self.a,"/pair/create").json()["code"]
        self.assertEqual(self.post(self.b,"/pair/join",{"code":code}).status_code,200)
        rid=self.get(self.a,"/pair/status").json()["requests"][0]["id"]
        self.assertEqual(self.post(self.a,"/pair/confirm",{"request_id":rid}).status_code,200)
        return self.get(self.a,"/pair/status").json()["pair"]["id"]

    def test_auth(self):
        self.assertEqual(self.client.get("/pair/status").status_code,401)
        self.assertEqual(self.client.get("/pair/status",headers={"Authorization":"Bearer forged"}).status_code,401)
        login=self.client.post("/auth/login",json={"display_name":"甲","password":"wrong-password-123"})
        self.assertEqual(login.status_code,401)
        self.assertEqual(self.client.post("/auth/register",json={"display_name":"丙","password":"test-password-12345","invite":self.app.state.store.issue_invite()}).status_code,403)
        rotated=self.post(self.a,"/auth/refresh").json()
        self.assertIn("token",rotated)
        self.assertEqual(self.get(self.a,"/pair/status").status_code,401)
        self.assertEqual(self.post(rotated,"/auth/logout").status_code,200)
        self.assertEqual(self.get(rotated,"/pair/status").status_code,401)

    def test_expired_auth(self):
        with self.app.state.store.db() as c:
            c.execute("UPDATE sessions SET expires=0")
        self.assertEqual(self.get(self.a,"/pair/status").status_code,401)

    def test_pair_expiry_reuse_and_confirmation(self):
        self.assertEqual(self.post(self.b,"/pair/join",{"code":"wrong"}).status_code,400)
        code=self.post(self.a,"/pair/create").json()["code"]
        with self.app.state.store.db() as c:
            c.execute("UPDATE pairing_invites SET expires=0")
        self.assertEqual(self.post(self.b,"/pair/join",{"code":code}).status_code,400)
        code=self.post(self.a,"/pair/create").json()["code"]
        self.post(self.b,"/pair/join",{"code":code})
        rid=self.get(self.a,"/pair/status").json()["requests"][0]["id"]
        self.assertIsNone(self.get(self.b,"/pair/status").json()["pair"])
        self.assertEqual(self.post(self.b,"/pair/confirm",{"request_id":rid}).status_code,403)
        self.assertEqual(self.post(self.b,"/pair/join",{"code":code}).status_code,400)
        self.assertEqual(self.post(self.b,"/pair/cancel",{"request_id":rid}).status_code,200)

    def test_concurrent_pair_and_unbind(self):
        code=self.post(self.a,"/pair/create").json()["code"]
        self.post(self.b,"/pair/join",{"code":code})
        rid=self.get(self.a,"/pair/status").json()["requests"][0]["id"]
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda _: self.post(self.a,"/pair/confirm",{"request_id":rid}).status_code,range(2)))
        self.assertEqual(results.count(200),1)
        self.post(self.a,"/pair/unbind")
        self.assertIsNone(self.get(self.b,"/pair/status").json()["pair"])

    def test_message_offline_receipts_dedup_and_restart(self):
        pid=self.bind()
        e=event("message",{"text":"今天辛苦了 🐕 <script>保持原文</script>"})
        with self.client.websocket_connect("/ws",headers=self.headers(self.a)) as a:
            until(a,"snapshot")
            a.send_json(e)
            self.assertEqual(until(a,"receipt")["status"],"QUEUED")
            a.send_json(e)
            until(a,"receipt")
            with self.client.websocket_connect("/ws",headers=self.headers(self.b)) as b:
                until(b,"snapshot")
                received=until(b,"event")["payload"]
                self.assertEqual(received["payload"],e["payload"])
                b.send_json(event("ack",{"event_id":e["event_id"],"status":"DELIVERED"}))
                until(b,"receipt")
                self.assertEqual(until(a,"receipt")["status"],"DELIVERED")
                b.send_json(event("ack",{"event_id":e["event_id"],"status":"READ"}))
                until(b,"receipt")
                self.assertEqual(until(a,"receipt")["status"],"READ")
        rows=self.get(self.a,"/events/history").json()["items"]
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["status"],"READ")
        with TestClient(create_app(Path(self.tmp.name)/"remote.db")) as restarted:
            self.assertEqual(restarted.get("/pair/status",headers=self.headers(self.a)).json()["pair"]["id"],pid)
            self.assertEqual(len(restarted.get("/messages/history",headers=self.headers(self.a)).json()["items"]),1)

    def test_forgery_illegal_action_and_unbound_send(self):
        self.bind()
        with self.client.websocket_connect("/ws",headers=self.headers(self.a)) as a:
            until(a,"snapshot")
            for e in ({**event("message",{"text":"hello"}),"sender_id":self.b["user_id"]},
                      {**event("message",{"text":"hello"}),"pair_id":"forged"},
                      event("interaction",{},action="os.system"),
                      event("message",{"text":"x"*2001}),
                      event("message",{"text":"x","command":"rm"}),
                      event("ack",{"event_id":event("message")["event_id"],"status":"READ"})):
                a.send_json(e)
                self.assertEqual(until(a,"error")["type"],"error")
            self.post(self.a,"/pair/unbind")
            a.send_json(event("message",{"text":"after unbind"}))
            until(a,"error")
        self.assertEqual(self.get(self.b,"/events/history").status_code,409)

    def test_permission_dnd_and_state_revocation(self):
        self.bind()
        self.post(self.b,"/preferences",{"actions":["pet"],"sharing":[],"dnd":False})
        with self.client.websocket_connect("/ws",headers=self.headers(self.a)) as a:
            until(a,"snapshot")
            a.send_json(event("interaction",{},action="kiss"))
            until(a,"error")
            self.post(self.b,"/preferences",{"actions":["pet"],"sharing":[],"dnd":True})
            a.send_json(event("interaction",{},action="pet"))
            until(a,"error")
            self.post(self.a,"/preferences",{"actions":[],"sharing":["mood"],"dnd":False})
            a.send_json(event("pet_status",{"revision":2,"state":{"mood":80,"pet_name":"secret"}}))
            until(a,"receipt")
            state=self.get(self.b,"/partner/status").json()["partner"]["state"]
            self.assertEqual(state,{"mood":80})
            a.send_json(event("pet_status",{"revision":1,"state":{"mood":10}}))
            until(a,"error")
            self.post(self.a,"/preferences",{"actions":[],"sharing":[],"dnd":False})
            self.assertEqual(self.get(self.b,"/partner/status").json()["partner"]["state"],{})

    def test_gifts_and_shared_data(self):
        self.bind()
        e=event("gift",{"gift_id":"flower","text":"加油"})
        with self.client.websocket_connect("/ws",headers=self.headers(self.a)) as a:
            until(a,"snapshot")
            a.send_json(e)
            until(a,"receipt")
            a.send_json(e)
            until(a,"receipt")
        with self.app.state.store.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM gifts").fetchone()[0],1)
        self.assertEqual(self.post(self.a,"/shared",{"operation":"create","kind":"memory","text":"共同经历"}).status_code,200)
        item=self.get(self.b,"/shared").json()["items"][0]
        self.assertEqual(self.post(self.a,"/shared",{"operation":"approve","id":item["id"]}).status_code,403)
        self.assertEqual(self.post(self.b,"/shared",{"operation":"approve","id":item["id"]}).status_code,200)
        self.assertEqual(self.get(self.a,"/shared").json()["items"][0]["approved"],1)

    def test_visiting_focus_invites_and_expiry(self):
        self.bind()
        with self.client.websocket_connect("/ws",headers=self.headers(self.a)) as a:
            until(a,"snapshot")
            with self.client.websocket_connect("/ws",headers=self.headers(self.b)) as b:
                until(b,"snapshot")
                for kind in ("visit","shared_session"):
                    req=event(kind+"_request",{"duration_seconds":2,**({"mode":"study"} if kind=="shared_session" else {})})
                    a.send_json(req)
                    until(a,"receipt")
                    received=until(b,"event")["payload"]
                    b.send_json(event(kind+"_accept",{"session_id":received["event_id"]}))
                    until(b,"receipt")
                    s=self.get(self.a,"/pair/status").json()["sessions"][0]
                    self.assertEqual(s["status"],"active")
                    if kind=="shared_session":
                        b.send_json(event("shared_session_update",{"session_id":s["id"],"operation":"pause","revision":s["revision"]}))
                        until(b,"receipt")
                        s=self.get(self.a,"/pair/status").json()["sessions"][0]
                        b.send_json(event("shared_session_update",{"session_id":s["id"],"operation":"resume","revision":s["revision"]}))
                        until(b,"error")
                    b.send_json(event(kind+"_end",{"session_id":s["id"]}))
                    until(b,"receipt")
        self.assertEqual(self.get(self.a,"/pair/status").json()["sessions"],[])

    def test_rate_limit(self):
        self.bind()
        with self.client.websocket_connect("/ws",headers=self.headers(self.a)) as a:
            until(a,"snapshot")
            for i in range(61):
                a.send_json(event("message",{"text":str(i)}))
                result=until(a,"receipt" if i<60 else "error")
            self.assertIn("频繁",result["message"])

    def test_malformed_preferences_and_shared_audit(self):
        self.bind()
        for data in ({"actions":[[]],"sharing":[],"dnd":False},
                     {"actions":[],"sharing":[{}],"dnd":False}):
            self.assertEqual(self.post(self.a,"/preferences",data).status_code,400)
        self.post(self.a,"/shared",{"operation":"create","kind":"anniversary","text":"初次见面","day":"2026-11-27"})
        item=self.get(self.b,"/shared").json()["items"][0]
        self.post(self.b,"/shared",{"operation":"approve","id":item["id"]})
        self.post(self.a,"/shared",{"operation":"edit","id":item["id"],"text":"修改后的纪念日","day":"2026-11-28"})
        self.assertFalse(self.get(self.b,"/shared").json()["items"][0]["approved"])
        with self.app.state.store.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM shared_audit").fetchone()[0],3)

    def test_deleted_content_cannot_replay_and_message_filter(self):
        self.bind()
        e=event("message",{"text":"删除正文"})
        with self.client.websocket_connect("/ws",headers=self.headers(self.a)) as a:
            until(a,"snapshot")
            a.send_json(e)
            until(a,"receipt")
            a.send_json(event("gift",{"gift_id":"heart"}))
            until(a,"receipt")
            self.assertEqual(len(self.get(self.a,"/messages/history").json()["items"]),1)
            self.post(self.a,"/history/clear")
            a.send_json(e)
            until(a,"error")
        self.assertEqual(self.get(self.a,"/events/history").json()["items"],[])

    def test_local_storage_idempotency_and_namespaces(self):
        s=RemoteStore(Path(self.tmp.name)/"client.db")
        e={**event("interaction",{},action="feed"),"pair_id":"p"}
        s.namespace="a"
        self.assertTrue(s.add(e,"in","DELIVERED"))
        self.assertFalse(s.add(e,"in","DELIVERED"))
        self.assertTrue(s.processed(e["event_id"]))
        self.assertFalse(s.processed(e["event_id"]))
        s.namespace="b"
        self.assertEqual(s.history("p"),[])
        s.close()


class ProtocolTests(unittest.TestCase):
    def test_tls_boundary(self):
        self.assertEqual(server_url("https://example.org/"),"https://example.org")
        for url in ("http://example.org","http://127.0.0.1","https://x/?token=secret","https://user:pass@x"):
            with self.assertRaises(ValueError):
                server_url(url)
        self.assertEqual(server_url("http://127.0.0.1",True),"http://127.0.0.1")

    def test_expires_unknown_and_private_fields(self):
        e=event("interaction",{},action="feed")
        e["expires_at"]=time.time()-1
        for bad in (e,event("python",{"code":"1"}),event("pet_status",{"revision":1,"state":{"clipboard":"private"}})):
            with self.assertRaises(ValueError):
                validate(bad)


if __name__=="__main__":
    unittest.main(verbosity=2)
