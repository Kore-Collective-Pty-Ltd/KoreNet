import json
import sys

files_to_validate = [
    "pacs008_1b_usd_gowthega_galaxy_india.json",
    "universal_settlement_gowthega_galaxy.json",
]

all_valid = True

for filename in files_to_validate:
    try:
        with open(filename, "r") as f:
            json.load(f)
        print(f"✅ {filename} is valid JSON")
    except FileNotFoundError:
        print(f"❌ {filename} not found")
        all_valid = False
    except json.JSONDecodeError as e:
        print(f"❌ {filename} has invalid JSON: {e}")
        all_valid = False
    except Exception as e:
        print(f"❌ {filename} error: {e}")
        all_valid = False

if all_valid:
    print("\n✅ All JSON files are valid")
    sys.exit(0)
else:
    print("\n❌ Some JSON files have errors")
    sys.exit(1)
