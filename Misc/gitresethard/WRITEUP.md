# Write-up_GlacierCTF 2025 Misc gitresethard

This challenge gives you a Git repository where the real flag has been “deleted”.
Your goal is to use Git to find the hidden history and then decrypt the flag.

---

## 1. Unpack the files

From the CTF you receive an archive, for example:

```bash
tar xzf gitresethard.tar.gz
cd gitresethard
# inside there is another archive that contains the bare Git repo
tar xzf repo.tar.gz
```

After this, you should have a folder structure like:

- `gitresethard/repo` – the **bare** Git repository (no normal files, only `.git` data)
- `gitresethard/sha256sum` – checksum of `repo.tar.gz`

Because the repo is bare, we cannot `cd` into it and see files directly;
we must use `git --git-dir=repo ...` for all Git commands.

---

## 2. Look at the visible history

```bash
cd gitresethard
git --git-dir=repo log --oneline --decorate --graph --all
```

You only see one commit:

- Commit `7a5f0a6` with some normal files (nothing that looks like a flag)

So the flag is probably in some “hidden” or deleted commit.

---

## 3. Find hidden / dangling commits with `git fsck`

Git keeps old objects (commits, files, etc.) even if they are no longer reachable
from any branch. These are called **dangling** objects.

We can ask Git to list them:

```bash
git --git-dir=repo fsck --full
```

Output:

```text
dangling commit 6a81c76ebba614823433d7caf0ea7e523a998fcb
```

This means there is an extra commit with hash
`6a81c76ebba614823433d7caf0ea7e523a998fcb` that is not on any branch,
but still stored in the repo.

---

## 4. Inspect the dangling commit

First, see what this commit changed:

```bash
git --git-dir=repo show --stat --oneline 6a81c76ebba614823433d7caf0ea7e523a998fcb
```

We learn that it added a file:

- `carpet/shit`

Now show the contents of that file:

```bash
git --git-dir=repo show 6a81c76ebba614823433d7caf0ea7e523a998fcb:carpet/shit
```

Output:

```bash
#!/bin/bash

openssl enc -d -aes-256-cbc -pbkdf2 -pass pass:tJnAQZQF2bKx4 -in <(base64 -d <(echo "U2FsdGVkX18liMZqk4AiqSRX5HZpfrnZAmrfRaS1UztVewZqjgX1wTHCNNj2H5crA/0VUhBXMk9bo/N/lKfFPQ==")) -A -out -
```

This script:

- Decodes a Base64 string
- Decrypts it with AES‑256‑CBC using OpenSSL
- Uses the password `tJnAQZQF2bKx4`
- Prints the decrypted result to standard output

So the Base64 + AES‑encrypted blob must contain the flag.

---

## 5. Decrypt the blob (manual way)

We can simply run the script content:

```bash
openssl enc -d -aes-256-cbc -pbkdf2 -pass pass:tJnAQZQF2bKx4 \
  -in <(base64 -d <(echo "U2FsdGVkX18liMZqk4AiqSRX5HZpfrnZAmrfRaS1UztVewZqjgX1wTHCNNj2H5crA/0VUhBXMk9bo/N/lKfFPQ==")) -A -out -
```

This prints the flag.

---

## 6. Automated solve script

To make life easier (and for re‑running the challenge quickly),
we can automate everything in a small script.

This repository now includes `solve.sh` in the root folder.
It will:

1. Run `git fsck` on the bare repo to find the dangling commit
2. Extract `carpet/shit` from that commit
3. Pipe it into `bash` to decrypt and print the flag

Usage from the directory that contains `gitresethard`:

```bash
chmod +x solve.sh
./solve.sh
```

If your bare repo lives somewhere else, pass the path explicitly:

```bash
./solve.sh /path/to/repo
```

The script will output the flag at the end.

---

## Final Flag

```text
gctf{0113_wh0_g1t_r3s3t3d_th3_c4t_4789}
```
