#define _POSIX_C_SOURCE 200809L
#include "protocol.h"
#ifdef WITH_TEAM
#include "team.h"
#endif
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define CHAT_PORT 4242
#define CLIENTS 32
#define QUEUE 65536

typedef struct {
    int fd;
    char ip[INET_ADDRSTRLEN];
    char name[NAME_MAX_LEN + 1];
    uint8_t input[FRAME_MAX];
    uint8_t output[QUEUE];
    size_t input_len;
    size_t output_len;
} Peer;

static volatile sig_atomic_t running = 1;

static void stop(int sig) {
    (void)sig;
    running = 0;
}

static void die(const char *s) {
    perror(s);
    exit(1);
}

static void nonblock(int fd) {
    int f = fcntl(fd, F_GETFL);
    if (f < 0 || fcntl(fd, F_SETFL, f | O_NONBLOCK) < 0) die("fcntl");
}

static void drop(Peer *peer) {
    if (peer->fd >= 0) {
        printf("DISCONNECT %s\n", peer->ip);
        close(peer->fd);
    }
    peer->fd = -1;
    peer->name[0] = '\0';
    peer->input_len = peer->output_len = 0;
}

static void enqueue(Peer *target, const uint8_t *msg, size_t len) {
    if (target->fd < 0) return;
    /* Повільний клієнт не повинен нескінченно накопичувати повідомлення. */
    if (len > QUEUE - target->output_len) {
        printf("DROP slow client %s\n", target->ip);
        drop(target);
    } else {
        memcpy(target->output + target->output_len, msg, len);
        target->output_len += len;
    }
}

static int check_identity(Peer peers[CLIENTS], Peer *peer, const Message *msg) {
    /* Ім’я займається до закриття з’єднання. */
    if (!peer->name[0]) {
        if (msg->kind != MSG_REGISTER || strcmp(msg->name, "SERVER") == 0) {
            printf("REJECT registration required or reserved name from %s\n", peer->ip);
            drop(peer);
            return 0;
        }
        int taken = 0;
        for (int j = 0; j < CLIENTS; j++) {
            if (&peers[j] != peer && peers[j].fd >= 0 &&
                strcmp(peers[j].name, msg->name) == 0) {
                taken = 1;
                break;
            }
        }
        if (taken) {
            printf("REJECT duplicate username %s from %s\n", msg->name, peer->ip);
            drop(peer);
            return 0;
        }
        memcpy(peer->name, msg->name, strlen(msg->name) + 1);
        printf("REGISTER %s @ %s\n", peer->name, peer->ip);
        return 1;
    }
    if (strcmp(msg->name, peer->name) != 0) {
        printf("REJECT username change from %s\n", peer->ip);
        drop(peer);
        return 0;
    }
    return 1;
}

static void route_message(Peer peers[CLIENTS], Peer *peer, Message *message) {
    Message msg = *message;
    memcpy(msg.ip, peer->ip, strlen(peer->ip) + 1); /* IP беремо із сокета, а не з пакета клієнта. */
    uint8_t frame[FRAME_MAX];
    size_t len = encode(frame, &msg, 1);

#ifdef WITH_TEAM
    if (!team_save(&msg)) {
        drop(peer);
        return;
    }
#endif
    if (msg.kind == MSG_PRIVATE) {
        int delivered = 0;
        int sender_sent = 0;
        for (int j = 0; j < CLIENTS; j++) {
            Peer *target = &peers[j];
            if (target->fd < 0 || !target->name[0]) continue;
            /* За IP можуть збігтися кілька клієнтів; за ім’ям — лише один. */
            if (strcmp(target->name, msg.recipient) == 0 ||
                strcmp(target->ip, msg.recipient) == 0) {
                enqueue(target, frame, len);
                delivered++;
                if (target == peer) sender_sent = 1;
            }
        }
#ifdef WITH_TEAM
        /* Offline recipients can read the committed message on next login. */
        if (!delivered) delivered = 1;
#endif
        if (delivered) {
            if (!sender_sent) enqueue(peer, frame, len);
        } else {
            Message notice = {0};
            strcpy(notice.name, "SERVER");
            strcpy(notice.ip, "0.0.0.0");
            strcpy(notice.recipient, msg.name);
            snprintf(notice.text, sizeof notice.text, "Recipient '%s' not found", msg.recipient);
            notice.kind = MSG_PRIVATE;
            uint8_t nbuf[FRAME_MAX];
            size_t nlen = encode(nbuf, &notice, 1);
            enqueue(peer, nbuf, nlen);
        }
    } else {
        for (int j = 0; j < CLIENTS; j++) {
            if (peers[j].fd >= 0 && peers[j].name[0]) enqueue(&peers[j], frame, len);
        }
    }
}

static void read_peer(Peer peers[CLIENTS], Peer *peer) {
    ssize_t count = recv(peer->fd, peer->input + peer->input_len, sizeof peer->input - peer->input_len, 0);
    if (count == 0) {
        drop(peer);
        return;
    }
    if (count < 0) {
        if (errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR) drop(peer);
        return;
    }
    peer->input_len += (size_t)count;

    /* Один recv() може містити частину кадра або кілька кадрів одразу. */
    while (peer->input_len && peer->fd >= 0) {
        Message message;
        size_t consumed;
        int result = decode(peer->input, peer->input_len, &consumed, &message);
        if (result < 0) {
            printf("REJECT malformed frame from %s\n", peer->ip);
            drop(peer);
            break;
        }
        if (result == 0) break;

        memmove(peer->input, peer->input + consumed, peer->input_len - consumed);
        peer->input_len -= consumed;
        if (!check_identity(peers, peer, &message)) break;
        if (message.kind != MSG_REGISTER) route_message(peers, peer, &message);
#ifdef WITH_TEAM
        else {
            uint8_t ack[FRAME_MAX];
            size_t n = encode(ack, &message, 0);
            enqueue(peer, ack, n);
        }
#endif
    }
}

static void flush_peer(Peer *peer) {
    ssize_t count = send(peer->fd, peer->output, peer->output_len, MSG_NOSIGNAL);
    if (count > 0) {
        /* Ненадісланий хвіст лишається в черзі до наступного POLLOUT. */
        memmove(peer->output, peer->output + count, peer->output_len - (size_t)count);
        peer->output_len -= (size_t)count;
    } else if (count < 0 && errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR) {
        drop(peer);
    }
}

static void accept_clients(int listener, Peer peers[CLIENTS]) {
    for (;;) {
        struct sockaddr_in address;
        socklen_t address_len = sizeof address;
        int fd = accept(listener, (struct sockaddr *)&address, &address_len);
        if (fd < 0) {
            if (errno == EAGAIN || errno == EWOULDBLOCK) return;
            if (errno == EINTR) continue;
            die("accept");
        }
        int slot = 0;
        while (slot < CLIENTS && peers[slot].fd >= 0) slot++;
        if (slot == CLIENTS) {
            close(fd);
            continue;
        }
        nonblock(fd);
        peers[slot] = (Peer){.fd = fd};
#ifdef WITH_TEAM
        strcpy(peers[slot].ip, "127.0.0.1");
#else
        inet_ntop(AF_INET, &address.sin_addr, peers[slot].ip, sizeof peers[slot].ip);
#endif
        printf("CONNECT %s\n", peers[slot].ip);
    }
}

static int server(const char *bind_ip) {
#ifdef WITH_TEAM
    (void)bind_ip;
    int listener = team_listen();
#else
    int listener = socket(AF_INET, SOCK_STREAM, 0);
    if (listener < 0) die("socket");
    int reuse = 1;
    setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof reuse);
    struct sockaddr_in address = {
        .sin_family = AF_INET,
        .sin_port = htons(CHAT_PORT),
        .sin_addr.s_addr = htonl(INADDR_ANY)
    };
    if (inet_pton(AF_INET, bind_ip, &address.sin_addr) != 1) {
        fprintf(stderr, "Invalid listening IPv4 address\n");
        close(listener);
        return 1;
    }
    if (bind(listener, (struct sockaddr *)&address, sizeof address) < 0) die("bind");
#endif
    if (listen(listener, CLIENTS) < 0) die("listen");
    nonblock(listener);

    Peer peers[CLIENTS];
    for (int i = 0; i < CLIENTS; i++) peers[i] = (Peer){.fd = -1};
#ifdef WITH_TEAM
    puts("SERVER ready on private Unix socket");
#else
    printf("SERVER listening on %s:4242 (TCP)\n", bind_ip);
#endif
    while (running) {
        struct pollfd events[CLIENTS + 1];
        events[0] = (struct pollfd){listener, POLLIN, 0};
        for (int i = 0; i < CLIENTS; i++) {
            short wanted = POLLIN;
            /* Постійний POLLOUT без даних у черзі спричинив би порожній цикл. */
            if (peers[i].output_len) wanted |= POLLOUT;
            events[i + 1] = (struct pollfd){peers[i].fd, wanted, 0};
        }
        if (poll(events, CLIENTS + 1, 500) < 0) {
            if (errno == EINTR) continue;
            die("poll");
        }
        /* Спочатку старі fd: нове підключення може зайняти щойно звільнений слот. */
        for (int i = 0; i < CLIENTS; i++) {
            Peer *peer = &peers[i];
            short ready = events[i + 1].revents;
            if (peer->fd < 0) continue;
            if (ready & POLLIN) read_peer(peers, peer);
            if (peer->fd >= 0 && (ready & POLLOUT) && peer->output_len) flush_peer(peer);
            if (peer->fd >= 0 && (ready & (POLLERR | POLLHUP | POLLNVAL))) drop(peer);
        }
        if (events[0].revents & POLLIN) accept_clients(listener, peers);
    }
    for (int i = 0; i < CLIENTS; i++) drop(&peers[i]);
    close(listener);
    return 0;
}

static int sendall(int fd, const uint8_t *b, size_t n) {
    /* Навіть блокуючий send() може надіслати лише частину буфера. */
    while (n) {
        ssize_t k = send(fd, b, n, MSG_NOSIGNAL);
        if (k < 0 && errno == EINTR) continue;
        if (k <= 0) return -1;
        b += k;
        n -= (size_t)k;
    }
    return 0;
}

static int has_control(const char *s) {
    for (size_t i = 0; s[i]; i++) {
        unsigned char c = (unsigned char)s[i];
        if (c < 32 || c == 127) return 1;
    }
    return 0;
}

static int parse_line(const char *line, Message *message) {
    const char *body = line;
    message->kind = MSG_PUBLIC;
    if (strncmp(line, "/dm ", 4) == 0 || strcmp(line, "/dm") == 0) {
        const char *recipient = strlen(line) > 4 ? line + 4 : "";
        while (*recipient == ' ') recipient++;
        const char *separator = strchr(recipient, ' ');
        if (!separator || separator == recipient) {
            fprintf(stderr, "Usage: /dm USERNAME_OR_IP MESSAGE\n");
            return 0;
        }
        size_t recipient_len = (size_t)(separator - recipient);
        if (recipient_len >= sizeof message->recipient) {
            fprintf(stderr, "Invalid recipient\n");
            return 0;
        }
        memcpy(message->recipient, recipient, recipient_len);
        message->recipient[recipient_len] = '\0';
        if (!valid_recipient(message->recipient)) {
            fprintf(stderr, "Invalid recipient (use username or IPv4)\n");
            return 0;
        }
        body = separator + 1;
        while (*body == ' ') body++;
        if (!*body) {
            fprintf(stderr, "Usage: /dm USERNAME_OR_IP MESSAGE\n");
            return 0;
        }
        message->kind = MSG_PRIVATE;
    }
    if (strlen(body) > TEXT_MAX) {
        fprintf(stderr, "Message too long (maximum 253 UTF-8 bytes)\n");
        return 0;
    }
    if (has_control(body)) {
        fprintf(stderr, "Control characters are not allowed\n");
        return 0;
    }
    strcpy(message->text, body);
    return 1;
}

static int print_messages(uint8_t *input, size_t *input_len) {
    while (*input_len) {
        Message msg;
        size_t consumed;
        int result = decode(input, *input_len, &consumed, &msg);
        if (result < 0) {
            fprintf(stderr, "Invalid server message\n");
            return 0;
        }
        if (result == 0) break;
        if (msg.kind == MSG_PRIVATE) {
            printf("[PM %s @ %s -> %s] %s\n", msg.name, msg.ip, msg.recipient, msg.text);
        } else {
            printf("[%s @ %s] %s\n", msg.name, msg.ip, msg.text);
        }
        memmove(input, input + consumed, *input_len - consumed);
        *input_len -= consumed;
    }
    return 1;
}

static int client(const char *ip, const char *name) {
    if (!valid_name(name)) {
        fprintf(stderr, "Name: 1..32 ASCII letters, digits, _ or -\n");
        return 1;
    }
    struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons(CHAT_PORT)};
    if (inet_pton(AF_INET, ip, &a.sin_addr) != 1) {
        fprintf(stderr, "Invalid IPv4 address\n");
        return 1;
    }
    int sock = socket(AF_INET, SOCK_STREAM, 0);
    if (sock < 0) die("socket");
    if (connect(sock, (struct sockaddr *)&a, sizeof a) < 0) die("connect");

    /* Реєструємося одразу, щоб отримувати DM ще до першого введеного рядка. */
    {
        Message reg = {0};
        strcpy(reg.name, name);
        reg.kind = MSG_REGISTER;
        uint8_t rb[FRAME_MAX];
        size_t rn = encode(rb, &reg, 0);
        if (sendall(sock, rb, rn) < 0) { close(sock); return 1; }
    }

    printf("CONNECTED %s:4242 as %s\nType a message, /dm TARGET TEXT for private, or /quit to exit.\n", ip, name);

    uint8_t input[FRAME_MAX];
    size_t input_len = 0, line_len = 0;
    char line[TEXT_MAX + 64];
    int line_too_long = 0;

    while (running) {
        struct pollfd events[2] = {{sock, POLLIN, 0}, {STDIN_FILENO, POLLIN, 0}};
        if (poll(events, 2, 500) < 0) {
            if (errno == EINTR) continue;
            die("poll");
        }

        if (events[0].revents & POLLIN) {
            ssize_t k = recv(sock, input + input_len, sizeof input - input_len, 0);
            if (k <= 0) { puts("SERVER disconnected"); break; }
            input_len += (size_t)k;
            if (!print_messages(input, &input_len)) {
                close(sock);
                return 1;
            }
        }
        if (events[0].revents & (POLLHUP | POLLERR | POLLNVAL)) break;

        if (events[1].revents & (POLLIN | POLLHUP)) {
            /* Читаємо по байту: stdio може сховати готові рядки від poll(). */
            char ch;
            ssize_t k = read(STDIN_FILENO, &ch, 1);
            if (k <= 0) break;
            if (ch == '\n') {
                line[line_len] = '\0';
                if (!strcmp(line, "/quit")) break;
                if (line_too_long) {
                    fprintf(stderr, "Input line too long\n");
                } else if (line_len) {
                    Message m = {0};
                    strcpy(m.name, name);
                    int send_it = parse_line(line, &m);
                    if (send_it) {
                        uint8_t b[FRAME_MAX];
                        size_t n = encode(b, &m, 0);
                        if (sendall(sock, b, n) < 0) break;
                    }
                }
                line_len = 0;
                line_too_long = 0;
            } else if (line_len + 1 < sizeof(line)) {
                line[line_len++] = ch;
            } else {
                line_too_long = 1;
            }
        }
    }
    close(sock);
    return 0;
}

int main(int argc, char **argv) {
    setvbuf(stdout, NULL, _IOLBF, 0);
    signal(SIGINT, stop);
    signal(SIGTERM, stop);
    signal(SIGPIPE, SIG_IGN);
    if (argc == 2 && !strcmp(argv[1], "server")) return server("0.0.0.0");
    if (argc == 3 && !strcmp(argv[1], "server")) return server(argv[2]);
    if (argc == 4 && !strcmp(argv[1], "client")) return client(argv[2], argv[3]);
    fprintf(stderr, "Usage: %s server [LISTEN_IPV4] | %s client SERVER_IPV4 USERNAME\n", argv[0], argv[0]);
    return 1;
}
