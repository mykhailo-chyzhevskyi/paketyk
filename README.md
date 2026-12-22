## Завдання до третього модуля з предмету Глобал лоджик "ПАКЕТИК" 🥳

## Команда

- **Чижевський Михайло** — бінарний протокол, TCP-сервер і консольний клієнт, аналіз трафіку, Azure, інтеграція та TLS.
- **Василюк Ростислав** — приватні повідомлення, акаунти й авторизація, SQLite, історія та видалення.
- **Рисич Кирило** — кросплатформний інтерфейс, теми, логотип, емодзі та пакування клієнтів.

## Готові клієнти

| Платформа | Файл | Як запустити |
|---|---|---|
| Android 8.0+ | [Paketyk.apk](deliverables/Paketyk-0.3.1/Paketyk.apk) | Встановити APK |
| Windows 10/11 x64 | [Paketyk-Windows.zip](deliverables/Paketyk-0.3.1/Paketyk-Windows.zip) | Розпакувати й запустити `Paketyk.exe` (потрібен WebView2 Runtime) |
| Linux x86_64 | [Paketyk-Linux.zip](deliverables/Paketyk-0.3.1/Paketyk-Linux.zip) | Розпакувати й виконати `sh Paketyk/Paketyk.sh` (потрібен Firefox) |

Сервер за замовчуванням — `9.205.250.199` (якщо VM увімкнена і сертифікат живий). При першому вході просто тисни «Реєстрація». Детальніше є в [гайді користувача](docs/user-guide.md).

## Як це влаштовано

```mermaid
flowchart LR
  C["Android / Windows / Linux"] -->|"WSS :443, JSON"| N["Nginx / TLS"]
  N -->|"WebSocket 127.0.0.1:8765"| G["Python team.py"]
  G -->|"Unix-сокет, бінарні кадри"| S["C chat-team"]
  S --> D["SQLite"]
  G --> D
