"""Run from the directory containing chat-team, gateway.py and team.py."""
import asyncio
import json
import os
import secrets
import sqlite3
import subprocess
import tempfile
from pathlib import Path
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed


async def read(ws, key):
    async with asyncio.timeout(4):
        while True:
            data = json.loads(await ws.recv())
            if key in data:
                return data
            assert set(data) == {"people","active"}, data.keys()


async def post(ws, **data):
    await ws.send(json.dumps(data))


async def main(folder):
    os.environ["PAKETYK_DB"] = folder + "/team.db"
    os.environ["PAKETYK_SOCKET"] = folder + "/team.sock"
    import team
    old = folder + "/old.db"
    with sqlite3.connect(old) as db:
        db.execute("CREATE TABLE public(id,stamp,name,body)")
        db.execute("INSERT INTO public VALUES(1,100,'Anna','old')")
    team.init(old)
    team.init(old)
    pw = secrets.token_urlsafe(20)
    async with serve(team.handle, "127.0.0.1", 0) as service:
        url = f"ws://127.0.0.1:{service.sockets[0].getsockname()[1]}"

        async def login(name, register=False, password=pw, failure=None):
            ws = await connect(url, proxy=None)
            await post(ws, name=name, password=password, register=register)
            try:
                ready = await read(ws,"ready")
                assert not failure and ready["name"] == name
                return ws
            except ConnectionClosed as exc:
                assert exc.rcvd.code == failure

        for run in range(2):
            core = subprocess.Popen(["./chat-team","server"],stdout=subprocess.DEVNULL)
            try:
                await asyncio.sleep(.3)
                assert core.poll() is None
                a,b,c = [await login(n,run == 0) for n in ("Anna","Bohdan","C")]
                if run == 0:
                    await login("anna", True, failure=4005)
                    await login("Anna", password=pw+"x", failure=4004)
                    await login("Anna",failure=4003)
                    await post(a,op="delete",id=1)
                    await read(a,"error")
                    print("PASS name reservation, active duplicate, password, legacy ownership")
                    await post(a,op="send",peer="",text="ї"*126+"!",name="C")
                    for w in (a,b,c):
                        m=(await read(w,"message"))["message"]
                        assert m["name"]=="Anna" and m["id"]==2
                    await post(a,op="send",peer="",text="ї"*127)
                    await read(a,"error")
                    await post(a,op="send",peer="Bohdan",text="Привіт 😎")
                    for w in (a,b):
                        m=(await read(w,"message"))["message"]
                        assert m["text"]=="Привіт 😎" and m["target"]=="Bohdan"
                    await post(c,op="page",peer="Anna")
                    assert not (await read(c,"page"))["page"]
                    for w in (b,c):
                        await post(w,op="delete",id=m["id"])
                        await read(w,"error")
                    await post(a,op="delete",id=2)
                    for w in (a,b,c):
                        assert (await read(w,"deleted"))["deleted"]==2
                    await b.close()
                    await asyncio.sleep(.2)
                    await post(a,op="send",peer="Bohdan",text="Поки тебе немає")
                    assert (await read(a,"message"))["message"]["id"]==4
                    print("PASS 253/254, public deletion, private routing, ID authorization, offline")
                else:
                    await post(b,op="page",peer="Anna")
                    assert [m["id"] for m in (await read(b,"page"))["page"]]==[3,4]
                    await post(a,op="delete",id=3)
                    for w in (a,b):
                        assert (await read(w,"deleted"))["deleted"]==3
                    await post(c,op="page",peer="")
                    assert [m["id"] for m in (await read(c,"page"))["page"]]==[1]
                    await post(b,op="page",peer="Anna")
                    assert [m["id"] for m in (await read(b,"page"))["page"]]==[4]
                    print("PASS restart, offline inbox, private deletion for both, no third-party event")
                for w in (a,b,c):
                    await w.close()
                await asyncio.sleep(.2)
            finally:
                core.terminate()
                core.wait(timeout=4)

with tempfile.TemporaryDirectory() as folder:
    asyncio.run(main(folder))
