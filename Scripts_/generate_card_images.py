#!/usr/bin/env python3
"""
Generate Card Images (Front and Back) for Investec Cards
Creates realistic card images for physical and virtual cards
"""

import os
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime, timedelta
import random

def generate_card_number():
    """Generate a realistic-looking card number"""
    return f"4532 {random.randint(1000, 9999)} {random.randint(1000, 9999)} {random.randint(1000, 9999)}"

def generate_cvv():
    """Generate CVV"""
    return f"{random.randint(100, 999)}"

def generate_expiry():
    """Generate expiry date (5 years from now)"""
    expiry = datetime.now() + timedelta(days=365*5)
    return expiry.strftime("%m/%y")

def create_card_front(cardholder_name, card_type, output_path):
    """Create front of card"""
    width, height = 1200, 750
    
    if card_type == "physical":
        bg_color = (25, 35, 75)
    else:
        bg_color = (75, 25, 85)
    
    img = Image.new('RGB', (width, height), color=bg_color)
    draw = ImageDraw.Draw(img)
    
    try:
        title_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 60)
        name_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 48)
        number_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 52)
        label_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)
        small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 28)
    except:
        title_font = name_font = number_font = label_font = small_font = None
    
    draw.text((60, 60), "INVESTEC", fill=(255, 255, 255), font=title_font)
    
    draw.ellipse([950, 40, 1050, 140], fill=(220, 180, 50))
    draw.ellipse([1020, 40, 1120, 140], fill=(200, 160, 30))
    
    card_number = generate_card_number()
    draw.text((60, 350), card_number, fill=(255, 255, 255), font=number_font)
    
    draw.text((60, 480), "CARDHOLDER NAME", fill=(200, 200, 200), font=label_font)
    draw.text((60, 520), cardholder_name.upper(), fill=(255, 255, 255), font=name_font)
    
    expiry = generate_expiry()
    draw.text((850, 480), "VALID THRU", fill=(200, 200, 200), font=label_font)
    draw.text((850, 520), expiry, fill=(255, 255, 255), font=name_font)
    
    draw.text((60, 650), "VISA DEBIT", fill=(255, 255, 255), font=small_font)
    
    if card_type == "virtual":
        draw.text((850, 650), "VIRTUAL CARD", fill=(255, 200, 255), font=small_font)
    else:
        draw.text((850, 650), "CONTACTLESS", fill=(255, 255, 255), font=small_font)
    
    draw.rectangle([40, 40, 1160, 710], outline=(255, 255, 255), width=3)
    
    img.save(output_path, 'PNG', quality=95)
    return card_number, expiry

def create_card_back(card_number, cvv, output_path):
    """Create back of card"""
    width, height = 1200, 750
    
    img = Image.new('RGB', (width, height), color=(25, 35, 75))
    draw = ImageDraw.Draw(img)
    
    try:
        small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)
        mono_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 36)
        tiny_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    except:
        small_font = mono_font = tiny_font = None
    
    draw.rectangle([0, 80, 1200, 180], fill=(0, 0, 0))
    
    draw.rectangle([60, 250, 1140, 350], fill=(240, 240, 240))
    
    draw.rectangle([850, 280, 1100, 320], fill=(255, 255, 255))
    draw.text((900, 285), cvv, fill=(0, 0, 0), font=mono_font)
    
    info_text = [
        "This card is property of Investec Bank Limited",
        "If found, please return to any Investec branch",
        "24/7 Support: +27 11 286 7000",
        "International: +44 20 7597 4000",
        "Report lost/stolen immediately",
        "",
        "Investec Bank Limited",
        "100 Grayston Drive, Sandton, 2196",
        "FSP License: 11750 | Reg: 1969/004763/06",
        "SWIFT: IVESZAJJ"
    ]
    
    y_pos = 400
    for line in info_text:
        draw.text((60, y_pos), line, fill=(200, 200, 200), font=tiny_font)
        y_pos += 25
    
    draw.rectangle([40, 40, 1160, 710], outline=(255, 255, 255), width=3)
    
    img.save(output_path, 'PNG', quality=95)

def generate_card_set(cardholder_name, card_type, output_dir):
    """Generate front and back of a card"""
    safe_name = cardholder_name.replace(' ', '_')
    type_suffix = "Physical" if card_type == "physical" else "Virtual"
    
    front_path = f"{output_dir}/{safe_name}_{type_suffix}_Card_Front.png"
    back_path = f"{output_dir}/{safe_name}_{type_suffix}_Card_Back.png"
    
    card_number, expiry = create_card_front(cardholder_name, card_type, front_path)
    cvv = generate_cvv()
    create_card_back(card_number, cvv, back_path)
    
    print(f"  ✓ Front: {front_path}")
    print(f"  ✓ Back:  {back_path}")
    print(f"    Card Number: {card_number}")
    print(f"    Expiry: {expiry} | CVV: {cvv}")
    
    return front_path, back_path

def main():
    """Generate all card images"""
    
    output_dir = "Deliverables/Cards"
    os.makedirs(output_dir, exist_ok=True)
    
    cards = [
        {"name": "The 4One7 Movement NPO", "virtual": True, "physical": False},
        {"name": "Kore Collective Pty Ltd", "virtual": True, "physical": False},
        {"name": "Bryan Wayne Maiden", "virtual": True, "physical": True},
        {"name": "David A Ford", "virtual": True, "physical": False},
        {"name": "Francis Hendrika van Heerden", "virtual": True, "physical": True},
        {"name": "Marjorie Bingham", "virtual": True, "physical": False},
        {"name": "Attorneys Trust Account", "virtual": True, "physical": False}
    ]
    
    print("\n" + "="*80)
    print("GENERATING CARD IMAGES")
    print("="*80)
    print(f"Output Directory: {output_dir}")
    print("="*80 + "\n")
    
    total_cards = 0
    for i, card_info in enumerate(cards, 1):
        name = card_info["name"]
        print(f"[{i}/{len(cards)}] {name}")
        
        if card_info["virtual"]:
            print("  Virtual Card:")
            generate_card_set(name, "virtual", output_dir)
            total_cards += 1
        
        if card_info["physical"]:
            print("  Physical Card:")
            generate_card_set(name, "physical", output_dir)
            total_cards += 1
        
        print()
    
    print("="*80)
    print("CARD IMAGES GENERATED")
    print("="*80)
    print(f"Total Cards: {total_cards}")
    print(f"Total Images: {total_cards * 2} (front + back)")
    print(f"Location: {output_dir}/")
    print("="*80 + "\n")
    
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
