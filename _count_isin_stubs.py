import json
with open('registries/isin_registry.json', encoding='utf-8') as f:
    data = json.load(f)

all_keys = list(data['isins'].keys())
empty = [k for k, v in data['isins'].items() if not v]
nonempty = [k for k, v in data['isins'].items() if v]

print("Total keys in isins dict:", len(all_keys))
print("  With data:", len(nonempty))
print("  Empty stubs:", len(empty))
print("  Metadata says:", data['metadata']['total_isins'])
print()
if empty:
    print("Empty stub ISINs (placeholders with no data):")
    for k in empty:
        print(" ", k)
