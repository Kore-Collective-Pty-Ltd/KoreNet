import sys, json, base64

d = json.load(sys.stdin)["data"]
ok = 0
empty = 0
for k, v in sorted(d.items()):
    val = base64.b64decode(v).decode() if v else ""
    status = "OK   " if val else "EMPTY"
    if val:
        ok += 1
    else:
        empty += 1
    print(f"  {status}  {k}")

print(f"\n{ok} populated, {empty} empty")
