import re
import os

log = os.path.join(os.environ["TEMP"], "_cqo_err.log")
text = open(log, encoding="utf-8", errors="replace").read()
pairs = re.findall(
    r"Unable to resolve service for type '([^']+)' while attempting to activate '([^']+)'",
    text,
)
missing = sorted({a for a, _ in pairs})
targets = sorted({b for _, b in pairs})
print("MISSING SERVICES (%d):" % len(missing))
for x in missing:
    print("  ", x)
print("ACTIVATION TARGETS (%d):" % len(targets))
for x in targets[:30]:
    print("  ", x)
