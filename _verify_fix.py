import re, pathlib
CONTROLLERS_DIR = pathlib.Path(r'C:\Code\KoreNet\KoreNet\KoreNet.API\Controllers')
PATTERN = re.compile(r'(\);[ \t]*\r?\n)([ \t]+)\}\);([ \t]*\r?\n)')
total = 0
for cs_file in CONTROLLERS_DIR.rglob('*.cs'):
    content = cs_file.read_text(encoding='utf-8')
    matches = PATTERN.findall(content)
    if matches:
        print(f'{cs_file.name}: {len(matches)} remaining')
        total += len(matches)
print(f'Total remaining: {total}')
