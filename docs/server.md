# Як я підняв сервер в Azure (версія 0.3.1)

Щоб чат працював не лише на локалхості, я розгорнув віртуальну машину `paketyk-server` в Azure (група `paketyk-rg`, регіон Denmark East). Характеристики скромні, але для чату вистачає з головою: Ubuntu Server 24.04 LTS, розмір `B1s` (1 ГБ RAM), публічна адреса — `9.205.250.199`.

## Як усе розкладено на сервері

| Компонент                | Де лежить / конфіг                                                          |
|--------------------------|-----------------------------------------------------------------------------|
| Базова C-служба          | `direct/server/paketyk.service`                                             |
| Drop-in для `chat-team`  | `direct/team-core.conf` → `/etc/systemd/system/paketyk.service.d/team.conf` |
| Python-шлюз              | `direct/team-ws.service` → `/etc/systemd/system/paketyk-ws.service`         |
| TLS і WebSocket          | `direct/wss.conf`                                                           |
| ACME HTTP challenge      | `direct/acme.conf`                                                          |
| Автооновлення сертифіката| `direct/paketyk-renew.service` та `.timer`                                  |
| База SQLite              | `/var/lib/paketyk/team.sqlite`                                              |
| Unix-сокет               | `/run/paketyk/core.sock`                                                    |

Ядро та шлюз запускаються не з-під рута, а від окремого користувача `paketyk`. Назовні дивиться лише Nginx: порт `443` приймає WSS із сертифікатом Let’s Encrypt, а порт `80` потрібен для його перевірки та оновлення. В Azure відкрито правило `Paketyk-Web` для TCP `80/443`, тоді як старий навчальний порт `4242` схований всередині. Самі ключі та сертифікати в репозиторій я, звісно, не заливав
