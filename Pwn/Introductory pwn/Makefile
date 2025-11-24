.PHONY: challenge dist clean

CFLAGS=-g -fno-stack-protector -no-pie

challenge: main.c
	${CC} ${CFLAGS} -o $@ $^

lsp:
	make -C . clean
	bear -- make -C . challenge

clean:
	${RM} challenge compile_commands.json
