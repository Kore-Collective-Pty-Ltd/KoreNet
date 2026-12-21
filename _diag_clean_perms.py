import json

# Load current permissions
perms = json.load(open(r"C:\Code\KoreNetFinal\KoreNet\_diag_current_perms.json"))

STALE_GUIDS = {"32fbd61c-9bf4-4127-886e-7f491c3aa95a", "7df5c721-7114-4ba8-9047-511f09b31342"}

# Filter out stale GUIDs
for resource in perms:
    original_count = len(resource.get("resourceAccess", []))
    resource["resourceAccess"] = [
        p for p in resource.get("resourceAccess", [])
        if p["id"] not in STALE_GUIDS
    ]
    new_count = len(resource["resourceAccess"])
    if original_count != new_count:
        print(f"Removed {original_count - new_count} stale entries from resource {resource['resourceAppId']}")

# Write cleaned version
with open(r"C:\Code\KoreNetFinal\KoreNet\_diag_cleaned_perms.json", "w") as f:
    json.dump(perms, f, indent=2)

print(f"Cleaned permissions written. Total resource access entries: {sum(len(r['resourceAccess']) for r in perms)}")
