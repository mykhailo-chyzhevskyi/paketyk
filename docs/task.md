### Task for team 6:

## ENG

Name: Advanced server-based chatting suite

Type: Client-server messenger, IP network

Protocol: Binary

Transport: TCP

Description: Write a messaging application that would implement
client-server architecture. The application should be able to be executed in
two modes: client or server.
    In server mode, it should provide the ability to route messages between
all connected clients; it should support only one “public chat”, so that any
message from any client will be visible to every connected, at this moment,
client. In server mode, the application should accept multiple connections
from the clients on TCP port 4242.
    Additionally, the server should modify the message and add an
additional atom, which would contain a sender client IP address.
    In client mode the application does not listen on any port. Instead it
immediately connects to the “remote” server (which can be actually running
on the same machine). As soon as a connection is established, both
operations, sending our messages and receiving other’s messages, should
be done through this connection. The server IP and the user name should
be specified via command line.
    In addition, the client should display the sender IP address together with
the incoming message.
    Optionally, the support of direct messages can be added, so that client
sets the recipient name and/or IP address in its message and server routes
this message only to the dedicated client instead of every client (like in
group chat).

## UKR

Назва: Просунутий серверний набір для чату (Advanced server-based chatting suite)

Тип: Клієнт-серверний месенджер, IP-мережа

Протокол: Бінарний

Транспорт: TCP

Опис: Напишіть застосунок для обміну повідомленнями, який реалізує клієнт-серверну архітектуру. Програма повинна запускатися у двох режимах: клієнта або сервера.

У режимі сервера вона має забезпечувати маршрутизацію повідомлень між усіма підключеними клієнтами; має підтримуватися лише один «спільний чат», тож будь-яке повідомлення від будь-якого клієнта буде видимим для кожного підключеного на цей момент клієнта. У режимі сервера застосунок повинен приймати кілька підключень від клієнтів на TCP-порту 4242.

Крім того, сервер повинен модифікувати повідомлення та додавати до нього додатковий атом, який міститиме IP-адресу клієнта-відправника.

У режимі клієнта застосунок не прослуховує жодного порту. Натомість він одразу підключається до «віддаленого» сервера (який насправді може працювати на тій самій машині). Щойно з'єднання встановлено, обидві операції — надсилання власних повідомлень та отримання чужих — повинні виконуватися через це з'єднання. IP-адреса сервера та ім'я користувача мають задаватися через командний рядок.

Також клієнт повинен відображати IP-адресу відправника разом із вхідним повідомленням.

Опціонально можна додати підтримку приватних повідомлень (direct messages), щоб клієнт вказував ім'я та/або IP-адресу одержувача у своєму повідомленні, а сервер направляв це повідомлення лише вказаному клієнту замість усіх клієнтів (як у груповому чаті).# Advanced server-based chatting suite — команда 6

Завдання — створити застосунок клієнт–сервер з бінарним протоколом поверх TCP. Програма запускається в режимі server або client. Сервер приймає кілька клієнтів на TCP-порту 4242, підтримує один спільний чат і додає атом IP-адреси відправника. Клієнт підключається до віддаленого сервера, передає й отримує повідомлення через одне з'єднання, отримує адресу сервера та ім'я з аргументів командного рядка і відображає IP-адресу автора. Додаткова вимога — приватна доставка за іменем або IP.

Реалізація навчального завдання міститься в chat/. Розширення для реальної командної роботи (акаунти, захищений інтернет-доступ, історія, видалення й GUI) містяться в direct/. У навчальному TCP-режимі IP відображається, у фінальній WSS-версії сервер бачить локальний шлюз і ця адреса клієнтам не показується.
