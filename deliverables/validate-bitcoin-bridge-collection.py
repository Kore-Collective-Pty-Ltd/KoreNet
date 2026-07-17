#!/usr/bin/env python3
"""
Validate Bitcoin-Bank-Bridge Postman Collection
"""

import json
import sys
from pathlib import Path


def validate_postman_collection(collection_path):
    """Validate Postman collection structure and content"""
    print("🔍 Validating Bitcoin-Bank-Bridge Postman Collection")
    print("=" * 60)

    try:
        with open(collection_path, "r") as f:
            collection = json.load(f)
    except FileNotFoundError:
        print(f"❌ Collection file not found: {collection_path}")
        return False
    except json.JSONDecodeError as e:
        print(f"❌ Invalid JSON: {e}")
        return False

    # Validate info section
    print("\n📋 Validating Collection Info...")
    if "info" not in collection:
        print("❌ Missing 'info' section")
        return False

    info = collection["info"]
    required_info = ["name", "description", "schema"]
    for field in required_info:
        if field not in info:
            print(f"❌ Missing required info field: {field}")
            return False
        print(f"✅ {field}: {info[field][:50]}...")

    # Validate schema version
    if "v2.1.0" not in info.get("schema", ""):
        print(f"⚠️  Warning: Schema version is {info.get('schema')}")
    else:
        print(f"✅ Schema version: v2.1.0")

    # Validate variables
    print("\n📊 Validating Collection Variables...")
    if "variable" not in collection:
        print("⚠️  No collection variables defined")
    else:
        variables = collection["variable"]
        print(f"✅ Found {len(variables)} collection variables")
        for var in variables:
            if "key" in var and "value" in var:
                print(f"  • {var['key']}: {var.get('type', 'string')}")

    # Validate authentication
    print("\n🔐 Validating Authentication...")
    if "auth" not in collection:
        print("⚠️  No authentication configured")
    else:
        auth_type = collection["auth"].get("type", "unknown")
        print(f"✅ Authentication type: {auth_type}")

    # Validate items (folders and requests)
    print("\n📁 Validating Collection Structure...")
    if "item" not in collection:
        print("❌ Missing 'item' section")
        return False

    items = collection["item"]
    total_folders = 0
    total_requests = 0

    for item in items:
        if "item" in item:
            # This is a folder
            total_folders += 1
            folder_name = item.get("name", "Unnamed")
            folder_items = item["item"]
            print(f"✅ Folder: {folder_name} ({len(folder_items)} requests)")

            for request_item in folder_items:
                if "request" in request_item:
                    total_requests += 1
                    req = request_item["request"]
                    method = req.get("method", "UNKNOWN")
                    req_name = request_item.get("name", "Unnamed")

                    # Validate URL
                    if "url" not in req:
                        print(f"  ❌ Request '{req_name}' missing URL")
                        return False

                    # Check for test scripts
                    has_tests = False
                    if "event" in request_item:
                        for event in request_item["event"]:
                            if event.get("listen") == "test":
                                has_tests = True
                                break

                    status = "✅" if has_tests else "⚠️ "
                    print(f"  {status} {method} - {req_name}")

    print(f"\n📈 Collection Summary:")
    print(f"  • Total Folders: {total_folders}")
    print(f"  • Total Requests: {total_requests}")

    # Validate pre-request scripts
    print("\n🔧 Validating Pre-request Scripts...")
    if "event" not in collection:
        print("⚠️  No collection-level pre-request scripts")
    else:
        prerequest_found = False
        for event in collection["event"]:
            if event.get("listen") == "prerequest":
                prerequest_found = True
                exec_lines = len(event.get("script", {}).get("exec", []))
                print(f"✅ Pre-request script found ({exec_lines} lines)")

        if not prerequest_found:
            print("⚠️  No pre-request script configured")

    # Validate specific Bitcoin-Bank-Bridge requirements
    print("\n🌉 Validating Bridge-Specific Requirements...")

    # Check for bridge workflow folders
    bridge_folders = [
        "Bridge Health & Monitoring",
        "Complete Bridge Workflow",
        "Enhanced Verification Suite",
        "Webhook & Async Processing",
    ]

    found_folders = []
    for item in items:
        item_name = item.get("name", "")
        for bridge_folder in bridge_folders:
            if bridge_folder.lower() in item_name.lower():
                found_folders.append(bridge_folder)
                print(f"✅ Found: {bridge_folder}")

    if len(found_folders) < 3:
        print(f"⚠️  Warning: Only found {len(found_folders)}/4 expected bridge folders")

    print("\n" + "=" * 60)
    print("✅ COLLECTION VALIDATION COMPLETED SUCCESSFULLY")
    print("=" * 60)
    print(f"\n📦 Collection: {info.get('name')}")
    print(f"📝 Description: {info.get('description', '')[:80]}...")
    print(
        f"🔢 Version: {info.get('version', {}).get('major', 0)}.{info.get('version', {}).get('minor', 0)}.{info.get('version', {}).get('patch', 0)}"
    )
    print(f"📁 Folders: {total_folders}")
    print(f"📄 Requests: {total_requests}")

    return True


def main():
    """Main validation function"""
    collection_path = (
        Path(__file__).parent
        / "Bitcoin-Bank-Bridge-Master-Collection.postman_collection.json"
    )

    if not collection_path.exists():
        # Try relative path from repo root
        collection_path = (
            Path(__file__).parent.parent
            / "deliverables"
            / "Bitcoin-Bank-Bridge-Master-Collection.postman_collection.json"
        )

    if not collection_path.exists():
        print(f"❌ Collection file not found at: {collection_path}")
        return False

    success = validate_postman_collection(collection_path)

    if success:
        print("\n🎉 All validations passed!")
        print("✅ Collection is ready for use in Postman")
        return True
    else:
        print("\n❌ Validation failed")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
