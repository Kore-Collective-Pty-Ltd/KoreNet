import os, glob

# Fix all .cs files in KoreNet.API (not just Controllers)
root = r'C:\Code\KoreNet\KoreNet\KoreNet.API'
pattern = 'Common.Fabric.Services.'
replacement = 'global::Common.Fabric.Services.'
files_changed = 0
occurrences = 0

# Skip files that already have global:: (from previous run on Controllers)
already_fixed = 'global::Common.Fabric.Services.'

for cs_file in glob.glob(os.path.join(root, '**', '*.cs'), recursive=True):
    with open(cs_file, 'r', encoding='utf-8', errors='replace') as f:
        content = f.read()
    # Only process files that still have unqualified Common.Fabric.Services.
    # (i.e., Common.Fabric.Services. that is NOT preceded by global::)
    if pattern in content:
        # Count how many are not already global::
        import re
        non_global = re.findall(r'(?<!global::)Common\.Fabric\.Services\.', content)
        if non_global:
            count = len(non_global)
            new_content = re.sub(r'(?<!global::)Common\.Fabric\.Services\.', 'global::Common.Fabric.Services.', content)
            with open(cs_file, 'w', encoding='utf-8', errors='replace') as f:
                f.write(new_content)
            files_changed += 1
            occurrences += count

print(f'Changed {occurrences} occurrences across {files_changed} files (non-Controllers)')
