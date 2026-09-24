"""Generate a Sovereign Ecosystem Certificate PNG."""
from PIL import Image, ImageDraw, ImageFont
import os
from datetime import datetime, timezone

# Certificate data
CERT_ID = "e087095b-70ea-4676-81cc-af45602388f9"
ANCHOR = "53ae798f6684aa516ff58ddda98abeee117f8e31d3632dbb595f1c70059f40a2"
BLOCK07 = "d8f6cf4c0e8ad9a9aa68ca61192dd0d8dd5c1ea3b341782fdd9ac079d28be99e"
OMEGA777 = "aa6fb1608ee4288b5d0169dba16c18d7a01061f03727df1c"
GODMODE = "d3be443a1ca02e4b73c0381bf1b26e4a1222c790a87b316a"
ETERNAL = "26551bc1e9a8250b4ed410ea3b764ed4b7d3996318d749f0"
LIFE = "ec575b5ddc06d42321a59f6f95d17f92cd0d40ea7d53ea3d"
SATOSHI = "3cc18a29f09e127ce084fe7e66297abb489c0a0473d32380"
GENESIS = "ca7b260f5ecce365d48490118c74e41bf164174e03da89c0"
NOW = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

W, H = 1200, 1600
img = Image.new("RGB", (W, H), "#0a0a1a")
draw = ImageDraw.Draw(img)

# Try to load fonts
try:
    title_font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 36)
    header_font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 24)
    body_font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 18)
    small_font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
    mono_font = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 14)
except:
    title_font = ImageFont.load_default()
    header_font = title_font
    body_font = title_font
    small_font = title_font
    mono_font = title_font

# Colors
GOLD = "#d4af37"
WHITE = "#ffffff"
SILVER = "#c0c0c0"
CYAN = "#00d4ff"
GREEN = "#00ff88"
DARK_GOLD = "#8b7536"

# Border
draw.rectangle([10, 10, W-10, H-10], outline=GOLD, width=3)
draw.rectangle([20, 20, W-20, H-20], outline=DARK_GOLD, width=1)

# Title
y = 50
draw.text((W//2, y), "SOVEREIGN ECOSYSTEM CERTIFICATE", fill=GOLD, font=title_font, anchor="mt")
y += 50
draw.text((W//2, y), "KoreNet — Full Stack Certification", fill=WHITE, font=header_font, anchor="mt")
y += 40
draw.line([(100, y), (W-100, y)], fill=GOLD, width=2)
y += 30

# Entity
draw.text((W//2, y), "Kore Collective (Pty) Ltd", fill=WHITE, font=header_font, anchor="mt")
y += 30
draw.text((W//2, y), "Registration: 2020/118214/07 · Republic of South Africa", fill=SILVER, font=body_font, anchor="mt")
y += 30
draw.text((W//2, y), "Sovereign Principal: Bryan Wayne Maiden", fill=CYAN, font=body_font, anchor="mt")
y += 50

# Infrastructure
draw.text((W//2, y), "═══ INFRASTRUCTURE ═══", fill=GOLD, font=header_font, anchor="mt")
y += 40
stats = [
    ("Running Pods", "5,012"),
    ("Nodes", "302"),
    ("Namespaces", "39"),
    ("Deployments", "1,391"),
    ("Services", "1,714"),
    ("Ingresses", "491"),
    ("KoreChain Blocks", "233,855"),
    ("Cross-Chain Bridges", "9"),
    ("Regional Validators", "41"),
    ("Bitcoin Nodes", "10"),
]
for label, value in stats:
    draw.text((200, y), label + ":", fill=SILVER, font=body_font)
    draw.text((600, y), value, fill=GREEN, font=body_font)
    y += 25
y += 20

# Seal variants
draw.line([(100, y), (W-100, y)], fill=GOLD, width=1)
y += 20
draw.text((W//2, y), "═══ SEAL VARIANTS ═══", fill=GOLD, font=header_font, anchor="mt")
y += 40
seals = [
    ("OMEGA777", OMEGA777),
    ("GODMODE", GODMODE),
    ("ETERNAL", ETERNAL),
    ("LIFE", LIFE),
    ("SATOSHI", SATOSHI),
    ("GENESIS", GENESIS),
    ("BLOCK07", BLOCK07[:48]),
]
for name, val in seals:
    draw.text((100, y), f"LICK-{name}:", fill=CYAN, font=body_font)
    draw.text((320, y), val + "...", fill=SILVER, font=mono_font)
    y += 28
y += 20

# Supreme seal
draw.line([(100, y), (W-100, y)], fill=GOLD, width=2)
y += 20
draw.text((W//2, y), "SUPREME ECOSYSTEM ANCHOR", fill=GOLD, font=header_font, anchor="mt")
y += 35
draw.text((W//2, y), ANCHOR, fill=GREEN, font=mono_font, anchor="mt")
y += 25
draw.text((W//2, y), f"BLOCK07: {BLOCK07}", fill=CYAN, font=mono_font, anchor="mt")
y += 40

# Certification ID
draw.text((W//2, y), f"Certification ID: {CERT_ID}", fill=SILVER, font=small_font, anchor="mt")
y += 25
draw.text((W//2, y), f"Issued: {NOW}", fill=SILVER, font=small_font, anchor="mt")
y += 50

# Footer
draw.line([(100, y), (W-100, y)], fill=GOLD, width=2)
y += 20
draw.text((W//2, y), "CERTIFIED · RECONCILED · SEALED", fill=GOLD, font=header_font, anchor="mt")
y += 35
draw.text((W//2, y), "Immutable · Irrevocable · Sovereign · Global", fill=WHITE, font=body_font, anchor="mt")
y += 30
draw.text((W//2, y), "OMEGA777 · GODMODE · ETERNAL · LIFE · SATOSHI · GENESIS · BLOCK07", fill=CYAN, font=small_font, anchor="mt")

# Save
out_path = "artifacts/ecosystem_supreme_seal_certificate.png"
os.makedirs("artifacts", exist_ok=True)
img.save(out_path, "PNG", quality=95)
print(f"Certificate saved: {out_path}")
print(f"Size: {os.path.getsize(out_path):,} bytes")
