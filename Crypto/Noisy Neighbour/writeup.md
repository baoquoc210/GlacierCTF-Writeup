# Write-up_GlacierCTF 2025 Crypto Noisy Neighbour

## 1. Challenge Summary

The script `chall.py` does two things:

- Generates a random 128‑bit `ticket`, then encrypts it with RSA and prints:
  - `N` (the RSA modulus),
  - `e` (a weirdly constructed public exponent),
  - `enc_ticket = ticket^e mod N`.
- Uses `ticket` as the AES‑CTR key to encrypt the flag and prints:
  - `enc_flag` (ciphertext bytes),
  - `nonce` (AES‑CTR nonce).

We are given only the printed values (`output.txt`), not the secret `ticket` or the real flag.

Goal: recover the flag of the form `gctf{...}`.

---

## 2. Code Analysis

Relevant parts of `chall.py`:

```python
ticket = random.getrandbits(128)

p = getPrime(1024)
q = getPrime(1024)
N = p * q
phi = (p - 1) * (q - 1)

e = getPrime(16) + (random.getrandbits(128) * phi)
enc_ticket = pow(ticket, e, N)

cipher = AES.new(long_to_bytes(ticket), AES.MODE_CTR)
nonce = cipher.nonce
enc_flag = cipher.encrypt(FLAG.encode())
```

Key observations:

- `ticket` is a 128‑bit random integer → 16‑byte AES key.
- `N = p * q` is a normal 2048‑bit RSA modulus.
- `phi = (p - 1)(q - 1)` is Euler’s totient.
- The exponent is **not** just a small prime:  
  `e = e0 + k * phi`, where  
  - `e0 = getPrime(16)` (a small ~16‑bit prime),  
  - `k = random.getrandbits(128)` (a large 128‑bit integer).

So:

```text
e = e0 + k·phi
```

Normally, knowing `N` and `e` is not enough to break RSA.  
Here, the way `e` is built leaks information about `phi`.

---

## 3. Recovering φ from e and N

We know:

- `e = e0 + k·phi`
- `phi < N` (always true for RSA),
- `k` is a 128‑bit integer,
- `e0` is tiny compared to `k·phi`.

Since `phi` and `N` are very close in size (for 1024‑bit primes, `phi ≈ N`), we have:

```text
e ≈ k·phi ≈ k·N  ⇒  k ≈ e / N
```

The trick:

1. Compute `k_candidate = e // N + 1`.  
   (For 2048‑bit RSA, this lands on the correct `k`.)
2. Compute `phi_candidate = e // k_candidate`.
3. Compute `e0_candidate = e - k_candidate * phi_candidate`.

If we found the right `k`, then:

- `phi_candidate` really is `phi`,
- `e0_candidate` is small (about 16 bits) and coprime to `phi`.

In our case this worked immediately and we got a 2047‑bit `phi_candidate` and a 16‑bit `e0_candidate`, which strongly suggests we recovered the true `phi`.

---

## 4. Factoring N using φ

Once we know `phi`, factoring `N` is standard:

We have:

```text
phi = (p - 1)(q - 1) = N - (p + q) + 1
⇒ p + q = N + 1 - phi
```

Let:

- `s = p + q = N + 1 - phi`
- `N = p · q`

Then `p` and `q` are the roots of:

```text
x² - s·x + N = 0
```

So:

```text
Δ = s² - 4N
sqrtΔ = integer square root of Δ
p = (s + sqrtΔ) // 2
q = (s - sqrtΔ) // 2
```

We check:

- `sqrtΔ * sqrtΔ == Δ` (Δ is a perfect square),
- `p * q == N`.

Both checks pass, so we have the correct `p` and `q`.

---

## 5. Recovering the Ticket (RSA Decryption)

We now know:

- `N`, `p`, `q`, and `phi`,
- `e0` such that `e = e0 + k·phi`.

Because `e ≡ e0 (mod phi)`, exponentiation with `e` and with `e0` are equivalent modulo `N`:

```text
ticket^e mod N = ticket^e0 mod N
```

So the RSA encryption effectively used public exponent `e0`.

We compute the private exponent `d`:

```python
d = inverse_mod(e0, phi)  # modular inverse of e0 mod phi
```

Then decrypt:

```python
ticket = pow(enc_ticket, d, N)
```

We get a 128‑bit integer, which is the AES key.  
Converted to bytes (big‑endian), it has length 16:

```text
Key hex: 04d5d2713032af7f8179373a46d38f65
```

---

## 6. Decrypting the Flag (AES‑CTR)

From `output.txt`, we have:

- `enc_flag` – the AES‑CTR ciphertext,
- `nonce` – the AES‑CTR nonce,
- recovered `key` – 16‑byte AES key derived from `ticket`.

Using PyCryptodome in Python:

```python
from Crypto.Cipher import AES

cipher = AES.new(key, AES.MODE_CTR, nonce=nonce)
plaintext = cipher.decrypt(enc_flag)
print(plaintext)
```

This prints:

```text
gctf{c0pp3rsm17h_ste4ling_y0ur_sm4ll_r00ts_2025-2079}
```

(There is an extra `\n` at the end because the original flag file had a newline.)

---

## 7. Final Flag

The recovered flag is:

```text
gctf{c0pp3rsm17h_ste4ling_y0ur_sm4ll_r00ts_2025-2079}
```
