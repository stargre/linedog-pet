import contextlib
import hashlib
import os
from pathlib import Path
import secrets
import sqlite3
import time


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Store:
    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.db() as c:
            if c.execute("PRAGMA user_version").fetchone()[0] > 1:
                raise RuntimeError("数据库版本高于当前服务端支持的版本")
            c.executescript("""
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,name TEXT NOT NULL,password TEXT NOT NULL,created REAL);
CREATE TABLE IF NOT EXISTS registrations(code TEXT PRIMARY KEY,expires REAL,used INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),expires REAL);
CREATE TABLE IF NOT EXISTS pairs(id TEXT PRIMARY KEY,created REAL,active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS members(user_id TEXT PRIMARY KEY REFERENCES users(id),pair_id TEXT NOT NULL REFERENCES pairs(id));
CREATE TABLE IF NOT EXISTS pairing_invites(code TEXT PRIMARY KEY,owner TEXT,expires REAL,used INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS pairing_requests(id TEXT PRIMARY KEY,owner TEXT,applicant TEXT,expires REAL,status TEXT);
CREATE TABLE IF NOT EXISTS preferences(user_id TEXT PRIMARY KEY,data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,id TEXT UNIQUE,pair_id TEXT,sender TEXT,recipient TEXT,kind TEXT,data TEXT,status TEXT,created REAL);
CREATE INDEX IF NOT EXISTS event_pair ON events(pair_id,seq);
CREATE INDEX IF NOT EXISTS event_delivery ON events(recipient,status);
CREATE TABLE IF NOT EXISTS event_receipts(event_id TEXT,user_id TEXT,status TEXT,created REAL,PRIMARY KEY(event_id,user_id));
CREATE TABLE IF NOT EXISTS event_ids(id TEXT PRIMARY KEY,sender TEXT,pair_id TEXT);
CREATE TABLE IF NOT EXISTS pet_states(user_id TEXT PRIMARY KEY,revision INTEGER,data TEXT);
CREATE TABLE IF NOT EXISTS gifts(event_id TEXT PRIMARY KEY,recipient TEXT,gift_id TEXT,opened INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS shared_sessions(id TEXT PRIMARY KEY,pair_id TEXT,owner TEXT,target TEXT,kind TEXT,status TEXT,deadline REAL,duration INTEGER,remaining REAL,revision INTEGER DEFAULT 0,mode TEXT);
CREATE TABLE IF NOT EXISTS shared_items(id TEXT PRIMARY KEY,pair_id TEXT,kind TEXT,text TEXT,day TEXT,author TEXT,approved INTEGER DEFAULT 0,updated REAL);
CREATE TABLE IF NOT EXISTS shared_audit(id TEXT PRIMARY KEY,item_id TEXT,pair_id TEXT,actor TEXT,operation TEXT,created REAL);
PRAGMA user_version=1;
""")
        if os.name != "nt":
            os.chmod(self.path, 0o600)

    @contextlib.contextmanager
    def db(self):
        c = sqlite3.connect(self.path, timeout=5)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        try:
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def issue_invite(self):
        code = secrets.token_urlsafe(32)
        with self.db() as c:
            c.execute("INSERT INTO registrations(code,expires) VALUES(?,?)", (digest(code), time.time()+86400))
        return code
