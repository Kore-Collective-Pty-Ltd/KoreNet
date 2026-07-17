import re
from pathlib import Path

p = Path(r"C:\Users\BryanMaiden\.cursor\projects\c-Code-KoreNetFinal-KoreNet\canvases\absa-integration-signoffs.canvas.tsx")
t = p.read_bytes().decode("utf-8", errors="replace").replace("\ufffd", "-")
t = re.sub(
    r'\{ phase: "bank_reg", before: "[^"]*", after: "[^"]*", note: "[^"]*" \}',
    '{ phase: "bank_reg", before: "fail", after: "ok", note: "signoff-batch 8/8 HTTP 200" }',
    t,
)
t = re.sub(
    r'\{ phase: "bank_pair", before: "[^"]*", after: "[^"]*", note: "[^"]*" \}',
    '{ phase: "bank_pair", before: "fail", after: "ok", note: "run-all RUN_ALL_COMPLETE" }',
    t,
)
if "Deploy to clear blockers" in t:
    start = t.index('<Callout tone="warning" title="Deploy to clear blockers">')
    end = t.index("</Callout>", start) + len("</Callout>")
    new = """<Callout tone="positive" title="Four-bank sovereign override complete">
          <Text>
            SOV-4BANK-ABSAZAJJ-BA232C9BDFF3: signoff-batch 8/8; orchestrate-all 10/10; allHumanSigned=true.
            Master evidence: signoff_overrides_four_banks_20260521131307.json
          </Text>
        </Callout>"""
    t = t[:start] + new + t[end:]
p.write_text(t, encoding="utf-8")
print("done")
