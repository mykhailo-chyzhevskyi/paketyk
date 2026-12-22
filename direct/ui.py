"""Shared Python interface for Android WebView, WebView2 and Firefox."""
from browser import document as doc, html as h, window as win
import json

storage = win.localStorage
icons = {
    "send": "M12 20V4M5 11l7-7 7 7",
    "back": "M20 12H4m7-7-7 7 7 7",
    "logout": "M10 4H4v16h6m-1-8h12m-5-5 5 5-5 5",
    "smile": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M8 14q4 5 8 0M9 9v1m6-1v1",
    "trash": "M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
    "group": "M15 20v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2m10-13a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0m5-3q6 3 0 7m1 3q4 1 4 6",
}


def icon(key, label):
    b = h.BUTTON(type="button", title=label, Class="icon")
    b.attrs["aria-label"] = label
    b.html = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' +
              icons[key] + '"/></svg>')
    return b


def avatar(name):
    if not name:
        node = h.DIV(Class="avatar group")
        node.html = icon("group","").html
        return node
    return h.DIV(name[0].upper(), Class="avatar tone" + str(sum(map(ord,name)) % 6))


def action(label, callback):
    button = h.BUTTON(label, type="button")
    button.bind("click", callback)
    return button


user = h.INPUT(id="name", required=True, maxlength=32, autocapitalize="off", autocomplete="username")
secret = h.INPUT(id="password", type="password", required=True, maxlength=128, autocomplete="current-password")
server = h.INPUT(id="host", required=True, autocapitalize="off")
user.value = storage.getItem("name") or ""
server.value = storage.getItem("host") or "9.205.250.199"
if server.value.startswith("127.0.0.1:18"):
    server.value = "9.205.250.199"
themes = {"graphite": "Графіт", "linen": "Льон", "blue": "Синя"}
selectors = []


def apply_theme(key):
    if key not in themes:
        key = "graphite"
    doc.documentElement.setAttribute("data-theme", key)
    for control in selectors:
        control.value = key


def change_theme(event):
    key = event.target.value
    apply_theme(key)
    storage.setItem("theme", key)


def theme_picker():
    control = h.SELECT(Class="theme", title="Тема оформлення")
    control.attrs["aria-label"] = "Тема оформлення"
    for key, title in themes.items():
        control <= h.OPTION(title, value=key)
    control.bind("change", change_theme)
    selectors.append(control)
    return control


login = h.FORM(id="login")
mark = h.DIV(Class="brand")
mark.html = '<img width="64" height="64" alt="" src="' + doc.querySelector('link[rel=icon]').href + '">' 
login <= mark + h.H1("Пакетик") + theme_picker()
tabs = h.DIV(Class="tabs")
signin = h.BUTTON("Вхід", type="button", Class="chosen")
signup = h.BUTTON("Реєстрація", type="button", id="signup")
tabs <= signin + signup
login <= tabs
login <= h.LABEL("Ім’я користувача" + user)
login <= h.LABEL("Пароль" + secret)
hint = h.SMALL("Вперше тут? Створіть акаунт у вкладці «Реєстрація».")
login <= hint
settings = h.DETAILS(h.SUMMARY("Сервер") + server)
error = h.DIV(id="error", role="alert")
join = h.BUTTON("Увійти", id="join", Class="primary")
login <= settings + error + join
gate = h.DIV(login, id="gate")
doc <= gate

panel = h.ASIDE()
identity = h.DIV()
logout = icon("logout","Вийти з акаунта")
logout.id = "leave"
panel <= h.HEADER(identity + theme_picker() + logout)
apply_theme(storage.getItem("theme"))
search = h.INPUT(placeholder="Пошук людей", type="search", id="search")
people = h.DIV(id="people")
panel <= search + people
back = icon("back","До чатів")
heading = h.DIV(id="heading")
retry = h.BUTTON("Повторити", type="button", id="retry")
room = h.SECTION(id="room")
room <= h.HEADER(back + heading + retry)
timeline = h.DIV(id="timeline")
older = h.BUTTON("Попередні повідомлення", type="button", id="older")
thread = h.DIV(id="thread",role="log")
timeline <= older + thread
notice = h.DIV(id="notice",role="alert")
palette = h.DIV(id="emoji")
smile = icon("smile","Додати емодзі")
field = h.INPUT(id="body", autocomplete="off", enterkeyhint="send", placeholder="Повідомлення")
counter = h.SPAN(id="count")
send = icon("send","Надіслати")
send.type = "submit"
send.id = "send"
compose = h.FORM(smile + field + counter + send, id="compose")
room <= timeline + notice + palette + compose
shell = h.MAIN(panel + room)
doc <= shell
shell.hidden = palette.hidden = retry.hidden = older.hidden = notice.hidden = True
socket = timer = None
online = registering = recovering = loading = more = False
me = peer = url = password = ""
contacts, active, records = [], [], []
unread, recent, drafts = {}, [], {}
attempt = 0


def mode(create):
    global registering
    registering = create
    signup.class_name = "chosen" if create else ""
    signin.class_name = "" if create else "chosen"
    secret.attrs["autocomplete"] = "new-password" if create else "current-password"
    join.text = "Створити акаунт" if create else "Увійти"
    hint.text = ("Ім’я постійне. Латинські літери, цифри, _ і -. Пароль від 10 символів. Збережіть його, відновлення поки немає."
                 if create else "Введіть пароль свого акаунта.")
    error.text = ""


def warn(text=""):
    notice.text = text
    notice.hidden = not text


def count(event=None):
    n = win.TextEncoder.new().encode(field.value).length
    counter.text = f"{n}/253"
    counter.class_name = "over" if n > 253 else ""
    send.disabled = not online or not field.value.strip() or n > 253


def info():
    heading.clear()
    status = "без зв’язку"
    if online:
        status = ("у мережі" if peer in active else "поза мережею") if peer else f"У мережі: {len(active)}"
    heading <= avatar(peer) + h.DIV(h.STRONG(peer or "Спільний чат") + h.SMALL(status,id="status"))
    retry.hidden = online
    identity.querySelector("small").textContent = "@"+me+("" if online else " · без зв’язку")


def directory(event=None):
    people.clear()
    query = search.value.strip().lower()
    for name in [""] + sorted((n for n in contacts if n != me),
                               key=lambda n: recent.index(n) if n in recent else len(recent)):
        label = name or "Спільний чат"
        if query not in label.lower():
            continue
        item = action("", lambda e, n=name: switch(n))
        item.class_name = "person selected" if name == peer else "person"
        detail = "Для всієї команди" if not name else ("у мережі" if name in active else "поза мережею")
        item <= avatar(name) + h.DIV(h.STRONG(label) + h.SMALL(detail))
        if unread.get(name):
            item <= h.SPAN(str(unread[name]),Class="badge")
        people <= item
    if not len(people.children):
        people <= h.P("Нікого не знайдено",Class="empty")


def post(**data):
    if socket is None or socket.readyState != 1 or not online:
        warn("Немає з’єднання")
        return False
    socket.send(json.dumps(data, ensure_ascii=False))
    return True


def switch(name):
    global peer, loading, more
    drafts[peer] = field.value
    peer = name
    field.value = drafts.get(peer, "")
    field.placeholder = "Приватне повідомлення" if peer else "Повідомлення для всіх"
    shell.class_name = "opened"
    palette.hidden = older.hidden = True
    unread[peer] = 0
    records.clear()
    thread.clear()
    loading = more = False
    warn()
    info()
    directory()
    count()
    post(op="page",peer=peer)


def previous(event=None):
    global loading
    if not loading and more and records and online:
        loading = post(op="page",peer=peer,before=records[0]["id"])
        older.disabled = loading


dialog = h.DIALOG()
cancel = h.BUTTON("Скасувати",type="button")
erase = h.BUTTON("Видалити",type="button",Class="danger")
dialog <= h.H3("Видалити повідомлення?") + h.P("Воно зникне для всіх учасників цієї розмови.") + cancel + erase
doc <= dialog
pending = None


def confirm(mid):
    global pending
    pending = mid
    dialog.showModal()


def delete(event):
    dialog.close()
    post(op="delete",id=pending)


def date(m):
    d = win.Date.new(m["stamp"]*1000)
    return (f"{d.getDate():02d}.{d.getMonth()+1:02d}.{d.getFullYear()}",
            f"{d.getHours():02d}:{d.getMinutes():02d}")


def bubble(m, last):
    day, clock = date(m)
    if last != day:
        thread <= h.DIV(day,Class="day")
    own = not m["legacy"] and m["name"] == me
    item = h.ARTICLE(Class="own" if own else "other")
    if not peer and not own:
        author = h.STRONG(m["name"] + (" · архів" if m["legacy"] else ""))
        if not m["legacy"]:
            author.bind("click",lambda e: switch(m["name"]))
        item <= author
    body = h.SPAN()
    body.text = m["text"]
    item <= body
    footer = h.FOOTER(clock)
    if own:
        remove = icon("trash","Видалити для всіх")
        remove.bind("click",lambda e: confirm(m["id"]))
        footer <= remove
    item <= footer
    thread <= item


def redraw(bottom=True):
    thread.clear()
    last = None
    for m in records:
        bubble(m,last)
        last = date(m)[0]
    older.hidden = not more
    older.disabled = loading
    if not records:
        thread <= h.DIV("Почніть розмову з " + peer if peer else "Напишіть перше повідомлення",Class="empty")
    if bottom:
        timeline.scrollTop = timeline.scrollHeight


def receive(event):
    global online, me, contacts, active, more, loading, attempt, recovering, registering
    data = json.loads(event.data)
    if "error" in data:
        warn(data["error"])
        return
    if "people" in data:
        contacts = data["people"]
        active = data.get("active",active)
    if data.get("ready"):
        me = data["name"]
        recent[:] = data.get("recent",[])
        online = True
        recovering = registering = False
        attempt = 0
        join.disabled = False
        secret.value = ""
        user.value = me
        storage.setItem("name",me)
        storage.setItem("host",server.value.strip())
        gate.hidden = True
        shell.hidden = False
        identity.clear()
        identity <= h.STRONG("Пакетик") + h.SMALL("@"+me)
        keep_list = shell.class_name != "opened" and win.innerWidth < 680
        switch(peer)
        if keep_list:
            shell.class_name = ""
        return
    if "people" in data and online:
        directory()
        info()
    if "page" in data and data["peer"] == peer:
        old = timeline.scrollHeight
        y = timeline.scrollTop
        loading = False
        more = data["more"]
        merged = {m["id"]:m for m in records}
        merged.update({m["id"]:m for m in data["page"]})
        records[:] = [merged[k] for k in sorted(merged)]
        redraw(not data["older"])
        if data["older"]:
            timeline.scrollTop = y + timeline.scrollHeight - old
    if "deleted" in data:
        records[:] = [m for m in records if m["id"] != data["deleted"]]
        redraw(False)
    if "message" in data:
        m = data["message"]
        name = m["target"] if m["name"] == me else (m["name"] if m["target"] else "")
        if name:
            if name in recent:
                recent.remove(name)
            recent.insert(0,name)
        if name != peer or (win.innerWidth < 680 and shell.class_name != "opened"):
            unread[name] = unread.get(name,0)+1
        if name == peer and not any(r["id"] == m["id"] for r in records):
            bottom = timeline.scrollHeight-timeline.scrollTop-timeline.clientHeight < 80
            if not records:
                thread.clear()
            bubble(m,date(records[-1])[0] if records else None)
            records.append(m)
            if bottom or m["name"] == me:
                timeline.scrollTop = timeline.scrollHeight
        directory()


def stop():
    global socket, online, timer
    if timer is not None:
        win.clearTimeout(timer)
        timer = None
    old, socket = socket, None
    online = False
    if old is not None:
        old.close()
    count()


def resume(event=None):
    if recovering and socket is None and not doc.hidden:
        connect()


def lost(code=0):
    global recovering, attempt, timer
    stop()
    join.disabled = False
    reason = {4001:"Перевірте ім’я та пароль.",4003:"Цей акаунт уже відкрито на іншому пристрої.",
              4004:"Неправильне ім’я або пароль.",4005:"Ім’я зайняте. Увійдіть або виберіть інше.",
              4006:"Забагато спроб. Спробуйте пізніше."}.get(code,"Сервер недоступний. Перевірте адресу та мережу.")
    if shell.hidden:
        error.text = reason
        return
    if win.innerWidth < 680 and shell.class_name != "opened":
        shell.class_name = "opened"
    info()
    recovering = code not in (4001,4004,4005,4006) and (code != 4003 or attempt < 5)
    if recovering:
        delay = min(30,2**min(attempt+1,5))
        attempt += 1
        timer = win.setTimeout(resume,delay*1000)
        reason += f" Повтор через {delay} с."
    warn(reason)


def connect(event=None):
    global socket
    stop()
    join.disabled = True
    warn()
    ws = socket = win.WebSocket.new(url)
    def opened(event):
        if ws is socket:
            ws.send(json.dumps(dict(name=me,password=password,register=registering), ensure_ascii=False))
    ws.onopen = opened
    ws.onmessage = lambda e: receive(e) if ws is socket else None
    ws.onclose = lambda e: lost(e.code) if ws is socket else None
    win.setTimeout(lambda: lost() if ws is socket and not online else None,16000)


def enter(e):
    global me, url, password
    e.preventDefault()
    if join.disabled:
        return
    me = user.value.strip()
    address = server.value.strip().removeprefix("wss://").removesuffix("/ws").rstrip("/")
    if not 1 <= len(me) <= 32 or not me.isascii() or not me.replace("_","a").replace("-","a").isalnum() or me.upper()=="SERVER":
        error.text = "Ім’я: до 32 латинських літер, цифр, _ або -."
        return
    if len(secret.value)<10 or not secret.value.strip():
        error.text = "Пароль має містити від 10 до 128 символів."
        return
    try:
        if not address or not all(c.isascii() and (c.isalnum() or c in ".-:") for c in address):
            raise ValueError
        url = win.URL.new("wss://"+address+"/ws").href
    except Exception:
        error.text = "Перевірте адресу сервера."
        return
    password = secret.value
    error.text = "Підключення…"
    connect()


def leave(event=None):
    global password, me, peer, recovering, attempt, contacts, active
    stop()
    recovering = False
    attempt = 0
    password = me = peer = field.value = secret.value = error.text = search.value = ""
    contacts, active = [], []
    for collection in (records, recent, drafts, unread):
        collection.clear()
    for node in (thread, people, heading, identity):
        node.clear()
    mode(False)
    shell.class_name = ""
    shell.hidden = palette.hidden = True
    gate.hidden = False


def submit(e):
    e.preventDefault()
    if send.disabled or any(ord(c)<32 or ord(c)==127 for c in field.value):
        return warn("Перевірте текст і кількість байтів.")
    if post(op="send",peer=peer,text=field.value):
        field.value = ""
        palette.hidden = True
        count()
        warn()
        field.focus()


def insert(symbol):
    field.setRangeText(symbol, field.selectionStart, field.selectionEnd,"end")
    count()


def toggle(event):
    palette.hidden = not palette.hidden


def to_list(event=None):
    shell.class_name = ""
    palette.hidden = True


for symbol in "😀 😄 😂 🥹 😊 😍 😎 🤔 😭 😅 🙃 😴 😡 🤯 🥳 👋 👍 👎 👏 🙏 💪 🤝 ❤️ 💙 💛 🔥 ✨ 🎉 🚀 ✅ 💯 🫶".split():
    palette <= action(symbol,lambda e,s=symbol: insert(s))
login.bind("submit",enter)
signup.bind("click",lambda e: mode(True) if not join.disabled else None)
signin.bind("click",lambda e: mode(False) if not join.disabled else None)
logout.bind("click",leave)
back.id = "back"
back.bind("click",to_list)
retry.bind("click",connect)
search.bind("input",directory)
older.bind("click",previous)
timeline.bind("scroll",lambda e: previous() if timeline.scrollTop==0 and timeline.scrollHeight>timeline.clientHeight else None)
compose.bind("submit",submit)
field.bind("input",count)
smile.bind("click",toggle)
cancel.bind("click",lambda e: dialog.close())
erase.bind("click",delete)
win.bind("offline",lambda e: lost() if socket is not None else None)
win.bind("online",resume)
doc.bind("visibilitychange",resume)
win.bind("pagehide",leave)
count()

