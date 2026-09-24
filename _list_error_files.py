import re
lines = open('_acr_build_77_7_22.txt', encoding='utf-8', errors='replace').readlines()
files = sorted(set(
    m.group(1)
    for l in lines
    for m in [re.search(r'/Controllers/(\w+\.cs)', l)]
    if m
))
print(f"Total files with errors: {len(files)}")
for f in files:
    print(f)
