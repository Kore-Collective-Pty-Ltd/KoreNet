import os, glob

root = r'C:\Code\KoreNet\KoreNet\KoreNet.API\Controllers'
pattern = 'Common.Fabric.Services.'
replacement = 'global::Common.Fabric.Services.'
files_changed = 0
occurrences = 0

for cs_file in glob.glob(os.path.join(root, '**', '*.cs'), recursive=True):
    with open(cs_file, 'r', encoding='utf-8') as f:
        content = f.read()
    if pattern in content:
        count = content.count(pattern)
        new_content = content.replace(pattern, replacement)
        with open(cs_file, 'w', encoding='utf-8') as f:
            f.write(new_content)
        files_changed += 1
        occurrences += count

print(f'Changed {occurrences} occurrences across {files_changed} files')
