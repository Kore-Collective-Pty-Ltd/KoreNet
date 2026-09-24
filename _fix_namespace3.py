import os, glob, re

# Fix all .cs files in KoreNet.API - normalize any stacked global:: to single one
root = r'C:\Code\KoreNet\KoreNet\KoreNet.API'
files_changed = 0
occurrences = 0

# Match any number (2+) of chained global:: before Common.Fabric.Services
stacked_pattern = re.compile(r'(?:global::){2,}Common\.Fabric\.Services\.')
single_global = 'global::Common.Fabric.Services.'

# Also fix using directives that got broken: "using global::Common.Fabric.Services;"
# should remain valid, but "using global::global::..." needs fixing too
using_stacked = re.compile(r'using (?:global::){2,}Common\.Fabric\.Services')
using_fixed = 'using global::Common.Fabric.Services'

for cs_file in glob.glob(os.path.join(root, '**', '*.cs'), recursive=True):
    try:
        with open(cs_file, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
        
        new_content = stacked_pattern.sub(single_global, content)
        new_content = using_stacked.sub(using_fixed, new_content)
        
        if new_content != content:
            count = len(stacked_pattern.findall(content)) + len(using_stacked.findall(content))
            with open(cs_file, 'w', encoding='utf-8', errors='replace') as f:
                f.write(new_content)
            files_changed += 1
            occurrences += count
    except Exception as e:
        print(f'Error processing {cs_file}: {e}')

print(f'Normalized {occurrences} stacked global:: occurrences across {files_changed} files')
