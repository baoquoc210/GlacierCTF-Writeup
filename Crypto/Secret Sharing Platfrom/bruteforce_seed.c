// Brute-force SSP_RNG_SEED (32-bit) from one observed share token HMAC
// and the corresponding secret_id, as described in the write-up.
//
// Requirements:
//   - OpenSSL development headers / libcrypto
// Compile:
//   gcc bruteforce_seed.c -o bruteforce_seed -lcrypto
//
// Usage:
//   ./bruteforce_seed <share_mac_hex> <secret_id>
//
// where:
//   - <share_mac_hex> is the 32-byte HMAC-SHA256 output for the share token
//     at ctr=12, encoded as 64 hex characters.
//   - <secret_id> is the decimal secret ID derived from ctr=11 via rand_pk().

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <openssl/evp.h>
#include <openssl/hmac.h>

static int hex2bytes(const char *hex, uint8_t *out, size_t outlen) {
    size_t len = strlen(hex);
    if (len != outlen * 2)
        return -1;
    for (size_t i = 0; i < outlen; i++) {
        char byte_hex[3] = {hex[2 * i], hex[2 * i + 1], 0};
        char *end = NULL;
        long v = strtol(byte_hex, &end, 16);
        if (end == byte_hex || v < 0 || v > 255)
            return -1;
        out[i] = (uint8_t)v;
    }
    return 0;
}

static uint64_t rand_pk_from_mac(const uint8_t mac[32]) {
    uint64_t x = 0;
    for (int i = 0; i < 8; i++) {
        x = (x << 8) | mac[i];
    }
    // match rand_pk() in models.py: & ((1 << 63) - 1)
    return x & ((1ULL << 63) - 1);
}

int main(int argc, char **argv) {
    if (argc != 3) {
        fprintf(stderr,
                "Usage: %s <share_mac_hex> <secret_id>\n"
                "  share_mac_hex: 64 hex chars (32-byte HMAC of ctr=12)\n"
                "  secret_id: decimal secret id from rand_pk() (ctr=11)\n",
                argv[0]);
        return 1;
    }

    uint8_t target_mac[32];
    if (hex2bytes(argv[1], target_mac, sizeof(target_mac)) != 0) {
        fprintf(stderr, "Invalid hex for share_mac_hex\n");
        return 1;
    }

    uint64_t target_secret_id = strtoull(argv[2], NULL, 10);
    printf("[*] Target secret_id: %llu\n",
           (unsigned long long)target_secret_id);

    uint8_t key[20];
    uint8_t mac[32];
    unsigned int mac_len = 0;

    uint8_t ctr11[16] = {0};
    uint8_t ctr12[16] = {0};
    ctr11[15] = 11;
    ctr12[15] = 12;

    uint64_t checked = 0;

    for (uint32_t seed = 0;; seed++) {
        // seed.to_bytes(20, big-endian) with only last 4 bytes non-zero
        memset(key, 0, sizeof(key));
        key[16] = (uint8_t)((seed >> 24) & 0xff);
        key[17] = (uint8_t)((seed >> 16) & 0xff);
        key[18] = (uint8_t)((seed >> 8) & 0xff);
        key[19] = (uint8_t)(seed & 0xff);

        // HMAC(key, ctr=12)
        HMAC(EVP_sha256(), key, (int)sizeof(key),
             ctr12, sizeof(ctr12),
             mac, &mac_len);
        if (mac_len != 32) {
            fprintf(stderr, "Unexpected mac_len (%u)\n", mac_len);
            return 1;
        }

        if (memcmp(mac, target_mac, 32) == 0) {
            // Candidate seed found, verify ctr=11 -> secret_id
            HMAC(EVP_sha256(), key, (int)sizeof(key),
                 ctr11, sizeof(ctr11),
                 mac, &mac_len);
            if (mac_len != 32) {
                fprintf(stderr, "Unexpected mac_len (%u)\n", mac_len);
                return 1;
            }
            uint64_t sid = rand_pk_from_mac(mac);
            if (sid == target_secret_id) {
                printf("[+] FOUND_SEED %u (0x%08x)\n", seed, seed);
                return 0;
            }
        }

        checked++;
        if ((checked & 0xFFFFFF) == 0) {
            // progress every ~16M seeds
            printf("\r[*] checked ~%llu seeds",
                   (unsigned long long)checked);
            fflush(stdout);
        }

        if (seed == 0xFFFFFFFFu)
            break;
    }

    printf("\n[-] Seed not found in full 32-bit space\n");
    return 1;
}

