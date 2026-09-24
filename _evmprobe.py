import json
import sys
import urllib.request

NOTARY = "0xDA871a91e20e2B67c6027aFF4DA165f4ADAfB8BA"


def rpc(url, method, params=None):
    payload = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": method, "params": params or []
    }).encode()
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read()).get("result")


for url in sys.argv[1:]:
    print(f"=== {url} ===")
    try:
        cid = rpc(url, "eth_chainId")
        blk = rpc(url, "eth_blockNumber")
        print(f"   chainId     : {cid}  ({int(cid, 16) if cid else '?'})")
        print(f"   blockNumber : {blk}  ({int(blk, 16) if blk else '?'})")

        g = rpc(url, "eth_getBlockByNumber", ["0x0", False])
        if g:
            print(f"   GENESIS hash: {g.get('hash')}")
            print(f"   genesis root: {g.get('stateRoot')}")

        h = rpc(url, "eth_getBlockByNumber", ["latest", False])
        if h:
            print(f"   head hash   : {h.get('hash')}")
            print(f"   head number : {h.get('number')}")

        code = rpc(url, "eth_getCode", [NOTARY, "latest"])
        present = bool(code and code != "0x")
        print(f"   notary {NOTARY[:10]}..: {'PRESENT' if present else 'absent'}")
        if present:
            print(f"   notary codesize: {(len(code) - 2) // 2} bytes")
    except Exception as e:  # unreachable / not serving
        print(f"   UNREACHABLE: {type(e).__name__}: {e}")
    print()
