"""Binary patch NCD app.py for archive frontend changes (action buttons + toolbar + JS functions)."""
import re

path = 'services/ncd-portal/app.py'
with open(path, 'rb') as f:
    raw = f.read()

changes = 0

# ── 1. Action buttons: add Archive/Unarchive after Forensic button ─────────────
old1 = (
    b"+ '<button class=\"act-btn\" style=\"border-color:#ff6b6b;color:#ff6b6b\" title=\"Inspector Gadget Forensic Report \xe2\x80\x94 full audit trail, views, actions, anomalies\"'"
    b" + _regOnclick('forensicReport', eid) + '>&#128270; Forensic</button>'\r\n"
    b"        + '</div></td></tr>';"
)
new1 = (
    b"+ '<button class=\"act-btn\" style=\"border-color:#ff6b6b;color:#ff6b6b\" title=\"Inspector Gadget Forensic Report \\u2014 full audit trail, views, actions, anomalies\"'"
    b" + _regOnclick('forensicReport', eid) + '>&#128270; Forensic</button>'\r\n"
    b"        + (!m._is_archived\r\n"
    b"          ? '<button class=\"act-btn\" style=\"border-color:#8b949e;color:#8b949e\" title=\"Archive \\u2014 hide from default register view\"'"
    b" + _regOnclick('archiveInstrument', eid) + '>&#128451; Archive</button>'\r\n"
    b"          : '<button class=\"act-btn\" style=\"border-color:#58a6ff;color:#58a6ff\" title=\"Unarchive \\u2014 restore to active register\"'"
    b" + _regOnclick('unarchiveInstrument', eid) + '>&#8617; Unarchive</button>')\r\n"
    b"        + '</div></td></tr>';"
)
if old1 in raw:
    raw = raw.replace(old1, new1, 1)
    changes += 1
    print('OK 1: action buttons patched')
else:
    # Try with garbled em-dash bytes
    old1b = (
        b"+ '<button class=\"act-btn\" style=\"border-color:#ff6b6b;color:#ff6b6b\" title=\"Inspector Gadget Forensic Report \xc3\xa2\xe2\x82\xac\xe2\x80\x9d full audit trail, views, actions, anomalies\"'"
        b" + _regOnclick('forensicReport', eid) + '>&#128270; Forensic</button>'\r\n"
        b"        + '</div></td></tr>';"
    )
    if old1b in raw:
        raw = raw.replace(old1b, new1, 1)
        changes += 1
        print('OK 1b: action buttons patched (garbled variant)')
    else:
        # Find offset for manual inspection
        idx = raw.find(b"Inspector Gadget Forensic Report")
        print(f'FAIL 1: action buttons not found, Forensic marker at offset {idx}')
        if idx >= 0:
            print(repr(raw[idx:idx+300]))

# ── 2. Toolbar: add archive toggle button ──────────────────────────────────────
old2 = (
    b'  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px">\r\n'
    b'    <h2 style="margin:0">Instrument Registry</h2>\r\n'
    b'    <button class="btn btn-secondary" onclick="loadRegistry()" style="padding:8px 16px;font-size:12px">&#8635; REFRESH</button>\r\n'
    b'  </div>\r\n'
    b'  <div style="margin-bottom:16px">'
)
new2 = (
    b'  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px">\r\n'
    b'    <h2 style="margin:0">Instrument Registry</h2>\r\n'
    b'    <div style="display:flex;gap:8px;align-items:center">\r\n'
    b'      <button class="btn btn-secondary" id="archive-toggle-btn" onclick="toggleArchiveView()" style="padding:8px 16px;font-size:12px;background:#21262d;border-color:#30363d">&#128451; Show Archive</button>\r\n'
    b'      <button class="btn btn-secondary" onclick="loadRegistry()" style="padding:8px 16px;font-size:12px">&#8635; REFRESH</button>\r\n'
    b'    </div>\r\n'
    b'  </div>\r\n'
    b'  <div style="margin-bottom:16px">'
)
if old2 in raw:
    raw = raw.replace(old2, new2, 1)
    changes += 1
    print('OK 2: toolbar patched')
else:
    print('FAIL 2: toolbar not found')
    idx = raw.find(b'Instrument Registry</h2>')
    print(f'  Instrument Registry header at offset {idx}')
    if idx >= 0:
        print(repr(raw[max(0,idx-150):idx+200]))

# ── 3. JS functions: add toggleArchiveView, archiveInstrument, unarchiveInstrument ──
# Insert before </script> that follows the registry tab JS
# Find the </script> closing the main JS block
insert_before = b'</script>\r\n</div><!-- end tab-issue -->'
js_funcs = (
    b"\r\nvar _showArchive = false;\r\n"
    b"function toggleArchiveView() {\r\n"
    b"  _showArchive = !_showArchive;\r\n"
    b"  var btn = document.getElementById('archive-toggle-btn');\r\n"
    b"  if (btn) {\r\n"
    b"    btn.innerHTML = _showArchive ? '&#8617; Hide Archive' : '&#128451; Show Archive';\r\n"
    b"    btn.style.borderColor = _showArchive ? '#58a6ff' : '#30363d';\r\n"
    b"    btn.style.color = _showArchive ? '#58a6ff' : '';\r\n"
    b"  }\r\n"
    b"  _registryLoaded = false;\r\n"
    b"  loadRegistry();\r\n"
    b"}\r\n"
    b"async function archiveInstrument(encodedId) {\r\n"
    b"  var ncdId = decodeURIComponent(encodedId);\r\n"
    b"  if (!confirm('Archive instrument ' + ncdId + '? It will be hidden from the default register view.')) return;\r\n"
    b"  try {\r\n"
    b"    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/archive', {method: 'POST', headers: {'Content-Type': 'application/json'}});\r\n"
    b"    var result = await resp.json();\r\n"
    b"    if (result.success) { _registryLoaded = false; loadRegistry(); }\r\n"
    b"    else alert('Archive failed: ' + (result.error || 'Unknown error'));\r\n"
    b"  } catch(err) { alert('Archive failed: ' + err.message); }\r\n"
    b"}\r\n"
    b"async function unarchiveInstrument(encodedId) {\r\n"
    b"  var ncdId = decodeURIComponent(encodedId);\r\n"
    b"  try {\r\n"
    b"    var resp = await fetch('/api/instruments/' + encodeURIComponent(ncdId) + '/unarchive', {method: 'POST', headers: {'Content-Type': 'application/json'}});\r\n"
    b"    var result = await resp.json();\r\n"
    b"    if (result.success) { _registryLoaded = false; loadRegistry(); }\r\n"
    b"    else alert('Unarchive failed: ' + (result.error || 'Unknown error'));\r\n"
    b"  } catch(err) { alert('Unarchive failed: ' + err.message); }\r\n"
    b"}\r\n"
)
if insert_before in raw:
    raw = raw.replace(insert_before, js_funcs + insert_before, 1)
    changes += 1
    print('OK 3: JS functions inserted')
else:
    print('FAIL 3: </script> closing marker not found')
    idx = raw.find(b'</script>')
    print(f'  First </script> at offset {idx}')

with open(path, 'wb') as f:
    f.write(raw)
print(f'Total changes applied: {changes}/3')
