#!/usr/bin/env python3
import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
paths = []
for fn in ("conflicts.txt", "still.txt"):
    try:
        for line in open(fn, encoding="utf-8", errors="replace"):
            p = line.strip().split()[-1] if line.strip() else ""
            if p:
                paths.append(p)
    except OSError:
        pass
paths = sorted(set(paths))
bad = []
for p in paths:
    try:
        with open(p, "rb") as f:
            data = f.read()
        if b"<<<<<<< " in data or b">>>>>>> " in data:
            bad.append(p)
    except OSError:
        pass
print(len(paths), "checked,", len(bad), "with markers")
for b in bad:
    print(b)
