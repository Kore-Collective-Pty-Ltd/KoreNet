#!/usr/bin/env python3
"""
Apply Bryan Wayne Maiden contact details to ALL accounts in KoreNet
For: Kore Collective, Bryan Wayne Maiden, #NOMFC, and any related accounts
Contact: +27 73 8555959, bryan@korecollective.co.za
"""

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

# Bryan Wayne Maiden contact details
BRYAN_CONTACT = {
    "name": "Bryan Wayne Maiden",
    "phone": "+27 73 8555959",
    "email": "bryan@korecollective.co.za",
    "role": "Primary Signatory",
    "authority": "FULL_POWER"
}

# Patterns to match for accounts that should be updated
ACCOUNT_PATTERNS = [
    r"kore.collective",
    r"kore collective",
    r"bryan.*maiden",
    r"bw.*maiden",
    r"nomfc",
    r"#nomfc",
    r"korecollective",
    r"bryan@",
    r"2020/118214/07"  # Kore Collective registration number
]

def should_update_file(content):
    """Check if file contains Kore Collective, Bryan Wayne Maiden, or NOMFC references"""
    content_lower = content.lower()
    for pattern in ACCOUNT_PATTERNS:
        if re.search(pattern, content_lower, re.IGNORECASE):
            return True
    return False

def update_json_contact_fields(data, path=""):
    """Recursively update contact fields in JSON data"""
    updated = False
    
    if isinstance(data, dict):
        # Check if this is a contact-related object
        keys_lower = {k.lower(): k for k in data.keys()}
        
        # Update phone fields
        phone_keys = ["phone", "contact_phone", "phone_number", "mobile", "telephone", "signatory_phone"]
        for pk in phone_keys:
            if pk in keys_lower:
                actual_key = keys_lower[pk]
                old_value = data[actual_key]
                if old_value and old_value != BRYAN_CONTACT["phone"]:
                    # Only update if it looks like a phone number or placeholder
                    if isinstance(old_value, str) and (old_value.startswith("+") or old_value == "TBD" or "phone" in old_value.lower() or old_value == ""):
                        data[actual_key] = BRYAN_CONTACT["phone"]
                        updated = True
        
        # Update email fields
        email_keys = ["email", "contact_email", "email_address", "signatory_email", "primary_email"]
        for ek in email_keys:
            if ek in keys_lower:
                actual_key = keys_lower[ek]
                old_value = data[actual_key]
                if old_value and old_value != BRYAN_CONTACT["email"]:
                    # Only update if it looks like an email or placeholder
                    if isinstance(old_value, str) and ("@" in old_value or old_value == "TBD" or old_value == ""):
                        # Check if this is a Kore Collective related email
                        if "kore" in old_value.lower() or "bryan" in old_value.lower() or old_value == "TBD" or old_value == "":
                            data[actual_key] = BRYAN_CONTACT["email"]
                            updated = True
        
        # Update signatory name if it's Bryan related
        name_keys = ["signatory_name", "account_holder_name", "primary_signatory", "signatory"]
        for nk in name_keys:
            if nk in keys_lower:
                actual_key = keys_lower[nk]
                old_value = data[actual_key]
                if isinstance(old_value, str) and ("bryan" in old_value.lower() or "maiden" in old_value.lower() or "bw" in old_value.lower()):
                    if old_value != BRYAN_CONTACT["name"]:
                        data[actual_key] = BRYAN_CONTACT["name"]
                        updated = True
        
        # Recursively process nested objects
        for key, value in data.items():
            if update_json_contact_fields(value, f"{path}.{key}"):
                updated = True
    
    elif isinstance(data, list):
        for i, item in enumerate(data):
            if update_json_contact_fields(item, f"{path}[{i}]"):
                updated = True
    
    return updated

def process_json_file(filepath):
    """Process a single JSON file and update contact details"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check if file should be updated
        if not should_update_file(content):
            return False, "No matching patterns"
        
        # Parse JSON
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            return False, "Invalid JSON"
        
        # Update contact fields
        if update_json_contact_fields(data):
            # Write back
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
            return True, "Updated"
        else:
            return False, "No fields to update"
    
    except Exception as e:
        return False, f"Error: {str(e)}"

def find_all_json_files(root_dir):
    """Find all JSON files in the repository"""
    json_files = []
    exclude_dirs = ['.git', 'node_modules', '__pycache__', '.venv', 'venv']
    
    for root, dirs, files in os.walk(root_dir):
        # Skip excluded directories
        dirs[:] = [d for d in dirs if d not in exclude_dirs]
        
        for file in files:
            if file.endswith('.json'):
                json_files.append(os.path.join(root, file))
    
    return json_files

def main():
    print("=" * 80)
    print("APPLY BRYAN WAYNE MAIDEN CONTACT TO ALL KORENET ACCOUNTS")
    print("=" * 80)
    print(f"\nContact Details:")
    print(f"  Name: {BRYAN_CONTACT['name']}")
    print(f"  Phone: {BRYAN_CONTACT['phone']}")
    print(f"  Email: {BRYAN_CONTACT['email']}")
    print(f"  Role: {BRYAN_CONTACT['role']}")
    print(f"  Authority: {BRYAN_CONTACT['authority']}")
    print(f"\nTimestamp: {datetime.now(timezone.utc).isoformat()}")
    
    repo_dir = "/home/ubuntu/repos/KoreNet"
    
    print(f"\nSearching for JSON files in {repo_dir}...")
    json_files = find_all_json_files(repo_dir)
    print(f"Found {len(json_files)} JSON files")
    
    print("\n" + "-" * 40)
    print("PROCESSING FILES")
    print("-" * 40)
    
    updated_files = []
    skipped_files = []
    error_files = []
    
    for filepath in json_files:
        relative_path = os.path.relpath(filepath, repo_dir)
        success, message = process_json_file(filepath)
        
        if success:
            updated_files.append(relative_path)
            print(f"  [UPDATED] {relative_path}")
        elif "Error" in message:
            error_files.append((relative_path, message))
        else:
            skipped_files.append((relative_path, message))
    
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"\nTotal JSON files scanned: {len(json_files)}")
    print(f"Files updated: {len(updated_files)}")
    print(f"Files skipped: {len(skipped_files)}")
    print(f"Files with errors: {len(error_files)}")
    
    if updated_files:
        print(f"\n--- Updated Files ({len(updated_files)}) ---")
        for f in updated_files[:50]:  # Show first 50
            print(f"  - {f}")
        if len(updated_files) > 50:
            print(f"  ... and {len(updated_files) - 50} more")
    
    if error_files:
        print(f"\n--- Files with Errors ({len(error_files)}) ---")
        for f, msg in error_files[:10]:
            print(f"  - {f}: {msg}")
    
    # Save summary
    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "contact_applied": BRYAN_CONTACT,
        "total_files_scanned": len(json_files),
        "files_updated": len(updated_files),
        "files_skipped": len(skipped_files),
        "files_with_errors": len(error_files),
        "updated_files_list": updated_files,
        "error_files_list": [(f, m) for f, m in error_files]
    }
    
    summary_path = os.path.join(repo_dir, "output", f"bryan_contact_update_summary_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json")
    os.makedirs(os.path.dirname(summary_path), exist_ok=True)
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2)
    print(f"\nSummary saved to: {summary_path}")
    
    return updated_files

if __name__ == "__main__":
    updated = main()
    print(f"\nTotal files updated: {len(updated)}")
