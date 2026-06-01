import json

with open('registries/isin_registry.json', encoding='utf-8') as f:
    reg = json.load(f)

for key in ['EU116D78B768', 'CE88469ADED2']:
    r = reg['isins'].get(key, {})
    print(f'=== {key} ===')
    print(f'  isin             : {r.get("isin")}')
    print(f'  instrument_type  : {r.get("instrument_type")}')
    print(f'  issuer           : {r.get("issuer")}')
    print(f'  holder           : {r.get("holder")}')
    print(f'  status           : {r.get("status")}')
    print(f'  externally_prov  : {r.get("externally_provided")}')
    print(f'  validation       : {r.get("validation")}')
    ad = r.get('additional_data', {})
    print(f'  anna_dsb_status  : {ad.get("anna_dsb_status")}')
    print(f'  ncd_id           : {r.get("ncd_id")}')
    print(f'  registration_id  : {r.get("registration_id")}')
    si = r.get('searchable_identifiers', {})
    print(f'  searchable_ids   : {json.dumps(si)}')
    print()
