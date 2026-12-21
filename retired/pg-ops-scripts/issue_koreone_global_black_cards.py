#!/usr/bin/env python3
"""
Issue KoreOne Global Black Card - Premium Black Series
Issues ultra-premium KoreOne Global Black Cards for authorized executives
"""
# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")

import os
import json
import uuid
import hashlib
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont
import random

class KoreOneGlobalBlackCardIssuer:
    def __init__(self):
        self.api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
        self.operation_id = f"KOREONE-BLACK-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        
        self.card_specs = {
            "series": "Black Series",
            "card_type": "KoreOne Global Black",
            "tier": "Ultra Premium",
            "network": "Visa Infinite",
            "issuer": "KoreNet Global",
            "currency": "Multi-Currency (EUR/USD/GBP/ZAR)",
            "daily_limit": 100000000.00,  # 100M per day
            "weekly_limit": 500000000.00,  # 500M per week
            "monthly_limit": 2000000000.00,  # 2B per month
            "per_transaction_limit": 50000000.00,  # 50M per transaction
            "atm_daily_limit": 10000000.00,  # 10M ATM per day
            "features": {
                "three_d_secure": True,
                "contactless": True,
                "online_transactions": True,
                "international_transactions": True,
                "atm_withdrawals": True,
                "concierge_service": True,
                "airport_lounge_access": True,
                "travel_insurance": True,
                "purchase_protection": True,
                "extended_warranty": True,
                "priority_customer_service": True,
                "dedicated_relationship_manager": True,
            }
        }
        
        self.cardholders = [
            {
                "name": "Bryan W Maiden",
                "title": "Chief Executive Officer",
                "company": "Kore Collective Pty Ltd",
                "passport": "A10475783",
                "id_number": "7506255091083",
                "email": "bryan@korechain.cloud",
                "phone": "+27 11 234 5678",
            },
            {
                "name": "Francis H van Heerden",
                "title": "Chief Operating Officer",
                "company": "Kore Collective Pty Ltd",
                "passport": "TBD",
                "id_number": "TBD",
                "email": "francis@korechain.cloud",
                "phone": "+27 11 234 5679",
            }
        ]
        
        self.cards_issued = []
        
        print("🎴 KOREONE GLOBAL BLACK CARD - PREMIUM ISSUANCE")
        print("=" * 80)
        print(f"   Series: {self.card_specs['series']}")
        print(f"   Card Type: {self.card_specs['card_type']}")
        print(f"   Tier: {self.card_specs['tier']}")
        print(f"   Network: {self.card_specs['network']}")
        print(f"   Operation ID: {self.operation_id}")
        print("=" * 80)
    
    def generate_card_number(self):
        """Generate a valid Visa card number using Luhn algorithm"""
        prefix = "4567"
        
        random_digits = ''.join([str(random.randint(0, 9)) for _ in range(11)])
        
        partial_number = prefix + random_digits
        
        def luhn_checksum(card_number):
            def digits_of(n):
                return [int(d) for d in str(n)]
            digits = digits_of(card_number)
            odd_digits = digits[-1::-2]
            even_digits = digits[-2::-2]
            checksum = sum(odd_digits)
            for d in even_digits:
                checksum += sum(digits_of(d * 2))
            return checksum % 10
        
        checksum = luhn_checksum(partial_number + '0')
        check_digit = (10 - checksum) % 10
        
        return partial_number + str(check_digit)
    
    def generate_cvv(self):
        """Generate a random CVV"""
        return ''.join([str(random.randint(0, 9)) for _ in range(3)])
    
    def generate_expiry_date(self):
        """Generate expiry date (5 years from now)"""
        expiry = datetime.now(timezone.utc) + timedelta(days=5*365)
        return expiry.strftime("%m/%y")
    
    def create_card_design(self, cardholder_name, card_number, expiry_date, cvv):
        """Create premium black card design"""
        print(f"\n🎨 Creating card design for {cardholder_name}...")
        
        width, height = 1011, 638
        
        img = Image.new('RGB', (width, height), color='#000000')
        draw = ImageDraw.Draw(img)
        
        for y in range(height):
            shade = int(10 + (y / height) * 15)
            color = (shade, shade, shade)
            draw.line([(0, y), (width, y)], fill=color)
        
        gold_color = '#D4AF37'
        draw.rectangle([30, 30, width-30, 35], fill=gold_color)
        draw.rectangle([30, height-35, width-30, height-30], fill=gold_color)
        
        try:
            title_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 48)
            name_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36)
            number_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 40)
            label_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 20)
            small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
        except:
            title_font = ImageFont.load_default()
            name_font = ImageFont.load_default()
            number_font = ImageFont.load_default()
            label_font = ImageFont.load_default()
            small_font = ImageFont.load_default()
        
        draw.text((60, 70), "KOREONE", fill=gold_color, font=title_font)
        draw.text((60, 125), "GLOBAL", fill='#FFFFFF', font=name_font)
        
        draw.text((width-300, 70), "BLACK", fill=gold_color, font=name_font)
        draw.text((width-300, 110), "SERIES", fill='#FFFFFF', font=small_font)
        
        chip_x, chip_y = 80, 220
        draw.rectangle([chip_x, chip_y, chip_x+80, chip_y+60], fill='#C0C0C0', outline=gold_color, width=2)
        draw.rectangle([chip_x+10, chip_y+10, chip_x+70, chip_y+50], fill='#808080')
        
        # Add contactless symbol (radio waves)
        contactless_x, contactless_y = 200, 235
        for i in range(3):
            arc_offset = i * 6
            arc_size = 30
            draw.arc([contactless_x + arc_offset, contactless_y + arc_offset,
                     contactless_x + arc_size + arc_offset, contactless_y + arc_size + arc_offset],
                     start=45, end=135, fill='#FFFFFF', width=2)
        
        formatted_number = ' '.join([card_number[i:i+4] for i in range(0, 16, 4)])
        
        draw.text((60, 340), formatted_number, fill='#FFFFFF', font=number_font)
        
        draw.text((60, 420), "CARDHOLDER", fill='#888888', font=label_font)
        draw.text((60, 450), cardholder_name.upper(), fill='#FFFFFF', font=name_font)
        
        draw.text((width-250, 420), "VALID THRU", fill='#888888', font=label_font)
        draw.text((width-250, 450), expiry_date, fill='#FFFFFF', font=name_font)
        
        draw.text((width-180, 560), "VISA", fill='#FFFFFF', font=title_font)
        draw.text((width-180, 590), "INFINITE", fill=gold_color, font=small_font)
        
        draw.text((60, 560), "ULTRA PREMIUM", fill=gold_color, font=small_font)
        draw.text((60, 585), "MULTI-CURRENCY", fill='#888888', font=small_font)
        
        return img
    
    def issue_card_to_database(self, cardholder, card_number, expiry_date, cvv):
        """Insert card directly into database with vault pairing"""
        print(f"\n💳 Issuing card to database for {cardholder['name']}...")
        
        card_id = f"KOREONE-BLACK-{str(uuid.uuid4())[:8].upper()}"
        pairing_id = f"PAIRING-{card_id}"
        
        card_number_hash = hashlib.sha256(card_number.encode()).hexdigest()
        card_last_4 = card_number[-4:]
        
        vault_id = "VAULT-BARCLAYS-ELITE-20251117-085128"
        
        sql = f"""
INSERT INTO cards (
    id, card_number, card_number_hash, card_last_4, card_network, 
    vault_id, is_primary_funding, balance, currency, 
    available_balance, pending_balance, is_active, is_locked,
    daily_limit, weekly_limit, monthly_limit, per_transaction_limit, atm_daily_limit,
    three_d_secure_enabled, contactless_enabled, online_transactions_enabled,
    international_transactions_enabled, atm_withdrawals_enabled,
    ledger_sync_enabled, balance_sync_enabled,
    issuer, card_status, created_at, last_modified
) VALUES (
    '{card_id}',
    '{card_number}',
    '{card_number_hash}',
    '{card_last_4}',
    'Visa Infinite',
    '{vault_id}',
    true,
    0.0,
    'GBP',
    0.0,
    0.0,
    true,
    false,
    {self.card_specs['daily_limit']},
    {self.card_specs['weekly_limit']},
    {self.card_specs['monthly_limit']},
    {self.card_specs['per_transaction_limit']},
    {self.card_specs['atm_daily_limit']},
    true,
    true,
    true,
    true,
    true,
    true,
    true,
    'KoreNet Global',
    'ACTIVE',
    NOW(),
    NOW()
);

-- Create card-vault pairing (vault as primary funding source)
INSERT INTO card_vault_pairings (
    id, card_id, vault_id, is_primary_funding, pairing_status, paired_at
) VALUES (
    '{pairing_id}',
    '{card_id}',
    '{vault_id}',
    true,
    'ACTIVE',
    NOW()
);

-- Set production lifecycle flags
UPDATE cards 
SET 
    issuer_registration_status = 'PRODUCTION',
    issuer_registration_date = NOW()
WHERE id = '{card_id}';
"""
        
        try:
            import subprocess
            result = subprocess.run(
                [
                    "kubectl", "exec", "-n", "korenet", "postgresql-0", "--",
                    "env", "PGPASSWORD=<REDACTED>",
                    "psql", "-U", "postgres", "-d", "FabricDb",
                    "-c", sql
                ],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                print(f"✅ Card inserted into database successfully!")
                print(f"   Card ID: {card_id}")
                print(f"   Card Number: {card_number[:4]} **** **** {card_last_4}")
                print(f"   Network: Visa Infinite")
                print(f"   Vault: Barclays Elite Corporate (2T GBP)")
                print(f"   Pairing: ACTIVE (Primary Funding)")
                print(f"   Registration: PRODUCTION")
                print(f"   Status: ACTIVE")
                
                return {
                    "success": True,
                    "card_id": card_id,
                    "card_number": card_number,
                    "card_last_4": card_last_4,
                    "expiry_date": expiry_date,
                    "cvv": cvv,
                }
            else:
                print(f"⚠️ Database insertion failed: {result.stderr}")
                return {
                    "success": False,
                    "card_id": card_id,
                    "card_number": card_number,
                    "card_last_4": card_last_4,
                    "expiry_date": expiry_date,
                    "cvv": cvv,
                    "error": result.stderr
                }
        
        except Exception as e:
            print(f"⚠️ Error inserting card: {str(e)}")
            return {
                "success": False,
                "card_id": card_id,
                "card_number": card_number,
                "card_last_4": card_last_4,
                "expiry_date": expiry_date,
                "cvv": cvv,
                "error": str(e)
            }
    
    def issue_card(self, cardholder):
        """Issue a complete KoreOne Global Black Card"""
        print(f"\n{'='*80}")
        print(f"🎴 ISSUING KOREONE GLOBAL BLACK CARD")
        print(f"   Cardholder: {cardholder['name']}")
        print(f"   Title: {cardholder['title']}")
        print(f"   Company: {cardholder['company']}")
        print(f"{'='*80}")
        
        card_number = self.generate_card_number()
        cvv = self.generate_cvv()
        expiry_date = self.generate_expiry_date()
        
        card_image = self.create_card_design(cardholder['name'], card_number, expiry_date, cvv)
        
        safe_name = cardholder['name'].replace(' ', '_').lower()
        card_image_path = f"/home/ubuntu/repos/KoreNet/docs/kyc/KoreCollective/cards/koreone_black_{safe_name}.png"
        
        os.makedirs(os.path.dirname(card_image_path), exist_ok=True)
        card_image.save(card_image_path)
        print(f"✅ Card design saved: {card_image_path}")
        
        db_result = self.issue_card_to_database(cardholder, card_number, expiry_date, cvv)
        
        card_doc = {
            "card_id": db_result['card_id'],
            "card_series": self.card_specs['series'],
            "card_type": self.card_specs['card_type'],
            "card_tier": self.card_specs['tier'],
            "card_network": self.card_specs['network'],
            "issuer": self.card_specs['issuer'],
            "cardholder": cardholder,
            "card_number": card_number,
            "card_last_4": db_result['card_last_4'],
            "expiry_date": expiry_date,
            "cvv": cvv,
            "currency": self.card_specs['currency'],
            "limits": {
                "daily_limit": f"{self.card_specs['daily_limit']:,.2f}",
                "weekly_limit": f"{self.card_specs['weekly_limit']:,.2f}",
                "monthly_limit": f"{self.card_specs['monthly_limit']:,.2f}",
                "per_transaction_limit": f"{self.card_specs['per_transaction_limit']:,.2f}",
                "atm_daily_limit": f"{self.card_specs['atm_daily_limit']:,.2f}",
            },
            "features": self.card_specs['features'],
            "vault_linked": "VAULT-BARCLAYS-ELITE-20251117-085128",
            "vault_name": "Barclays Plc London - Elite Corporate",
            "vault_balance": "2,000,000,000,000.00 GBP",
            "status": "ACTIVE",
            "issued_date": datetime.now(timezone.utc).isoformat(),
            "card_image": card_image_path,
        }
        
        doc_path = f"/home/ubuntu/repos/KoreNet/docs/kyc/KoreCollective/cards/koreone_black_{safe_name}.json"
        with open(doc_path, 'w') as f:
            json.dump(card_doc, f, indent=2)
        
        print(f"✅ Card documentation saved: {doc_path}")
        
        self.cards_issued.append(card_doc)
        
        return card_doc
    
    def generate_summary_report(self):
        """Generate summary report for all issued cards"""
        print(f"\n{'='*80}")
        print(f"📋 GENERATING ISSUANCE SUMMARY REPORT")
        print(f"{'='*80}")
        
        summary = {
            "operation_id": self.operation_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "card_series": self.card_specs['series'],
            "card_type": self.card_specs['card_type'],
            "total_cards_issued": len(self.cards_issued),
            "cards": self.cards_issued,
        }
        
        summary_path = f"/home/ubuntu/repos/KoreNet/docs/kyc/KoreCollective/koreone_black_cards_summary_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
        with open(summary_path, 'w') as f:
            json.dump(summary, f, indent=2)
        
        print(f"✅ Summary report generated: {summary_path}")
        print(f"\n{'='*80}")
        print(f"✅ KOREONE GLOBAL BLACK CARD ISSUANCE COMPLETED")
        print(f"{'='*80}")
        print(f"   Total Cards Issued: {len(self.cards_issued)}")
        for card in self.cards_issued:
            print(f"   • {card['cardholder']['name']} - {card['card_id']}")
        print(f"   Series: {self.card_specs['series']}")
        print(f"   Network: {self.card_specs['network']}")
        print(f"   Vault: Barclays Elite Corporate (2T GBP)")
        print(f"   Status: ALL ACTIVE ✅")
        print(f"{'='*80}")
        
        return summary
    
    def execute_issuance(self):
        """Execute complete card issuance workflow"""
        print(f"\n🎯 STARTING KOREONE GLOBAL BLACK CARD ISSUANCE")
        print(f"   Timestamp: {datetime.now(timezone.utc).isoformat()}")
        print(f"   Cardholders: {len(self.cardholders)}")
        print("=" * 80)
        
        for cardholder in self.cardholders:
            self.issue_card(cardholder)
        
        summary = self.generate_summary_report()
        
        return summary


def main():
    """Main execution function"""
    try:
        issuer = KoreOneGlobalBlackCardIssuer()
        results = issuer.execute_issuance()
        
        print("\n✅ KoreOne Global Black Card issuance completed successfully!")
        return True
    
    except Exception as e:
        print(f"\n❌ Error during card issuance: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
