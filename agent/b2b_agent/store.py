"""Readings wait here until Bin to Bottle has them, so nothing is lost when the internet drops. About two
million readings fit (weeks for a typical cellar); past that the oldest are dropped first."""
import sqlite3
import threading

MAX_ROWS = 2_000_000


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.execute("pragma journal_mode=wal")
        self.db.execute("pragma synchronous=normal")
        self.db.execute("create table if not exists q (point_id text not null, ts integer not null, value real, primary key (point_id, ts))")
        self.lock = threading.Lock()

    def add(self, rows):
        if not rows:
            return
        with self.lock:
            self.db.executemany("insert or replace into q values (?, ?, ?)", rows)

    def take(self, n=5000):
        with self.lock:
            return self.db.execute("select rowid, point_id, ts, value from q order by ts limit ?", (n,)).fetchall()

    def ack(self, rowids):
        with self.lock:
            self.db.executemany("delete from q where rowid = ?", [(r,) for r in rowids])

    def count(self):
        with self.lock:
            return self.db.execute("select count(*) from q").fetchone()[0]

    def trim(self):
        with self.lock:
            extra = self.db.execute("select count(*) from q").fetchone()[0] - MAX_ROWS
            if extra > 0:
                self.db.execute("delete from q where rowid in (select rowid from q order by ts limit ?)", (extra,))
            return max(0, extra)

    def close(self):
        with self.lock:
            self.db.close()
