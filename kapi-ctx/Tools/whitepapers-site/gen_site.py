"""Assemble the whitepapers.korenet.cloud static site build context.

Copies the canonical October 2026 publication release into ./site/ and
generates a branded index.html cataloguing every document.
"""
import os, shutil, html, json, hashlib, time

SRC = r'C:/Code/KoreNetFinal/KoreNet/.acr/acq-ctx/assets/brand-release/Kore_Ecosystem_Final_Publication_Release_Oct2026/Kore_Ecosystem_Final_Publication_Release'
DST = os.path.join(os.path.dirname(__file__), 'site')

SECTIONS = [
    ('', 'Release Index'),
    ('Flagship_Whitepapers', 'Flagship Whitepapers'),
    ('Module_Whitepapers', 'Module Whitepapers'),
    ('Publication_Standards', 'Publication Standards'),
    ('A1_Infographics', 'A1 Infographic Plates'),
    ('Master_Visuals', 'Master Visuals'),
    ('extracted-marks', 'Brand Marks'),
]

BRAND_ASSETS = r'C:/Code/KoreNetFinal/KoreNet/.acr/acq-ctx/assets/branding/derivatives'
CRESTS = ['korenation-royal-crest-64.png', 'korenation-royal-crest-128.png',
          'korenation-royal-crest-256.png', 'korenation-royal-crest-512.png']

if os.path.isdir(DST):
    shutil.rmtree(DST)

brand_dir = os.path.join(DST, 'brand')
os.makedirs(brand_dir, exist_ok=True)
for f in CRESTS:
    p = os.path.join(BRAND_ASSETS, f)
    if os.path.isfile(p):
        shutil.copy(p, os.path.join(brand_dir, f))

catalog = []
for sub, title in SECTIONS:
    src_dir = os.path.join(SRC, sub) if sub else SRC
    if not os.path.isdir(src_dir):
        continue
    files = sorted(f for f in os.listdir(src_dir) if os.path.isfile(os.path.join(src_dir, f)))
    out_dir = os.path.join(DST, sub) if sub else DST
    os.makedirs(out_dir, exist_ok=True)
    for f in files:
        if f in ('manifest.json', 'RELEASE_NOTES.txt'):
            continue
        data = open(os.path.join(src_dir, f), 'rb').read()
        shutil.copy(os.path.join(src_dir, f), os.path.join(out_dir, f))
        catalog.append({'section': title, 'file': f'{sub}/{f}' if sub else f,
                        'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)})

json.dump({'generatedAt': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
           'release': 'Kore Ecosystem Final Publication Release — October 2026',
           'documents': catalog}, open(os.path.join(DST, 'manifest.json'), 'w'), indent=2)

def sec_block(title, items):
    if not items:
        return ''
    lis = '\n'.join(
        f'      <li><a href="{html.escape(i["file"])}">{html.escape(os.path.basename(i["file"]))}</a>'
        f'<span class="meta">{(i["bytes"]/1048576):.2f} MB</span></li>'
        for i in items)
    return f'  <section><h2>{html.escape(title)}</h2><ul>\n{lis}\n  </ul></section>'

groups = {}
for i in catalog:
    groups.setdefault(i['section'], []).append(i)

body = '\n'.join(sec_block(t, groups.get(t, [])) for _, t in SECTIONS)

index = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>KoreNet Whitepapers · whitepapers.korenet.cloud</title>
<style>
  :root {{ --navy:#0A1A3A; --gold:#C9A227; --cream:#F7F1DF; --ink:#1B1B1B; }}
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ font-family:Georgia,'Times New Roman',serif; background:var(--cream); color:var(--ink); }}
  header {{ background:var(--navy); color:var(--cream); padding:2.5rem 1.5rem; border-bottom:4px solid var(--gold); }}
  header h1 {{ font-size:1.8rem; letter-spacing:.02em; }}
  header p {{ margin-top:.5rem; opacity:.85; font-size:.95rem; }}
  main {{ max-width:960px; margin:0 auto; padding:2rem 1.5rem 4rem; }}
  section {{ margin:1.75rem 0; }}
  h2 {{ font-size:1.15rem; color:var(--navy); border-bottom:2px solid var(--gold); padding-bottom:.35rem; margin-bottom:.75rem; }}
  ul {{ list-style:none; }}
  li {{ display:flex; justify-content:space-between; gap:1rem; padding:.45rem .25rem; border-bottom:1px solid rgba(10,26,58,.12); }}
  a {{ color:var(--navy); text-decoration:none; }}
  a:hover {{ color:var(--gold); text-decoration:underline; }}
  .meta {{ color:#6b6b6b; font-size:.8rem; white-space:nowrap; }}
  footer {{ max-width:960px; margin:0 auto; padding:0 1.5rem 2rem; font-size:.8rem; color:#6b6b6b; }}
</style>
</head>
<body>
<header>
  <h1>KoreNet Ecosystem — Final Publication Release</h1>
  <p>October 2026 · {len(catalog)} documents · Kore Collective (Pty) Ltd · SARB/PA/BL/2026/043394F77434</p>
</header>
<main>
{body}
</main>
<footer>KoreNet · whitepapers.korenet.cloud · Document hashes in <a href="manifest.json">manifest.json</a></footer>
</body>
</html>
"""
open(os.path.join(DST, 'index.html'), 'w', encoding='utf-8').write(index)
print(f'site assembled: {len(catalog)} files -> {DST}')
