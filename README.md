# GlacierCTF – Challenge Write‑ups

This repository contains my personal write‑ups, solve scripts, and original challenge files for selected tasks from GlacierCTF 2025.


---

## Repository Layout

Top‑level categories:

- `Crypto/` – cryptography challenges and write‑ups
- `Pwn/` – binary exploitation
- `Reverse/` – reverse‑engineering
- `web/` – web security
- `Misc/` – miscellaneous (forensics, tooling, weird protocols, etc.)

Each challenge folder typically contains:

- The original challenge artifacts (`challenge` binary / web app / files)
- Deployment helpers (e.g. `Dockerfile`, `deploy.sh`, `entrypoint.sh`)
- A solver script (`solve.py`, Go/Rust/Zig source, etc.)
- A Markdown write‑up (`WRITEUP.md` or `writeup.md`) when available

---

## Challenge Index

### Crypto

- **AES zippy**  
  - Write‑up: [`Crypto/AES zippy/WRITEUP.md`](Crypto/AES%20zippy/WRITEUP.md)  
  - Theme: Compression side‑channel + AES‑GCM nonce reuse to forge a valid ciphertext and leak the flag.

- **C.M.P.R.W**  
  - Write‑up: [`Crypto/C.M.P.R.W/WRITEUP.md`](Crypto/C.M.P.R.W/WRITEUP.md)  
  - Theme: Classical crypto / miscellaneous crypto reasoning (GlacierCTF 2024).

- **Introductory Crypto**  
  - Write‑up: [`Crypto/Introductory Crypto/writeup.md`](Crypto/Introductory%20Crypto/writeup.md)  
  - Theme: AES‑CBC bit‑flipping via IV manipulation; the write‑up is based on the “AES (Authentic Engagement Solutions)” challenge.

- **Noisy Neighbour**  
  - Write‑up: [`Crypto/Noisy Neighbour/writeup.md`](Crypto/Noisy%20Neighbour/writeup.md)  
  - Theme: Recovering RSA secrets (φ and the factors) from a “noisy” setup, then decrypting AES‑CTR.

- **Secret Sharing Platfrom**  
  - Write‑up: [`Crypto/Secret Sharing Platfrom/WRITEUP.md`](Crypto/Secret%20Sharing%20Platfrom/WRITEUP.md)  
  - Theme: Flask web app around HOTP/TOTP secrets and “secret sharing”; analysis and exploitation of the platform logic.

- **hypercube**  
  - Write‑up: [`Crypto/hypercube/WRITEUP.md`](Crypto/hypercube/WRITEUP.md)  
  - Theme: Custom cipher + cube‑attack style reasoning; includes Rust source and a detailed beginner‑friendly explanation.

---

### Pwn

- **Introductory pwn**  
  - Folder: `Pwn/Introductory pwn/`  
  - Contains the challenge source (`main.c`), payloads, and a small `README.md` explaining the task.

- **Writergate Warmup**  
  - Write‑up: [`Pwn/Writergate Warmup/writeup.md`](Pwn/Writergate%20Warmup/writeup.md)  
  - Theme: Intro pwn focused on I/O buffering and unintended leaks, with a step‑by‑step exploit and Python solve script.

---

### Reverse

- **Introductory rev challenge**  
  - Write‑up: [`Reverse/Introductory rev challenge/writeup.md`](Reverse/Introductory%20rev%20challenge/writeup.md)  
  - Theme: First‑steps reverse engineering a simple ELF and recovering the correct flag.

- **Wisdom**  
  - Write‑up: [`Reverse/Wisdom/WRITEUP.md`](Reverse/Wisdom/WRITEUP.md)  
  - Theme: Reverse a 64‑bit ELF, understand the verification logic, then invert the transformation to recover the flag.

- **guessy‑timezones**  
  - Write‑up: [`Reverse/guessy-timezones/WRITEUP.md`](Reverse/guessy-timezones/WRITEUP.md)  
  - Theme: Reverse a menu‑driven binary that uses timezones/magic numbers; includes a full walkthrough and exploit script.

---

### Web

- **Glacier AI Store**  
  - Write‑up: [`web/Glacier AI Store/GLACIER_AI_STORE_WRITEUP.md`](web/Glacier%20AI%20Store/GLACIER_AI_STORE_WRITEUP.md)  
  - Theme: “AI‑driven” store where you talk to a chatbot; the write‑up explains how to reason about the navigation and exploit the app.

- **Glacier Profiles**  
  - Write‑up: [`web/Glacier Profiles/writeup.md`](web/Glacier%20Profiles/writeup.md)  
  - Theme: Hidden `phpinfo()` debug feature + SPX profiler; using profiling data as a side channel to brute‑force a password.

- **Glacier ToDo**  
  - Write‑up: [`web/Glacier ToDo/WRITEUP.md`](web/Glacier%20ToDo/WRITEUP.md)  
  - Theme: Path traversal in usernames to write arbitrary files into the webroot, turning todo entries into a PHP web shell.

---

### Misc

- **findme v2**  
  - Write‑up: [`Misc/findme v2/writeup.md`](Misc/findme%20v2/writeup.md)  
  - Theme: Misc/forensics around a PDF and hidden image; gentle introduction to file inspection and extraction.

- **gitresethard**  
  - Write‑up: [`Misc/gitresethard/WRITEUP.md`](Misc/gitresethard/WRITEUP.md)  
  - Theme: Digging through a bare Git repository, recovering dangling commits/objects, and decrypting an embedded flag.

- **Repo Viewer**  
  - Write‑up: [`Misc/Repo Viewer/WRITEUP.md`](Misc/Repo%20Viewer/WRITEUP.md)  
  - Theme: Service that accepts a git bundle and runs `less README.md`; exploitation via crafted git repositories.

- **Repo Viewer Revenge**  
  - Write‑up: [`Misc/Repo Viewer Revenge/writeup.md`](Misc/Repo%20Viewer%20Revenge/writeup.md)  
  - Theme: Archive and symlink tricks combined with subtle gzip differences to achieve the desired file layout and get the flag.

- **RFC 1035**  
  - Write‑up: [`Misc/RFC 1035/WRITEUP.md`](Misc/RFC%201035/WRITEUP.md)  
  - Theme: DNS over TCP (RFC 1035); crafting and parsing raw DNS packets to extract the flag.

- **typstmk**  
  - Write‑up: [`Misc/typstmk/WRITEUP.md`](Misc/typstmk/WRITEUP.md)  
  - Theme: Typst + misconfigured `--root` behavior; abusing two compile passes and a timings JSON to exfiltrate `/flag.txt`.

---

## Write‑up Naming Check

Below is a quick cross‑check between **folder names** and the **challenge names used in the write‑ups**:

| Folder                                         | Write‑up title / name                                          | Status / Notes                                                                 |
|-----------------------------------------------|----------------------------------------------------------------|-------------------------------------------------------------------------------|
| `Crypto/AES zippy`                            | “GlacierCTF 2025 – ‘AES zippy’ write‑up”                      | Matches folder name.                                                          |
| `Crypto/C.M.P.R.W`                            | “GlacierCTF 2024 – C.M.P.R.W Write‑up”                        | Matches folder name.                                                          |
| `Crypto/Introductory Crypto`                  | “GlacierCTF 2024 – AES (Authentic Engagement Solutions)”      | **Content name does not mention “Introductory Crypto”.**                      |
| `Crypto/Noisy Neighbour`                      | “Noisy Neighbour – Writeup”                                   | Matches folder name.                                                          |
| `Crypto/Secret Sharing Platfrom`              | “GlacierCTF 2025 – ‘Secret Sharing Platform’ Write‑up”        | Same challenge, but folder spells `Platfrom` vs `Platform` in the write‑up.  |
| `Crypto/hypercube`                            | “GlacierCTF 2025 – hypercube (Crypto) Write‑up”               | Matches folder name.                                                          |
| `Misc/findme v2`                              | “Glacier CTF – Misc: findme v2”                               | Matches folder name.                                                          |
| `Misc/gitresethard`                           | “Git Reset Hard (Misc) – Beginner‑Friendly Write‑up”          | Matches concept; folder uses slug `gitresethard`.                             |
| `Misc/Repo Viewer`                            | “GlacierCTF 2024 – Misc: Repo Viewer”                         | Matches folder name.                                                          |
| `Misc/Repo Viewer Revenge`                    | “GlacierCTF 2024 – Repo Viewer Revenge (Misc)”                | Matches folder name.                                                          |
| `Misc/RFC 1035`                               | “Challenge: ‘RFC 1035’ (GlacierCTF)”                          | Matches folder name.                                                          |
| `Misc/typstmk`                                | “typstmk write‑up”                                            | Matches folder name.                                                          |
| `Pwn/Writergate Warmup`                       | “Writergate Warmup – Beginner‑Friendly Writeup”               | Matches folder name.                                                          |
| `Reverse/Introductory rev challenge`          | “Introductory Reverse Challenge Write‑Up”                     | Matches (minor `rev` vs `Reverse` wording).                                   |
| `Reverse/Wisdom`                              | “Glacier CTF – Reverse: Wisdom (Write‑up)”                    | Matches folder name.                                                          |
| `Reverse/guessy-timezones`                    | “Reverse: *guessy-timezones* Write‑up”                        | Matches folder name.                                                          |
| `web/Glacier AI Store`                        | “Glacier AI Store – Beginner‑Friendly Write‑Up”               | Matches folder name.                                                          |
| `web/Glacier Profiles`                        | “Glacier Profiles – Beginner‑Friendly Walkthrough”            | Matches folder name.                                                          |
| `web/Glacier ToDo`                            | “Glacier TODO Web Challenge Writeup”                          | Matches concept (`ToDo` vs `TODO` is just capitalization).                    |

If you want **strict** matching between folder names and the text in the write‑ups, the main ones to consider adjusting are:

- `Crypto/Introductory Crypto` (write‑up still talks about “AES (Authentic Engagement Solutions)”)
- `Crypto/Secret Sharing Platfrom` (folder typo vs “Platform” in the write‑up title)

---

## How to Use This Repo

- Browse to a category (`Crypto/`, `Pwn/`, etc.).
- Open a challenge folder and read the `WRITEUP.md` / `writeup.md` first.
- Check the accompanying source or `solve.py` if you want to reproduce the exploit.
- Many challenges also include Docker files and deploy scripts if you want to spin up the original environment locally.

Feel free to adapt this structure or wording to match your personal style before publishing on GitHub.

