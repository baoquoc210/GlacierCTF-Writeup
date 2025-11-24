#!/usr/bin/env python3
import base64
import os
import re
import socket
import sys

AD = b"GlacierCTF2025"
ADMIN_PT = b"Hello GlacierCTF"
ADMIN_SECRET = b"Glacier CTF Open"
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="
BASE64_LAST_CHAR = "AQgw"  # Possible values for the 22nd char (index 21) when encoding 16 bytes

R = 0xe1000000000000000000000000000000
IDENT = 1 << 127


def gf_mul(x: int, y: int) -> int:
    """GF(2^128) multiplication with the GCM polynomial (bit representation matches GHASH)."""
    z = 0
    v = x
    for i in range(128):
        if (y >> (127 - i)) & 1:
            z ^= v
        if v & 1:
            v = (v >> 1) ^ R
        else:
            v >>= 1
    return z


def gf_square(x: int) -> int:
    return gf_mul(x, x)


def gf_pow(x: int, exp: int) -> int:
    res = IDENT
    while exp:
        if exp & 1:
            res = gf_mul(res, x)
        x = gf_square(x)
        exp >>= 1
    return res


def gf_inv(x: int) -> int:
    # Fermat: x^(2^128-2)
    return gf_pow(x, (1 << 128) - 2)


def gf_sqrt(x: int) -> int:
    # In characteristic 2, square root is x^(2^(n-1))
    for _ in range(127):
        x = gf_square(x)
    return x


def ghash(H_bytes: bytes, A: bytes, C: bytes) -> bytes:
    """Recompute GHASH for given hash subkey, associated data, and ciphertext."""
    H = int.from_bytes(H_bytes, "big")
    y = 0

    for i in range(0, len(A), 16):
        block = A[i : i + 16]
        if len(block) < 16:
            block = block.ljust(16, b"\x00")
        y = gf_mul(y ^ int.from_bytes(block, "big"), H)

    for i in range(0, len(C), 16):
        block = C[i : i + 16]
        if len(block) < 16:
            block = block.ljust(16, b"\x00")
        y = gf_mul(y ^ int.from_bytes(block, "big"), H)

    len_block = (len(A) * 8).to_bytes(8, "big") + (len(C) * 8).to_bytes(8, "big")
    y = gf_mul(y ^ int.from_bytes(len_block, "big"), H)
    return y.to_bytes(16, "big")


def parse_size(line: str) -> int:
    # "[+] Storage left: 98/65536 bytes" -> 98
    token = line.split()[3]  # "98/65536"
    return int(token.split("/")[0])


class Client:
    def __init__(self, host: str, port: int):
        self.sock = socket.create_connection((host, port))
        self.f = self.sock.makefile("rwb", buffering=0)
        self.queries = 0
        self._sync_prompt()

    def _sync_prompt(self):
        """Drain output until the main menu shows up, then consume the '> ' prompt."""
        while True:
            line = self.f.readline()
            if not line:
                raise SystemExit("Connection closed unexpectedly")
            if b"Choose action" in line:
                # Prompt prints 'Choose action:\\n> '
                self.f.read(2)
                return

    def _read_encrypt_response(self):
        """Parse one encrypt response already in the socket stream."""
        ct_line = ""
        size_line = ""
        while True:
            line = self.f.readline()
            if not line:
                raise SystemExit("Connection closed while waiting for response")
            text = line.decode().strip()
            if "ct.hex()" in text:
                ct_line = text
            if "Storage left:" in text:
                size_line = text
                break

        # Consume the menu of the next loop to keep the stream clean
        while True:
            line = self.f.readline()
            if not line:
                raise SystemExit("Connection closed while syncing prompt")
            if b"Choose action" in line:
                self.f.read(2)
                break

        self.queries += 1
        adjusted_size = parse_size(size_line) - 16 * self.queries

        try:
            ct_hex = ct_line.split("ct.hex()='")[1].split("'")[0]
            tag_hex = ct_line.split("tag.hex()='")[1].split("'")[0]
        except Exception:
            raise SystemExit(f"Failed to parse ciphertext line: {ct_line}")

        try:
            ct = bytes.fromhex(ct_hex)
            tag = bytes.fromhex(tag_hex)
        except Exception:
            raise SystemExit(f"Failed to decode hex from line: {ct_line}")
        return adjusted_size, ct, tag

    def encrypt_batch(self, batch):
        """
        Send many encrypt requests back-to-back, then parse their outputs in order.
        `batch` is an iterable of (pt_bytes, nonce_bytes).
        """
        for pt, nonce in batch:
            self.f.write(b"0\n")
            self.f.write(pt.hex().encode() + b"\n")
            self.f.write(nonce.hex().encode() + b"\n")

        results = []
        for _ in batch:
            results.append(self._read_encrypt_response())
        return results

    def decrypt(self, ct: bytes, nonce: bytes, tag: bytes) -> str:
        self.f.write(b"1\n")
        self.f.write(ct.hex().encode() + b"\n")
        self.f.write(nonce.hex().encode() + b"\n")
        self.f.write(tag.hex().encode() + b"\n")
        return self.f.read().decode(errors="ignore")


def leak_field(client: Client, prefix: str, length: int) -> str:
    recovered = ""
    for i in range(length):
        alphabet = BASE64_LAST_CHAR if i == length - 1 else ALPHABET
        batch = []
        chars = []
        for c in alphabet:
            batch.append(((prefix + recovered + c).encode(), os.urandom(16)))
            chars.append(c)

        scores = [res[0] for res in client.encrypt_batch(batch)]
        best_idx = scores.index(min(scores))
        recovered += chars[best_idx]
        print(f"[leak] {prefix}{recovered}")
    return recovered


def main():
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} HOST PORT")
        return

    host, port = sys.argv[1], int(sys.argv[2])
    client = Client(host, port)

    # 1) Compression oracle to learn the hidden admin nonce + tag
    nonce_b64 = leak_field(client, "[+] Nonce: ", 22) + "=="
    tag_b64 = leak_field(client, "[+] Tag: ", 22) + "=="
    admin_nonce = base64.b64decode(nonce_b64)
    admin_tag = base64.b64decode(tag_b64)
    print(f"[+] Recovered admin nonce: {nonce_b64}")
    print(f"[+] Recovered admin tag:   {tag_b64}")

    # 2) Reuse the admin nonce once to obtain keystream + a second tag
    _, c2, tag2 = client.encrypt_batch([(b"A" * 16, admin_nonce)])[0]
    keystream = bytes(a ^ b for a, b in zip(c2, b"A" * 16))
    c1 = bytes(a ^ b for a, b in zip(ADMIN_PT, keystream))
    c_diff = int.from_bytes(bytes(a ^ b for a, b in zip(c1, c2)), "big")
    delta = int.from_bytes(bytes(a ^ b for a, b in zip(admin_tag, tag2)), "big")

    # 3) Recover the GHASH subkey H (messages are 1 block long so H^2 = delta / c_diff)
    if c_diff == 0:
        raise SystemExit("Unexpected zero difference between ciphertexts")
    H_sq = gf_mul(delta, gf_inv(c_diff))
    H = gf_sqrt(H_sq)
    H_bytes = H.to_bytes(16, "big")

    # 4) Recover E_K(J0) from the admin tag and GHASH of the admin ciphertext
    GH1 = ghash(H_bytes, AD, c1)
    ek_j0 = bytes(a ^ b for a, b in zip(admin_tag, GH1))

    # 5) Forge ciphertext/tag for a plaintext that contains ADMIN_SECRET
    forged_ct = bytes(a ^ b for a, b in zip(ADMIN_SECRET, keystream[: len(ADMIN_SECRET)]))
    GHf = ghash(H_bytes, AD, forged_ct)
    forged_tag = bytes(a ^ b for a, b in zip(ek_j0, GHf))

    # 6) Trigger decrypt to print the flag
    out = client.decrypt(forged_ct, admin_nonce, forged_tag)
    print(out)


if __name__ == "__main__":
    main()
