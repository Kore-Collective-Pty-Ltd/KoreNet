import yaml
import sys

with open("Infrastructure/helm/korenet-umbrella/Chart.yaml", "r") as f:
    chart_data = yaml.safe_load(f)

seen_deps = set()
clean_deps = []

for dep in chart_data.get("dependencies", []):
    dep_name = dep.get("name", "")

    if not dep_name or dep_name in seen_deps:
        continue

    if isinstance(dep.get("version"), list):
        dep["version"] = dep["version"][0]

    seen_deps.add(dep_name)
    clean_deps.append(dep)

chart_data["dependencies"] = clean_deps

with open("Infrastructure/helm/korenet-umbrella/Chart.yaml", "w") as f:
    yaml.dump(chart_data, f, default_flow_style=False, sort_keys=False)

print(
    f"Cleaned Chart.yaml: removed {len(chart_data.get('dependencies', [])) - len(clean_deps)} duplicate dependencies"
)
print(f"Final dependency count: {len(clean_deps)}")
