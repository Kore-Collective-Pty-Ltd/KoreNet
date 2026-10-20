"""Normalise the `model:` key in every agent manifest to an approved model."""

import collections
import glob
import os

ALLOWED = {"auto", "claude-fable-5-1", "claude-opus-5-5", "gpt-6.1-sol", "gpt-6-astra", "model-router"}
TARGET = "auto"

before = collections.Counter()
changed = []
nomodel = []

for path in sorted(glob.glob(".github/agents/*.agent.md")):
    raw = open(path, "rb").read()
    newline = "\r\n" if b"\r\n" in raw else "\n"
    lines = raw.decode("utf-8").replace("\r\n", "\n").split("\n")

    if lines[0].strip() != "---":
        continue
    close = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if close is None:
        continue
    hit = next((i for i in range(1, close) if lines[i].startswith("model:")), None)
    if hit is None:
        nomodel.append(os.path.basename(path))
        continue

    current = lines[hit].split(":", 1)[1].strip()
    before[current] += 1
    if current in ALLOWED:
        continue

    lines[hit] = "model: " + TARGET
    open(path, "wb").write(newline.join(lines).encode("utf-8"))
    changed.append((os.path.basename(path), current))

print("=== BEFORE ===")
for model, count in before.most_common():
    print("   %-22s %d" % (model, count))
if nomodel:
    print("   (no model key): %d  %s" % (len(nomodel), nomodel[:5]))

print("\n=== CHANGED -> %s : %d file(s) ===" % (TARGET, len(changed)))
for name, old in changed:
    print("   %-34s was %s" % (name, old))
