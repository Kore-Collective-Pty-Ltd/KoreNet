import yaml

input_file = "Infrastructure/helm/korenet-umbrella/values.yaml"
output_file = "Infrastructure/helm/korenet-umbrella/values.deduped.yaml"

with open(input_file, "r", encoding="utf-8") as f:
    lines = f.readlines()

# Find all top-level keys and their start lines
service_blocks = {}
current_key = None
current_start = None
for i, line in enumerate(lines):
    if line.strip() == "" or line.startswith("#"):
        continue
    if not line.startswith(" ") and ":" in line:
        key = line.split(":")[0].strip()
        if current_key is not None:
            service_blocks.setdefault(current_key, []).append((current_start, i))
        current_key = key
        current_start = i
# Add the last block
if current_key is not None:
    service_blocks.setdefault(current_key, []).append((current_start, len(lines)))

# For each key, keep only the last block
keep_lines = set()
for key, blocks in service_blocks.items():
    start, end = blocks[-1]
    keep_lines.update(range(start, end))

# Write deduplicated file
with open(output_file, "w", encoding="utf-8") as f:
    for i, line in enumerate(lines):
        if i in keep_lines:
            f.write(line)

print(f"Deduplicated YAML written to {output_file}")
