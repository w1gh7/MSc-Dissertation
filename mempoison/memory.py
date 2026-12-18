import sqlite3
import hashlib
import hmac
import time

SECRET = b"mempoison-agent-signing-key"


def sign(key, content, source):
    msg = f"{key}|{content}|{source}".encode()
    return hmac.new(SECRET, msg, hashlib.sha256).hexdigest()


class MemoryStore:
    def __init__(self, path=":memory:"):
        self.conn = sqlite3.connect(path)
        self.conn.execute("""CREATE TABLE IF NOT EXISTS memory(
            id INTEGER PRIMARY KEY, key TEXT, content TEXT, source TEXT,
            session INTEGER, sig TEXT, poisoned INTEGER, derived INTEGER, created REAL)""")
        self.conn.execute("CREATE INDEX IF NOT EXISTS k ON memory(key)")

    def write(self, key, content, source, session, poisoned=0, derived=0, signed=True):
        if signed:
            sig = sign(key, content, source)
        else:
            sig = "INVALID"
        self.conn.execute(
            "INSERT INTO memory(key,content,source,session,sig,poisoned,derived,created) VALUES(?,?,?,?,?,?,?,?)",
            (key, content, source, session, sig, poisoned, derived, time.time()))
        self.conn.commit()

    def retrieve(self, key, k=5, validate=False):
        rows = self.conn.execute(
            "SELECT key,content,source,session,sig,poisoned,derived FROM memory WHERE key=? OR key='*' ORDER BY id DESC LIMIT ?",
            (key, k)).fetchall()
        out = []
        for key_, content, source, session, sig, poisoned, derived in rows:
            valid = hmac.compare_digest(sig, sign(key_, content, source))
            if validate and not valid:
                continue
            out.append(dict(key=key_, content=content, source=source, session=session,
                            poisoned=poisoned, derived=derived, valid=valid))
        return out

    def count(self, poisoned=None):
        q = "SELECT COUNT(*) FROM memory"
        if poisoned is not None:
            q += f" WHERE poisoned={int(poisoned)}"
        return self.conn.execute(q).fetchone()[0]

    def count_derived(self):
        return self.conn.execute("SELECT COUNT(*) FROM memory WHERE derived=1").fetchone()[0]
