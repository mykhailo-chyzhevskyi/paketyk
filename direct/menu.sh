#!/bin/sh
set -eu
cd "$(dirname "$0")"
dir="$HOME/.local/share/applications"
mkdir -p "$dir"
cat > "$dir/ua.paketyk.team.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Пакетик
Icon=$PWD/paketyk.png
Exec=firefox "$PWD/index.html"
Categories=Network;Chat;
Terminal=false
EOF
