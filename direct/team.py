"""Authenticated WebSocket gateway. The C service commits messages before echoing them."""
import asyncio
import json
import os
import sqlite3
import sys
import time
from collections import defaultdict, deque
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed
from gateway import valid, packet, atom, read_frame

DB = os.environ["PAKETYK_DB"]
SOCKET = os.environ["PAKETYK_SOCKET"]
hasher = PasswordHasher(memory_cost=19456, time_cost=2, parallelism=1)
hash_slot = asyncio.Semaphore(1)
sessions = {}
attempts = defaultdict(deque)
MAX_ID = 2**63 - 1


def database():
    db = sqlite3.connect(DB, isolation_level=None, timeout=1.5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA secure_delete=ON")
    return db


def init(old=None):
    db = database()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS accounts(
            name TEXT PRIMARY KEY COLLATE NOCASE, password_hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS messages(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stamp INTEGER NOT NULL DEFAULT(unixepoch()),
            author TEXT REFERENCES accounts(name),
            recipient TEXT REFERENCES accounts(name),
            legacy TEXT, body TEXT NOT NULL,
            CHECK ((author IS NOT NULL AND legacy IS NULL) OR
                   (author IS NULL AND legacy IS NOT NULL AND recipient IS NULL)));
        CREATE INDEX IF NOT EXISTS inbox ON messages(recipient,id);
        CREATE INDEX IF NOT EXISTS sent ON messages(author,recipient,id);
        CREATE TABLE IF NOT EXISTS migrations(source TEXT PRIMARY KEY);
    """)
    if old and not db.execute("SELECT 1 FROM migrations").fetchone():
        if not Path(old).is_file():
            raise FileNotFoundError(old)
        db.execute("ATTACH DATABASE ? AS old", (old,))
        db.executescript("""
            BEGIN IMMEDIATE;
            INSERT INTO messages(stamp,legacy,body)
              SELECT stamp,name,body FROM old.public ORDER BY id;
            INSERT INTO migrations VALUES('v02');
            COMMIT;
        """)
    db.close()


def rows(db, name, peer, boundary, forward=False):
    if forward:
        clause = "(recipient IS NULL OR author=? OR recipient=?) AND id>? ORDER BY id"
        args = (name, name, boundary)
    elif peer:
        clause = """((author=? AND recipient=?) OR (author=? AND recipient=?))
                    AND id<? ORDER BY id DESC"""
        args = (name, peer, peer, name, boundary)
    else:
        clause = "recipient IS NULL AND id<? ORDER BY id DESC"
        args = (boundary,)
    batch = db.execute("""SELECT id,stamp,coalesce(author,legacy) AS name,
                         coalesce(recipient,'') AS target, body AS text,
                         legacy IS NOT NULL AS legacy FROM messages WHERE """ +
                       clause + " LIMIT 51", args).fetchall()
    result = [dict(r) for r in batch[:50]]
    return (result if forward else result[::-1]), len(batch) > 50


def allowed(key, count, seconds):
    if len(attempts) > 512:
        for old in list(attempts):
            if not attempts[old] or attempts[old][-1] < time.monotonic()-3600:
                del attempts[old]
    q = attempts[key]
    now = time.monotonic()
    while q and q[0] < now - seconds:
        q.popleft()
    if len(q) >= count:
        return False
    q.append(now)
    return True


async def authenticate(db, request, ip):
    name, password = request.get("name"), request.get("password")
    if not valid(name) or name.upper() == "SERVER" or not isinstance(password, str):
        raise ValueError
    if not 10 <= len(password) <= 128 or not password.strip():
        raise ValueError
    if not allowed(ip, 24, 60):
        raise PermissionError
    async with hash_slot:
        row = db.execute("SELECT * FROM accounts WHERE name=?", (name,)).fetchone()
        if request.get("register") is True:
            if row:
                raise FileExistsError
            if not allowed("register:"+ip, 8, 3600):
                raise PermissionError
            digest = await asyncio.to_thread(hasher.hash, password)
            db.execute("INSERT INTO accounts VALUES(?,?)", (name, digest))
            return name
        if not row:
            raise VerifyMismatchError
        await asyncio.to_thread(hasher.verify, row["password_hash"], password)
        return row["name"]


async def send(ws, **payload):
    await ws.send(json.dumps(payload, ensure_ascii=False))


async def notify(names, **payload):
    recipients = [ws for user, ws in list(sessions.items()) if not names or user in names]
    await asyncio.gather(*(send(ws, **payload) for ws in recipients), return_exceptions=True)


def recent_peers(db, name):
    return [row[0] for row in db.execute("""
        SELECT CASE WHEN author=? THEN recipient ELSE author END AS peer
        FROM messages WHERE recipient IS NOT NULL AND (author=? OR recipient=?)
        GROUP BY peer ORDER BY max(id) DESC""", (name, name, name))]


def people(db):
    return [r[0] for r in db.execute("SELECT name FROM accounts ORDER BY name")]


async def stream(ws, reader, db, name, cursor):
    while True:
        await read_frame(reader)
        while True:
            batch, more = rows(db, name, None, cursor, True)
            for msg in batch:
                cursor = msg["id"]
                await send(ws, message=msg)
            if not more:
                break


async def commands(ws, db, name, writer):
    async for raw in ws:
        try:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError
            op = data.get("op")
            if op == "delete":
                mid = data["id"]
                if type(mid) is not int or not 0 < mid < MAX_ID:
                    raise ValueError
                row = db.execute("DELETE FROM messages WHERE id=? AND author=? RETURNING recipient",
                                 (mid, name)).fetchone()
                if row is None:
                    await send(ws, error="Можна видалити лише своє повідомлення.")
                    continue
                await notify({name, row[0]} if row[0] else None, deleted=mid)
                continue
            peer = data.get("peer", "")
            if peer != "":
                if not valid(peer) or peer == name or not db.execute(
                        "SELECT 1 FROM accounts WHERE name=? COLLATE BINARY", (peer,)).fetchone():
                    raise ValueError
            if op == "page":
                before = data.get("before", MAX_ID)
                if type(before) is not int or not 0 < before <= MAX_ID:
                    raise ValueError
                batch, more = rows(db, name, peer, before)
                await send(ws, page=batch, peer=peer, more=more, older="before" in data)
            elif op == "send" and "peer" in data:
                writer.write(packet(name, data["text"], peer))
                await writer.drain()
            else:
                raise ValueError
        except (TypeError, ValueError, KeyError, RecursionError):
            await send(ws, error="Перевірте адресата та текст до 253 байтів.")


async def handle(ws):
    db = database()
    writer = name = None
    tasks = []
    try:
        try:
            req = json.loads(await asyncio.wait_for(ws.recv(), 12))
            if not isinstance(req, dict):
                raise ValueError
            ip = ws.request.headers.get("X-Real-IP") or ws.remote_address[0]
            name = await authenticate(db, req, ip)
            req.clear()
        except VerifyMismatchError:
            return await ws.close(4004, "credentials")
        except FileExistsError:
            return await ws.close(4005, "registered")
        except PermissionError:
            return await ws.close(4006, "retry later")
        except (ValueError, TypeError, RecursionError):
            return await ws.close(4001, "update client")
        if name in sessions:
            return await ws.close(4003, "active")
        sessions[name] = ws
        reader, writer = await asyncio.open_unix_connection(SOCKET)
        registration = atom(0, name) + bytes([5, 2, 10])
        writer.write(registration)
        await writer.drain()
        ack = await asyncio.wait_for(reader.readexactly(len(registration)), 4)
        if ack != registration:
            raise ValueError
        cursor = db.execute("SELECT coalesce(max(id),0) FROM messages").fetchone()[0]
        await send(ws, ready=True, name=name, people=people(db), recent=recent_peers(db,name))
        await notify(None, people=people(db), active=list(sessions))
        tasks = [asyncio.create_task(stream(ws, reader, db, name, cursor)),
                 asyncio.create_task(commands(ws, db, name, writer))]
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in done:
            t.result()
    except (ConnectionClosed, OSError, EOFError, ValueError, KeyError, sqlite3.Error):
        if ws.close_code is None:
            await ws.close(4002, "unavailable")
    finally:
        for t in tasks:
            t.cancel()
        if writer:
            writer.close()
        db.close()
        await asyncio.gather(*tasks, return_exceptions=True)
        if sessions.get(name) is ws:
            del sessions[name]
            await notify(None, people=people_from_disk(), active=list(sessions))


def people_from_disk():
    db = database()
    try:
        return people(db)
    finally:
        db.close()


async def main():
    init()
    async with serve(handle, "127.0.0.1", int(os.getenv("PAKETYK_PORT", "8765")),
                     origins=["null", None], compression=None, max_size=4096,
                     ping_interval=15, ping_timeout=10):
        await asyncio.Future()


if __name__ == "__main__":
    if "--init" in sys.argv:
        init(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        asyncio.run(main())

