#ifndef PROTOCOL_H
#define PROTOCOL_H

#include <stddef.h>
#include <stdint.h>

#define FRAME_MAX 1024
#define TEXT_MAX 253
#define NAME_MAX_LEN 32

/* LEN включає ID і LEN; ATOM_END передається одним байтом. */
enum AtomId {
    ATOM_NAME = 0,
    ATOM_PUBLIC = 1,
    ATOM_PRIVATE = 2,
    ATOM_RECIPIENT = 3,
    ATOM_IP = 4,
    ATOM_REGISTER = 5,
    ATOM_END = 10
};

typedef enum {
    MSG_PUBLIC,
    MSG_PRIVATE,
    MSG_REGISTER
} MessageKind;

typedef struct {
    char name[NAME_MAX_LEN + 1];
    char text[TEXT_MAX + 1];
    char recipient[46];
    char ip[46];
    MessageKind kind;
} Message;

/* 1 — готовий кадр, 0 — бракує даних, -1 — неправильний формат.
 * consumed має значення лише для готового кадра. */
int decode(const uint8_t *buf, size_t len, size_t *consumed, Message *msg);
size_t encode(uint8_t *buf, const Message *msg, int include_ip);
int valid_name(const char *name);
int valid_recipient(const char *recipient);

#endif
