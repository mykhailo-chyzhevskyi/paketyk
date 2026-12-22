"""Binary frame helpers used by the authenticated WebSocket gateway."""
import re

NAME = re.compile(r"[A-Za-z0-9_-]{1,32}")


def valid(name):
    return isinstance(name, str) and NAME.fullmatch(name) and name != "SERVER"


def atom(tag, value):
    payload = value.encode()
    return bytes((tag, len(payload) + 2)) + payload


def packet(name, text, target=""):
    if not isinstance(text, str) or not text.strip() or len(text.encode()) > 253:
        raise ValueError
    if re.search(r"[\x00-\x1f\x7f]", text) or (target != "" and not valid(target)):
        raise ValueError
    body = atom(2, text) + atom(3, target) if target else atom(1, text)
    return atom(0, name) + body + b"\n"


async def read_frame(reader):
    fields = {}
    while True:
        tag = (await reader.readexactly(1))[0]
        if tag == 10:
            return dict(name=fields[0], text=fields.get(1, fields.get(2)),
                        target=fields.get(3, ""))
        size = (await reader.readexactly(1))[0]
        if size < 2 or tag in fields or tag > 4:
            raise ValueError
        fields[tag] = (await reader.readexactly(size - 2)).decode(errors="replace")
