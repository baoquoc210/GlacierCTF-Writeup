# Write-up_GlacierCTF 2025 Crypto C.M.P.R.W

Flag: `gctf{y0u_4r3_7H3_TrUE_rN635u5_n0W_7rY_j3N5H1n_1Mp4C7}`

---

## 1. Challenge overview

We are given a Python service:

- It prints a welcome message.
- There are 100 “free trial” rounds.
- Then there are 200 “real” rounds; if you win all 200 in a row you get the flag.

In every round:

1. The computer secretly chooses one of the tags  
   `["crypto", "misc", "pwn", "rev", "web"]`
2. You input one of these tags.
3. The server prints **`"tie"`, `"win"`, or `"lose"`**.

You never see the computer’s tag directly, only the result of the match.

The Python code (file `challenge`) shows how things work.

```python
TAGS = ["crypto", "misc", "pwn", "rev", "web"]

def graph(tags: list):
    assert(len(tags) == 5)
    G = nx.DiGraph()
    G.add_nodes_from(tags)
    edges = []
    for i in range(len(tags)):
        j1, j2 = (i+1) % len(tags), (i+3) % len(tags)
        edges.append((tags[i], tags[j1]))
        edges.append((tags[i], tags[j2]))
    G.add_edges_from(edges)
    return G

GRAPH = graph(TAGS)

def result(s1: str, s2: str):
    if (s1 == s2):
        return "tie"
    if ((s1, s2) in GRAPH.edges):
        return "win"
    elif ((s2, s1) in GRAPH.edges):
        return "lose"
```

So this is a **directed graph** on the 5 tags; edges mean “wins against”.

The interesting part is how the computer chooses its tag:

```python
def RNGesus():
    state = bytes_to_long(os.urandom(8))
    while (True):
        yield state & 0xf
        for _ in range(4):
            bit = (state ^ (state >> 3) ^ (state >> 7)) & 1
            state = (state >> 1) | (bit << 63)
```

And in `main()`:

```python
choice = next(rng) % 5
```

So each round:

- The RNG outputs a 4‑bit value `out = state & 0xF` (a **nibble**).
- The tag index is `choice = out % 5`.
- The RNG then advances by 4 steps of a 64‑bit LFSR.

Our job: from 100 rounds of `"tie"/"win"/"lose"` we must recover the internal state and predict the next 200 tags.

---

## 2. Understanding the tag graph

Let’s label the tags by index:

```text
0: crypto
1: misc
2: pwn
3: rev
4: web
```

The edges are constructed as:

- From each `i`, edges to `(i+1) mod 5` and `(i+3) mod 5`.

If we compute who beats whom, we get:

```text
Computer plays -> tags that beat it

crypto -> pwn, web
misc   -> crypto, rev
pwn    -> misc, web
rev    -> crypto, pwn
web    -> misc, rev
```

This table is all we need for the second phase (when we already know the computer’s tag).

---

## 3. The RNG structure

The RNG is a 64‑bit LFSR:

```python
bit = (state ^ (state >> 3) ^ (state >> 7)) & 1
state = (state >> 1) | (bit << 63)
```

This is linear over GF(2). The important facts:

- `state` is 64 bits.
- In each round:
  - Output nibble: `out_i = state_i & 0xF` (low 4 bits).
  - Then apply **4 LFSR steps** to get `state_{i+1}`.

So the sequence of nibbles `(out_0, out_1, …)` is a **linear function** of the initial 64‑bit state.

In particular:

- The first 16 nibbles already give you 64 bits of information about the initial state (4 bits per nibble).
- Later nibbles are linear combinations of those 64 bits.

We do not see `out_i` directly, but we get constraints on it through the game results.

---

## 4. From results to nibble constraints

The computer’s tag is:

```python
comp_idx = (out_i % 5)
comp_tag = TAGS[comp_idx]
```

If we **always play `"crypto"`** in the free rounds, then:

```text
our tag index = 0 (crypto)
computer tag index = j = out_i % 5
```

Using the graph, we can precompute:

```text
If we choose "crypto", then:

result = "tie"  -> computer tag is crypto (index 0)
result = "win"  -> computer tag is misc or rev (indices 1 or 3)
result = "lose" -> computer tag is pwn or web (indices 2 or 4)
```

Now, map indices back to possible nibble values `out_i` in `0..15`, using `j = out_i % 5`.

All nibbles 0–15 grouped by index:

```text
index 0: 0,  5, 10, 15
index 1: 1,  6, 11
index 2: 2,  7, 12
index 3: 3,  8, 13
index 4: 4,  9, 14
```

Therefore, when we always play `"crypto"`:

```text
result "tie"  -> out_i ∈ {0, 5, 10, 15}
result "win"  -> out_i ∈ {1, 3, 6, 8, 11, 13}
result "lose" -> out_i ∈ {2, 4, 7, 9, 12, 14}
```

So each observed result gives a **small set of allowed nibbles** for `state_i & 0xF`.

---

## 5. Modelling the RNG with a solver

We only know, for each round `i`:

- The result `r_i ∈ {"tie", "win", "lose"}`.
- Hence `state_i & 0xF` must be one of the values allowed by `r_i`.
- And `state_{i+1}` is obtained from `state_i` by 4 LFSR steps.

This is a perfect fit for a bit‑vector SMT solver like **Z3**.

### 5.1 Variables

Let `N` be the number of free rounds we use (in the final exploit we used `N = 60`):

- Introduce bit‑vector variables:

```text
State[0], State[1], ..., State[N]  (each 64-bit)
```

`State[0]` is the initial RNG state we want to recover.

### 5.2 Constraints

Define the LFSR step on bit‑vectors (careful to use logical shifts in Z3):

```python
def zstep(st):
    bit = st ^ z3.LShR(st, 3) ^ z3.LShR(st, 7)
    bit = z3.Extract(0, 0, bit)                # take lowest bit
    return z3.LShR(st, 1) | (z3.ZeroExt(63, bit) << 63)
```

For each round `i = 0..N-1`:

1. Link `State[i]` and `State[i+1]` by 4 steps:
   ```python
   nxt = State[i]
   for _ in range(4):
       nxt = zstep(nxt)
   solver.add(State[i+1] == nxt)
   ```

2. Constrain the output nibble:
   ```python
   out = State[i] & 0xF
   allowed_nibbles = ALLOWED[results[i]]  # one of the three sets above
   solver.add(z3.Or([out == v for v in allowed_nibbles]))
   ```

After adding all these constraints, we call:

```python
solver.check()
```

In practice, by about **50–60 rounds** there is a **unique solution** for `State[0]`. In the exploit we used 60 free rounds to be safe.

If the solver returns `sat`, we read:

```python
seed = model[State[0]].as_long()
```

Now we know the exact 64‑bit state the server started from.

---

## 6. Predicting the computer’s choices

Once we have `seed`, we can simulate the RNG locally with the exact same code:

```python
def step(state):
    bit = (state ^ (state >> 3) ^ (state >> 7)) & 1
    return (state >> 1) | (bit << 63)

def rng_outputs(seed, count):
    state = seed
    outs = []
    for _ in range(count):
        outs.append(state & 0xF)     # this is the nibble used for choice
        for _ in range(4):
            state = step(state)
    return outs
```

- The server uses the same RNG instance for both free and real rounds.
- So if we simulate `100 + 200` nibbles starting from `seed`:
  - `outs[0..99]` are the nibbles used in the free trials.
  - `outs[100..299]` are the nibbles used in the 200 winning rounds.

For every nibble `nib` used in the real rounds:

```python
comp_idx = nib % 5
computer_tag = TAGS[comp_idx]
```

We choose a tag that **beats** that index, using the table from section 2, e.g.:

```python
WIN_TAG = {
    0: 'pwn',    # beats crypto
    1: 'crypto', # beats misc
    2: 'misc',   # beats pwn
    3: 'crypto', # beats rev
    4: 'misc',   # beats web
}
```

So the move we send is simply:

```python
choice = WIN_TAG[comp_idx]
```

This guarantees a `"win"` every round, as long as our `seed` is correct.

---

## 7. Final exploit strategy

Putting everything together, the final exploit script does:

1. **Connect** to the remote (`nc challs.glacierctf.com 13375`).
2. **Stage 1 – Learn RNG from free trials**
   - For the first `N_OBS = 60` free trials:
     - Always send `"crypto"`.
     - Record each result in an array `results[0..59]`.
   - Build and solve the Z3 model with these 60 rounds to recover `seed = State[0]`.
3. **Stage 2 – Precompute future outputs**
   - Simulate the RNG locally with `seed` to obtain `outs = rng_outputs(seed, 100 + 200)`.
   - Take `outs2 = outs[100:]` which are the 200 nibbles used in the real game.
4. **Stage 3 – Play perfectly**
   - For each nibble `nib` in `outs2`:
     - Compute `comp_idx = nib % 5`.
     - Send `WIN_TAG[comp_idx]` to the server.
   - You can send interactively or batch some moves; in my final script I:
     - Collected 60 interactive free rounds.
     - Then sent the remaining 40 free `"crypto"` answers and all 200 winning answers in one payload.
5. **Stage 4 – Get the flag**
   - Read all remaining output.
   - The server prints:
     ```text
     Congratulations! Here is your prize! gctf{y0u_4r3_7H3_TrUE_rN635u5_n0W_7rY_j3N5H1n_1Mp4C7}
     ```

So the final flag is:

```text
gctf{y0u_4r3_7H3_TrUE_rN635u5_n0W_7rY_j3N5H1n_1Mp4C7}
```

---

## 8. Key ideas recap

- The RNG is a 64‑bit **LFSR**, completely determined by its initial state.
- Each round outputs a nibble `(state & 0xF)`, which is mapped to a tag index via `% 5`.
- By always playing a fixed tag (here `"crypto"`), each `'tie'/'win'/'lose'` becomes a **small set of possible nibbles**.
- Over enough rounds (≈50–60), these constraints uniquely determine the **initial 64‑bit state**.
- Once we know the state, we can simulate all future nibbles and **pre‑compute winning moves** for all 200 rounds.
- Sending those moves yields 200 wins in a row and the flag. 
