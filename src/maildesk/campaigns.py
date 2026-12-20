"""Persistent campaign scheduling and contact progress."""
from __future__ import annotations
import json, sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

class CampaignStore:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("""CREATE TABLE IF NOT EXISTS campaigns (
            id INTEGER PRIMARY KEY, created TEXT NOT NULL, config TEXT NOT NULL,
            contacts TEXT NOT NULL, round INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'active', next_run TEXT NOT NULL)""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS campaign_contacts (
            campaign_id INTEGER NOT NULL, round INTEGER NOT NULL, position INTEGER NOT NULL,
            email TEXT NOT NULL, name TEXT NOT NULL, fields TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending', at TEXT, error TEXT NOT NULL DEFAULT '',
            PRIMARY KEY(campaign_id, round, position))""")
        self.db.commit()

    def close(self): self.db.close()

    def create(self, contacts, config: dict, now=None) -> int:
        now = now or datetime.now(); stamp = now.isoformat(timespec='seconds')
        with self.db:
            cur = self.db.execute("INSERT INTO campaigns(created,config,contacts,next_run) VALUES(?,?,?,?)",
                (stamp, json.dumps(config, ensure_ascii=False), json.dumps([c.__dict__ for c in contacts], ensure_ascii=False), stamp))
            cid = cur.lastrowid
            self._populate(cid, 1, contacts)
        return int(cid)

    def _populate(self, cid, round_no, contacts):
        self.db.executemany("INSERT OR IGNORE INTO campaign_contacts(campaign_id,round,position,email,name,fields) VALUES(?,?,?,?,?,?)",
            [(cid, round_no, i, c['email'], c.get('name',''), json.dumps(c.get('fields',{}), ensure_ascii=False)) for i,c in enumerate(contacts)])

    def pending(self, cid, round_no=1, limit=None):
        q = "SELECT position,email,name,fields FROM campaign_contacts WHERE campaign_id=? AND round=? AND status='pending' ORDER BY position"
        args=[cid,round_no]
        if limit is not None: q += " LIMIT ?"; args.append(max(0,limit))
        return self.db.execute(q,args).fetchall()

    def mark(self, cid, round_no, position, status, error=''):
        with self.db: self.db.execute("UPDATE campaign_contacts SET status=?,at=?,error=? WHERE campaign_id=? AND round=? AND position=?", (status,datetime.now().isoformat(timespec='seconds'),error,cid,round_no,position))

    def sent_count(self, cid, round_no=1):
        return self.db.execute("SELECT COUNT(*) FROM campaign_contacts WHERE campaign_id=? AND round=? AND status='sent'",(cid,round_no)).fetchone()[0]

    def due(self, config, when=None):
        when = when or datetime.now(); d=when.date()
        start=date.fromisoformat(config['start']) if config.get('start') else None
        end=date.fromisoformat(config['end']) if config.get('end') else None
        if start and d < start or end and d > end or when.weekday() not in config.get('weekdays', list(range(7))): return False
        start_t=datetime.strptime(config.get('window_start','00:00'),'%H:%M').time(); end_t=datetime.strptime(config.get('window_end','23:59'),'%H:%M').time()
        return start_t <= when.time() <= end_t if start_t <= end_t else when.time() >= start_t or when.time() <= end_t
