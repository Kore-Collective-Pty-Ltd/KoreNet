path = r'services\ecostress-lab\app.py'
with open(path, 'rb') as f:
    raw = f.read()

lines = raw.split(b'\n')
fixed = []
for line in lines:
    if b'Sovereign Observability' in line and b'\xe2' in line:
        fixed.append(b'# ------------ Sovereign Observability -----------------------------------------')
    else:
        fixed.append(line)
result = b'\n'.join(fixed)
with open(path, 'wb') as f:
    f.write(result)
print('Fixed.')
for i, l in enumerate(result.split(b'\n')[22:26], 23):
    print(f'  L{i}: {l.decode("utf-8", errors="replace")}')
