import json
import os
import shutil

SRC = r"MSTeamsNotification.Module\TeamsAgentManifests\korenet-tools-openapi.json"
DST = r"C:\Code\_fleetgen\MSTeamsNotification.Module\TeamsAgentManifests\korenet-tools-openapi.json"
BACKUP = os.path.join(os.environ["TEMP"], "fleetgen_template_backup")
os.makedirs(BACKUP, exist_ok=True)


def stats(p):
    j = json.load(open(p, encoding="utf-8-sig"))
    ops = sum(
        1
        for x in j["paths"].values()
        for k in x
        if k.lower() in ("get", "post", "put", "patch", "delete")
    )
    return ops, j.get("security"), list(j["components"]["securitySchemes"])


print("  before -> _fleetgen template:", stats(DST))
shutil.copy2(DST, os.path.join(BACKUP, "korenet-tools-openapi.json"))

raw = open(SRC, "rb").read()
crlf = raw.count(b"\r\n")
lf_only = raw.count(b"\n") - crlf
print(f"  copying fixed template ({len(raw)} bytes, CRLF={crlf}, LFonly={lf_only})")
open(DST, "wb").write(raw)

print("  after  -> _fleetgen template:", stats(DST))
print(f"  backup: {BACKUP}")
