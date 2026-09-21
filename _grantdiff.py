import re

def tools(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"^tools:\s*(\[.*?\])\s*$", text, re.S | re.M)
    return re.findall(r"'([^']+)'", m.group(1)) if m else []

for agent in ["the-commander", "copilot-prime", "bob-the-builder"]:
    ts = tools(f".github/agents/{agent}.agent.md")
    mcp = [t for t in ts if t.endswith("/*")]
    print(f"  {agent:<18} total={len(ts):<4} mcp-servers={len(mcp)}")
    for key in ["golive", "runbook", "kubernetes", "korenet-mcp", "eventbus"]:
        hits = [t for t in mcp if key in t]
        print(f"       {key:<14} {hits if hits else 'NONE'}")
    print()
