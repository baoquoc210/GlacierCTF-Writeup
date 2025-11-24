# Write-up_GlacierCTF 2025 Crypto hypercube

This is a step‑by‑step write‑up aimed at newer CTF players.  
I’ll first explain what the service does in simple terms, then the basic idea of the cube attack we used, and finally how the Python script ties it all together.

Flag we got:

`gctf{x0ring_d03s_n0+_incr34s3_4lg3br4ic_d3gr33}`

---

## 1. Challenge overview

The server runs a binary that:

1. Picks a random 16‑byte key `K` (never shown).
2. Lets you send any plaintext (multiple of 16 bytes, up to a limit).
3. For each 16‑byte block, it computes:
   ```text
   CT = Ascon(K, PT) ⊕ AES(K, PT) ⊕ SHA256(K, PT) ⊕ Skinny(K, PT)
   ```
4. Prints the ciphertext blocks as hex.
5. Asks you to guess the key in hex; if correct, you get the flag.

So it’s a **PRF oracle**: you can query as much as you want, but only on the same secret key.

We also get the Rust source code, so we know exactly what each primitive does.

---

## 2. What the cipher actually does

The key idea: every primitive is heavily reduced (very few rounds), so the cipher is much weaker than it looks.

- **Key**: 16 bytes.
- **Ascon part** (`src/ascon.rs`):
  - Uses the `ascon-core` crate.
  - State = `(IV, k0, k1, pt0, pt1)` where `k0 || k1` is the key and `pt0 || pt1` is the plaintext.
  - Calls `state.permute_n(3)` → only 3 rounds.
  - Output = first 16 bytes of the state.

- **AES part** (`src/aes.rs`, `src/aes_util.rs`):
  - State starts as the plaintext.
  - XOR with key (AddRoundKey).
  - **Exactly one** round:
    - `sub_bytes` (standard AES S‑box),
    - `shift_rows`,
    - `mix_columns`,
    - XOR with key again.
  - No key schedule, no multiple rounds.

- **SHA‑256 part** (`src/sha256.rs`):
  - State `state[0..3]` = key interpreted as four 32‑bit words.
  - State `state[4..7]` = plaintext as four 32‑bit words.
  - Runs only **2 compression rounds** (instead of 64).
  - Output = first 4 words (16 bytes).

- **Skinny‑128 part** (`src/skinny128.rs`):
  - SKINNY‑128 block cipher with tweakey type TK1.
  - Only **2 rounds**.
  - No whitening before or after.

Finally, `src/hypercube.rs` just XORs all four 16‑byte outputs to produce the final 16‑byte result.

All of this means: the overall function from `(K, PT)` to `CT` is a low‑degree polynomial over GF(2). That’s what allows a cube attack.

---

## 3. High‑level idea: cube attack in plain words

Think of each output bit of the cipher as a big Boolean function:

```text
f(K, PT) → {0, 1}
```

where:
- `K` is 128 key bits,
- `PT` is 128 plaintext bits.

This function can be written as a sum (XOR) of monomials like:
```text
K_3 * K_67 * PT_12 * PT_5 * … (mod 2)
```

The **degree** of a monomial is how many variables are multiplied together. A full‑round cipher has high degree (many bits multiplied).  
But here we have **few rounds** everywhere, so the degree stays small.

Now pick a small set of plaintext bits, for example bits `{i, j}`. These are your **cube bits**.

For those bits, consider all 4 possible assignments:
```text
PT_i, PT_j ∈ {(0,0), (0,1), (1,0), (1,1)}
```

For each of these 4 plaintexts, compute the output bit `f(K, PT)` and XOR them all together. This is the **cube sum**:

```text
CubeSum(K) =  ⊕  f(K, PT with PT_i, PT_j ranging over all 4 possibilities)
```

What’s the magic?

- Any term in `f` which contains at least one of the cube bits (`PT_i` or `PT_j`) appears an even number of times when you sum over the 4 possibilities and cancels out.
- If the total degree is low enough, after this cancellation you often end up with an expression that is **linear in the key bits only**:

  ```text
  CubeSum(K) = const ⊕ K_a ⊕ K_b ⊕ …
  ```

This is called the **superpoly**. Each such cube gives a linear equation on the key bits.  
If we find enough different cubes and their corresponding superpolys, we can solve for the key.

---

## 4. Using the source: offline cube search

Because we have the Rust code, we can:

- Re‑implement the cipher in Python.
- Experiment with cube bits locally.
- Find cubes whose superpolys are linear in the key.

The script `solve.py` does exactly this:

1. **Re‑implement hypercube in Python**
   - Ascon: port the 3‑round permutation (matching `ascon-core`).
   - AES: port 1 round with the same S‑box, ShiftRows, MixColumns.
   - SHA‑256: port the 2‑round compression with the same constants and rotations.
   - Skinny‑128: port the 2‑round Skinny TK1 implementation.
   - XOR all four to match the Rust `HyperCube::encrypt`.

   We verified the Python version by checking:
   - For key = 0 and pt = 0, both Rust and Python give the same ciphertext:
     `f2b53a3e3b50a50ad1aff8f52ec743b9`.

2. **Define helpers for cube sums**
   - `set_plaintext_bit(pt, bit_index, bit_val)` to flip bits in the plaintext.
   - `get_output_bit(ct, bit_index)` to read a single output bit.
   - `cube_sum(key_bytes, fixed_pt, cube_bits)` to XOR `encrypt(key, pt)` over all assignments to those cube bits.

3. **Check if the cube sum is linear in the key**
   - For a candidate cube and an output bit, define:
     ```text
     f_for_key(K) = that output bit of cube_sum(K, fixed_pt, cube_bits)
     ```
   - Use a BLR‑style linearity test:
     ```text
     f(k1) ⊕ f(k2) ⊕ f(k3) ⊕ f(k1⊕k2⊕k3) == 0
     ```
     for several random triples `(k1, k2, k3)`.
   - If this holds for many trials, we treat the superpoly as linear/affine in the key.

4. **Recover the superpoly**
   - Evaluate `f_for_key` at:
     - `K = 0` → this gives the constant term.
     - `K = e_j` (a vector with just bit `j` set) for `j = 0..127`.
   - If flipping bit `j` changes the result, then key bit `K_j` appears in the superpoly.
   - So we recover:
     ```text
     CubeSum(K) = const ⊕ ⊕_{j in mask_indices} K_j
     ```

5. **Keep only independent equations**
   - Each superpoly corresponds to a linear equation:
     ```text
     ⊕_{j in mask_indices} K_j = const
     ```
   - We treat the set of key indices as a bitmask, and use Gaussian elimination (over GF(2)) to maintain a basis.
   - Only keep an equation if it increases the rank (i.e., it’s not a combination of previous ones).

We repeat this search over random 2‑bit cubes until the rank reaches 128. That means we have 128 linearly independent equations for 128 unknown key bits.

In practice, `offline_search_for_cubes_parallel` hits rank 128 after at most 1000 cubes.

---

## 5. Online phase: talking to the real server

Now we have a list of cubes and their superpolys, but all of that was with our **local** cipher and random keys.  
We need to transfer this to the **real** key on the server.

Key points:

- The superpoly structure depends on the cipher, not on the particular key value.
- So the same cube bits and output bit will still give the same linear relation in the real world, just with the unknown key bits.

Steps in the script:

1. **Build all plaintexts needed for all cubes at once**
   - For each cube in `equations`, with dimension `d=2`, we enumerate the 4 plaintexts:
     ```text
     pt = base_pt with cube_bits set according to mask 0..3
     ```
   - We collect them into a big list of 16‑byte blocks.
   - For 128 cubes, that’s 512 blocks total.

2. **Call the oracle once**
   - The script opens a connection to `challs.glacierctf.com:13380`.
   - It waits for the `pt (hex):` prompt, sends all 512 blocks concatenated as hex, then reads the line starting with `ct:`.
   - This line is the concatenation of the 512 ciphertext blocks.

3. **Rebuild all cube sums from the oracle output**
   - We split the big ciphertext string back into 512 blocks of 16 bytes.
   - For each cube, we know which indices in this list belong to it.
   - We XOR those blocks to get the cube sum for that cube (just like locally).
   - For each cube, we take the relevant output bit and set:
     ```text
     value = that bit
     rhs = const ⊕ value
     ```
     so the equation is:
     ```text
     ⊕_{j in mask_indices} K_j = rhs
     ```

4. **Solve the linear system**
   - We now have 128 equations in 128 unknown key bits.
   - Run Gaussian elimination over GF(2) to solve.
   - In this challenge the rank is 128 and there are 0 free bits, so we get a **unique key**.

5. **Submit the key**
   - The script stays on the same connection (so the key is the same).
   - It waits for the `key (hex):` prompt and sends the recovered key in hex.
   - The server responds with:
     ```text
     here you go: gctf{x0ring_d03s_n0+_incr34s3_4lg3br4ic_d3gr33}
     ```

---

## 6. How to run the solver

In the challenge directory:

1. Make sure you have Python 3 with `multiprocessing` available (standard library).
2. Run:
   ```bash
   python3 solve.py
   ```
3. It will:
   - Do the offline cube search (may take a bit, but is parallelized).
   - Build the plaintext batch and query the remote once.
   - Solve the linear system to get the key.
   - Send the key and print the flag.

You’ll see logs like:

- `rank=...` for the offline cube search.
- `Linear system rank = 128, free bits = 0`.
- `Candidate key: ...`.
- Finally, the flag line from the server.

---

## 7. Takeaways

- **“Many ciphers” doesn’t mean secure**: Here they used Ascon, AES, SHA‑256, and Skinny, which sound scary, but with only 1–3 rounds each, they are very weak.
- **XOR doesn’t increase algebraic degree**: If each component has low degree, their XOR still has low degree, so cube attacks can work.
- **Having the source is powerful**: We could do heavy offline experimentation (cube search) without touching the remote service.
- **Cube attacks are not magic**: At a very high level, you:
  - Sum an output bit over a small set of plaintext variations.
  - Hope that all “complicated” terms cancel.
  - End up with a simple (linear) expression in the key bits.
  - Collect enough such linear equations and solve.

Once you’ve seen this pattern once, a lot of “reduced rounds + strange combination + PRF oracle” crypto challenges start to look much less scary.  
This challenge is a nice example of how algebraic structure leaks when you reduce the number of rounds too far.***
