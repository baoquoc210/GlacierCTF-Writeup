# Write-up_GlacierCTF 2025 Crypto AES zippy

Idea in one sentence
--------------------
We use a compression side‑channel to **guess hidden bytes** of an admin log (nonce + tag), then abuse a **nonce‑reuse bug in AES‑GCM** plus some simple math to forge a valid ciphertext that makes the server print the flag.


1. Understanding the service
----------------------------
The challenge gives us a TCP service with two actions:

- `0) encrypt`: We send:
  - a plaintext (hex‑encoded),
  - a nonce (hex‑encoded).
  The server encrypts our data with AES‑GCM and returns the ciphertext, tag and how much “storage” is left.

- `1) decrypt`: We send:
  - a ciphertext, nonce and tag (all hex‑encoded),
  and if everything is valid, the server prints some logs and can eventually reveal the flag.

Internally the server also keeps **admin logs**. One of those admin logs is an encryption of:

- plaintext: `Hello GlacierCTF`
- key: same key as the user
- nonce: random, but important
- tag: the GCM authentication tag for that admin message

The admin nonce and tag are **secret**, but they are stored as base64 text inside the logs.


2. The compression side‑channel
------------------------------
Before answering an encrypt request, the server creates a big string roughly like:

- `ADMIN_LOGS || NORMAL_LOGS || our_current_request`

Then it compresses this whole thing with gzip and tells us the compressed size (hidden inside the “Storage left” line).

Key observation:

- Compression works better when there are repeated substrings.
- So if we send input that **matches part of the hidden logs**, the compressed size becomes **smaller**.

This gives us a classic **compression oracle** (similar to the CRIME / BREACH attacks).

In the logs there are lines like:

- `[+] Nonce: <base64 value>`
- `[+] Tag:   <base64 value>`

We do not see those lines directly, but we can try to **guess** the base64 value one character at a time:

1. Choose a prefix we know exists in the logs, e.g. `"[+] Nonce: "`.
2. To recover the first unknown character:
   - For every possible base64 character, send a plaintext
     `" [ ] Nonce: " + guessed_chars_so_far + candidate_char`.
   - For each candidate, the server compresses its logs + our plaintext and returns the length.
   - The candidate with the **smallest compressed size** is the most likely to match the secret log.
3. Append that winning character to our guess and move on to the next position.

Doing this 22 times gives us the 22‑character base64 nonce string (we add `==` padding at the end to get 16 bytes).
We repeat the exact same trick for the `[+] Tag: ` line to get the admin tag.

In code, this logic is implemented by `leak_field()` in `solve.py`.


3. Nonce reuse in AES‑GCM
-------------------------
AES‑GCM uses:

- a secret key `K`,
- a nonce `N`,
- a “hash subkey” `H` derived from `K`,
- and a special block `E_K(J0)` derived from the nonce.

If you encrypt **two different messages with the same key and the same nonce**, this is called **nonce reuse** and completely breaks GCM’s security.

The bug in this challenge:

- The server **should** remember which nonces it has used and refuse to encrypt again with the same nonce.
- It does that for user requests, but **it forgets to add the admin nonce** to the “used nonces” list.
- So after we recover the admin nonce via the compression oracle, we can **call encrypt again using that exact nonce**.

We do:

- encrypt our own plaintext `b"A"*16` (16 bytes of ASCII `A`) with the **admin nonce**.
- The server returns `(C2, Tag2)`.

Since AES‑GCM is basically “XOR with a keystream” plus a tag, we can get the keystream for that block:

- `keystream = C2 XOR "A"*16`

Now we know the keystream the admin used for their message as well.


4. Reconstructing the admin ciphertext
--------------------------------------
The admin plaintext is known: `ADMIN_PT = b"Hello GlacierCTF"` (16 bytes).

For a one‑block message, AES‑GCM ciphertext is:

- `C = P XOR keystream`

So we can reconstruct the admin ciphertext:

- `C1 = ADMIN_PT XOR keystream`

We also know:

- `C2`, our ciphertext for `"A"*16`
- `Tag1`: the admin tag (from the logs, leaked via compression)
- `Tag2`: our tag from the second encryption (nonce reused)


5. Using one‑block GCM math (short version)
-------------------------------------------
For new players: you don’t need to understand all the finite‑field math details to follow the idea. The important part is:

- For one‑block messages, GCM’s tag is a simple function of:
  - the hash key `H`,
  - the ciphertext block, and
  - the block `E_K(J0)` (a secret derived from the key + nonce).

Because we have:

- same key and nonce,
- two different plaintexts (admin’s and ours),
- their ciphertexts and tags,

we can write simple equations relating `Tag1`, `Tag2`, `C1`, `C2`, and `H`.

From those, it is possible to:

1. Recover the hash key `H`.
2. Compute `E_K(J0)` using the admin ciphertext and tag.

In the code, this is done using helper functions:

- `gf_mul`, `gf_inv`, `gf_square`, `gf_sqrt` implement arithmetic in the finite field used by GCM.
- `ghash()` recomputes the GHASH value for a given `H`, associated data `AD`, and ciphertext.

Once we know `H` and `E_K(J0)`, we can create a **valid tag for any 16‑byte ciphertext we want** (for this nonce).


6. Forging a ciphertext that reveals the flag
--------------------------------------------
We want the server to decrypt something that makes it read the flag. The challenge uses a special admin plaintext:

- `ADMIN_SECRET = b"Glacier CTF Open"`

When the server decrypts a message containing this admin secret with a valid tag, the code path eventually prints `/flag.txt`.

We already know the keystream for this nonce from earlier. So we can:

1. Create a forged ciphertext block:
   - `forged_ct = ADMIN_SECRET XOR keystream[:len(ADMIN_SECRET)]`
2. Compute the correct GHASH value for this ciphertext with the recovered `H`.
3. Add back `E_K(J0)` to get a valid tag:
   - `forged_tag = E_K(J0) XOR GHASH(H, AD, forged_ct)`

This gives us `(forged_ct, admin_nonce, forged_tag)` that the server will happily accept and decrypt.

Finally, we send these three values to the `decrypt` option of the service, and the server prints the contents of `/flag.txt` – our flag.


7. Using the ready‑made exploit script
-------------------------------------
All of the above steps are implemented in `solve.py`. You do **not** need to re‑implement the math by hand during the CTF.

Usage:

```bash
python3 solve.py challs.glacierctf.com 13373
```

What the script does step‑by‑step:

1. Connects to the remote service.
2. Uses the compression oracle (`leak_field`) to recover:
   - the admin nonce (base64 → bytes),
   - the admin tag (base64 → bytes).
3. Reuses the admin nonce to encrypt `"A"*16` and derives the keystream.
4. Reconstructs the admin ciphertext `C1` for `Hello GlacierCTF`.
5. Uses one‑block GCM math to recover:
   - the hash key `H`,
   - `E_K(J0)`.
6. Forges a ciphertext + tag for `ADMIN_SECRET`.
7. Calls `decrypt` with the forged values and prints the final output (including the flag).

If everything works, you will see something like:

```text
Ciphertext:
> Nonce:
> Tag:
> gctf{...flag...}
```


8. Flag
-------
Actual flag obtained from the remote instance:

```text
gctf{ZiPPY_iS_0UT_heRE_5NItchin6_on_@lL_tHE_nONC3s}
```
