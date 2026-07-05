#!/usr/bin/env python3
"""
Generate comprehensive Africa accounts summary PDF
"""

import os
import json
import zipfile
from datetime import datetime, timezone
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.units import inch

OUTPUT_DIR = '/tmp/final_zips'
KORE_BLUE = HexColor('#1a365d')
KORE_GOLD = HexColor('#c9a227')

def main():
    print("Loading African accounts data...")
    
    # Load comprehensive results
    with open('/tmp/africa_comprehensive_update/africa_comprehensive_results_20251213_010132.json', 'r') as f:
        data = json.load(f)
    
    accounts = data.get('accounts', [])
    print(f"Loaded {len(accounts)} accounts")
    
    # Load kingdoms and CB data
    with open('/tmp/africa_kingdoms_infinity/africa_kingdoms_infinity_results_20251213_012811.json', 'r') as f:
        kingdoms_data = json.load(f)
    
    kingdom_treasuries = kingdoms_data.get('kingdom_treasury_accounts', [])
    cb_treasuries = kingdoms_data.get('central_bank_treasury_accounts', [])
    
    print(f"Loaded {len(kingdom_treasuries)} kingdom treasuries")
    print(f"Loaded {len(cb_treasuries)} central bank treasuries")
    
    # Generate summary PDF
    fn = f"{OUTPUT_DIR}/africa_accounts_summary.pdf"
    c = canvas.Canvas(fn, pagesize=landscape(A4))
    w, h = landscape(A4)
    
    # Page 1: Title and Overview
    c.setFillColor(KORE_BLUE)
    c.rect(0, h-100, w, 100, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(w/2, h-40, "AFRICAN SOVEREIGN TREASURY ACCOUNTS")
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(w/2, h-60, "Kore Collective Pty Ltd (Reg: 2020/118214/07)")
    c.setFont("Helvetica", 10)
    c.drawCentredString(w/2, h-78, f"Comprehensive Summary | Generated: {datetime.now().strftime('%d %B %Y')}")
    
    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(3)
    c.line(50, h-105, w-50, h-105)
    
    y = h-130
    c.setFillColor(black)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "EXECUTIVE SUMMARY")
    
    y -= 20
    c.setFont("Helvetica", 9)
    
    # Calculate totals
    total_balance = sum(float(a.get('balance_local', 0)) for a in accounts)
    total_credit = sum(float(a.get('credit_line_local', 0)) for a in accounts)
    total_lp = sum(float(a.get('liquidity_pool_local', 0)) for a in accounts)
    total_ncd = len(accounts) * 500_000_000  # 0.5B USD each
    
    kingdom_total = len(kingdom_treasuries) * 45_000_000_000  # $45B each
    cb_total = len(cb_treasuries) * 45_000_000_000  # $45B each
    
    summaries = [
        f"Total Sovereign Treasury Accounts: {len(accounts)}",
        f"Total Countries: 54",
        f"Total Kingdom Treasury Accounts: {len(kingdom_treasuries)} ($45B USD each = ${kingdom_total/1e9:.0f}B total)",
        f"Total Central Bank Treasury Accounts: {len(cb_treasuries)} ($45B USD each = ${cb_total/1e9:.0f}B total)",
        f"Total NCDs Issued: {len(accounts)} x $0.5B USD = ${total_ncd/1e9:.0f}B USD",
        f"Directors: Bryan Wayne Maiden, Francis Hendrika van Heerden",
        f"Only Signatory: Bryan Wayne Maiden",
        f"Bank Officer: Mxolisi Ngamlana",
        f"FNB Nostro: 62890547123 (FIRNZAJJ)",
    ]
    
    for s in summaries:
        c.drawString(60, y, s)
        y -= 14
    
    # Page 2+: Account Details Table
    c.showPage()
    w, h = landscape(A4)
    
    page_num = 1
    accounts_per_page = 35
    
    def draw_header(c, w, h, page):
        c.setFillColor(KORE_BLUE)
        c.rect(0, h-50, w, 50, fill=True, stroke=False)
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 12)
        c.drawCentredString(w/2, h-25, f"SOVEREIGN TREASURY ACCOUNTS - Page {page}")
        c.setFont("Helvetica", 8)
        c.drawCentredString(w/2, h-40, "Kore Collective Pty Ltd | All balances in local currency equivalent to 10B ZAR")
        
        c.setStrokeColor(KORE_GOLD)
        c.setLineWidth(2)
        c.line(20, h-55, w-20, h-55)
        
        # Table header
        y = h-70
        c.setFillColor(HexColor('#f0f4f8'))
        c.rect(20, y-12, w-40, 14, fill=True, stroke=False)
        c.setFillColor(black)
        c.setFont("Helvetica-Bold", 5)
        c.drawString(25, y-8, "No.")
        c.drawString(45, y-8, "Country")
        c.drawString(100, y-8, "Bank")
        c.drawString(220, y-8, "Account ID")
        c.drawString(320, y-8, "Currency")
        c.drawString(355, y-8, "Balance")
        c.drawString(420, y-8, "Credit Line")
        c.drawString(490, y-8, "Liquidity Pool")
        c.drawString(570, y-8, "NCD (USD)")
        c.drawString(630, y-8, "ISIN")
        c.drawString(710, y-8, "Signatory")
        
        return y - 15
    
    y = draw_header(c, w, h, page_num)
    
    for i, acc in enumerate(accounts):
        if y < 40:
            c.showPage()
            page_num += 1
            y = draw_header(c, w, h, page_num)
        
        c.setFont("Helvetica", 4)
        c.setFillColor(black)
        c.drawString(25, y, str(i+1))
        c.drawString(45, y, acc.get('country', '')[:12])
        c.drawString(100, y, acc.get('bank', '')[:25])
        c.drawString(220, y, acc.get('account_id', '')[:20])
        c.drawString(320, y, acc.get('currency', 'ZAR'))
        
        balance = float(acc.get('balance_local', 0))
        credit = float(acc.get('credit_line_local', 0))
        lp = float(acc.get('liquidity_pool_local', 0))
        
        c.drawString(355, y, f"{balance:,.0f}")
        c.drawString(420, y, f"{credit:,.0f}")
        c.drawString(490, y, f"{lp:,.0f}")
        c.drawString(570, y, "500,000,000")
        c.drawString(630, y, acc.get('ncd', {}).get('isin', 'N/A')[:15])
        c.drawString(710, y, "Bryan Wayne Maiden")
        
        y -= 7
    
    # Kingdom Treasuries Page
    c.showPage()
    page_num += 1
    w, h = landscape(A4)
    
    c.setFillColor(KORE_BLUE)
    c.rect(0, h-50, w, 50, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(w/2, h-25, "KINGDOM TREASURY ACCOUNTS")
    c.setFont("Helvetica", 8)
    c.drawCentredString(w/2, h-40, "African Kingdoms | $45 Billion USD per Kingdom")
    
    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(2)
    c.line(20, h-55, w-20, h-55)
    
    y = h-70
    c.setFillColor(HexColor('#f0f4f8'))
    c.rect(20, y-12, w-40, 14, fill=True, stroke=False)
    c.setFillColor(black)
    c.setFont("Helvetica-Bold", 6)
    c.drawString(25, y-8, "No.")
    c.drawString(50, y-8, "Kingdom")
    c.drawString(200, y-8, "Country")
    c.drawString(300, y-8, "Central Bank")
    c.drawString(480, y-8, "Balance (USD)")
    c.drawString(600, y-8, "Account ID")
    
    y -= 15
    c.setFont("Helvetica", 6)
    for i, kt in enumerate(kingdom_treasuries):
        c.drawString(25, y, str(i+1))
        c.drawString(50, y, kt.get('kingdom', '')[:30])
        c.drawString(200, y, kt.get('country', '')[:20])
        c.drawString(300, y, kt.get('central_bank', '')[:35])
        c.drawString(480, y, "$45,000,000,000")
        c.drawString(600, y, kt.get('account_id', '')[:25])
        y -= 12
    
    y -= 15
    c.setFont("Helvetica-Bold", 8)
    c.drawString(300, y, "TOTAL:")
    c.drawString(480, y, f"${kingdom_total:,.0f}")
    
    # Central Bank Treasuries Page
    c.showPage()
    page_num += 1
    
    c.setFillColor(KORE_BLUE)
    c.rect(0, h-50, w, 50, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(w/2, h-25, "CENTRAL BANK TREASURY ACCOUNTS - KORE COLLECTIVE")
    c.setFont("Helvetica", 8)
    c.drawCentredString(w/2, h-40, "All 54 African Central Banks | $45 Billion USD per Central Bank")
    
    c.setStrokeColor(KORE_GOLD)
    c.setLineWidth(2)
    c.line(20, h-55, w-20, h-55)
    
    y = h-70
    c.setFillColor(HexColor('#f0f4f8'))
    c.rect(20, y-12, w-40, 14, fill=True, stroke=False)
    c.setFillColor(black)
    c.setFont("Helvetica-Bold", 5)
    c.drawString(25, y-8, "No.")
    c.drawString(45, y-8, "Country")
    c.drawString(120, y-8, "Central Bank")
    c.drawString(350, y-8, "Balance (USD)")
    c.drawString(450, y-8, "Account ID")
    c.drawString(600, y-8, "Signatory")
    
    y -= 12
    c.setFont("Helvetica", 4)
    for i, cb in enumerate(cb_treasuries):
        if y < 40:
            c.showPage()
            page_num += 1
            c.setFillColor(KORE_BLUE)
            c.rect(0, h-50, w, 50, fill=True, stroke=False)
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 12)
            c.drawCentredString(w/2, h-25, f"CENTRAL BANK TREASURY ACCOUNTS - Page {page_num}")
            c.setStrokeColor(KORE_GOLD)
            c.setLineWidth(2)
            c.line(20, h-55, w-20, h-55)
            y = h-70
            c.setFont("Helvetica", 4)
        
        c.setFillColor(black)
        c.drawString(25, y, str(i+1))
        c.drawString(45, y, cb.get('country', '')[:15])
        c.drawString(120, y, cb.get('central_bank', '')[:45])
        c.drawString(350, y, "$45,000,000,000")
        c.drawString(450, y, cb.get('account_id', '')[:30])
        c.drawString(600, y, "Bryan Wayne Maiden")
        y -= 8
    
    y -= 15
    c.setFont("Helvetica-Bold", 7)
    c.drawString(200, y, "TOTAL:")
    c.drawString(350, y, f"${cb_total:,.0f}")
    
    # Footer on last page
    c.setFillColor(KORE_BLUE)
    c.rect(0, 0, w, 25, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica", 5)
    c.drawCentredString(w/2, 14, "Kore Collective Pty Ltd (Reg: 2020/118214/07) | African Sovereign Treasury Accounts Summary")
    c.drawCentredString(w/2, 6, f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    
    c.save()
    print(f"Summary PDF created: {fn}")
    
    # Update Africa ZIP
    ts = "20251213_013651"
    old_zip = f"{OUTPUT_DIR}/africa_complete_{ts}.zip"
    new_zip = f"{OUTPUT_DIR}/africa_complete_with_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    
    # Copy old zip and add summary
    import shutil
    shutil.copy(old_zip, new_zip)
    
    with zipfile.ZipFile(new_zip, 'a', zipfile.ZIP_DEFLATED) as z:
        z.write(fn, "africa_accounts_summary.pdf")
    
    print(f"Updated Africa ZIP: {new_zip}")
    
    return new_zip

if __name__ == "__main__":
    main()
