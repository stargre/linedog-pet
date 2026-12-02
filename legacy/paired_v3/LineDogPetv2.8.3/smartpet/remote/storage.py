import json
from pathlib import Path
import sqlite3
import time


class RemoteStore:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.c = sqlite3.connect(path)
        self.c.row_factory = sqlite3.Row
        self.c.executescript("""
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS history(namespace TEXT,id TEXT,pair_id TEXT,direction TEXT,data TEXT,status TEXT,processed INTEGER DEFAULT 0,seen INTEGER DEFAULT 0,created REAL,PRIMARY KEY(namespace,id));
CREATE TABLE IF NOT EXISTS effects(namespace TEXT,id TEXT,PRIMARY KEY(namespace,id));
PRAGMA user_version=1;
""")
        self.namespace = ""

    def add(self, e, direction, status):
        with self.c:
            result = self.c.execute("INSERT OR IGNORE INTO history(namespace,id,pair_id,direction,data,status,created) VALUES(?,?,?,?,?,?,?)",
                (self.namespace,e["event_id"],e.get("pair_id",""),direction,json.dumps(e,ensure_ascii=False),status,time.time()))
        return result.rowcount == 1

    def mark(self, eid, status):
        with self.c:
            row = self.c.execute("SELECT status FROM history WHERE namespace=? AND id=?", (self.namespace,eid)).fetchone()
            order = {"PENDING":0,"FAILED":0,"QUEUED":1,"DELIVERED":2,"READ":3,"EXECUTED":3,"REJECTED":3,"EXPIRED":3}
            if row and (status == "PENDING" or order.get(status,0) >= order.get(row[0],0)):
                self.c.execute("UPDATE history SET status=? WHERE namespace=? AND id=?", (status,self.namespace,eid))

    def processed(self, eid):
        # Claim before effect: a crash may skip an animation but never repeats feeding.
        with self.c:
            return self.c.execute("INSERT OR IGNORE INTO effects VALUES(?,?)", (self.namespace,eid)).rowcount == 1

    def pending(self, pair_id):
        return [json.loads(x[0]) for x in self.c.execute("SELECT data FROM history WHERE namespace=? AND pair_id=? AND direction='out' AND status='PENDING' ORDER BY created", (self.namespace,pair_id))]

    def history(self, pair_id, query="", limit=50, offset=0):
        return [dict(x) for x in self.c.execute("SELECT * FROM history WHERE namespace=? AND pair_id=? AND data LIKE ? ORDER BY created DESC LIMIT ? OFFSET ?", (self.namespace,pair_id,"%"+query+"%",limit,offset))]

    def clear(self, pair_id):
        with self.c:
            self.c.execute("DELETE FROM history WHERE namespace=? AND pair_id=?", (self.namespace,pair_id))

    def close(self):
        self.c.close()
