path = 'services/ncd-portal/app.py'
with open(path, 'rb') as f:
    raw = f.read()

old_chunk = (
    b'def public_registry_lookup(ncd_id):\r\n'
    b'    """Public instrument lookup \xc3\xa2\xe2\x82\xac\xe2\x80\x9d used by Euroclear/Bloomberg/Clearstream for verification."""\r\n'
    b'    with _registry_lock:\r\n'
    b'        instruments = _load_registry()\r\n'
    b'    search_key = ncd_id.strip()\r\n'
    b'    for inst in instruments:\r\n'
    b'        if (\r\n'
    b'            (inst.get("ncd_id") or "") == search_key\r\n'
    b'            or (inst.get("isin") or "") == search_key\r\n'
    b'            or (inst.get("cusip") or "") == search_key\r\n'
    b'            or (inst.get("uetr") or "") == search_key\r\n'
    b'            or (inst.get("escrow_id") or "") == search_key\r\n'
    b'            or (inst.get("instrument_kore_id") or "") == search_key\r\n'
    b'        ):\r\n'
    b'            safe = {\r\n'
    b'                k: v\r\n'
    b'                for k, v in inst.items()\r\n'
    b'                if k not in ("zip_filename", "final_pack_pdf")\r\n'
    b'            }\r\n'
    b'            inst_status = inst.get("status", "ACTIVE")\r\n'
    b'            pub_status = (\r\n'
    b'                "CANCELLED" if inst_status == "CANCELLED" else "REGISTERED_AND_ACTIVE"\r\n'
    b'            )\r\n'
    b'            return jsonify({"found": True, "status": pub_status, "instrument": safe})\r\n'
)

new_chunk = (
    b'def public_registry_lookup(ncd_id):\r\n'
    b'    """Public instrument lookup - used by Euroclear/Bloomberg/Clearstream for verification."""\r\n'
    b'    with _registry_lock:\r\n'
    b'        instruments = _load_registry()\r\n'
    b'    from datetime import date as _date\r\n'
    b'    today = _date.today().isoformat()\r\n'
    b'    search_key = ncd_id.strip()\r\n'
    b'    for inst in instruments:\r\n'
    b'        if (\r\n'
    b'            (inst.get("ncd_id") or "") == search_key\r\n'
    b'            or (inst.get("isin") or "") == search_key\r\n'
    b'            or (inst.get("cusip") or "") == search_key\r\n'
    b'            or (inst.get("uetr") or "") == search_key\r\n'
    b'            or (inst.get("escrow_id") or "") == search_key\r\n'
    b'            or (inst.get("instrument_kore_id") or "") == search_key\r\n'
    b'        ):\r\n'
    b'            # Archived, cancelled, or matured instruments are not exposed publicly\r\n'
    b'            inst_status = (inst.get("status") or "ACTIVE").upper()\r\n'
    b'            mat = inst.get("maturity_date") or ""\r\n'
    b'            if inst.get("is_archived") or inst_status == "CANCELLED" or (mat and mat < today):\r\n'
    b'                return (\r\n'
    b'                    jsonify({"found": False, "status": "NOT_FOUND", "message": "Instrument not found in public registry"}),\r\n'
    b'                    404,\r\n'
    b'                )\r\n'
    b'            safe = {\r\n'
    b'                k: v\r\n'
    b'                for k, v in inst.items()\r\n'
    b'                if k not in ("zip_filename", "final_pack_pdf")\r\n'
    b'            }\r\n'
    b'            pub_status = "REGISTERED_AND_ACTIVE"\r\n'
    b'            return jsonify({"found": True, "status": pub_status, "instrument": safe})\r\n'
)

if old_chunk in raw:
    patched = raw.replace(old_chunk, new_chunk, 1)
    with open(path, 'wb') as f:
        f.write(patched)
    print('OK: public_registry_lookup patched')
else:
    print('FAIL: old_chunk not found - checking surrounding context...')
    marker = b'def public_registry_lookup'
    idx = raw.find(marker)
    if idx >= 0:
        print('function found at offset', idx)
        print(repr(raw[idx:idx+500]))
    else:
        print('function not found at all')
