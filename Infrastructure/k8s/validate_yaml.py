import yaml
import sys

files = [
    "cert-rotation-cronjob.yaml",
    "cert-updater-rbac.yaml",
    "cert-updater-secrets.yaml",
]
for file in files:
    try:
        with open(file, "r") as f:
            yaml.safe_load(f)
        print(f"✓ {file}: Valid YAML syntax")
    except yaml.YAMLError as e:
        print(f"✗ {file}: YAML syntax error - {e}")
        sys.exit(1)
    except Exception as e:
        print(f"✗ {file}: Error - {e}")
        sys.exit(1)
print("All YAML files have valid syntax")
