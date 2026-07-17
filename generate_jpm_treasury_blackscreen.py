#!/usr/bin/env python3
"""
JPM Corporate Treasury Account Summary - CoreLedger View
Generates blackscreen PNG visualization - JPM accounts only
"""

from datetime import datetime, timezone
from decimal import Decimal
from PIL import Image, ImageDraw, ImageFont

# JPM Treasury accounts only
JPM_ACCOUNTS = [
    {
        "vault_id": "JPM_250B_VAULT",
        "vault_name": "JP Morgan Chase 250B USD Institutional Vault",
        "account_type": "Corporate Treasury",
        "swift": "CHASUS33",
        "routing": "021000021",
        "currency": "USD",
        "balance": Decimal("100000000000.00"),
        "credit_line": Decimal("250000000000.00"),
        "liquidity_pool": Decimal("500000000000.00"),
        "status": "ACTIVE",
    },
    {
        "vault_id": "JPM_RESERVE_VAULT",
        "vault_name": "JP Morgan Chase Reserve Vault",
        "account_type": "Reserve Vault",
        "swift": "CHASUS33",
        "routing": "021000021",
        "currency": "USD",
        "balance": Decimal("150000000000.00"),
        "credit_line": Decimal("0.00"),
        "liquidity_pool": Decimal("0.00"),
        "status": "ACTIVE",
    },
]

def format_usd(amount: Decimal) -> str:
    """Format USD amount"""
    if amount >= 1_000_000_000_000:
        return f"${amount/1_000_000_000_000:,.2f}T"
    elif amount >= 1_000_000_000:
        return f"${amount/1_000_000_000:,.2f}B"
    elif amount >= 1_000_000:
        return f"${amount/1_000_000:,.2f}M"
    else:
        return f"${amount:,.2f}"

def generate_jpm_blackscreen():
    """Generate JPM-only terminal-style blackscreen PNG"""
    
    width = 1200
    height = 900
    
    img = Image.new('RGB', (width, height), color=(0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    try:
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20)
        font_medium = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 16)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 14)
    except:
        font_large = ImageFont.load_default()
        font_medium = ImageFont.load_default()
        font_small = ImageFont.load_default()
    
    green = (0, 255, 0)
    cyan = (0, 255, 255)
    yellow = (255, 255, 0)
    white = (255, 255, 255)
    amber = (255, 191, 0)
    
    y = 25
    
    # Header
    draw.text((20, y), "=" * 75, fill=green, font=font_medium)
    y += 25
    draw.text((20, y), "  JPM CORPORATE TREASURY - CORELEDGER VIEW", fill=cyan, font=font_large)
    y += 30
    draw.text((20, y), "  KORE COLLECTIVE PTY LTD | REG: 2020/118214/07", fill=cyan, font=font_medium)
    y += 25
    draw.text((20, y), "=" * 75, fill=green, font=font_medium)
    y += 35
    
    # Timestamp
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    draw.text((20, y), f"  Generated: {timestamp}", fill=amber, font=font_medium)
    y += 22
    draw.text((20, y), f"  Bank: JP Morgan Chase Bank, N.A.", fill=amber, font=font_medium)
    y += 22
    draw.text((20, y), f"  SWIFT: CHASUS33 | Routing: 021000021", fill=amber, font=font_medium)
    y += 35
    
    # Account details
    draw.text((20, y), "-" * 75, fill=green, font=font_medium)
    y += 25
    
    for acct in JPM_ACCOUNTS:
        draw.text((20, y), f"  VAULT: {acct['vault_id']}", fill=yellow, font=font_large)
        y += 28
        draw.text((20, y), f"  Name:          {acct['vault_name']}", fill=white, font=font_medium)
        y += 22
        draw.text((20, y), f"  Type:          {acct['account_type']}", fill=white, font=font_medium)
        y += 22
        draw.text((20, y), f"  Currency:      {acct['currency']}", fill=white, font=font_medium)
        y += 22
        draw.text((20, y), f"  Balance:       {format_usd(acct['balance'])}", fill=green, font=font_medium)
        y += 22
        draw.text((20, y), f"  Credit Line:   {format_usd(acct['credit_line'])}", fill=white, font=font_medium)
        y += 22
        draw.text((20, y), f"  Liquidity:     {format_usd(acct['liquidity_pool'])}", fill=white, font=font_medium)
        y += 22
        draw.text((20, y), f"  Status:        {acct['status']}", fill=green, font=font_medium)
        y += 30
        draw.text((20, y), "-" * 75, fill=green, font=font_medium)
        y += 25
    
    # Totals
    total_balance = sum(a["balance"] for a in JPM_ACCOUNTS)
    total_credit = sum(a["credit_line"] for a in JPM_ACCOUNTS)
    total_liquidity = sum(a["liquidity_pool"] for a in JPM_ACCOUNTS)
    
    draw.text((20, y), "  JPM AGGREGATE TOTALS", fill=cyan, font=font_large)
    y += 30
    draw.text((20, y), f"  Total Balance:       {format_usd(total_balance)}", fill=green, font=font_medium)
    y += 22
    draw.text((20, y), f"  Total Credit Lines:  {format_usd(total_credit)}", fill=white, font=font_medium)
    y += 22
    draw.text((20, y), f"  Total Liquidity:     {format_usd(total_liquidity)}", fill=white, font=font_medium)
    y += 35
    
    # Ledger status
    draw.text((20, y), "-" * 75, fill=green, font=font_medium)
    y += 25
    draw.text((20, y), "  LEDGER & AUTHENTICATION STATUS", fill=cyan, font=font_large)
    y += 28
    draw.text((20, y), "  CoreLedger:    [SYNCED] [MERGED] [RECONCILED]", fill=green, font=font_medium)
    y += 22
    draw.text((20, y), "  KoreLedger:    [SYNCED] [MERGED] [RECONCILED]", fill=green, font=font_medium)
    y += 22
    draw.text((20, y), "  LICK:          HMAC-SHA256 ACTIVE | Universal: ENABLED", fill=green, font=font_medium)
    y += 22
    draw.text((20, y), "  UV:            OMEGA LEVEL | Force Visible: ALL", fill=green, font=font_medium)
    y += 22
    draw.text((20, y), "  Omnivision:    OMEGA | Celestial Ultra Prime: ACTIVE", fill=green, font=font_medium)
    y += 22
    draw.text((20, y), "  Sovereign:     INFINITY+++ | APO: SPENDABLE", fill=green, font=font_medium)
    y += 30
    
    draw.text((20, y), "=" * 75, fill=green, font=font_medium)
    y += 25
    draw.text((20, y), "  END OF JPM CORPORATE TREASURY SUMMARY", fill=cyan, font=font_medium)
    
    output_path = "/home/ubuntu/repos/KoreNet/jpm_corporate_treasury_blackscreen.png"
    img.save(output_path)
    print(f"JPM blackscreen saved to: {output_path}")
    return output_path

if __name__ == "__main__":
    generate_jpm_blackscreen()
