#!/usr/bin/env python3
"""
GlacierCTF 2024 - hypercube solver (cube attack)

This is a fresh implementation based on the challenge source.
It:
  1. Reimplements the reduced "hypercube" cipher in Python.
  2. Searches offline for cubes that give linear relations in the key bits.
  3. Uses those cubes once against the remote service to recover the key.
  4. Sends the key and prints the flag.

The code is written to be easy to read and tweak.
"""

import os
import random
import socket
import struct
import multiprocessing as mp
from dataclasses import dataclass
from typing import List, Tuple


# ============================================================================
# 1. Cipher reimplementation (must exactly match the Rust code)
# ============================================================================

BLOCK_SIZE = 16
KEY_BITS = 128
MASK64 = (1 << 64) - 1


# ---- Ascon (3 rounds of the core permutation) ----

def _rotr64(x: int, r: int) -> int:
    return ((x >> r) | (x << (64 - r))) & MASK64


def _ascon_round_constant(round_idx: int) -> int:
    return ((0xF - round_idx) << 4) | round_idx


def _ascon_round(state: List[int], c: int) -> List[int]:
    # S-box layer (matches ascon-core 0.5.1)
    x0 = state[0] ^ state[4]
    x2 = state[2] ^ state[1] ^ c
    x4 = state[4] ^ state[3]

    t0 = x0 ^ (~state[1] & x2)
    t1 = state[1] ^ (~x2 & state[3])
    t2 = x2 ^ (~state[3] & x4)
    t3 = state[3] ^ (~x4 & x0)
    t4 = x4 ^ (~x0 & state[1])

    t1 ^= t0
    t3 ^= t2
    t0 ^= t4

    t0 &= MASK64
    t1 &= MASK64
    t2 &= MASK64
    t3 &= MASK64
    t4 &= MASK64

    x0 = t0 ^ _rotr64(t0, 9)
    x1 = t1 ^ _rotr64(t1, 22)
    x2 = t2 ^ _rotr64(t2, 5)
    x3 = t3 ^ _rotr64(t3, 7)
    x4 = t4 ^ _rotr64(t4, 34)

    return [
        t0 ^ _rotr64(x0, 19),
        t1 ^ _rotr64(x1, 39),
        (~(t2 ^ _rotr64(x2, 1))) & MASK64,
        t3 ^ _rotr64(x3, 10),
        t4 ^ _rotr64(x4, 7),
    ]


def ascon_encrypt(key: bytes, pt: bytes) -> bytes:
    k0 = struct.unpack("<Q", key[0:8])[0]
    k1 = struct.unpack("<Q", key[8:16])[0]
    x3 = struct.unpack("<Q", pt[0:8])[0]
    x4 = struct.unpack("<Q", pt[8:16])[0]

    IV = 0x676C616369657200
    state = [IV, k0, k1, x3, x4]

    # permute_n(3) -> apply rounds with indices 9,10,11
    for r in range(12 - 3, 12):
        state = _ascon_round(state, _ascon_round_constant(r))

    # As in ascon-core: state is 5 be64 words, we take first 16 bytes
    out = b"".join(struct.pack(">Q", w) for w in state)[:16]
    return out


# ---- AES (1 round, key = 128-bit, no schedule) ----

AES_SBOX = [
    0x63, 0x7C, 0x77, 0x7B, 0xF2, 0x6B, 0x6F, 0xC5, 0x30, 0x01, 0x67, 0x2B, 0xFE, 0xD7, 0xAB, 0x76,
    0xCA, 0x82, 0xC9, 0x7D, 0xFA, 0x59, 0x47, 0xF0, 0xAD, 0xD4, 0xA2, 0xAF, 0x9C, 0xA4, 0x72, 0xC0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16,
]


def _aes_shift_rows(state: List[int]) -> List[int]:
    s = state[:]
    # match the Rust shift_rows (cyclic left shifts by row index)
    tmp = s[1]
    s[1] = s[5]
    s[5] = s[9]
    s[9] = s[13]
    s[13] = tmp

    tmp = s[2]
    s[2] = s[10]
    s[10] = tmp
    tmp = s[6]
    s[6] = s[14]
    s[14] = tmp

    tmp = s[3]
    s[3] = s[15]
    s[15] = s[11]
    s[11] = s[7]
    s[7] = tmp
    return s


def _aes_xtime(x: int) -> int:
    return ((x << 1) & 0xFF) ^ (0x1B if (x & 0x80) else 0)


def _aes_mix_columns(state: List[int]) -> List[int]:
    s = state[:]
    for c in range(4):
        i = 4 * c
        t = s[i] ^ s[i + 1] ^ s[i + 2] ^ s[i + 3]
        u = s[i]
        s[i] ^= t ^ _aes_xtime(s[i] ^ s[i + 1])
        s[i + 1] ^= t ^ _aes_xtime(s[i + 1] ^ s[i + 2])
        s[i + 2] ^= t ^ _aes_xtime(s[i + 2] ^ s[i + 3])
        s[i + 3] ^= t ^ _aes_xtime(s[i + 3] ^ u)
    return s


def aes_encrypt(key: bytes, pt: bytes) -> bytes:
    state = [a ^ b for a, b in zip(pt, key)]
    state = [AES_SBOX[x] for x in state]
    state = _aes_shift_rows(state)
    state = _aes_mix_columns(state)
    state = [a ^ b for a, b in zip(state, key)]
    return bytes(state)


# ---- SHA-256 (only 2 rounds, custom initialization) ----

K32 = [
    0x428A2F98, 0x71374491, 0xB5C0FBCF, 0xE9B5DBA5, 0x3956C25B, 0x59F111F1, 0x923F82A4, 0xAB1C5ED5,
    0xD807AA98, 0x12835B01, 0x243185BE, 0x550C7DC3, 0x72BE5D74, 0x80DEB1FE, 0x9BDC06A7, 0xC19BF174,
    0xE49B69C1, 0xEFBE4786, 0x0FC19DC6, 0x240CA1CC, 0x2DE92C6F, 0x4A7484AA, 0x5CB0A9DC, 0x76F988DA,
    0x983E5152, 0xA831C66D, 0xB00327C8, 0xBF597FC7, 0xC6E00BF3, 0xD5A79147, 0x06CA6351, 0x14292967,
    0x27B70A85, 0x2E1B2138, 0x4D2C6DFC, 0x53380D13, 0x650A7354, 0x766A0ABB, 0x81C2C92E, 0x92722C85,
    0xA2BFE8A1, 0xA81A664B, 0xC24B8B70, 0xC76C51A3, 0xD192E819, 0xD6990624, 0xF40E3585, 0x106AA070,
    0x19A4C116, 0x1E376C08, 0x2748774C, 0x34B0BCB5, 0x391C0CB3, 0x4ED8AA4A, 0x5B9CCA4F, 0x682E6FF3,
    0x748F82EE, 0x78A5636F, 0x84C87814, 0x8CC70208, 0x90BEFFFA, 0xA4506CEB, 0xBEF9A3F7, 0xC67178F2,
]


def _rotr32(x: int, r: int) -> int:
    return ((x >> r) | (x << (32 - r))) & 0xFFFFFFFF


def _sha_compress_small(state: List[int]) -> List[int]:
    a, b, c, d, e, f, g, h = state
    for i in range(2):
        s1 = _rotr32(e, 6) ^ _rotr32(e, 11) ^ _rotr32(e, 25)
        ch = (e & f) ^ ((~e) & g)
        t1 = (h + s1 + ch + K32[i]) & 0xFFFFFFFF
        s0 = _rotr32(a, 2) ^ _rotr32(a, 13) ^ _rotr32(a, 22)
        maj = (a & b) ^ (a & c) ^ (b & c)
        t2 = (s0 + maj) & 0xFFFFFFFF

        h = g
        g = f
        f = e
        e = (d + t1) & 0xFFFFFFFF
        d = c
        c = b
        b = a
        a = (t1 + t2) & 0xFFFFFFFF
    return [a, b, c, d, e, f, g, h]


def sha_encrypt(key: bytes, pt: bytes) -> bytes:
    k_words = [struct.unpack("<I", key[i:i + 4])[0] for i in range(0, 16, 4)]
    p_words = [struct.unpack("<I", pt[i:i + 4])[0] for i in range(0, 16, 4)]
    state = k_words + p_words
    state = _sha_compress_small(state)
    return b"".join(struct.pack("<I", w) for w in state[:4])


# ---- Skinny-128 (2 rounds, TK1) ----

SK_SBOX = [
    0x65, 0x4C, 0x6A, 0x42, 0x4B, 0x63, 0x43, 0x6B, 0x55, 0x75, 0x5A, 0x7A, 0x53, 0x73, 0x5B, 0x7B,
    0x35, 0x8C, 0x3A, 0x81, 0x89, 0x33, 0x80, 0x3B, 0x95, 0x25, 0x98, 0x2A, 0x90, 0x23, 0x99, 0x2B,
    0xE5, 0xCC, 0xE8, 0xC1, 0xC9, 0xE0, 0xC0, 0xE9, 0xD5, 0xF5, 0xD8, 0xF8, 0xD0, 0xF0, 0xD9, 0xF9,
    0xA5, 0x1C, 0xA8, 0x12, 0x1B, 0xA0, 0x13, 0xA9, 0x05, 0xB5, 0x0A, 0xB8, 0x03, 0xB0, 0x0B, 0xB9,
    0x32, 0x88, 0x3C, 0x85, 0x8D, 0x34, 0x84, 0x3D, 0x91, 0x22, 0x9C, 0x2C, 0x94, 0x24, 0x9D, 0x2D,
    0x62, 0x4A, 0x6C, 0x45, 0x4D, 0x64, 0x44, 0x6D, 0x52, 0x72, 0x5C, 0x7C, 0x54, 0x74, 0x5D, 0x7D,
    0xA1, 0x1A, 0xAC, 0x15, 0x1D, 0xA4, 0x14, 0xAD, 0x02, 0xB1, 0x0C, 0xBC, 0x04, 0xB4, 0x0D, 0xBD,
    0xE1, 0xC8, 0xEC, 0xC5, 0xCD, 0xE4, 0xC4, 0xED, 0xD1, 0xF1, 0xDC, 0xFC, 0xD4, 0xF4, 0xDD, 0xFD,
    0x36, 0x8E, 0x38, 0x82, 0x8B, 0x30, 0x83, 0x39, 0x96, 0x26, 0x9A, 0x28, 0x93, 0x20, 0x9B, 0x29,
    0x66, 0x4E, 0x68, 0x41, 0x49, 0x60, 0x40, 0x69, 0x56, 0x76, 0x58, 0x78, 0x50, 0x70, 0x59, 0x79,
    0xA6, 0x1E, 0xAA, 0x11, 0x19, 0xA3, 0x10, 0xAB, 0x06, 0xB6, 0x08, 0xBA, 0x00, 0xB3, 0x09, 0xBB,
    0xE6, 0xCE, 0xEA, 0xC2, 0xCB, 0xE3, 0xC3, 0xEB, 0xD6, 0xF6, 0xDA, 0xFA, 0xD3, 0xF3, 0xDB, 0xFB,
    0x31, 0x8A, 0x3E, 0x86, 0x8F, 0x37, 0x87, 0x3F, 0x92, 0x21, 0x9E, 0x2E, 0x97, 0x27, 0x9F, 0x2F,
    0x61, 0x48, 0x6E, 0x46, 0x4F, 0x67, 0x47, 0x6F, 0x51, 0x71, 0x5E, 0x7E, 0x57, 0x77, 0x5F, 0x7F,
    0xA2, 0x18, 0xAE, 0x16, 0x1F, 0xA7, 0x17, 0xAF, 0x01, 0xB2, 0x0E, 0xBE, 0x07, 0xB7, 0x0F, 0xBF,
    0xE2, 0xCA, 0xEE, 0xC6, 0xCF, 0xE7, 0xC7, 0xEF, 0xD2, 0xF2, 0xDE, 0xFE, 0xD7, 0xF7, 0xDF, 0xFF,
]

KEY_PERM = [9, 15, 8, 13, 10, 14, 12, 11, 0, 1, 2, 3, 4, 5, 6, 7]
SR_PERM = [0, 1, 2, 3, 7, 4, 5, 6, 10, 11, 8, 9, 13, 14, 15, 12]
SK_CONST = [
    0x01, 0x03, 0x07, 0x0F, 0x1F, 0x3E, 0x3D, 0x3B, 0x37, 0x2F, 0x1E, 0x3C, 0x39, 0x33, 0x27, 0x0E,
    0x1D, 0x3A, 0x35, 0x2B, 0x16, 0x2C, 0x18, 0x30, 0x21, 0x02, 0x05, 0x0B, 0x17, 0x2E, 0x1C, 0x38,
    0x31, 0x23, 0x06, 0x0D, 0x1B, 0x36, 0x2D, 0x1A, 0x34, 0x29, 0x12, 0x24, 0x08, 0x11, 0x22, 0x04,
    0x09, 0x13, 0x26, 0x0C, 0x19, 0x32, 0x25, 0x0A,
]


def _skinny_key_schedule_tk1(key: bytes, rounds: int = 2) -> List[bytes]:
    """
    Exact translation of key_schedule_128(..., TK1) from the Rust code:
      - state is 16 bytes
      - for each round, first 8 bytes are copied as round key bytes 0..7
      - bytes 8..15 start at 0 and only get modified by constants
      - then state is permuted with KEY_PERM; no LFSR for TK1.
    """
    state = list(key[:16])
    round_keys: List[bytes] = []

    for r in range(rounds):
        rk = [0] * 16
        # initial 8 bytes
        for i in range(8):
            rk[i] = state[i]

        # add constants (nibble-wise)
        rk[0] ^= SK_CONST[r] & 0xF
        rk[4] ^= (SK_CONST[r] >> 4) & 0xF
        rk[8] ^= 0x2

        round_keys.append(bytes(rk))

        # apply permutation to state
        tmp = [0] * len(state)
        for i in range(len(state)):
            tmp[i] = state[KEY_PERM[i]]
        state = tmp

    return round_keys


def _skinny_round(state: bytes, round_key: bytes) -> bytes:
    s = [SK_SBOX[b] for b in state]
    s = [a ^ b for a, b in zip(s, round_key)]
    s = [s[i] for i in SR_PERM]

    tmp = [0] * 16
    for col in range(4):
        t = s[12 + col]
        tmp[12 + col] = s[col] ^ s[8 + col]
        tmp[8 + col] = s[4 + col] ^ s[8 + col]
        tmp[4 + col] = s[col]
        tmp[col] = t ^ tmp[12 + col]
    return bytes(tmp)


def skinny_encrypt(key: bytes, pt: bytes) -> bytes:
    rks = _skinny_key_schedule_tk1(key, rounds=2)
    s = pt
    for rk in rks:
        s = _skinny_round(s, rk)
    return s


# ---- Combined "hypercube" PRF ----

def hypercube_encrypt_block(key: bytes, pt: bytes) -> bytes:
    """Implements the same PRF as the Rust HyperCube::encrypt."""
    a1 = ascon_encrypt(key, pt)
    a2 = aes_encrypt(key, pt)
    a3 = sha_encrypt(key, pt)
    a4 = skinny_encrypt(key, pt)
    return bytes(x ^ y ^ z ^ w for x, y, z, w in zip(a1, a2, a3, a4))


# ============================================================================
# 2. Cube attack helpers (offline part)
# ============================================================================

def key_int_to_bytes(k: int) -> bytes:
    """Key bits are interpreted little-endian: bit 0 is LSB of key[0]."""
    return k.to_bytes(16, "little")


def random_key_int() -> int:
    return random.getrandbits(KEY_BITS)


def set_pt_bit(pt: bytearray, bit_index: int, bit_val: int) -> None:
    """Bit index 0 = LSB of pt[0]."""
    byte_idx = bit_index // 8
    bit_pos = bit_index % 8
    if bit_val:
        pt[byte_idx] |= (1 << bit_pos)
    else:
        pt[byte_idx] &= ~(1 << bit_pos)


def get_bit_from_bytes(data: bytes, bit_index: int) -> int:
    b = data[bit_index // 8]
    pos = bit_index % 8
    return (b >> pos) & 1


def cube_output_sum(key_bytes: bytes, base_pt: bytes, pt_bits: List[int]) -> bytes:
    """
    XOR encryptions over all assignments to the given plaintext bit positions.
    If |pt_bits| = d, this does 2^d encryptions.
    """
    d = len(pt_bits)
    acc = bytes(BLOCK_SIZE)
    for mask in range(1 << d):
        pt = bytearray(base_pt)
        for i, bit_idx in enumerate(pt_bits):
            set_pt_bit(pt, bit_idx, (mask >> i) & 1)
        ct = hypercube_encrypt_block(key_bytes, bytes(pt))
        acc = bytes(a ^ b for a, b in zip(acc, ct))
    return acc


def eval_cube_for_key(k_int: int, pt_bits: List[int], base_pt: bytes, out_bit: int) -> int:
    key_bytes = key_int_to_bytes(k_int)
    ct = cube_output_sum(key_bytes, base_pt, pt_bits)
    return get_bit_from_bytes(ct, out_bit)


def test_affine_in_key(pt_bits: List[int], base_pt: bytes, out_bit: int, trials: int = 16) -> bool:
    """
    BLR-style test:
        f(k1) ^ f(k2) ^ f(k3) ^ f(k1 ^ k2 ^ k3) should be 0 for linear/affine f.
    """
    for _ in range(trials):
        k1 = random_key_int()
        k2 = random_key_int()
        k3 = random_key_int()
        v1 = eval_cube_for_key(k1, pt_bits, base_pt, out_bit)
        v2 = eval_cube_for_key(k2, pt_bits, base_pt, out_bit)
        v3 = eval_cube_for_key(k3, pt_bits, base_pt, out_bit)
        v4 = eval_cube_for_key(k1 ^ k2 ^ k3, pt_bits, base_pt, out_bit)
        if (v1 ^ v2 ^ v3 ^ v4) != 0:
            return False
    return True


def derive_superpoly(pt_bits: List[int], base_pt: bytes, out_bit: int) -> Tuple[int, List[int]]:
    """
    Assuming the cube-summed output bit is affine in key:
        F(K) = const ⊕ XOR_{j in J} K_j
    find const and the index set J.
    """
    f0 = eval_cube_for_key(0, pt_bits, base_pt, out_bit)
    indices: List[int] = []
    for j in range(KEY_BITS):
        k = 1 << j
        fj = eval_cube_for_key(k, pt_bits, base_pt, out_bit)
        if fj ^ f0:
            indices.append(j)
    return f0, indices


@dataclass
class Equation:
    pt_bits: List[int]
    base_pt: bytes
    out_bit: int
    const_term: int
    key_mask: int  # bit j set if K_j participates


def _mask_from_indices(indices: List[int]) -> int:
    m = 0
    for j in indices:
        if 0 <= j < KEY_BITS:
            m |= (1 << j)
    return m


def _insert_into_basis(row: int, basis: List[int]) -> bool:
    """
    Incremental Gaussian elimination over GF(2) to track rank.
    Returns True if row increases rank, False if dependent.
    """
    x = row
    while x:
        pivot = x.bit_length() - 1
        if basis[pivot]:
            x ^= basis[pivot]
        else:
            basis[pivot] = x
            return True
    return False


def _search_single_cube(args):
    """
    Worker: for one cube candidate, try to find one useful equation.
    """
    pt_bits, base_pt, out_bits, lin_trials = args
    for out_bit in out_bits:
        if not test_affine_in_key(pt_bits, base_pt, out_bit, trials=lin_trials):
            continue
        const, idxs = derive_superpoly(pt_bits, base_pt, out_bit)
        if not idxs:
            continue
        mask = _mask_from_indices(idxs)
        if mask == 0:
            continue
        return Equation(
            pt_bits=list(pt_bits),
            base_pt=base_pt,
            out_bit=out_bit,
            const_term=const,
            key_mask=mask,
        )
    return None


def find_equations_parallel(
    target_rank: int = KEY_BITS,
    cube_dim: int = 2,
    max_cubes: int = 1000,
    pt_bit_range: Tuple[int, int] = (1, 63),
    out_bits_per_cube: int = 32,
    linearity_trials: int = 256,
) -> List[Equation]:
    """
    Offline search for cubes whose superpolys are linear in the key bits.
    Runs until the rank of the collected key masks reaches 'target_rank'
    or we run out of cube candidates.
    """
    low, high = pt_bit_range
    pt_candidates = list(range(low, high + 1))
    seen_cubes = set()
    equations: List[Equation] = []

    basis = [0] * KEY_BITS
    rank = 0

    tasks = []
    while len(seen_cubes) < max_cubes:
        cube = tuple(sorted(random.sample(pt_candidates, cube_dim)))
        if cube in seen_cubes:
            continue
        seen_cubes.add(cube)
        base_pt = os.urandom(BLOCK_SIZE)
        bits_to_check = random.sample(range(8 * BLOCK_SIZE), out_bits_per_cube)
        tasks.append((cube, base_pt, bits_to_check, linearity_trials))

    print(f"[+] Prepared {len(tasks)} cube candidates")

    workers = mp.cpu_count()
    print(f"[+] Spawning {workers} workers, target rank {target_rank}")

    with mp.Pool(processes=workers) as pool:
        for res in pool.imap_unordered(_search_single_cube, tasks):
            if res is None:
                continue
            # Check if this mask increases rank
            if not _insert_into_basis(res.key_mask, basis):
                continue
            equations.append(res)
            rank += 1
            print(f"    rank now {rank}")
            if rank >= target_rank:
                print("[+] Reached full rank, stopping search")
                break

    print(f"[+] Collected {len(equations)} equations, final rank {rank}")
    return equations


# ============================================================================
# 3. Using the oracle: build system for the unknown key
# ============================================================================

def build_plaintext_batch(equations: List[Equation]) -> Tuple[List[bytes], List[List[int]]]:
    """
    For each equation, construct all plaintext blocks for its cube.
    Returns:
      - all_pts: flat list of 16-byte plaintexts
      - per_eq_indices: for each equation, indices into all_pts that belong to it
    """
    all_pts: List[bytes] = []
    per_eq_indices: List[List[int]] = []

    for eq in equations:
        idx_list: List[int] = []
        d = len(eq.pt_bits)
        for mask in range(1 << d):
            pt = bytearray(eq.base_pt)
            for i, bit_idx in enumerate(eq.pt_bits):
                set_pt_bit(pt, bit_idx, (mask >> i) & 1)
            all_pts.append(bytes(pt))
            idx_list.append(len(all_pts) - 1)
        per_eq_indices.append(idx_list)

    print(f"[+] Built {len(all_pts)} plaintext blocks from {len(equations)} equations")
    return all_pts, per_eq_indices


def recv_until(sock: socket.socket, marker: bytes) -> bytes:
    buf = b""
    while not buf.endswith(marker):
        chunk = sock.recv(1)
        if not chunk:
            raise ConnectionError("socket closed")
        buf += chunk
    return buf


def recv_line(sock: socket.socket) -> bytes:
    buf = b""
    while not buf.endswith(b"\n"):
        chunk = sock.recv(1)
        if not chunk:
            raise ConnectionError("socket closed")
        buf += chunk
    return buf


def query_oracle_once(sock: socket.socket, all_pts: List[bytes]) -> List[bytes]:
    """
    Sends all plaintext blocks in a single query.
    Returns the list of ciphertext blocks.
    """
    recv_until(sock, b"pt (hex):")
    payload = b"".join(all_pts).hex().encode()
    sock.sendall(payload + b"\n")

    recv_until(sock, b"ct: ")
    ct_line = recv_line(sock).strip()
    all_ct = bytes.fromhex(ct_line.decode())

    if len(all_ct) % BLOCK_SIZE != 0:
        raise ValueError("ciphertext length not multiple of block size")

    blocks = [
        all_ct[i * BLOCK_SIZE:(i + 1) * BLOCK_SIZE]
        for i in range(len(all_ct) // BLOCK_SIZE)
    ]
    if len(blocks) != len(all_pts):
        raise ValueError(f"expected {len(all_pts)} blocks, got {len(blocks)}")
    return blocks


def build_linear_system_from_oracle(
    equations: List[Equation],
    per_eq_indices: List[List[int]],
    ct_blocks: List[bytes],
) -> Tuple[List[int], List[int]]:
    """
    For each equation, compute cube sum from oracle ciphertexts and
    produce a row in the linear system:
        (key_mask . key_bits) = rhs
    """
    rows: List[int] = []
    rhs: List[int] = []

    for eq, idx_list in zip(equations, per_eq_indices):
        acc = bytes(BLOCK_SIZE)
        for idx in idx_list:
            acc = bytes(a ^ b for a, b in zip(acc, ct_blocks[idx]))
        observed = get_bit_from_bytes(acc, eq.out_bit)
        rhs_bit = eq.const_term ^ observed
        rows.append(eq.key_mask)
        rhs.append(rhs_bit & 1)

    return rows, rhs


def solve_gf2(rows: List[int], rhs: List[int], n_vars: int = KEY_BITS) -> List[int]:
    """
    Gaussian elimination over GF(2) for a system rows[i] . x = rhs[i].
    Returns one solution vector (bits list). Assumes full rank or at least consistent.
    """
    m = len(rows)
    rows = rows[:]
    rhs = rhs[:]
    where = [-1] * n_vars

    row = 0
    for col in range(n_vars):
        sel = -1
        for i in range(row, m):
            if (rows[i] >> col) & 1:
                sel = i
                break
        if sel == -1:
            continue
        rows[row], rows[sel] = rows[sel], rows[row]
        rhs[row], rhs[sel] = rhs[sel], rhs[row]
        where[col] = row

        for i in range(m):
            if i != row and ((rows[i] >> col) & 1):
                rows[i] ^= rows[row]
                rhs[i] ^= rhs[row]
        row += 1

    # check for inconsistency
    for i in range(row, m):
        if rows[i] == 0 and rhs[i] == 1:
            raise ValueError("system inconsistent")

    sol = [0] * n_vars
    for col in range(n_vars):
        if where[col] != -1:
            sol[col] = rhs[where[col]]
        else:
            sol[col] = 0
    return sol


def bits_to_key_bytes(bits: List[int]) -> bytes:
    """
    Convert 128 bits (bit 0 is bit 0 of key[0]) to 16-byte key.
    """
    val = 0
    for i, b in enumerate(bits):
        if b & 1:
            val |= (1 << i)
    return val.to_bytes(16, "little")


# ============================================================================
# 4. Main attack logic
# ============================================================================

HOST = "challs.glacierctf.com"
PORT = 13380


def main():
    random.seed(1337)

    print("[+] Offline cube search (this may take a bit)...")
    equations = find_equations_parallel()

    print("[+] Building batch for oracle query...")
    all_pts, per_eq_indices = build_plaintext_batch(equations)

    print("[+] Connecting to remote service...")
    with socket.create_connection((HOST, PORT)) as sock:
        ct_blocks = query_oracle_once(sock, all_pts)

        print("[+] Building linear system from oracle response...")
        rows, rhs = build_linear_system_from_oracle(equations, per_eq_indices, ct_blocks)

        print("[+] Solving system over GF(2)...")
        key_bits = solve_gf2(rows, rhs, n_vars=KEY_BITS)
        key_bytes = bits_to_key_bytes(key_bits)
        print(f"[+] Recovered key candidate: {key_bytes.hex()}")

        # Send key and read flag
        recv_until(sock, b"key (hex):")
        # there might be a trailing newline; consume one line
        # (harmless if no extra line)
        try:
            sock.setblocking(False)
            try:
                _ = sock.recv(1)
            except BlockingIOError:
                pass
        finally:
            sock.setblocking(True)

        sock.sendall(key_bytes.hex().encode() + b"\n")
        response = recv_line(sock).decode().strip()
        print(f"[+] Server says: {response}")


if __name__ == "__main__":
    main()
