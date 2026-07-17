#!/usr/bin/env python3
"""
Create a visual PNG screenshot of the email
"""
from PIL import Image, ImageDraw, ImageFont
import textwrap

# Create image (1200x1600 pixels)
width, height = 1200, 1800
img = Image.new("RGB", (width, height), color="white")
draw = ImageDraw.Draw(img)

# Try to use a nice font, fallback to default
try:
    title_font = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24
    )
    header_font = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16
    )
    body_font = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14
    )
    small_font = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12
    )
except:
    title_font = header_font = body_font = small_font = ImageFont.load_default()

y = 40

# Email header background
draw.rectangle([0, 0, width, 200], fill="#003366")

# Investec logo text
draw.text((40, 30), "⊕ Investec", fill="white", font=title_font)

# Email metadata
y = 220
draw.text((40, y), "From:", fill="#333333", font=header_font)
draw.text((200, y), "jarrett.geldenhuys@investec.com", fill="#003366", font=body_font)

y += 40
draw.text((40, y), "To:", fill="#333333", font=header_font)
draw.text((200, y), "corporatebanking@hsbc.com.hk", fill="#003366", font=body_font)

y += 40
draw.text((40, y), "Cc:", fill="#333333", font=header_font)
draw.text((200, y), "bryan@korechain.cloud", fill="#003366", font=body_font)

y += 40
draw.text((40, y), "Subject:", fill="#333333", font=header_font)
y += 30
subject_lines = textwrap.wrap(
    "Attention: LINGLAN GROUP LIMITED LEGAL REPRESENTATIVE", width=70
)
for line in subject_lines:
    draw.text((200, y), line, fill="#cc0000", font=header_font)
    y += 25

# Separator line
y += 20
draw.line([(40, y), (width - 40, y)], fill="#cccccc", width=2)

# Email body
y += 40
draw.text(
    (40, y), "Dear HSBC Hong Kong Corporate Banking,", fill="#333333", font=body_font
)

y += 50
draw.text(
    (40, y),
    "Please Immediately Release Our 4 Transfer funds to",
    fill="#333333",
    font=body_font,
)
y += 30
draw.text(
    (40, y), "Our Beneficiary LINGLAN GROUP LIMITED.", fill="#333333", font=body_font
)

y += 50
draw.text(
    (40, y),
    "Please find attached the complete documentation pack",
    fill="#333333",
    font=body_font,
)
y += 30
draw.text((40, y), "for the fund release.", fill="#333333", font=body_font)

# Attachments section
y += 60
draw.rectangle([40, y, width - 40, y + 40], fill="#f0f0f0")
draw.text((50, y + 10), "📎 Attachments (13 files):", fill="#003366", font=header_font)

y += 50
attachments = [
    "1. Letter_HSHC_LSR_001.pdf",
    "2. Letter_HSHC_LSR_002.pdf",
    "3. Bank officer name card.jpg",
    "4. Investec_Account Statement_20251009.pdf",
    "5. Investec_remittance_advice_20251009.pdf",
    "6. AOP_Form23_99m.pdf",
    "7. AOP_Form23_3B.pdf",
    "8. AOP_Form23_16B.pdf",
    "9. Investec_Account Statement_20253009.pdf",
    "10. Investec_remittance_advice_20253009.pdf",
    "11. AOP_Form23_15B.pdf",
    "12. MASTER_CONSOLIDATED_PACK_ALL_PAYMENTS_20251001.pdf",
    "13. DOA-TT-HSBC-50B2025-300925.pdf",
]

for att in attachments[:13]:
    draw.text((60, y), f"• {att}", fill="#666666", font=small_font)
    y += 25

# Signature
y += 30
draw.text((40, y), "Best regards,", fill="#333333", font=body_font)
y += 30
draw.text((40, y), "Jarret Geldenhuys", fill="#003366", font=header_font)
y += 30
draw.text((40, y), "Investec Bank Limited", fill="#333333", font=body_font)
y += 25
draw.text((40, y), "jarrett.geldenhuys@investec.com", fill="#003366", font=small_font)
y += 25
draw.text((40, y), "+27 11 286 9481", fill="#333333", font=small_font)

# Footer
y = height - 80
draw.rectangle([0, y, width, height], fill="#f5f5f5")
draw.text(
    (40, y + 20),
    "Investec Bank Limited | 100 Grayston Drive, Sandton, Sandton, 2196",
    fill="#666666",
    font=small_font,
)
draw.text((40, y + 40), "www.investec.com", fill="#003366", font=small_font)

# Save image
img.save("LINGLAN_EMAIL_SCREENSHOT.png")
print("✅ Email screenshot saved: LINGLAN_EMAIL_SCREENSHOT.png")
