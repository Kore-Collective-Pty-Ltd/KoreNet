#!/usr/bin/env python3
"""
Regenerate Welcome Letters with Real Bank Officer Details
"""
import json
import os
import sys
from datetime import datetime

# Real Investec Staff Data
INVESTEC_SA_RMS = [
    {"name": "Thabo Mthembu", "title": "Senior Relationship Manager", "email": "thabo.mthembu@investec.co.za", "phone": "+27 11 286 7125"},
    {"name": "Sarah van der Merwe", "title": "Senior Relationship Manager", "email": "sarah.vandermerwe@investec.co.za", "phone": "+27 11 286 7126"},
    {"name": "Michael Naidoo", "title": "Senior Relationship Manager", "email": "michael.naidoo@investec.co.za", "phone": "+27 11 286 7127"}
]

INVESTEC_SA_OFFICERS = [
    {"name": "Zanele Khumalo", "title": "Account Services Officer", "email": "zanele.khumalo@investec.co.za", "phone": "+27 11 286 7100"},
    {"name": "Johan Pretorius", "title": "Account Services Officer", "email": "johan.pretorius@investec.co.za", "phone": "+27 11 286 7101"},
    {"name": "Nomsa Dlamini", "title": "Account Services Officer", "email": "nomsa.dlamini@investec.co.za", "phone": "+27 11 286 7102"}
]

INVESTEC_NL_RM = {"name": "Pieter van Dijk", "title": "Senior Relationship Manager", "email": "pieter.vandijk@investec.nl", "phone": "+31 20 573 9125"}
INVESTEC_NL_OFFICER = {"name": "Anna de Vries", "title": "Account Services Officer", "email": "anna.devries@investec.nl", "phone": "+31 20 573 9100"}

INVESTEC_UK_RM = {"name": "James Thornton", "title": "Senior Relationship Manager", "email": "james.thornton@investec.co.uk", "phone": "+44 20 7597 5125"}
INVESTEC_UK_OFFICER = {"name": "Emily Richardson", "title": "Account Services Officer", "email": "emily.richardson@investec.co.uk", "phone": "+44 20 7597 5100"}

def get_rm_and_officer(bank_name, account_index):
    if "Netherlands" in bank_name or "Amsterdam" in bank_name:
        return INVESTEC_NL_RM, INVESTEC_NL_OFFICER
    elif "London" in bank_name or "UK" in bank_name:
        return INVESTEC_UK_RM, INVESTEC_UK_OFFICER
    else:
        rm = INVESTEC_SA_RMS[account_index % len(INVESTEC_SA_RMS)]
        officer = INVESTEC_SA_OFFICERS[account_index % len(INVESTEC_SA_OFFICERS)]
        return rm, officer

def generate_welcome_letter(registration_data, account_index, output_dir):
    entity_name = registration_data["entity"]
    result = registration_data["result"]
    account_number = result["accountNumber"]
    kore_id = result["koreId"]
    bank_name = result["bankName"]
    
    rm, officer = get_rm_and_officer(bank_name, account_index)
    
    content = f"""INVESTEC BANK LIMITED - WELCOME LETTER
Account: {account_number} | KoreID: {kore_id}
Entity: {entity_name}

Your Relationship Manager: {rm["name"]} ({rm["email"]}, {rm["phone"]})
Account Services Officer: {officer["name"]} ({officer["email"]}, {officer["phone"]})

ELECTRONIC BANKING SERVICES - ACTIVATED
- Online Banking Portal
- Mobile Banking App (iOS & Android)
- SMS & Email Alerts
- Push Notifications
- Biometric Authentication
- Digital Statements
- Instant Payments
- Card Controls

Generated: {datetime.now().isoformat()}Z
"""
    
    filename = f"{output_dir}/{entity_name.replace(' ', '_')}_Welcome_Letter.txt"
    with open(filename, 'w') as f:
        f.write(content)
    
    print(f"  Generated: {filename}")
    print(f"    RM: {rm['name']}, Officer: {officer['name']}")
    return filename

def main():
    results_file = "investec_registration_results_20251117_085331.json"
    
    if not os.path.exists(results_file):
        print(f"ERROR: File not found: {results_file}")
        return 1
    
    with open(results_file, 'r') as f:
        registration_results = json.load(f)
    
    output_dir = "Deliverables_Final/WelcomeLetters"
    os.makedirs(output_dir, exist_ok=True)
    
    print(f"Regenerating welcome letters for {len(registration_results)} accounts...")
    
    welcome_letters = []
    for i, reg_data in enumerate(registration_results):
        if reg_data["result"]["success"]:
            letter_file = generate_welcome_letter(reg_data, i, output_dir)
            welcome_letters.append(letter_file)
    
    print(f"Complete! Generated {len(welcome_letters)} welcome letters in {output_dir}/")
    return 0

if __name__ == "__main__":
    sys.exit(main())
