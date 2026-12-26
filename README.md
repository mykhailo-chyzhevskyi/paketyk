# Paketyk — Lightweight C/TCP Custom-Protocol Messaging System

A lightweight client-server messaging system built on a **pure C/TCP core** with a custom binary / `0x0A`-delimited atom framing protocol (no JSON overhead on the wire), direct messaging, SQLite persistence, TLS termination, multi-platform clients, and Microsoft Azure VM deployment.

## Key Features

- **Pure C / TCP Server Core (`chat-team`):** Handles low-level socket I/O, custom binary atom framing (`0x0A`), and message routing.
- **Python WebSocket Gateway (`team.py`):** Bridges WebSocket client connections (`127.0.0.1:8765`) to the C server core over Unix domain sockets.
- **Direct Messages & Accounts:** User registration, authentication, private messaging, message history, and deletion backed by **SQLite**.
- **TLS & Cloud Deployment:** **Nginx** reverse proxy terminating **WSS (`:443`)** on **Microsoft Azure**.
- **Cross-Platform Clients:** Packaged builds for **Android**, **Windows**, and **Linux**.

## Architecture

```mermaid
flowchart LR
  C["Android / Windows / Linux"] -->|"WSS :443, JSON"| N["Nginx / TLS"]
  N -->|"WebSocket 127.0.0.1:8765"| G["Python team.py"]
  G -->|"Unix socket, binary frames"| S["C chat-team"]
  S --> D["SQLite"]
  G --> D
```

## Prebuilt Clients (`v0.3.1`)

| Platform | Package | How to Run |
|---|---|---|
| Android 8.0+ | [Paketyk.apk](deliverables/Paketyk-0.3.1/Paketyk.apk) | Install APK |
| Windows 10/11 x64 | [Paketyk-Windows.zip](deliverables/Paketyk-0.3.1/Paketyk-Windows.zip) | Extract and run `Paketyk.exe` (requires WebView2 Runtime) |
| Linux x86_64 | [Paketyk-Linux.zip](deliverables/Paketyk-0.3.1/Paketyk-Linux.zip) | Extract and run `sh Paketyk/Paketyk.sh` (requires Firefox) |

See the [User Guide](docs/user-guide.md) for setup and usage details.

## Team

- **Mykhailo Chyzhevskyi** — binary protocol, TCP server & console client, traffic analysis, Azure deployment, integration, and TLS.
- **Rostyslav Vasyliuk** — direct messages, accounts & authentication, SQLite storage, history, and message deletion.
- **Kyrylo Rysych** — cross-platform UI, themes, logo, emoji support, and client packaging.

---

<details>
<summary>🇺🇦 Інформація для запуску та захисту (UA)</summary>

### Підключення до сервера за замовчуванням

- **Сервер за замовчуванням:** `9.205.250.199` (якщо Azure VM увімкнена і TLS-сертифікат активний).
- **Перший вхід:** натисніть **«Реєстрація»** у клієнті.
- **Документація:** дивіться [гайд користувача](docs/user-guide.md).

### Команда

- **Чижевський Михайло** — бінарний протокол, TCP-сервер і консольний клієнт, аналіз трафіку, Azure, інтеграція та TLS.
- **Василюк Ростислав** — приватні повідомлення, акаунти й авторизація, SQLite, історія та видалення.
- **Рисич Кирило** — кросплатформний інтерфейс, теми, логотип, емодзі та пакування клієнтів.

</details>
