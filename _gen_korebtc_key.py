"""
Generate a fresh Bitcoin signet signing keypair and compute the P2WPKH
signetchallenge for KoreBTC sovereign miner setup.
"""
import os, hashlib, struct, subprocess, json

# --- secp256k1 constants ---
P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
Gx = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
Gy = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8

def mod_inv(a, p):
    return pow(a, p - 2, p)

def point_add(P1, P2):
    if P1 is None: return P2
    if P2 is None: return P1
    x1, y1 = P1; x2, y2 = P2
    if x1 == x2:
        if y1 != y2: return None
        lam = (3 * x1 * x1 * mod_inv(2 * y1, P)) % P
    else:
        lam = ((y2 - y1) * mod_inv(x2 - x1, P)) % P
    x3 = (lam * lam - x1 - x2) % P
    y3 = (lam * (x1 - x3) - y1) % P
    return (x3, y3)

def scalar_mult(k, point):
    result = None
    addend = point
    while k:
        if k & 1:
            result = point_add(result, addend)
        addend = point_add(addend, addend)
        k >>= 1
    return result

def hash160(data: bytes) -> bytes:
    sha = hashlib.sha256(data).digest()
    ripemd = hashlib.new("ripemd160", sha).digest()
    return ripemd

def to_wif(privkey_bytes: bytes) -> str:
    """WIF compressed (signet uses same as mainnet version byte 0x80)."""
    payload = b'\x80' + privkey_bytes + b'\x01'
    checksum = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    from_bytes = int.from_bytes(payload + checksum, 'big')
    alphabet = b'123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
    result = b''
    while from_bytes:
        from_bytes, r = divmod(from_bytes, 58)
        result = bytes([alphabet[r]]) + result
    # leading zeros
    for byte in (payload + checksum):
        if byte == 0:
            result = bytes([alphabet[0]]) + result
        else:
            break
    return result.decode()

# Generate a deterministic but unique key for KoreBTC sovereign miner
# Use sha256 of a well-known seed so it's reproducible
SEED = b"KORENET_SOVEREIGN_BTC_MINER_2026_V1"
privkey_int = int.from_bytes(hashlib.sha256(SEED).digest(), 'big') % N

privkey_bytes = privkey_int.to_bytes(32, 'big')
print(f"Private key (hex): {privkey_bytes.hex()}")

# Compute compressed pubkey
Gpoint = (Gx, Gy)
pubpoint = scalar_mult(privkey_int, Gpoint)
x, y = pubpoint
prefix = b'\x02' if y % 2 == 0 else b'\x03'
compressed_pubkey = prefix + x.to_bytes(32, 'big')
print(f"Compressed pubkey: {compressed_pubkey.hex()}")

# WIF
wif = to_wif(privkey_bytes)
print(f"WIF:               {wif}")

# Compute signetchallenge: P2WPKH = OP_0 PUSH20 <hash160(pubkey)>
h160 = hash160(compressed_pubkey)
signetchallenge = "0014" + h160.hex()
print(f"Signetchallenge:   {signetchallenge}")
print(f"Hash160:           {h160.hex()}")

# Save to file for use in other scripts
out = {
    "privkey_hex": privkey_bytes.hex(),
    "pubkey_hex": compressed_pubkey.hex(),
    "wif": wif,
    "signetchallenge": signetchallenge,
    "hash160": h160.hex()
}
with open("_korebtc_miner_key.json", "w") as f:
    json.dump(out, f, indent=2)
print("\nSaved to _korebtc_miner_key.json")
