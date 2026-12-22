#define _POSIX_C_SOURCE 200809L
#include "team.h"
#include <sqlite3.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

static sqlite3 *db;
static sqlite3_stmt *save;

static void finish(void) {
    sqlite3_finalize(save);
    sqlite3_close(db);
}

int team_listen(void) {
    const char *path = getenv("PAKETYK_SOCKET");
    const char *file = getenv("PAKETYK_DB");
    struct sockaddr_un addr = {.sun_family = AF_UNIX};
    if (!path || strlen(path) >= sizeof addr.sun_path || !file) exit(1);
    atexit(finish);
    if (sqlite3_open(file, &db) != SQLITE_OK ||
        sqlite3_busy_timeout(db, 1500) != SQLITE_OK ||
        sqlite3_exec(db, "PRAGMA foreign_keys=ON", NULL, NULL, NULL) != SQLITE_OK ||
        sqlite3_prepare_v2(db, "INSERT INTO messages(author,recipient,body) "
                               "VALUES(?,NULLIF(?,''),?)", -1, &save, NULL) != SQLITE_OK) {
        fprintf(stderr, "Database: %s\n", sqlite3_errmsg(db));
        exit(1);
    }
    /* Only the gateway service may register authenticated identities. */
    strcpy(addr.sun_path, path);
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    unlink(path);
    if (fd < 0 || bind(fd, (struct sockaddr *)&addr, sizeof addr) < 0) {
        perror("team socket");
        exit(1);
    }
    return fd;
}

int team_save(const Message *msg) {
    int ok = sqlite3_bind_text(save, 1, msg->name, -1, SQLITE_TRANSIENT) == SQLITE_OK &&
             sqlite3_bind_text(save, 2, msg->recipient, -1, SQLITE_TRANSIENT) == SQLITE_OK &&
             sqlite3_bind_text(save, 3, msg->text, -1, SQLITE_TRANSIENT) == SQLITE_OK &&
             sqlite3_step(save) == SQLITE_DONE;
    sqlite3_reset(save);
    return ok;
}
