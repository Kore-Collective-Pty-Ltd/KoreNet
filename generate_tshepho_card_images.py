#!/usr/bin/env python3
"""
Generate KoreOne Global Black Card images for Tshepho Johnny Madisa
"""

from PIL import Image, ImageDraw, ImageFont
import os

# Card dimensions (standard credit card: 85.6mm x 53.98mm at 300 DPI)
CARD_WIDTH = 1011
CARD_HEIGHT = 638

def create_card_front():
    """Create the front of the KoreOne Global Black Card"""
    # Create black background
    img = Image.new('RGB', (CARD_WIDTH, CARD_HEIGHT), color='#000000')
    draw = ImageDraw.Draw(img)
    
    # Try to use a nice font, fallback to default
    try:
        title_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 48)
        name_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36)
        number_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 42)
        label_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 20)
        small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)
    except:
        title_font = ImageFont.load_default()
        name_font = ImageFont.load_default()
        number_font = ImageFont.load_default()
        label_font = ImageFont.load_default()
        small_font = ImageFont.load_default()
    
    # Add gold accents (top and bottom borders)
    draw.rectangle([(0, 0), (CARD_WIDTH, 15)], fill='#D4AF37')
    draw.rectangle([(0, CARD_HEIGHT-15), (CARD_WIDTH, CARD_HEIGHT)], fill='#D4AF37')
    
    # Add KoreOne logo/text (top left)
    draw.text((50, 50), "KOREONE", fill='#D4AF37', font=title_font)
    draw.text((50, 105), "GLOBAL BLACK", fill='#FFFFFF', font=label_font)
    
    # Add MasterCard logo placeholder (top right)
    # Draw two overlapping circles to represent MasterCard logo
    circle_radius = 35
    circle_y = 70
    draw.ellipse([(CARD_WIDTH-180, circle_y-circle_radius), 
                  (CARD_WIDTH-180+circle_radius*2, circle_y+circle_radius)], 
                 fill='#EB001B')
    draw.ellipse([(CARD_WIDTH-130, circle_y-circle_radius), 
                  (CARD_WIDTH-130+circle_radius*2, circle_y+circle_radius)], 
                 fill='#F79E1B')
    draw.text((CARD_WIDTH-180, circle_y+circle_radius+10), "mastercard", 
              fill='#FFFFFF', font=label_font)
    
    # Add chip placeholder (left side, middle-upper area)
    chip_x, chip_y = 80, 220
    chip_width, chip_height = 80, 60
    draw.rectangle([(chip_x, chip_y), (chip_x+chip_width, chip_y+chip_height)], 
                   fill='#C0C0C0', outline='#808080', width=2)
    # Add chip pattern
    for i in range(3):
        for j in range(4):
            draw.rectangle([(chip_x+10+i*20, chip_y+10+j*12), 
                          (chip_x+25+i*20, chip_y+20+j*12)], 
                         fill='#808080')
    
    # Add contactless symbol (next to chip)
    contactless_x = chip_x + chip_width + 30
    contactless_y = chip_y + 15
    for i in range(3):
        draw.arc([(contactless_x-10-i*8, contactless_y-10-i*8),
                  (contactless_x+10+i*8, contactless_y+10+i*8)],
                 start=-45, end=45, fill='#FFFFFF', width=3)
    
    # Add card number (masked)
    card_number = "•••• •••• •••• 9434"
    draw.text((80, 340), card_number, fill='#FFFFFF', font=number_font)
    
    # Add cardholder name
    draw.text((80, 420), "CARD HOLDER", fill='#A0A0A0', font=label_font)
    draw.text((80, 450), "TSHEPHO JOHNNY MADISA", fill='#FFFFFF', font=name_font)
    
    # Add expiry date
    draw.text((650, 420), "VALID THRU", fill='#A0A0A0', font=label_font)
    draw.text((650, 450), "11/30", fill='#FFFFFF', font=name_font)
    
    # Add "INFINITE" text (bottom right)
    draw.text((CARD_WIDTH-200, CARD_HEIGHT-80), "INFINITE", 
              fill='#D4AF37', font=small_font)
    
    return img

def create_card_back():
    """Create the back of the KoreOne Global Black Card"""
    # Create black background
    img = Image.new('RGB', (CARD_WIDTH, CARD_HEIGHT), color='#000000')
    draw = ImageDraw.Draw(img)
    
    try:
        small_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
        tiny_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14)
    except:
        small_font = ImageFont.load_default()
        tiny_font = ImageFont.load_default()
    
    # Add gold accents
    draw.rectangle([(0, 0), (CARD_WIDTH, 15)], fill='#D4AF37')
    draw.rectangle([(0, CARD_HEIGHT-15), (CARD_WIDTH, CARD_HEIGHT)], fill='#D4AF37')
    
    # Add magnetic stripe
    draw.rectangle([(0, 60), (CARD_WIDTH, 130)], fill='#2C2C2C')
    
    # Add signature panel
    draw.rectangle([(80, 180), (CARD_WIDTH-80, 250)], fill='#FFFFFF')
    draw.text((90, 190), "Authorized Signature", fill='#000000', font=tiny_font)
    
    # Add CVV panel
    cvv_x = CARD_WIDTH - 200
    draw.rectangle([(cvv_x, 180), (cvv_x+110, 250)], fill='#FFFFFF')
    draw.text((cvv_x+10, 210), "CVV: ***", fill='#000000', font=small_font)
    
    # Add card info
    info_y = 300
    info_text = [
        "KoreOne Global Black Card",
        "Card ID: KORE-CRD-00DEAF44-188F",
        "",
        "24/7 Customer Service:",
        "+44 20 7946 0958",
        "support@korenet.cloud",
        "",
        "Issued by: KoreNet Financial Services",
        "Powered by: Barclays Institutional Vault"
    ]
    
    for i, line in enumerate(info_text):
        draw.text((80, info_y + i*25), line, fill='#FFFFFF', font=tiny_font)
    
    # Add MasterCard logo (bottom right)
    circle_radius = 25
    circle_y = CARD_HEIGHT - 80
    draw.ellipse([(CARD_WIDTH-140, circle_y-circle_radius), 
                  (CARD_WIDTH-140+circle_radius*2, circle_y+circle_radius)], 
                 fill='#EB001B')
    draw.ellipse([(CARD_WIDTH-100, circle_y-circle_radius), 
                  (CARD_WIDTH-100+circle_radius*2, circle_y+circle_radius)], 
                 fill='#F79E1B')
    
    return img

# Create output directory
output_dir = '/home/ubuntu/repos/KoreNet/docs/cards/images'
os.makedirs(output_dir, exist_ok=True)

# Generate card images
print("Generating KoreOne Global Black Card images for Tshepho Johnny Madisa...")

front_img = create_card_front()
front_path = f'{output_dir}/KoreOne_Black_Tshepho_Johnny_Madisa_9434_front.png'
front_img.save(front_path, 'PNG', quality=95)
print(f"✅ Front card image saved: {front_path}")

back_img = create_card_back()
back_path = f'{output_dir}/KoreOne_Black_Tshepho_Johnny_Madisa_9434_back.png'
back_img.save(back_path, 'PNG', quality=95)
print(f"✅ Back card image saved: {back_path}")

print(f"\n📸 Card images generated successfully!")
print(f"   Front: {os.path.getsize(front_path)} bytes")
print(f"   Back: {os.path.getsize(back_path)} bytes")
