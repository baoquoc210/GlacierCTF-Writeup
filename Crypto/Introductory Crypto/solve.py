import socket
import json
import base64

HOST = "challs.glacierctf.com"
PORT = 13387


def recv_until(sock, terminator: bytes) -> bytes:
    data = b""
    while terminator not in data:
        chunk = sock.recv(1)
        if not chunk:
            break
        data += chunk
    return data


def main():
    s = socket.create_connection((HOST, PORT))

    # Initial banner and first menu prompt
    recv_until(s, b"> ")

    # 1) Get a token
    s.sendall(b"1\n")

    # Prompt for name
    recv_until(s, b"> ")

    # Send a simple name
    s.sendall(b"AAAA\n")

    # Receive token and next main menu prompt
    out = recv_until(s, b"> ")
    text = out.decode(errors="ignore")

    marker = "Here is your token: "
    try:
        token_line = text.split(marker, 1)[1].split("\n", 1)[0].strip()
    except IndexError:
        raise SystemExit("Failed to parse token from server output:\n" + text)

    token = json.loads(token_line)

    iv = base64.b64decode(token["iv"])
    ct = token["ct"]

    # Flip the 7th byte (index 6) of the IV to change '0' -> '1' in 'admin=0'
    iv_list = list(iv)
    iv_list[6] ^= 0x01
    new_iv = bytes(iv_list)

    new_token = {
        "iv": base64.b64encode(new_iv).decode(),
        "ct": ct,
    }

    new_token_str = json.dumps(new_token)

    # Now choose option 2 (redeem token)
    s.sendall(b"2\n")

    # Prompt for token
    recv_until(s, b"> ")

    s.sendall(new_token_str.encode() + b"\n")

    # Read response until next menu prompt
    out = recv_until(s, b"> ")
    text = out.decode(errors="ignore")

    # Extract flag
    flag = None
    for part in text.split():
        if part.startswith("gctf{"):
            flag = part
            # Trim trailing characters after '}' if present
            if "}" in flag:
                flag = flag.split("}", 1)[0] + "}"
            break

    if flag:
        print(flag)
    else:
        print("Flag not found in output:\n", text)


if __name__ == "__main__":
    main()
