"""Transactional local business database. Callers never interpolate SQL values."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path


SCHEMA = '''
CREATE TABLE IF NOT EXISTS schema_version(version INTEGER PRIMARY KEY);
INSERT OR IGNORE INTO schema_version VALUES(1);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS migration_records(id TEXT PRIMARY KEY,created_at TEXT NOT NULL,details TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS pet_profiles(pet_id TEXT PRIMARY KEY,character_id TEXT UNIQUE NOT NULL,nickname TEXT NOT NULL,
 total_xp INTEGER NOT NULL DEFAULT 0 CHECK(total_xp>=0),affection INTEGER NOT NULL DEFAULT 0 CHECK(affection BETWEEN 0 AND 100),
 mood REAL NOT NULL,energy REAL NOT NULL,satiety REAL NOT NULL DEFAULT 80,curiosity REAL NOT NULL DEFAULT 80,
 adopted_at TEXT NOT NULL,last_active_at TEXT NOT NULL,total_companion_seconds INTEGER NOT NULL DEFAULT 0,
 home_position TEXT NOT NULL DEFAULT '[12,14]',feeds INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS tasks(task_id TEXT PRIMARY KEY,title TEXT NOT NULL,description TEXT NOT NULL DEFAULT '',category_id TEXT,
 tags TEXT NOT NULL DEFAULT '[]',priority INTEGER NOT NULL DEFAULT 1,status TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,
 due_at TEXT,estimated_minutes INTEGER NOT NULL DEFAULT 25,actual_focus_seconds INTEGER NOT NULL DEFAULT 0,
 completed_at TEXT,parent_task_id TEXT REFERENCES tasks(task_id) ON DELETE SET NULL,notes TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS focus_sessions(session_id TEXT PRIMARY KEY,pet_id TEXT REFERENCES pet_profiles(pet_id),
 task_id TEXT REFERENCES tasks(task_id) ON DELETE SET NULL,scene_id TEXT,tags TEXT NOT NULL DEFAULT '[]',mode TEXT NOT NULL,
 status TEXT NOT NULL,started_at TEXT NOT NULL,completed_at TEXT,effective_seconds REAL NOT NULL DEFAULT 0,
 target_seconds INTEGER NOT NULL,manual INTEGER NOT NULL DEFAULT 0,cycle_id TEXT);
CREATE INDEX IF NOT EXISTS focus_date ON focus_sessions(completed_at,status);
CREATE INDEX IF NOT EXISTS focus_task ON focus_sessions(task_id);
CREATE INDEX IF NOT EXISTS tasks_due ON tasks(due_at,status);
CREATE TABLE IF NOT EXISTS focus_segments(segment_id TEXT PRIMARY KEY,session_id TEXT REFERENCES focus_sessions(session_id),
 recorded_at TEXT NOT NULL,effective_seconds REAL NOT NULL,reason TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS wallets(id INTEGER PRIMARY KEY CHECK(id=1),balance INTEGER NOT NULL CHECK(balance>=0));
INSERT OR IGNORE INTO wallets VALUES(1,0);
CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY,result TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS resource_ledger(transaction_id TEXT PRIMARY KEY,event_id TEXT NOT NULL,transaction_type TEXT NOT NULL,
 resource_type TEXT NOT NULL,amount INTEGER NOT NULL,balance_before INTEGER NOT NULL,balance_after INTEGER NOT NULL,
 source TEXT NOT NULL,source_id TEXT NOT NULL,pet_id TEXT,created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ledger_source ON resource_ledger(source,source_id);
CREATE TABLE IF NOT EXISTS inventory(item_id TEXT PRIMARY KEY,quantity INTEGER NOT NULL CHECK(quantity>=0));
CREATE TABLE IF NOT EXISTS equipped_outfits(pet_id TEXT REFERENCES pet_profiles(pet_id),slot TEXT,item_id TEXT NOT NULL,PRIMARY KEY(pet_id,slot));
CREATE TABLE IF NOT EXISTS furniture_instances(instance_id TEXT PRIMARY KEY,item_id TEXT NOT NULL,map_id TEXT NOT NULL,
 grid_x INTEGER NOT NULL,grid_y INTEGER NOT NULL,rotation INTEGER NOT NULL DEFAULT 0,placed_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS exploration_sessions(exploration_id TEXT PRIMARY KEY,pet_id TEXT NOT NULL,map_id TEXT NOT NULL,
 focus_session_id TEXT UNIQUE REFERENCES focus_sessions(session_id),status TEXT NOT NULL,started_at TEXT NOT NULL,
 required_seconds INTEGER NOT NULL,progress_seconds REAL NOT NULL DEFAULT 0,completed_at TEXT,reward_snapshot TEXT,reward_claimed_at TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS exploration_pet_busy ON exploration_sessions(pet_id) WHERE status IN ('READY','EXPLORING','PAUSED');
CREATE TABLE IF NOT EXISTS collection_records(item_id TEXT PRIMARY KEY,discovered_at TEXT NOT NULL,source_map TEXT,owned_count INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS claims(event_id TEXT PRIMARY KEY,kind TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS cooldowns(key TEXT PRIMARY KEY,available_at TEXT NOT NULL);
'''


class LifeDatabase:
    def __init__(self, path):
        self.path=str(path)
        if self.path!=':memory:':
            Path(path).parent.mkdir(parents=True,exist_ok=True)
        self.con=sqlite3.connect(self.path,timeout=5,isolation_level=None)
        self.con.row_factory=sqlite3.Row
        self.con.execute('PRAGMA foreign_keys=ON')
        self.con.execute('PRAGMA journal_mode=WAL')
        self.con.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        self.con.execute('BEGIN IMMEDIATE')
        try:
            yield self
            self.con.commit()
        except BaseException:
            self.con.rollback()
            raise

    def execute(self, sql, args=()):
        return self.con.execute(sql,args)

    def rows(self, sql, args=()):
        return [dict(r) for r in self.con.execute(sql,args)]

    def one(self, sql, args=()):
        row=self.con.execute(sql,args).fetchone()
        return dict(row) if row else None

    def get(self, key, default=None):
        row=self.one('SELECT value FROM settings WHERE key=?',(key,))
        return json.loads(row['value']) if row else default

    def put(self, key, value):
        self.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(key,json.dumps(value,ensure_ascii=False)))

    def close(self):
        self.con.close()
