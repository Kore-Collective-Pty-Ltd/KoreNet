#!/usr/bin/env python3
"""Create Investec Bank crest/logo for sender branding"""

from PIL import Image, ImageDraw, ImageFont
import os

def create_investec_crest():
    """Create a simple Investec crest with their corporate colors"""
    # Investec corporate blue: #003366
    investec_blue = (0, 51, 102)
    white = (255, 255, 255)
    gold = (212, 175, 55)
    
    # Create image with transparent background
    size = 200
    img = Image.new('RGBA', (size, size), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)
    
    # Draw circular background
    margin = 10
    draw.ellipse([margin, margin, size-margin, size-margin], fill=investec_blue, outline=gold, width=3)
    
    # Draw inner circle
    inner_margin = 25
    draw.ellipse([inner_margin, inner_margin, size-inner_margin, size-inner_margin], outline=gold, width=2)
    
    # Draw "I" letter in center (Investec initial)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 80)
    except:
        font = ImageFont.load_default()
    
    # Draw the letter "I" centered
    text = "I"
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    x = (size - text_width) // 2
    y = (size - text_height) // 2 - 10
    draw.text((x, y), text, fill=white, font=font)
    
    # Add "INVESTEC" text at bottom
    try:
        small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
    except:
        small_font = ImageFont.load_default()
    
    text2 = "INVESTEC"
    bbox2 = draw.textbbox((0, 0), text2, font=small_font)
    text2_width = bbox2[2] - bbox2[0]
    x2 = (size - text2_width) // 2
    draw.text((x2, size - 45), text2, fill=white, font=small_font)
    
    # Save the crest
    output_path = '/home/ubuntu/repos/KoreNet/assets/investec_crest.png'
    img.save(output_path, 'PNG')
    print(f"Created Investec crest: {output_path}")
    return output_path

if __name__ == "__main__":
    create_investec_crest()
