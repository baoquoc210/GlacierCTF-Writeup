# Write-up_GlacierCTF 2025 Reverse guessy-timezones

### Challenge summary

- Binary: `challenge` (64‑bit ELF, dynamically linked, not stripped).
- Remote: `nc challs.glacierctf.com 13386`
- Goal: Find the correct “magic number” to win the prize (the flag).
- Flag format: `gctf{...}`

The program is presented as a “timezone clock app” that also lets you guess a magic number to win a flag.

---

## 1. First look at the binary

Files in the challenge directory:

- `challenge` – the main ELF binary.
- `flag.txt` – contains a fake flag locally.
- `sha256sum` – hashes for the files.

Running `strings challenge` reveals a lot of useful text:

- Menu commands: `help`, `zones`, `time`, `solve`, `exit`, `quit`
- Messages about a “magic number” and the flag
- Time format strings: `%Y-%m-%d %H:%M:%S %Z` and `%Y%m%d%H%M%S`
- A list of timezones.
- A path `/flag.txt`.
- Very important debug strings:
  - `THIS IS THE STRING: %s`
  - `THIS IS THE SEED: %d`

Those last two are a big hint that something related to randomness and seeding is going on.

---

## 2. Understanding the menu flow

Using `objdump -d ./challenge` or a disassembler, we can follow `main`:

- It prints a welcome banner and a help message.
- Then it enters a loop:
  - Read a line from stdin.
  - Strip the newline.
  - Compare the command against:
    - `"help"` → print help text.
    - `"zones"` → print list of timezones.
    - `"time"` → ask for a timezone and show the time.
    - `"solve"` → ask for the magic number and check it.
    - `"exit"` / `"quit"` → exit.
    - Anything else → print “Unknown command”.

So the interesting actions are:

- `time`: somehow related to timezones and (as we’ll see) seeding randomness.
- `solve`: where the magic number is checked and the flag is printed if correct.

---

## 3. The core logic: `printTimeAndSetWinningNumber`

The disassembly shows a function called `printTimeAndSetWinningNumber` that is called from the `"time"` command handling.

The rough behavior (based on the disassembly) is:

1. `setenv("TZ", <chosen_timezone>, 1);`
2. `tzset();`
3. `localtime(&time_value);`
4. `strftime` with format `%Y-%m-%d %H:%M:%S %Z` into a buffer → printed as a nicely formatted time.
5. Another `strftime` with format `%Y%m%d%H%M%S` into a secondary string buffer.
6. Convert that string to a number using `strtol`.
7. Print:
   - `THIS IS THE STRING: <the 14-digit time string>`
   - `THIS IS THE SEED: <the integer value>`
8. Call `srand(seed);`
9. Call `rand()` and store the result in the global variable `winning_number`.

So every time you use the `time` command with a valid timezone:

- The program deterministically constructs a 14-digit string representation of the current time in that timezone (`YYYYMMDDHHMMSS`).
- It uses that as a seed for the C PRNG (`srand`).
- It generates exactly one random number with `rand()`.
- That random number is saved as `winning_number`.

Also, because of the debug messages, the seed is printed directly in the output – which makes our job even easier.

---

## 4. The `solve` logic

When the user types `solve`:

1. The program first checks if `winning_number` is non-zero.
   - If `winning_number == 0`, it prints:
     - `Not so fast! Please test my app before you attempt to solve!`
     - This means you must call `time` at least once before you can solve.
2. If `winning_number != 0`:
   - It prompts: `Enter the magic number:`
   - Reads a line, converts it with `strtol` to an integer.
   - Compares the user input to `winning_number`.
     - If equal: prints the “you weren’t supposed to get it” text and then prints the flag from `/flag.txt`.
     - If not equal: prints `Sorry, that is not the correct number. Try again.`

So, conceptually:

- `winning_number = rand()` seeded by a value derived from the current time string.
- `solve` just compares your input to `winning_number`.

If there were no debug prints, we would have to reconstruct the seed from the timestamp. With the debug prints, we can simply read the printed seed and emulate `rand()` ourselves.

---

## 5. Local vs remote behavior

Locally:

- The binary tries to open `/flag.txt`.
- On our local environment, `/flag.txt` doesn’t exist (or is protected), so even if we guess the right number, we only see either:
  - A fake flag from the local `flag.txt`, or
  - An error if it fails to open `/flag.txt`.

On the remote server:

- `/flag.txt` contains the real flag.
- We must attack the actual service at `challs.glacierctf.com:13386`.

---

## 6. Interacting with the remote service

Connecting with `nc`:

```bash
nc challs.glacierctf.com 13386
```

We see the same menu. If we type:

```text
time
Europe/Vienna
```

the server responds with something like:

```text
Time in Europe/Vienna       : 2025-11-22 18:19:16 Europe

THIS IS THE STRING: 20251122181916
THIS IS THE SEED: 351381276
```

Now we know the **exact seed** that was used for `srand`.

---

## 7. Exploit idea

Given:

- Seed `S` printed as `THIS IS THE SEED: S`.
- `winning_number` is generated as:

```c
srand(S);
int winning_number = rand();
```

We can replicate this on our side using the same C standard library implementation of `rand()` (glibc on Linux). Then we simply send that `winning_number` back via the `solve` command.

In other words:

1. Connect to the service.
2. Send `time`, then a valid timezone (e.g. `Europe/Vienna`).
3. Parse the output to extract the seed `S`.
4. Call `srand(S); rand();` locally to compute the same `winning_number`.
5. Send `solve`, then the `winning_number`.
6. Receive the flag.

This is a classic example of **predictable PRNG due to known seed** – and here the seed is literally printed as debug output.

---

## 8. Automating the exploit (Python)

We can implement the logic in Python using `socket` and `ctypes` to call glibc’s `srand` and `rand` exactly like the binary does:

High-level steps:

1. Connect with `socket.create_connection((HOST, PORT))`.
2. Read until we see the prompt `> `.
3. Send:
   - `time\n`
   - Then read until the timezone prompt and send e.g. `Europe/Vienna\n`.
4. Read until the next prompt `> ` and capture the entire output chunk.
5. Use a regular expression to extract the seed:
   - e.g. `r"THIS IS THE SEED: (\d+)"`.
6. Use `ctypes` to load `libc.so.6`, then:

   ```python
   libc = ctypes.CDLL('libc.so.6')
   libc.srand(ctypes.c_uint(seed))
   winning = libc.rand()
   ```

7. Send `solve\n`, read until the `Enter the magic number:` prompt.
8. Send the computed `winning` followed by `\n`.
9. Read the rest of the output – which contains the flag.

Running such a script against the challenge host produces the success message and the real flag.

---

## 9. Final flag

From the remote service, after performing the above steps, we get:

```text
Anyways, here is your flag: gctf{S33ded_P5eud0_R4nd0mn3ss_1s_4lw4ys_b4d!}
```

So the flag is:

`gctf{S33ded_P5eud0_R4nd0mn3ss_1s_4lw4ys_b4d!}`

---

## 10. Takeaways

- Seeding a PRNG with predictable values (like a timestamp) is dangerous.
- Printing the seed or internal state makes it trivial to reproduce the PRNG output.
- If a “magic number” or token is generated from such a PRNG, an attacker can:
  - Recover the seed.
  - Recompute the “secret” locally.
  - Bypass any guessing game logic and retrieve sensitive information (like the flag).
