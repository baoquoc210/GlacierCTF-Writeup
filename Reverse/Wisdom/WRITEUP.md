# Write-up_GlacierCTF 2025 Reverse Wisdom

### Overview
The challenge gives a 64-bit ELF binary `challenge` that asks for input:

```text
Enter thy wisdom:
Unwise...
```

If we enter the correct flag, it prints:

```text
You are very wise!
```

Flag format: `gctf{.*}`.

---

### 1. Quick binary reconnaissance

First, inspect the binary:

```bash
file challenge
./challenge
strings challenge | grep -i gctf
```

There is no visible `gctf{` string, so the flag is likely stored in an encoded form or derived at runtime.

Disassembling with `objdump`:

```bash
objdump -d -M intel challenge | less
```

We quickly spot two important functions: `main` and `check_flag`.

---

### 2. Understanding `main`

Disassembly around `main`:

```asm
0000000000400536 <main>:
  400536: 53                      push   rbx
  400537: 48 83 ec 40             sub    rsp,0x40
  40053b: bf f0 12 40 00          mov    edi,0x4012f0      ; "Enter thy wisdom: "
  400540: b8 00 00 00 00          mov    eax,0x0
  400545: e8 46 fe ff ff          call   400390 <printf@plt>

  40054a: 48 8b 15 ef 2a 00 00    mov    rdx,[rip+0x2aef] ; stdin
  400551: be 40 00 00 00          mov    esi,0x40         ; 64 bytes
  400556: 48 89 e7                mov    rdi,rsp          ; buffer on stack
  400559: e8 62 fe ff ff          call   4003c0 <fgets@plt>

  40056e–40057b: strip newline and compute strlen
  400577: 48 83 f8 2e             cmp    rax,0x2e         ; length == 0x2e?
  40057b: 74 15                   je     400592
  ...
  400592: 48 89 e7                mov    rdi,rsp          ; buffer as argument
  400595: e8 46 ff ff ff          call   4004e0 <check_flag>
  40059a: 85 c0                   test   eax,eax
  40059c: 74 df                   je     40057d           ; if 0, print "Unwise..."
  40059e: bf 05 13 40 00          mov    edi,0x401305     ; "You are very wise!"
  4005a3: e8 c8 fd ff ff          call   400370 <puts@plt>
```

Key points:
- It reads up to 64 characters into a stack buffer.
- It removes the trailing newline.
- It requires the input length to be exactly `0x2e` (46) characters.
- Then it calls `check_flag(input)` and prints success if the function returns `1`.

So the real logic is inside `check_flag`.

---

### 3. Analyzing `check_flag`

Disassembly of `check_flag`:

```asm
00000000004004e0 <check_flag>:
  4004e0: 48 83 ec 08             sub    rsp,0x8
  4004e4: ba 00 00 00 00          mov    edx,0x0          ; i = 0

loop:
  400500: 0f b6 04 17             movzx  eax,BYTE PTR [rdi+rdx]    ; al = input[i]
  400504: 32 82 40 13 40 00       xor    al,BYTE PTR [rdx+0x401340]; al ^= KEY[i]
  40050a: 29 d0                   sub    eax,edx                  ; al -= i
  40050c: 02 05 22 2b 00 00       add    al,BYTE PTR [rip+0x2b22] ; al += MAGIC
  400512: 88 04 17                mov    BYTE PTR [rdi+rdx],al    ; input[i] = al

  400515: 48 83 c2 01             add    rdx,0x1                  ; i++
  400519: 48 83 fa 2e             cmp    rdx,0x2e                 ; i < 46?
  40051d: 75 e1                   jne    400500                   ; loop

  40051f: be 80 13 40 00          mov    esi,0x401380             ; FLAG (target bytes)
  400524: e8 87 fe ff ff          call   4003b0 <memcmp@plt>      ; memcmp(input, FLAG, 0x2e)
  400529: 85 c0                   test   eax,eax
  40052b: 0f 94 c0                sete   al                       ; al = (memcmp==0)
  40052e: 0f b6 c0                movzx  eax,al
  400531: 48 83 c4 08             add    rsp,0x8
  400535: c3                      ret
```

Interpretation:
- The function transforms the input in-place, byte by byte.
- For each index `i` from `0` to `45`:
  1. `al = input[i]`
  2. `al ^= KEY[i]`
  3. `al -= i`
  4. `al += MAGIC`
  5. Write back to `input[i]`.
- After the loop, it compares the transformed input with a constant array `FLAG` at address `0x401380` using `memcmp`.
- If they match, it returns `1`, otherwise `0`.

So `FLAG` is the encoded value, and `KEY` + `MAGIC` define the encoding.

---

### 4. Extracting the constants (KEY, FLAG, MAGIC)

We can use `gdb` to inspect the static data at those addresses:

```bash
gdb -q ./challenge \
  -ex 'x/46xb 0x401340' \
  -ex 'x/46xb 0x401380' \
  -ex 'x/b 0x403034' \
  -ex 'quit'
```

This reveals:

- `KEY` (`0x401340`):

```text
36 d1 d9 db 89 a5 be de
5e e6 0f 12 02 1a e1 c0
0b 4c a3 b0 08 e9 a0 d0
d1 ea 88 71 23 87 d0 41
d8 04 09 a2 fd 20 02 28
0d 75 8d 66 a8 5c
```

- `FLAG` (target array, `0x401380`):

```text
af 0f 09 18 4c 47 33 44
64 0e bc 75 bd a5 d6 ee
a0 c9 22 3a b9 cf 3c d6
eb e7 fd 45 be f8 20 b0
2b 6e a7 fe 02 49 73 84
a2 78 f0 88 c2 52
```

- `MAGIC` (`0x403034`):

```text
5e
```

Now we know the exact transformation and all constants.

---

### 5. Deriving the inverse transformation

The forward transformation for each byte is:

```c
// i = index, x = original input[i], y = resulting FLAG[i]
tmp = x ^ KEY[i];
tmp = tmp - i;
tmp = tmp + MAGIC;
y = tmp;
```

We want to compute `x` given `y`, `KEY[i]`, and `MAGIC`.

Rewrite mathematically (byte operations modulo 256):

```text
tmp = (x ^ KEY[i])
tmp2 = (tmp - i)      = (tmp - i) mod 256
y    = (tmp2 + MAGIC) = (x ^ KEY[i] - i + MAGIC) mod 256
```

So:

```text
tmp2 = (y - MAGIC) mod 256
tmp  = (tmp2 + i) mod 256
x    = tmp ^ KEY[i]
```

In code form:

```python
tmp2 = (y - MAGIC) & 0xff
tmp  = (tmp2 + i) & 0xff
x    = tmp ^ KEY[i]
```

Applying this for all indices `i = 0..45` will decode the original input (the flag).

---

### 6. Writing a small decoder script

Create a quick Python script (or run it inline) to recover the flag:

```bash
python3 - << 'EOF'
key = [0x36,0xd1,0xd9,0xdb,0x89,0xa5,0xbe,0xde,
       0x5e,0xe6,0x0f,0x12,0x02,0x1a,0xe1,0xc0,
       0x0b,0x4c,0xa3,0xb0,0x08,0xe9,0xa0,0xd0,
       0xd1,0xea,0x88,0x71,0x23,0x87,0xd0,0x41,
       0xd8,0x04,0x09,0xa2,0xfd,0x20,0x02,0x28,
       0x0d,0x75,0x8d,0x66,0xa8,0x5c]

flag_t = [0xaf,0x0f,0x09,0x18,0x4c,0x47,0x33,0x44,
          0x64,0x0e,0xbc,0x75,0xbd,0xa5,0xd6,0xee,
          0xa0,0xc9,0x22,0x3a,0xb9,0xcf,0x3c,0xd6,
          0xeb,0xe7,0xfd,0x45,0xbe,0xf8,0x20,0xb0,
          0x2b,0x6e,0xa7,0xfe,0x02,0x49,0x73,0x84,
          0xa2,0x78,0xf0,0x88,0xc2,0x52]

MAGIC = 0x5e

res = []
for i, y in enumerate(flag_t):
    tmp2 = (y - MAGIC) & 0xff
    tmp  = (tmp2 + i) & 0xff
    x    = tmp ^ key[i]
    res.append(x)

print(''.join(chr(c) for c in res))
EOF
```

Output:

```text
gctf{Ke3P_g0iNg_Y0u_goT_tH1s_00055ba509ea6138}
```

This already matches the expected flag format.

---

### 7. Verifying with the original binary

To be sure, feed the recovered flag back into the binary:

```bash
printf 'gctf{Ke3P_g0iNg_Y0u_goT_tH1s_00055ba509ea6138}\n' | ./challenge
```

Program output:

```text
Enter thy wisdom: You are very wise!
```

So the flag is confirmed to be correct.

---

### 8. Final flag

```text
gctf{Ke3P_g0iNg_Y0u_goT_tH1s_00055ba509ea6138}
```
