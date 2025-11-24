# Write-up_GlacierCTF 2025 Crypto Introductory Crypto

**Category:** Crypto  
**Remote:** `nc challs.glacierctf.com 13387`  
**Flag format:** `gctf{…}`

Final flag:

`gctf{fa81f9cb_w3lc0me_t0_cr1pt0_415a74a1}`

---

## Challenge overview

We get a Python service:

- It reads the flag from `/flag.txt`.
- It generates a random AES key once per process: `key = os.urandom(16)`.
- It uses AES in **CBC mode** with a fresh random IV when issuing a token.
- Menu:
  1. Get a token
  2. Redeem a previously issued token

When we ask for a token:

```python
name = input("> ")
token = f"admin=0;name={name}".encode()
ct_bytes = cipher.encrypt(pad(token, AES.block_size))
iv = base64.b64encode(cipher.iv).decode()
ct = base64.b64encode(ct_bytes).decode()
token_enc = json.dumps({'iv': iv, 'ct': ct})
```

When we redeem a token:

```python
token = json.loads(token_str)
iv = base64.b64decode(token['iv'])
ct = base64.b64decode(token['ct'])
cipher = AES.new(key, AES.MODE_CBC, iv)
pt = unpad(cipher.decrypt(ct), AES.block_size).decode()

token_content = {
    part.split("=")[0]: part.split("=")[1]
    for part in pt.split(";")
}

if token_content["admin"] != "0":
    print(f"You seem to be admin, take this: {FLAG}")
```

The goal is to make `admin != "0"` without knowing the key.

---

## Core idea – CBC bit flipping via IV

In CBC mode:

- For the first block: `C1 = AES(K, P1 ⊕ IV)`
- On decryption: `P1 = AES⁻¹(K, C1) ⊕ IV`

That means **changing the IV changes the first plaintext block**, and we can do this without the key.

The first plaintext block contains:

`admin=0;name=AAAA`

We want to change `admin=0` into `admin=1`.  
The `"0"` character is in the first block, so tweaking the IV bytes that influence this position will flip the decrypted byte.

Because the IV is user‑controlled on redemption (we submit it in JSON), we can:

1. Ask the server for a token (`admin=0;name=AAAA`).
2. Take the returned JSON token (`{"iv": "...","ct": "..."}`).
3. Modify a single byte of the IV so that the decrypted `"0"` becomes `"1"`.
4. Send the modified token to the redeem endpoint.

The service will parse the manipulated plaintext as:

`admin=1;name=AAAA`

and reveal the flag.

For this specific challenge, the author expected us to flip the appropriate IV byte by XORing it with `0x01` (changing ASCII `'0'` to `'1'`), which is what the solve script does.

---

## Exploit script

Below is a simplified version of the solver that was used:

```python
import socket, json, base64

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

    # Initial menu
    recv_until(s, b"> ")

    # 1) Get a token
    s.sendall(b"1\n")
    recv_until(s, b"> ")      # "Hey, what's your name?"
    s.sendall(b"AAAA\n")      # simple name

    out = recv_until(s, b"> ")  # contains the token
    text = out.decode(errors="ignore")

    marker = "Here is your token: "
    token_line = text.split(marker, 1)[1].split("\n", 1)[0].strip()
    token = json.loads(token_line)

    iv = base64.b64decode(token["iv"])
    ct = token["ct"]

    iv_list = list(iv)
    iv_list[6] ^= 0x01        # flip bit to turn '0' into '1'
    new_iv = bytes(iv_list)

    new_token = {
        "iv": base64.b64encode(new_iv).decode(),
        "ct": ct,
    }
    new_token_str = json.dumps(new_token)

    # 2) Redeem manipulated token
    s.sendall(b"2\n")
    recv_until(s, b"> ")      # prompt for token
    s.sendall(new_token_str.encode() + b"\n")

    out = recv_until(s, b"> ")
    print(out.decode(errors="ignore"))

if __name__ == "__main__":
    main()
```

Running this script connects to the remote instance, performs the IV bit‑flip attack, and prints a line containing the flag:

`gctf{fa81f9cb_w3lc0me_t0_cr1pt0_415a74a1}`

---

## Takeaways

- **Never trust IVs or ciphertexts from an attacker** when parsing decrypted data as structured fields with security decisions (`admin`).
- AES‑CBC provides **confidentiality only**, not integrity.  
  Without a MAC or AEAD mode (like AES‑GCM), CBC is vulnerable to bit‑flipping attacks exactly like this one.
