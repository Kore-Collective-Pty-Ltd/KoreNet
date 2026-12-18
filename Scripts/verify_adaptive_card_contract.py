"""Verify every Adaptive Card sender satisfies Graph's attachment-id contract."""
import io
import re
import sys

TARGETS = [
    "KoreNet.API/Controllers/GraphController.cs",
    "KoreNet.Teams/Services/GraphTeamsClient.cs",
    "Tools/benjii-controlplane/src/infrastructure/graph/graphMessageClient.ts",
    "Tools/mcp-graph-server/src/index.ts",
    "infra/mcp-watchdog/servers/graph-mcp.js",
]

failed = 0
for path in TARGETS:
    try:
        text = io.open(path, encoding="utf-8", errors="replace").read()
    except FileNotFoundError:
        print(f"  {path:<58} MISSING")
        failed += 1
        continue

    sites = []
    for m in re.finditer(r"vnd\.microsoft\.card\.adaptive", text):
        seg = text[max(0, m.start() - 500):m.start() + 700]
        # Incoming-webhook payloads ({type:'message', attachments:[...]}) are a different
        # Teams surface and carry no body/attachment-id contract - only assess chatMessage.
        if re.search(r"\b(body|Body)\s*[:=]", seg):
            sites.append(m.start())

    refs = re.findall(r"<attachment([^>]*)>", text)
    bare = [r for r in refs if "id" not in r]

    ids_ok = 0
    for i in sites:
        seg = text[max(0, i - 400):i + 400]
        if re.search(r"(?:\bId\s*=|\bid\s*:)\s*", seg):
            ids_ok += 1

    ok = sites and ids_ok == len(sites) and refs and not bare
    if not ok:
        failed += 1
    print(f"  {path.split('/')[-1]:<26} sites={len(sites)} withId={ids_ok} "
          f"bodyRefs={len(refs)} bareRefs={len(bare)}  {'PASS' if ok else 'FAIL'}")

print(f"\n  RESULT: {'ALL SENDERS COMPLIANT' if failed == 0 else str(failed) + ' FAILING'}")
sys.exit(1 if failed else 0)
