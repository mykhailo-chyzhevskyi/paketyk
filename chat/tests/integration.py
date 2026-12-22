"""Compact TCP integration tests for the C chat server and client."""
import json, pathlib, socket, subprocess, time

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOST, PORT = "127.0.0.1", 4242


def frame(name, text=None, to=None, ip=None, dm=False, reg=False):
    if reg:
        v = name.encode()
        return bytes([0, len(v) + 2]) + v + b"\x05\x02\x0a"
    atoms = [(0, name)] + ([(2 if dm else 1, text)] if text is not None else [])
    atoms += ([(3, to)] if to else []) + ([(4, ip)] if ip else [])
    return b"".join(bytes([i, len(v.encode()) + 2]) + v.encode() for i, v in atoms) + b"\x0a"


def recv_frame(sock):
    def exact(n):
        buf = b""
        while len(buf) < n:
            chunk = sock.recv(n - len(buf))
            if not chunk:
                raise EOFError("closed")
            buf += chunk
        return buf

    out = {}
    while (ident := exact(1)[0]) != 0x0A:
        out[ident] = exact(exact(1)[0] - 2).decode()
    return out


def connect():
    s = socket.create_connection((HOST, PORT), timeout=2)
    s.settimeout(3)
    return s


def assert_rejected(pkt, pre_reg=None):
    s = connect()
    try:
        s.sendall((frame(pre_reg, reg=True) if pre_reg else b"") + pkt)
        assert s.recv(1) == b""
    except ConnectionResetError:
        pass
    finally:
        s.close()


checks, clients = [], []
passed = lambda msg: (checks.append(msg), print("PASS", msg, flush=True))

log = open(ROOT / "server-test.log", "w", encoding="utf-8")
server = subprocess.Popen([str(ROOT / "chat"), "server"], stdout=log, stderr=subprocess.STDOUT)

try:
    for _ in range(40):
        try:
            a = connect()
            break
        except OSError:
            time.sleep(0.05)
    else:
        raise RuntimeError("server did not start")

    b, c = connect(), connect()
    clients = [a, b, c]
    for s, n in zip(clients, ("Mykhailo", "Kyrylo", "Observer")):
        s.sendall(frame(n, reg=True))
    time.sleep(0.1)

    # 1. Розсилка, UTF-8 і підміна IP
    a.sendall(frame("Mykhailo", "Привіт команді", ip="203.0.113.99"))
    for s in clients:
        assert recv_frame(s) == {0: "Mykhailo", 1: "Привіт команді", 4: HOST}
    passed("broadcast with UTF-8 and peer IP override")

    # 2. Фрагментація по 1 байту, 0x0A у довжині та 2 кадри в одному записі
    for byte in frame("Mykhailo", "length8!"):
        a.sendall(bytes([byte]))
        time.sleep(0.001)
    b.sendall(frame("Kyrylo", "first") + frame("Kyrylo", "second"))
    for s in clients:
        got = [recv_frame(s)[1] for _ in range(3)]
        assert got.count("length8!") == 1
        assert [m for m in got if m != "length8!"] == ["first", "second"]
    passed("TCP framing: fragmentation, 0x0a length, coalesced frames")

    # 3. Максимальна довжина (253 байти)
    a.sendall(frame("Mykhailo", "x" * 253))
    for s in clients:
        assert len(recv_frame(s)[1]) == 253
    passed("maximum 253-byte UTF-8 message")

    # 4. Приватне повідомлення (DM) — тільки відправник і отримувач
    a.sendall(frame("Mykhailo", "secret note", to="Kyrylo", dm=True))
    for s in (a, b):
        assert recv_frame(s) == {0: "Mykhailo", 2: "secret note", 3: "Kyrylo", 4: HOST}
    a.sendall(frame("Mykhailo", "after-dm"))
    assert all(recv_frame(s)[1] == "after-dm" for s in (c, a, b))
    passed("direct message routed only to sender and recipient")

    # 5. DM неіснуючому користувачу
    a.sendall(frame("Mykhailo", "hi?", to="GhostUser", dm=True))
    notice = recv_frame(a)
    assert notice[0] == "SERVER" and "GhostUser" in notice[2]
    passed("DM to unknown user returns SERVER notice")

    # 6. Биті кадри
    for bad in (b"\x00\x01", b"\x09\x02", b"\x00\x03A\x0a", b"\x00\x03A\x02\x04hi\x0a", frame("A", "bad\x1b")):
        assert_rejected(bad)
    passed("malformed frames rejected")

    # 7. Захист сеансу та імен
    for pkt, pre in [
        (frame("Kyrylo", reg=True), None),
        (frame("Anonymous", "no auth"), None),
        (frame("SERVER", reg=True), None),
        (frame("Kyrylo", "forged"), "Probe"),
    ]:
        assert_rejected(pkt, pre_reg=pre)
    passed("session identity rules enforced")

    # 8. Перепідключення та звільнення імені
    c.close()
    clients.remove(c)
    time.sleep(0.1)
    c = connect()
    clients.append(c)
    c.sendall(frame("Observer", reg=True) + frame("Observer", "reconnected"))
    assert all(recv_frame(s)[1] == "reconnected" for s in clients)
    passed("disconnect, name release, and reconnect")

    # 9. Реальні C-клієнти (спільний чат, /dm, /quit)
    cli1, cli2, cli3 = (
        subprocess.Popen([str(ROOT / "chat"), "client", HOST, n],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for n in ("Rostyslav", "KyryloDM", "MykhailoDM")
    )
    time.sleep(0.15)
    cli1.stdin.write("client test\n/dm KyryloDM secret\n")
    cli1.stdin.flush()
    assert all(recv_frame(s)[1] == "client test" for s in clients)
    time.sleep(0.15)
    for p in (cli1, cli2, cli3):
        p.stdin.write("/quit\n")
        p.stdin.flush()
    out1, err1 = cli1.communicate(timeout=3)
    out2, err2 = cli2.communicate(timeout=3)
    out3, err3 = cli3.communicate(timeout=3)
    assert all(p.returncode == 0 for p in (cli1, cli2, cli3)) and not (err1 or err2 or err3)
    assert f"[PM Rostyslav @ {HOST} -> KyryloDM] secret" in out1 and "secret" in out2 and "secret" not in out3
    (ROOT / "client-test.log").write_text(out1, encoding="utf-8")
    passed("real C clients exchange public and /dm messages")

    # 10. Невалідні аргументи запуску
    for args in [("client", "wrong", "User"), ("client", HOST, "bad name")]:
        assert subprocess.run([str(ROOT / "chat"), *args], capture_output=True).returncode != 0
    passed("invalid CLI arguments rejected")

    print(f"RESULT: {len(checks)} checks passed", flush=True)
    (ROOT / "test-results.json").write_text(json.dumps({"passed": checks, "count": len(checks)}, indent=2))
finally:
    for s in clients:
        s.close()
    server.terminate()
    try:
        server.wait(timeout=3)
    except subprocess.TimeoutExpired:
        server.kill()
        server.wait()
    log.close()