# Write-up_GlacierCTF 2025 Misc RFC 1035

Flag:  
`gctf{RFC1035_DnS0v3r_TCP_1s_gr34t626ca30d6151c8}`

---

## 1. Challenge overview

We are given:

- A binary: `app`
- An image file: `flag.png`

The challenge name “RFC 1035” points to the DNS specification, so it is a strong hint that the binary is a DNS server and somehow uses DNS to hide or deliver the flag.

High‑level idea of the solution:

- `app` is a DNS server that listens on both UDP and TCP.
- It loads `flag.png` into memory on startup.
- For a specific DNS query, it sends the content of `flag.png` inside a **TXT record**.
- Only DNS **over TCP** returns the data; UDP gives `REFUSED`.

If we send the correct DNS query over TCP, we can reconstruct the PNG from the TXT answer and read the flag from the image.

Remote service details:

- Host: `challs.glacierctf.com`
- Port: `13381`
- Protocol: DNS over **TCP**

The “magic” query is:

- Name: `flag.example.com`
- Type: `TXT`
- Class: `IN`

---

## 2. What the binary does (short version)

From inspecting the Go code / binary:

- It uses the Go DNS library `github.com/miekg/dns`.
- It starts a DNS server on UDP and TCP.
- It reads `flag.png` into memory.
- When it receives a TCP DNS query for:
  - `qname == "flag.example.com"` and
  - `qtype == TXT`
  it returns a TXT record whose content is the bytes of `flag.png`, split into length‑prefixed chunks.

UDP queries for the same name are refused, so the solver must use DNS over **TCP**.

---

## 3. Quick DNS background (for new CTF players)

- DNS translates names like `example.com` to IP addresses.
- Most DNS traffic is over **UDP**, but DNS also supports **TCP** (e.g., for large answers).
- DNS messages have:
  - A 12‑byte header
  - A **Question** section (what you’re asking for)
  - An **Answer** section (the records returned)
- A TXT record (type 16) stores data as one or more strings:
  - Each string is stored as `1 byte length + that many bytes of data`.

This challenge hides an entire PNG file in those TXT strings and makes you pull it out over TCP.

---

## 4. Exploit plan

1. Build a DNS query for `flag.example.com` of type TXT.
2. Send it to `challs.glacierctf.com:13381` using DNS over TCP:
   - Prefix the DNS packet with a 2‑byte length field.
3. Receive the response and strip the 2‑byte length prefix.
4. Parse the DNS message just enough to:
   - Skip the header and question.
   - Find the TXT answer.
   - Extract and concatenate all TXT chunks into one byte string.
5. Save that byte string as `remote_flag.png`.
6. Open `remote_flag.png` and read the flag printed in the image.

---

## 5. Exploit script (Python 3)

The script below does all of the above in a single run.  
Just save it as `solve_rfc1035.py` and run with `python3 solve_rfc1035.py`.

```python
#!/usr/bin/env python3
"""
Exploit script for GlacierCTF - RFC 1035.

Connects to the DNS server over TCP, sends a TXT query for
flag.example.com, reconstructs the PNG from the TXT answer,
and saves it as remote_flag.png.
"""

import socket
import struct

HOST = "challs.glacierctf.com"
PORT = 13381
DOMAIN = "flag.example.com"


def build_dns_query(name: str) -> bytes:
    """
    Build a minimal DNS query for a TXT record for the given name.
    """
    # QNAME is a sequence of labels: [len(label), label bytes] ... 0x00
    parts = name.split(".")
    qname = b"".join(struct.pack("B", len(p)) + p.encode() for p in parts) + b"\x00"

    # Header: ID, flags, QDCOUNT, ANCOUNT, NSCOUNT, ARCOUNT
    # ID: 0xbee5 (arbitrary), flags: 0x0100 (standard query, recursion desired)
    header = struct.pack(">HHHHHH", 0xBEE5, 0x0100, 1, 0, 0, 0)

    # Question: QTYPE=TXT(16), QCLASS=IN(1)
    question = qname + struct.pack(">HH", 16, 1)
    return header + question


def dns_query_tcp(host: str, port: int, message: bytes) -> bytes:
    """
    Send a DNS message over TCP and return the raw DNS response.
    DNS over TCP prefixes each message with a 2-byte length field.
    """
    length_prefix = struct.pack(">H", len(message))

    with socket.create_connection((host, port), timeout=5) as s:
        # Send length + message
        s.sendall(length_prefix + message)

        # First read 2-byte length of the response
        raw_len = s.recv(2)
        if len(raw_len) < 2:
            raise RuntimeError("Short read on response length")
        (resp_len,) = struct.unpack(">H", raw_len)

        # Then read exactly resp_len bytes
        data = b""
        while len(data) < resp_len:
            chunk = s.recv(resp_len - len(data))
            if not chunk:
                break
            data += chunk

    if len(data) != resp_len:
        raise RuntimeError("Did not receive full DNS response")
    return data


def extract_txt_png(resp: bytes) -> bytes:
    """
    Very small DNS parser:
    - Skip header and question.
    - Read first answer.
    - Extract TXT RDATA and concatenate all TXT chunks.
    Returns the raw PNG bytes contained in the TXT record.
    """
    # DNS header is 12 bytes
    off = 12

    # Skip Question name (QNAME): labels until zero byte
    while resp[off] != 0:
        off += 1 + resp[off]
    off += 1  # skip the zero-length label byte

    # Skip QTYPE (2 bytes) + QCLASS (2 bytes)
    off += 4

    # Now at the beginning of the Answer section.
    # Skip NAME in the answer (usually a compression pointer).
    if resp[off] & 0xC0 == 0xC0:
        # Compressed name: 2-byte pointer
        off += 2
    else:
        # Uncompressed name (not expected here, but handle for completeness)
        while resp[off] != 0:
            off += 1 + resp[off]
        off += 1

    # TYPE (2) + CLASS (2) + TTL (4) + RDLENGTH (2)
    _rtype, _rclass, _ttl, rdlength = struct.unpack(">HHIH", resp[off:off + 10])
    off += 10

    # RDATA for TXT: one or more length-prefixed strings
    rdata = resp[off:off + rdlength]
    out = b""
    i = 0
    while i < len(rdata):
        length = rdata[i]
        i += 1
        out += rdata[i:i + length]
        i += length

    return out


def main() -> None:
    print(f"[+] Building TXT query for {DOMAIN}")
    query = build_dns_query(DOMAIN)

    print(f"[+] Sending DNS-over-TCP query to {HOST}:{PORT}")
    resp = dns_query_tcp(HOST, PORT, query)

    print("[+] Extracting PNG bytes from TXT answer")
    png_bytes = extract_txt_png(resp)

    out_name = "remote_flag.png"
    with open(out_name, "wb") as f:
        f.write(png_bytes)

    print(f"[+] Saved {len(png_bytes)} bytes to {out_name}")
    print("[+] Open the PNG and read the flag :)")


if __name__ == "__main__":
    main()
```

---

## 6. Why this works

- The challenge binary checks for a TCP DNS query with:
  - Name `flag.example.com`
  - Type TXT
- It responds with a TXT record whose payload is the bytes of `flag.png`, split in length‑prefixed chunks as required by the DNS TXT format.
- Our script:
  - Builds the exact query the server expects.
  - Speaks DNS over TCP correctly (length prefix + DNS message).
  - Parses just enough of the response to get the TXT RDATA.
  - Reassembles the PNG bytes and writes them to `remote_flag.png`.

Opening `remote_flag.png` reveals the flag:

`gctf{RFC1035_DnS0v3r_TCP_1s_gr34t626ca30d6151c8}`

---

## 7. Notes and cleanup

- If you ran the binary locally (e.g., `./app -listen :8053`), stop it after testing.
- Remove temporary files like `/tmp/rfc_app.log`, `/tmp/local_flag.png`, and any test images you created if you want to clean up your environment.

This write‑up should give new CTF players a gentle introduction to:

- Reading challenge binaries at a high level.
- Understanding DNS over TCP.
- Manually crafting a minimal DNS query and parsing the response to extract hidden data.
