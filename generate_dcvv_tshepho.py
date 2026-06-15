#!/usr/bin/env python3
"""
Generate dynamic CVV for Tshepho Johnny Madisa's KoreOne Global Black Card
"""

import requests
import json
import os
from datetime import datetime

API_BASE_URL = "https://korecard.korenet.cloud"
JWT_TOKEN = os.getenv("JWT_TOKEN")
if not JWT_TOKEN:
    raise ValueError("JWT_TOKEN environment variable is required")

CARD_ID = "KORE-CRD-00DEAF44-188F"

def generate_dynamic_cvv(card_id):
    """Generate a time-limited dynamic CVV for the card"""
    url = f"{API_BASE_URL}/v1/cards/{card_id}/security/dcvv"
    headers = {
        "Authorization": f"Bearer {JWT_TOKEN}",
        "Content-Type": "application/json"
    }
    
    print(f"\n{'='*80}")
    print(f"Generating Dynamic CVV for Card: {card_id}")
    print(f"{'='*80}\n")
    
    try:
        response = requests.post(url, headers=headers, timeout=30)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}\n")
        
        if response.status_code == 200:
            data = response.json()
            return {
                "success": True,
                "dcvv": data.get("dcvv"),
                "expiresAt": data.get("expiresAt"),
                "cardId": card_id
            }
        else:
            return {
                "success": False,
                "error": response.text,
                "cardId": card_id
            }
    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "cardId": card_id
        }

def main():
    print("\n" + "="*80)
    print("Dynamic CVV Generation - Tshepho Johnny Madisa")
    print("="*80 + "\n")
    
    result = generate_dynamic_cvv(CARD_ID)
    
    if result["success"]:
        print("✅ Dynamic CVV generated successfully!")
        print(f"\nCard ID: {result['cardId']}")
        print(f"Dynamic CVV: {result['dcvv']}")
        print(f"Expires At: {result['expiresAt']}")
        print(f"\n⚠️  This CVV is valid for 5 minutes only")
    else:
        print("❌ Dynamic CVV generation failed!")
        print(f"Error: {result.get('error', 'Unknown error')}")

if __name__ == "__main__":
    main()
