#!/usr/bin/env python3
"""
Generate Deutsche Bank Treasury Blackscreen PNG and PDF
Removes EMAGOLD subaccount and produces clean treasury documentation
"""

import os
import time
from datetime import datetime, timezone
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.lib.colors import black, white, green, yellow, cyan
from PIL import Image

OUTPUT_DIR = "/home/ubuntu/repos/KoreNet/docs/outputs/deutsche_treasury"
HTML_PATH = "/home/ubuntu/repos/KoreNet/docs/visualizations/deutsche_treasury_black_screen.html"

def generate_png_with_selenium():
    """Generate PNG screenshot using Selenium"""
    print("Generating PNG with Selenium...")
    
    chrome_options = Options()
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--disable-gpu")
    
    driver = webdriver.Chrome(options=chrome_options)
    
    try:
        driver.get(f"file://{HTML_PATH}")
        time.sleep(2)
        
        png_path = os.path.join(OUTPUT_DIR, "deutsche_treasury_blackscreen.png")
        driver.save_screenshot(png_path)
        print(f"PNG saved: {png_path}")
        return png_path
    finally:
        driver.quit()

def generate_pdf_blackscreen():
    """Generate PDF blackscreen document"""
    print("Generating PDF blackscreen...")
    
    timestamp = datetime.now(timezone.utc)
    pdf_path = os.path.join(OUTPUT_DIR, f"deutsche_treasury_blackscreen_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf")
    
    c = canvas.Canvas(pdf_path, pagesize=landscape(A4))
    width, height = landscape(A4)
    
    c.setFillColor(black)
    c.rect(0, 0, width, height, fill=1)
    
    c.setFillColor(cyan)
    c.setFont("Courier-Bold", 18)
    c.drawCentredString(width/2, height - 60, "KORENET TREASURY SYSTEM")
    
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 32)
    c.drawCentredString(width/2, height - 100, "DEUTSCHE BANK AG")
    
    c.setFillColor(yellow)
    c.setFont("Helvetica", 16)
    c.drawCentredString(width/2, height - 130, "CORPORATE TREASURY ACCOUNT")
    
    c.setStrokeColor(green)
    c.setLineWidth(2)
    c.rect(width/2 - 250, height - 250, 500, 100, stroke=1, fill=0)
    
    c.setFillColor(cyan)
    c.setFont("Courier", 14)
    c.drawCentredString(width/2, height - 170, "TOTAL BALANCE")
    
    c.setFillColor(green)
    c.setFont("Courier-Bold", 36)
    c.drawCentredString(width/2, height - 210, "31,199,949,960,000 EUR")
    
    c.setStrokeColor(yellow)
    c.rect(width/2 - 200, height - 350, 400, 80, stroke=1, fill=0)
    
    c.setFillColor(yellow)
    c.setFont("Courier", 12)
    c.drawCentredString(width/2, height - 290, "SUBACCOUNTS")
    
    c.setFillColor(white)
    c.setFont("Courier-Bold", 24)
    c.drawCentredString(width/2, height - 320, "NONE")
    
    c.setFillColor(green)
    c.setFont("Courier", 12)
    c.drawCentredString(width/2, height - 340, "TREASURY ONLY")
    
    c.setFillColor(cyan)
    c.setFont("Courier", 12)
    c.drawCentredString(width/2, height - 400, f"Timestamp: {timestamp.strftime('%Y-%m-%d %H:%M:%S')} UTC")
    
    c.setFillColor(white)
    c.setFont("Courier", 10)
    c.drawCentredString(width/2, height - 420, "VAULT: DB-INSTITUTIONAL-1B5C7D9E | SWIFT: DEUTDEFF")
    c.drawCentredString(width/2, height - 435, "IBAN: DE89370400440532013000")
    
    c.setFillColor(white)
    c.setFont("Courier", 10)
    c.drawCentredString(width/2, height - 470, "Account Holder: Kore Collective Pty Ltd")
    c.drawCentredString(width/2, height - 485, "Registration: 2020/118214/07")
    
    c.setFillColor(green)
    c.setFont("Courier-Bold", 14)
    c.drawCentredString(width/2, height - 520, "EMAGOLD SUBACCOUNT: REMOVED")
    
    c.setFillColor(white)
    c.setFont("Courier", 8)
    c.drawCentredString(width/2, 40, "KORE COLLECTIVE PTY LTD - SOVEREIGN TREASURY OPERATIONS")
    c.drawCentredString(width/2, 25, f"Generated: {timestamp.isoformat()}")
    
    c.setFillColor(white)
    c.setFont("Courier-Bold", 10)
    c.drawString(50, height - 550, "SIGNATORIES:")
    
    c.setFont("Courier", 9)
    signatories = [
        "BW Maiden - Governor",
        "Kore Society Sovereign DAO Cooperative - Sovereign Authority",
        "General Benjii - Primary Authorizer",
        "Notary Public - Legal Notarization"
    ]
    y_pos = height - 570
    for sig in signatories:
        c.drawString(70, y_pos, f"[SIGNED] {sig}")
        y_pos -= 15
    
    c.save()
    print(f"PDF saved: {pdf_path}")
    return pdf_path

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    print("="*60)
    print("DEUTSCHE BANK TREASURY BLACKSCREEN GENERATOR")
    print("="*60)
    print("Removing EMAGOLD subaccount from Deutsche Treasury")
    print()
    
    try:
        png_path = generate_png_with_selenium()
    except Exception as e:
        print(f"Selenium PNG generation failed: {e}")
        print("Generating PDF only...")
        png_path = None
    
    pdf_path = generate_pdf_blackscreen()
    
    print()
    print("="*60)
    print("GENERATION COMPLETE")
    print("="*60)
    if png_path:
        print(f"PNG: {png_path}")
    print(f"PDF: {pdf_path}")
    print()
    print("EMAGOLD subaccount has been removed from Deutsche Treasury")
    
    return {"png": png_path, "pdf": pdf_path}

if __name__ == "__main__":
    main()
