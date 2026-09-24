import os
import sys

WT = os.environ["KN_T150_WT"]

EDITS = [
    ("crm-portal", '_apex_cp = register_apex_elite(app, "crm")',
     ["# --- CRM Modernisation intelligence layer ---",
      "from crm_intelligence import register_crm_intelligence  # noqa: E402",
      "",
      "register_crm_intelligence(app)"]),
    ("ncd-portal", '_apex_cp = register_apex_elite(app, "ncd")',
     ["# --- NCD Platform modernisation layer ---",
      "from ncd_platform import register_ncd_platform  # noqa: E402",
      "",
      "register_ncd_platform(app)"]),
    ("command-dashboard", 'register_ai_chat_popout(app, brand="Command", service="command-dashboard")',
     ["# --- Fleet Interaction + Operations feature layers ---",
      "from fleet_interaction import register_fleet_interaction  # noqa: E402",
      "from operations import register_operations  # noqa: E402",
      "",
      "register_fleet_interaction(app)",
      "register_operations(app)"]),
    ("governance-dashboard", 'register_ai_chat_popout(app, brand="Governance", service="governance-dashboard")',
     ["# --- Governance feature layer ---",
      "from governance import register_governance  # noqa: E402",
      "",
      "register_governance(app)"]),
    ("one-dashboard", 'register_ai_chat_popout(app, brand="One", service="one-dashboard")',
     ["# --- Observability + Communication feature layers ---",
      "from observability import register_observability  # noqa: E402",
      "from communication import register_communication  # noqa: E402",
      "",
      "register_observability(app)",
      "register_communication(app)"]),
    ("sentinel-dashboard", 'register_ai_chat_popout(app, brand="Sentinel", service="sentinel-dashboard")',
     ["# --- Security feature layer ---",
      "from security import register_security  # noqa: E402",
      "",
      "register_security(app)"]),
    ("admin-portal", 'register_ai_chat_popout(app, brand="Admin", service="admin-portal")',
     ["# --- Documents feature layer ---",
      "from documents import register_documents  # noqa: E402",
      "",
      "register_documents(app)"]),
    ("benjii-dashboard", 'register_ai_chat_popout(app, brand="Benjii", service="benjii-dashboard")',
     ["# --- AI & Agent Platform feature layer ---",
      "from ai_platform import register_ai_platform  # noqa: E402",
      "",
      "register_ai_platform(app)"]),
    ("verification-portal", 'register_ai_chat_popout(app, brand="Verification", service="verification-portal")',
     ["# --- Identity feature layer ---",
      "from identity import register_identity  # noqa: E402",
      "",
      "register_identity(app)"]),
    ("superadmin-dashboard", 'register_ai_chat_popout(app, brand="SuperAdmin", service="superadmin-dashboard")',
     ["# --- User Experience feature layer ---",
      "from ux_platform import register_ux_platform  # noqa: E402",
      "",
      "register_ux_platform(app)"]),
    ("customer-portal", 'register_ai_chat_popout(app, brand="Customer", service="customer-portal")',
     ["# --- Mobile backend feature layer ---",
      "from mobile import register_mobile  # noqa: E402",
      "",
      "register_mobile(app)"]),
    ("aile-dashboard", 'register_ai_chat_popout(app, brand="Aile", service="aile-dashboard")',
     ["# --- Platform Architecture feature layer ---",
      "from platform_arch import register_platform  # noqa: E402",
      "",
      "register_platform(app)"]),
]

failed = []
for portal, anchor, block in EDITS:
    path = os.path.join(WT, "services", portal, "app.py")
    with open(path, "r", encoding="utf-8", newline="") as fh:
        content = fh.read()
    nl = "\r\n" if "\r\n" in content else "\n"
    if anchor not in content:
        failed.append(f"{portal}: ANCHOR MISSING")
        continue
    marker = block[1]  # the import line
    if marker in content:
        failed.append(f"{portal}: already wired (marker present)")
        continue
    idx = content.index(anchor)
    nl_pos = content.find(nl, idx)
    line_end = (nl_pos + len(nl)) if nl_pos != -1 else len(content)
    injection = nl + nl.join(block) + nl
    new = content[:line_end] + injection + content[line_end:]
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(new)
    print(f"WIRED {portal} (nl={'CRLF' if nl == chr(13)+chr(10) else 'LF'})")

if failed:
    print("FAILURES:")
    for f in failed:
        print("  -", f)
    sys.exit(1)
print("ALL 12 DASHBOARDS WIRED")
