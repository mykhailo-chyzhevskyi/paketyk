from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import base64
import shutil
import urllib.request

build = Path("build")
assets = build / "assets"
assets.mkdir(parents=True, exist_ok=True)
runtime = build / "brython/brython/data"
license_path = build / "LICENSE-brython.txt"
if not license_path.exists():
    urllib.request.urlretrieve("https://raw.githubusercontent.com/brython-dev/brython/3.13.2/LICENCE.txt", license_path)
shutil.copy(license_path, assets)
for file in ("brython.js", "brython_stdlib.js"):
    shutil.copy(runtime / file, assets)
css = Path("style.css").read_text(encoding="utf8")
code = Path("ui.py").read_text(encoding="utf8")
logo = base64.b64encode(Path("art/paketyk.png").read_bytes()).decode()
page = f"""<!doctype html>
<html lang="uk"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,interactive-widget=resizes-content">
<meta http-equiv="Content-Security-Policy" content="img-src data:; default-src 'none'; style-src 'unsafe-inline'; script-src 'self' file: 'unsafe-inline' 'unsafe-eval'; connect-src wss:">
<link rel="icon" href="data:image/png;base64,{logo}"><title>Пакетик</title><style>{css}</style>
<script src="brython.js"></script><script src="brython_stdlib.js"></script>
</head><body onload="brython({{debug:0}})">
<script type="text/python">
{code}
</script></body></html>"""
(assets / "index.html").write_text(page, encoding="utf8")
out = Path("../deliverables/Paketyk-0.3.1")
out.mkdir(parents=True, exist_ok=True)
import sys
if "--android-only" in sys.argv:
    sys.exit(0)
with ZipFile(out / "Paketyk-Linux.zip", "w", ZIP_DEFLATED) as z:
    z.write("art/paketyk.png", "Paketyk/paketyk.png")
    z.write("menu.sh", "Paketyk/menu.sh")
    for file in assets.iterdir():
        z.write(file, "Paketyk/" + file.name)
    z.writestr("Paketyk/Paketyk.sh", '#!/bin/sh\ncd "$(dirname "$0")" || exit 1\nexec firefox "$PWD/index.html"\n')
sdk = build / "wv.zip"
if not sdk.exists():
    urllib.request.urlretrieve("https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.2903.40/microsoft.web.webview2.1.0.2903.40.nupkg", sdk)
if hashlib.sha256(sdk.read_bytes()).hexdigest().upper() != "EF128016DD1E51C59178C827ED5B8AA3322C57AFA8675D930F8109505542AD74":
    raise ValueError("WebView2 SDK checksum")
with ZipFile(sdk) as z:
    z.extractall(build / "wv")
