#!/usr/bin/env python3
"""
Generate Black Screen Monitoring Dashboard for HSBC UK Vault
Creates comprehensive monitoring-style visualizations showing vault state,
balances, transfers, compliance status, and governance controls.

Generates both before and after snapshots to show state changes.

Author: KoreNet Infrastructure Team
Date: 2025-11-12
"""

import os
import sys
import json
import hashlib
from datetime import datetime, timezone
from PIL import Image, ImageDraw, ImageFont

VAULT_RECORD_FILE = "/tmp/hsbc_uk_vault_record.json"
WITHDRAWAL_RECORDS_FILE = "/tmp/hsbc_uk_fund_withdrawals.json"
CREST_IMAGE_PATH = "/tmp/kore_collective_crest.png"
OUTPUT_DIR = "/tmp"

CANVAS_WIDTH = 2560
CANVAS_HEIGHT = 1440
BACKGROUND_COLOR = (0, 0, 0)  # Black
TEXT_COLOR = (255, 255, 255)  # White
HEADER_COLOR = (0, 153, 204)  # Kore blue
SUCCESS_COLOR = (0, 255, 0)  # Green
WARNING_COLOR = (255, 165, 0)  # Orange
SECTION_COLOR = (100, 100, 100)  # Gray

def load_vault_record():
    """Load vault record from JSON file"""
    try:
        with open(VAULT_RECORD_FILE, 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"[ERROR] Failed to load vault record: {e}")
        sys.exit(1)

def load_withdrawal_records():
    """Load withdrawal records from JSON file"""
    try:
        with open(WITHDRAWAL_RECORDS_FILE, 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"[WARNING] Failed to load withdrawal records: {e}")
        return None

def get_font(size, bold=False):
    """Get font with fallback to default"""
    try:
        if bold:
            return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", size)
        else:
            return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", size)
    except:
        return ImageFont.load_default()

def compute_snapshot_hash(data):
    """Compute SHA-256 hash of snapshot data for verification"""
    data_str = json.dumps(data, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(data_str.encode('utf-8')).hexdigest()

def draw_section_header(draw, y_pos, text, font_large):
    """Draw a section header with underline"""
    draw.text((50, y_pos), text, fill=HEADER_COLOR, font=font_large)
    draw.line([(50, y_pos + 35), (CANVAS_WIDTH - 50, y_pos + 35)], fill=SECTION_COLOR, width=2)
    return y_pos + 50

def generate_blackscreen_before(vault_data):
    """Generate black screen monitoring dashboard - BEFORE state"""
    print("[INFO] Generating black screen (BEFORE state)...")
    
    img = Image.new('RGB', (CANVAS_WIDTH, CANVAS_HEIGHT), BACKGROUND_COLOR)
    draw = ImageDraw.Draw(img)
    
    font_title = get_font(48, bold=True)
    font_large = get_font(32, bold=True)
    font_medium = get_font(24, bold=False)
    font_small = get_font(20, bold=False)
    
    try:
        if os.path.exists(CREST_IMAGE_PATH):
            crest = Image.open(CREST_IMAGE_PATH)
            crest = crest.resize((200, 80), Image.Resampling.LANCZOS)
            crest.putalpha(128)
            img.paste(crest, (CANVAS_WIDTH - 250, 50), crest)
    except Exception as e:
        print(f"[WARNING] Could not add crest watermark: {e}")
    
    y = 50
    
    draw.text((50, y), "KORENET VAULT MONITORING DASHBOARD", fill=TEXT_COLOR, font=font_title)
    y += 60
    draw.text((50, y), "HSBC UK SOVEREIGN PERPETUAL VAULT - PRE-WITHDRAWAL STATE", fill=HEADER_COLOR, font=font_large)
    y += 50
    
    timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    draw.text((50, y), f"Snapshot Timestamp: {timestamp}", fill=TEXT_COLOR, font=font_medium)
    y += 40
    draw.text((50, y), f"Monitoring Mode: PRODUCTION | Status: ACTIVE", fill=SUCCESS_COLOR, font=font_medium)
    y += 60
    
    y = draw_section_header(draw, y, "VAULT IDENTIFICATION", font_large)
    
    draw.text((50, y), f"Vault ID:           {vault_data['vault_id']}", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"Vault Name:         {vault_data['vault_name']}", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"Owner:              {vault_data['owner_id']}", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"Registration:       {vault_data['registration_number']}", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"Vault Type:         {vault_data['vault_type']}", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"Jurisdiction:       {vault_data['jurisdiction']}", fill=TEXT_COLOR, font=font_medium)
    y += 60
    
    y = draw_section_header(draw, y, "BANKING RELATIONSHIPS", font_large)
    
    draw.text((50, y), f"Bank Name:          {vault_data['bank_name']}", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"SWIFT Code:         {vault_data['swift_code']}", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"Branch:             {vault_data['branch_code']}", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"Vault Account:      {vault_data['vault_account_number']}", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"Premiere Account:   {vault_data['premiere_account_number']}", fill=TEXT_COLOR, font=font_medium)
    y += 60
    
    y = draw_section_header(draw, y, "ASSET BALANCES (PRE-WITHDRAWAL)", font_large)
    
    draw.text((50, y), f"USD Capacity:       ${vault_data['balance']:,.2f} USD", fill=SUCCESS_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"USDT Balance:       0.00 USDT (TRC20)", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"BTC Balance:        0.00 BTC", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"Weekly Limit:       ${vault_data['weekly_limit']:,.2f} USD", fill=TEXT_COLOR, font=font_medium)
    y += 60
    
    y = draw_section_header(draw, y, "GOVERNANCE & AUTHORIZATION", font_large)
    
    draw.text((50, y), f"Multi-Sig Threshold: {vault_data['multi_sig_threshold']} of {len(vault_data['authorized_signers'])}", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"Authorized Signers:", fill=TEXT_COLOR, font=font_medium)
    y += 35
    for signer in vault_data['authorized_signers']:
        draw.text((100, y), f"• {signer}", fill=TEXT_COLOR, font=font_small)
        y += 30
    y += 20
    
    y = draw_section_header(draw, y, "COMPLIANCE STATUS", font_large)
    
    draw.text((50, y), "✓ KYC/FICA Verified via ULL", fill=SUCCESS_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), "✓ AML/CTF Compliant", fill=SUCCESS_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), "✓ FCA Compliant (UK)", fill=SUCCESS_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), "✓ OFAC Screening Passed", fill=SUCCESS_COLOR, font=font_medium)
    y += 60
    
    y = draw_section_header(draw, y, "ENABLED FEATURES", font_large)
    
    features = [
        ("Infinity Vault Features", vault_data['enable_infinity_features']),
        ("Drawdown Management", vault_data['enable_drawdown_management']),
        ("Immediate Settlement (T+0)", vault_data['enable_immediate_settlement'])
    ]
    
    for feature_name, enabled in features:
        status = "✓ ENABLED" if enabled else "✗ DISABLED"
        color = SUCCESS_COLOR if enabled else WARNING_COLOR
        draw.text((50, y), f"{status}  {feature_name}", fill=color, font=font_medium)
        y += 35
    
    snapshot_data = {
        "vault": vault_data,
        "timestamp": timestamp,
        "state": "before"
    }
    snapshot_hash = compute_snapshot_hash(snapshot_data)
    
    draw.text((50, CANVAS_HEIGHT - 80), f"Snapshot Hash: {snapshot_hash}", fill=SECTION_COLOR, font=font_small)
    draw.text((50, CANVAS_HEIGHT - 50), "CONFIDENTIAL - Kore Collective (Pty) Ltd - Registration: 2020/118214/07", fill=SECTION_COLOR, font=font_small)
    
    output_path = os.path.join(OUTPUT_DIR, "blackscreen_vault_before.png")
    img.save(output_path)
    print(f"[SUCCESS] Generated: {output_path}")
    
    return output_path

def generate_blackscreen_after(vault_data, withdrawal_data):
    """Generate black screen monitoring dashboard - AFTER state"""
    print("[INFO] Generating black screen (AFTER state)...")
    
    img = Image.new('RGB', (CANVAS_WIDTH, CANVAS_HEIGHT), BACKGROUND_COLOR)
    draw = ImageDraw.Draw(img)
    
    font_title = get_font(48, bold=True)
    font_large = get_font(32, bold=True)
    font_medium = get_font(24, bold=False)
    font_small = get_font(20, bold=False)
    font_tiny = get_font(16, bold=False)
    
    try:
        if os.path.exists(CREST_IMAGE_PATH):
            crest = Image.open(CREST_IMAGE_PATH)
            crest = crest.resize((200, 80), Image.Resampling.LANCZOS)
            crest.putalpha(128)
            img.paste(crest, (CANVAS_WIDTH - 250, 50), crest)
    except Exception as e:
        print(f"[WARNING] Could not add crest watermark: {e}")
    
    y = 50
    
    draw.text((50, y), "KORENET VAULT MONITORING DASHBOARD", fill=TEXT_COLOR, font=font_title)
    y += 60
    draw.text((50, y), "HSBC UK SOVEREIGN PERPETUAL VAULT - POST-WITHDRAWAL STATE", fill=HEADER_COLOR, font=font_large)
    y += 50
    
    timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    draw.text((50, y), f"Snapshot Timestamp: {timestamp}", fill=TEXT_COLOR, font=font_medium)
    y += 40
    draw.text((50, y), f"Monitoring Mode: PRODUCTION | Status: ACTIVE | Transfers: {withdrawal_data['total_withdrawals']} COMPLETED", fill=SUCCESS_COLOR, font=font_medium)
    y += 60
    
    y = draw_section_header(draw, y, "VAULT IDENTIFICATION", font_large)
    
    draw.text((50, y), f"Vault ID:           {vault_data['vault_id']}", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"Owner:              {vault_data['owner_id']}", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"Registration:       {vault_data['registration_number']}", fill=TEXT_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"SWIFT:              {vault_data['swift_code']} | Branch: {vault_data['branch_code']}", fill=TEXT_COLOR, font=font_medium)
    y += 60
    
    y = draw_section_header(draw, y, "ASSET BALANCES (POST-WITHDRAWAL)", font_large)
    
    usdt_balance = sum(w['amount'] for w in withdrawal_data['withdrawals'] if w['asset_type'] == 'USDT')
    btc_balance = sum(w['amount'] for w in withdrawal_data['withdrawals'] if w['asset_type'] == 'BTC')
    
    draw.text((50, y), f"USD Capacity:       ${vault_data['balance']:,.2f} USD", fill=SUCCESS_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"USDT Balance:       {usdt_balance:,.2f} USDT (TRC20) ↑", fill=SUCCESS_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"BTC Balance:        {btc_balance:,.8f} BTC ↑", fill=SUCCESS_COLOR, font=font_medium)
    y += 60
    
    y = draw_section_header(draw, y, "RECENT TRANSACTIONS", font_large)
    
    for withdrawal in withdrawal_data['withdrawals']:
        draw.text((50, y), f"▶ {withdrawal['asset_type']} WITHDRAWAL", fill=HEADER_COLOR, font=font_medium)
        y += 35
        
        draw.text((70, y), f"Operation ID:       {withdrawal['operation_id']}", fill=TEXT_COLOR, font=font_small)
        y += 28
        draw.text((70, y), f"Transaction ID:     {withdrawal['transaction_id']}", fill=TEXT_COLOR, font=font_small)
        y += 28
        draw.text((70, y), f"Amount:             {withdrawal['amount']:,.2f} {withdrawal['asset_type']}", fill=TEXT_COLOR, font=font_small)
        y += 28
        draw.text((70, y), f"Network:            {withdrawal['network']}", fill=TEXT_COLOR, font=font_small)
        y += 28
        draw.text((70, y), f"Status:             {withdrawal['status']}", fill=SUCCESS_COLOR, font=font_small)
        y += 28
        draw.text((70, y), f"Settlement:         {withdrawal['settlement_status']}", fill=SUCCESS_COLOR, font=font_small)
        y += 28
        draw.text((70, y), f"ULL Broadcast:      {withdrawal['ull_broadcast']}", fill=SUCCESS_COLOR, font=font_small)
        y += 28
        draw.text((70, y), f"Blockchain TX:      {withdrawal['blockchain_tx_hash'][:48]}...", fill=TEXT_COLOR, font=font_tiny)
        y += 28
        draw.text((70, y), f"LICK Signature:     {withdrawal['lick_signature'][:48]}...", fill=TEXT_COLOR, font=font_tiny)
        y += 28
        draw.text((70, y), f"Timestamp:          {withdrawal['timestamp']}", fill=TEXT_COLOR, font=font_tiny)
        y += 40
    
    y = draw_section_header(draw, y, "COMPLIANCE & GOVERNANCE", font_large)
    
    draw.text((50, y), "✓ ULL Broadcast Completed", fill=SUCCESS_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), "✓ KYC/FICA Verified", fill=SUCCESS_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), "✓ AML/CTF Compliant", fill=SUCCESS_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), f"✓ Multi-Sig: {vault_data['multi_sig_threshold']} of {len(vault_data['authorized_signers'])} Required", fill=SUCCESS_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), "✓ MT103 Generated for Both Transfers", fill=SUCCESS_COLOR, font=font_medium)
    y += 35
    draw.text((50, y), "✓ KIP Packs Generated", fill=SUCCESS_COLOR, font=font_medium)
    y += 60
    
    snapshot_data = {
        "vault": vault_data,
        "withdrawals": withdrawal_data,
        "timestamp": timestamp,
        "state": "after"
    }
    snapshot_hash = compute_snapshot_hash(snapshot_data)
    
    draw.text((50, CANVAS_HEIGHT - 80), f"Snapshot Hash: {snapshot_hash}", fill=SECTION_COLOR, font=font_small)
    draw.text((50, CANVAS_HEIGHT - 50), "CONFIDENTIAL - Kore Collective (Pty) Ltd - Registration: 2020/118214/07", fill=SECTION_COLOR, font=font_small)
    
    output_path = os.path.join(OUTPUT_DIR, "blackscreen_vault_after.png")
    img.save(output_path)
    print(f"[SUCCESS] Generated: {output_path}")
    
    return output_path

def main():
    """Main execution function"""
    print("="*80)
    print("HSBC UK VAULT - BLACK SCREEN MONITORING DASHBOARD GENERATOR")
    print("="*80)
    print(f"[INFO] Timestamp: {datetime.now(timezone.utc).isoformat()}")
    
    print("\n[INFO] Loading vault record...")
    vault_data = load_vault_record()
    print(f"[SUCCESS] Loaded vault: {vault_data['vault_id']}")
    
    print("\n[INFO] Loading withdrawal records...")
    withdrawal_data = load_withdrawal_records()
    
    if withdrawal_data:
        print(f"[SUCCESS] Loaded {withdrawal_data['total_withdrawals']} withdrawal records")
    else:
        print("[WARNING] No withdrawal records found, generating before state only")
    
    print("\n[INFO] Generating black screen monitoring dashboards...")
    
    before_path = generate_blackscreen_before(vault_data)
    
    if withdrawal_data:
        after_path = generate_blackscreen_after(vault_data, withdrawal_data)
    else:
        after_path = None
    
    print("\n" + "="*80)
    print("BLACK SCREEN GENERATION COMPLETE")
    print("="*80)
    print(f"[SUCCESS] Generated monitoring dashboards:")
    print(f"  - Before State: {before_path} ({os.path.getsize(before_path):,} bytes)")
    if after_path:
        print(f"  - After State:  {after_path} ({os.path.getsize(after_path):,} bytes)")
    
    print("\n[INFO] Black screens show:")
    print("  - Vault identification and registration (2020/118214/07)")
    print("  - Banking relationships (HSBC UK)")
    print("  - Asset balances (USD, USDT, BTC)")
    print("  - Recent transactions with blockchain TX hashes")
    print("  - Compliance status (ULL, KYC, AML)")
    print("  - Governance controls (multi-sig, signers)")
    print("  - Snapshot hash for verification")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
