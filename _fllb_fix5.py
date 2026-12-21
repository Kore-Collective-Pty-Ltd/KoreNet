p = r"C:\Code\KoreNetFinal\KoreNet\Scripts\force_lift_liquidity_blanket_quantum_sovereign.py"
raw = open(p, "rb").read().decode("utf-8")

# 1) add _lick_key_bytes helper after _lick_signing_key's raise block
old1 = (
    '    raise RunbookGateError(\r\n'
    '        "LICK HMAC key unavailable (env + Key Vault shim both failed) - fail-CLOSED"\r\n'
    '    )\r\n'
    '\r\n'
    '\r\n'
    'def _auth_headers('
)
new1 = (
    '    raise RunbookGateError(\r\n'
    '        "LICK HMAC key unavailable (env + Key Vault shim both failed) - fail-CLOSED"\r\n'
    '    )\r\n'
    '\r\n'
    '\r\n'
    'def _lick_key_bytes() -> bytes:\r\n'
    '    """Decode the LICK key exactly like the server (Common.Fabric\r\n'
    '    LickKeyService.DecodeKey): base64 first, UTF-8 fallback. Signing\r\n'
    '    with the wrong byte representation produces invalid signatures.\r\n'
    '    """\r\n'
    '    key = _lick_signing_key()\r\n'
    '    try:\r\n'
    '        return base64.b64decode(key, validate=True)\r\n'
    '    except Exception:\r\n'
    '        return key.encode("utf-8")\r\n'
    '\r\n'
    '\r\n'
    'def _auth_headers('
)
assert raw.count(old1) == 1, f"old1 count={raw.count(old1)}"
raw = raw.replace(old1, new1, 1)

# 2) use decoded key bytes in the HMAC
old2 = (
    '    sig = hmac.new(\r\n'
    '        _lick_signing_key().encode(), canonical.encode(), hashlib.sha256\r\n'
    '    ).hexdigest()'
)
new2 = (
    '    sig = hmac.new(\r\n'
    '        _lick_key_bytes(), canonical.encode(), hashlib.sha256\r\n'
    '    ).hexdigest()'
)
assert raw.count(old2) == 1, f"old2 count={raw.count(old2)}"
raw = raw.replace(old2, new2, 1)

with open(p, "wb") as fh:
    fh.write(raw.encode("utf-8"))
print("fixed")
