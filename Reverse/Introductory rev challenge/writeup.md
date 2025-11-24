# Write-up_GlacierCTF 2025 Reverse Introductory rev challenge

## Challenge Overview

- Provided file: `challenge`
- Type: 64‑bit ELF, dynamically linked, stripped
- Goal: Find the correct flag in the format `gctf{.*}`

## Step 1 – Quick Recon

First, identify the binary type:

```bash
file challenge
```

Output (simplified):

```text
challenge: ELF 64-bit LSB executable, x86-64, dynamically linked, stripped
```

Next, look for any obvious strings:

```bash
strings -n 4 challenge | head -n 100
```

We immediately see many flag‑looking strings:

```text
gctf{318259a6_w3lc0m3_t0_r3v_e8187d73}
gctf{49a12f66_w3lc0m3_t0_r3v_d4457a83}
...
gctf{bd88c4d4_w3lc0m3_t0_r3v_574dc8aa}
...
Enter flag:
Correct
Incorrect
```

So the binary clearly contains a *list* of possible flags and checks the user input against exactly one of them.

## Step 2 – Disassemble the Binary

Since the binary is stripped (no symbol names), we use `objdump` to see the assembly:

```bash
objdump -d -M intel challenge > challenge.S
```

Open `challenge.S` in an editor and look near the end of the main function. The interesting code region is around `0x400cf0`:

```asm
400cee:  call   400370 <puts@plt>        ; prints "Enter flag: "
400cf3:  mov    rdx,QWORD PTR [rip+0x4356] ; stdin
400cfa:  lea    rax,[rbp-0x750]
400d01:  mov    esi,0x100
400d06:  mov    rdi,rax
400d09:  call   400390 <fgets@plt>      ; read input

400d0e:  lea    rax,[rbp-0x750]
400d15:  mov    esi,0xa
400d1a:  mov    rdi,rax
400d1d:  call   400380 <strchr@plt>     ; look for '\n'
400d22:  mov    QWORD PTR [rbp-0x8],rax
400d26:  cmp    QWORD PTR [rbp-0x8],0x0
400d2b:  je     400d34
400d2d:  mov    rax,QWORD PTR [rbp-0x8]
400d31:  mov    BYTE PTR [rax],0x0      ; replace '\n' with '\0'

400d34:  mov    rdx,QWORD PTR [rbp-0x500] ; pointer to the **correct flag**
400d3b:  lea    rax,[rbp-0x750]           ; user input buffer
400d42:  mov    rsi,rdx
400d45:  mov    rdi,rax
400d48:  call   4003a0 <strcmp@plt>       ; strcmp(input, correct_flag)
400d4d:  test   eax,eax
400d4f:  jne    400d5d
400d51:  mov    edi,0x402f6c
400d56:  call   400370 <puts@plt>        ; "Correct"
400d5b:  jmp    400d67
400d5d:  mov    edi,0x402f74
400d62:  call   400370 <puts@plt>        ; "Incorrect"
```

Key point: the comparison uses whatever string pointer is stored at `[rbp-0x500]`. Earlier in the same function there is a long sequence of instructions filling many stack slots with addresses of flag strings, including `[rbp-0x500]`.

## Step 3 – Find Which Flag `[rbp-0x500]` Points To

We already know all the candidate flags live in the `.rodata` section. We can see their addresses with:

```bash
strings -t x challenge | grep 'gctf{' | head
```

Example snippet:

```text
   19a8 gctf{bd88c4d4_w3lc0m3_t0_r3v_574dc8aa}
   ...
```

The hexadecimal offset (here `0x19a8`) is relative to the start of the file’s `.rodata` region in memory; in the disassembly, those get shown as full addresses like `0x4019a8`.

Looking back in the disassembly where the stack slots are initialized, we find that `[rbp-0x500]` is set to the address `0x4019a8`. Cross‑checking with the `strings -t x` output shows:

- `0x4019a8` → `gctf{bd88c4d4_w3lc0m3_t0_r3v_574dc8aa}`

Therefore, when `strcmp` is called, it is effectively doing:

```c
strcmp(user_input, "gctf{bd88c4d4_w3lc0m3_t0_r3v_574dc8aa}");
```

If they match exactly, it prints `"Correct"`, otherwise `"Incorrect"`.

## Step 4 – Verify the Flag

Finally, we just test this candidate against the binary:

```bash
./challenge
Enter flag:
gctf{bd88c4d4_w3lc0m3_t0_r3v_574dc8aa}
```

Output:

```text
Enter flag:
Correct
```

So the correct flag is:

```text
gctf{bd88c4d4_w3lc0m3_t0_r3v_574dc8aa}
```

## Summary

- The binary contains many fake flags in `.rodata`.
- The code initializes a table of pointers to these strings on the stack.
- Only one of those pointers (at `[rbp-0x500]`) is used in the final `strcmp` against user input.
- That pointer resolves to `gctf{bd88c4d4_w3lc0m3_t0_r3v_574dc8aa}`, which is the real flag.

This is a classic introductory reverse‑engineering challenge: learn to use `strings`, identify the input handling and comparison, and trace which constant is actually used for validation.
