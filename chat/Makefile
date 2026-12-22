CC = cc
CFLAGS = -std=c11 -O2 -Wall -Wextra -Wpedantic

chat: src/chat.c src/protocol.c src/protocol.h
	$(CC) $(CFLAGS) src/chat.c src/protocol.c -o chat

chat-team: src/chat.c src/protocol.c src/protocol.h src/team.c src/team.h
	$(CC) $(CFLAGS) -DWITH_TEAM src/chat.c src/protocol.c src/team.c -lsqlite3 -o chat-team

test: chat
	python3 tests/integration.py

clean:
	rm -f chat chat-team

.PHONY: test clean
