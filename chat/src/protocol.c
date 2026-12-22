#include "protocol.h"
#include <arpa/inet.h>
#include <string.h>

int valid_name(const char *name) {
    size_t len = strlen(name);
    if (!len || len > NAME_MAX_LEN) return 0;
    for (size_t i = 0; i < len; i++) {
        char ch = name[i];
        if (!((ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') ||
              (ch >= '0' && ch <= '9') || ch == '_' || ch == '-')) {
            return 0;
        }
    }
    return 1;
}

int valid_recipient(const char *recipient) {
    if (valid_name(recipient)) return 1;
    struct in_addr address;
    return inet_pton(AF_INET, recipient, &address) == 1;
}

int decode(const uint8_t *buf, size_t len, size_t *consumed, Message *msg) {
    size_t offset = 0;
    unsigned seen = 0;
    memset(msg, 0, sizeof *msg);
    *consumed = 0;

    while (offset < len) {
        unsigned id = buf[offset];
        /* 0x0a — кінець лише на межі атомів, а не всередині LEN або тексту. */
        if (id == ATOM_END) {
            if (!(seen & (1u << ATOM_NAME)) || !valid_name(msg->name)) return -1;
            int has_public = (seen & (1u << ATOM_PUBLIC)) != 0;
            int has_private = (seen & (1u << ATOM_PRIVATE)) != 0;
            int has_recipient = (seen & (1u << ATOM_RECIPIENT)) != 0;
            int has_register = (seen & (1u << ATOM_REGISTER)) != 0;
            if (has_public + has_private + has_register != 1) return -1;
            if (has_register) {
                if (has_recipient) return -1;
                msg->kind = MSG_REGISTER;
            } else if (has_public) {
                if (has_recipient || !msg->text[0]) return -1;
                msg->kind = MSG_PUBLIC;
            } else {
                if (!msg->text[0] || !has_recipient || !valid_recipient(msg->recipient)) return -1;
                msg->kind = MSG_PRIVATE;
            }
            *consumed = offset + 1;
            return 1;
        }

        if (id > ATOM_REGISTER) return -1;
        if (offset + 2 > len) return 0;
        size_t atom_len = buf[offset + 1];
        if (atom_len < 2) return -1;
        /* Решта атома може прийти наступним recv(). */
        if (offset + atom_len > len) return 0;

        unsigned field_bit = 1u << id;
        if (seen & field_bit) return -1;
        seen |= field_bit;
        if (id == ATOM_REGISTER) {
            if (atom_len != 2) return -1;
            offset += atom_len;
            continue;
        }

        char *field;
        size_t capacity;
        switch (id) {
        case ATOM_NAME:
            field = msg->name;
            capacity = sizeof msg->name;
            break;
        case ATOM_PUBLIC:
        case ATOM_PRIVATE:
            field = msg->text;
            capacity = sizeof msg->text;
            break;
        case ATOM_RECIPIENT:
            field = msg->recipient;
            capacity = sizeof msg->recipient;
            break;
        default: /* ATOM_IP */
            field = msg->ip;
            capacity = sizeof msg->ip;
            break;
        }
        size_t payload_len = atom_len - 2;
        const uint8_t *payload = buf + offset + 2;
        /* Залишаємо місце для NUL; вбудований NUL обрізав би поле як C-рядок. */
        if (payload_len >= capacity || memchr(payload, 0, payload_len)) return -1;
        for (size_t i = 0; i < payload_len; i++) {
            if (payload[i] < 32 || payload[i] == 127) return -1;
        }
        memcpy(field, payload, payload_len);
        offset += atom_len;
    }
    return len >= FRAME_MAX ? -1 : 0;
}

static size_t write_atom(uint8_t *buf, unsigned id, const char *text) {
    size_t len = strlen(text);
    buf[0] = (uint8_t)id;
    buf[1] = (uint8_t)(len + 2);
    memcpy(buf + 2, text, len);
    return len + 2;
}

size_t encode(uint8_t *buf, const Message *msg, int include_ip) {
    size_t len = write_atom(buf, ATOM_NAME, msg->name);
    if (msg->kind == MSG_REGISTER) {
        buf[len++] = ATOM_REGISTER;
        buf[len++] = 2;
    } else if (msg->kind == MSG_PRIVATE) {
        len += write_atom(buf + len, ATOM_PRIVATE, msg->text);
        len += write_atom(buf + len, ATOM_RECIPIENT, msg->recipient);
    } else {
        len += write_atom(buf + len, ATOM_PUBLIC, msg->text);
    }
    if (include_ip) len += write_atom(buf + len, ATOM_IP, msg->ip);
    buf[len++] = ATOM_END;
    return len;
}
