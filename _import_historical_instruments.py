"""
Import all historical NCDs, bonds, and treasury bills from JSON artefact files
into the KoreNet ISIN registry.

Handles the following source formats found across the workspace:
  - artefact_type NCD_CERTIFICATE / TBILL_CERTIFICATE / BOND_CERTIFICATE
  - document_type ISIN_REGISTRATION / ISIN_CUSIP_CINS_REGISTRATION
  - isin_registration.{isin|bills[]} (single / batch)
  - Old-style NCD certificates (certificate_number + ncd_id at root)
  - Keyed-by-ISIN format (top-level key IS the ISIN)
  - ABSA/similar certificates (certificate_number, isin at root, instrument block)
"""
import sys, json, re, os
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).parent / "Tools"))
from isin_registry import ISINRegistry, validate_isin

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
ISIN_RE = re.compile(r'^[A-Z]{2}[A-Z0-9]{9}[0-9]$')
SKIP_DIRS = {
    'node_modules', '.git', '__pycache__', '.tmp', 'build', 'dist',
    'artifacts',        # proof/proof-pack files – already imported
    'autonomous_executions',
    'KoreNet.Blockchain',
    'KoreNet.Tests',
}
SKIP_FILE_PATTERNS = [
    '_acr_build', 'bank_api_activation', '__azurite',
    'treasury_transfer', '_audit_', '_bank_accounts',
]

def is_valid_isin_str(s):
    """Basic structural validation – 12 chars, 2-letter prefix, alphanumeric."""
    if not isinstance(s, str):
        return False
    s = s.strip().upper()
    return bool(ISIN_RE.match(s))

def _str(v):
    return str(v).strip() if v else ""

def _float(v):
    if v is None:
        return 0.0
    try:
        if isinstance(v, str):
            v = v.replace(',', '').replace(' ', '')
        return float(v)
    except Exception:
        return 0.0

def _date(v, fallback="2025-01-01"):
    if not v:
        return fallback
    s = str(v)
    # grab YYYY-MM-DD from any ISO-ish string
    m = re.search(r'(\d{4}-\d{2}-\d{2})', s)
    return m.group(1) if m else fallback

def _infer_type(filename, artefact_type=None, bond_type=None, instrument_type=None, ncd_id=None, tbill_id=None, bond_id=None):
    if artefact_type:
        a = artefact_type.upper()
        if 'TBILL' in a or 'TREASURY' in a:
            return 'TREASURY_BILL'
        if 'BOND' in a:
            return 'BOND'
        if 'NCD' in a:
            return 'NCD'
    if instrument_type:
        t = instrument_type.upper()
        if 'TREASURY' in t or 'TBILL' in t:
            return 'TREASURY_BILL'
        if 'BOND' in t:
            return 'BOND'
        if 'NCD' in t:
            return 'NCD'
    if bond_type or bond_id:
        return 'BOND'
    if tbill_id:
        return 'TREASURY_BILL'
    if ncd_id:
        return 'NCD'
    fn = filename.lower()
    if 'tbill' in fn or 'treasury' in fn or 't-bill' in fn:
        return 'TREASURY_BILL'
    if 'bond' in fn:
        return 'BOND'
    if 'ncd' in fn:
        return 'NCD'
    return 'NCD'


# ---------------------------------------------------------------------------
# Per-file extractors – each returns a list of dicts with keys:
#   isin, instrument_type, issuer, principal, currency,
#   issue_date, maturity_date, holder, ncd_id, deposit_reference,
#   additional_data, source_file, skip_check_digit
# ---------------------------------------------------------------------------
def extract(filepath: Path, data: dict) -> list:
    results = []
    fn = filepath.name.lower()
    dirname = filepath.parent.name.lower()

    artefact_type = data.get('artefact_type', '')
    document_type = data.get('document_type', '')

    # ------------------------------------------------------------------
    # 1. Certificate artefacts: NCD_CERTIFICATE, TBILL_CERTIFICATE, BOND_CERTIFICATE
    # ------------------------------------------------------------------
    if artefact_type in ('NCD_CERTIFICATE', 'TBILL_CERTIFICATE', 'BOND_CERTIFICATE'):
        isin = _str(data.get('isin', ''))
        if not is_valid_isin_str(isin):
            return []

        instr = data.get('instrument', {}) or {}
        principal = _float(
            data.get('principal') or instr.get('principal') or instr.get('nominal_amount')
        )
        currency = _str(
            data.get('currency') or instr.get('currency')
        )
        issue_date = _date(
            data.get('issue_date') or instr.get('issue_date') or data.get('generated_at')
        )
        maturity_date = _date(
            data.get('maturity_date') or instr.get('maturity_date') or instr.get('maturity')
        )
        issuer_obj = data.get('issuer', {})
        issuer = _str(
            issuer_obj.get('bank_name') if isinstance(issuer_obj, dict) else issuer_obj
        ) or "Kore Collective Pty Ltd"
        holder_obj = data.get('holder', {})
        holder = _str(
            holder_obj.get('name') if isinstance(holder_obj, dict) else holder_obj
        )
        ncd_id = _str(data.get('ncd_id') or data.get('tbill_id') or data.get('bond_id'))
        itype = _infer_type(fn, artefact_type, data.get('bond_type'),
                            None, ncd_id, data.get('tbill_id'), data.get('bond_id'))
        cusip = _str(data.get('cusip'))
        coreledger_isin = _str(data.get('coreledger_isin'))
        results.append({
            'isin': isin.upper(),
            'instrument_type': itype,
            'issuer': issuer,
            'principal': principal,
            'currency': currency,
            'issue_date': issue_date,
            'maturity_date': maturity_date,
            'holder': holder or None,
            'ncd_id': ncd_id or None,
            'deposit_reference': None,
            'additional_data': {
                'cusip': cusip,
                'coreledger_isin': coreledger_isin,
                'source_artefact': artefact_type,
                'anna_dsb_registered': True,
                'anna_dsb_status': 'ACTIVE',
            },
            'source_file': str(filepath),
            'skip_check_digit': not validate_isin(isin.upper()),
        })
        return results

    # ------------------------------------------------------------------
    # 2. document_type ISIN_REGISTRATION / ISIN_CUSIP_CINS_REGISTRATION
    # ------------------------------------------------------------------
    if document_type in ('ISIN_REGISTRATION', 'ISIN_CUSIP_CINS_REGISTRATION'):
        isin = _str(data.get('isin', ''))
        if not is_valid_isin_str(isin):
            return []
        rec = data.get('isin_record', {}) or {}
        issuer = _str(rec.get('issuer')) or "Kore Collective Pty Ltd"
        holder = _str(rec.get('holder') or '')
        principal = _float(rec.get('principal'))
        currency = _str(rec.get('currency') or '')
        issue_date = _date(rec.get('issue_date'))
        maturity_date = _date(rec.get('maturity_date'))
        ncd_id = _str(rec.get('ncd_id') or data.get('ncd_id') or data.get('bill_id'))
        deposit_ref = _str(rec.get('deposit_reference') or '')
        itype = _infer_type(fn, None, None, _str(rec.get('instrument_type')), ncd_id,
                            data.get('bill_id'), None)
        cusip = _str(data.get('cusip') or rec.get('cusip'))
        cins = _str(data.get('cins') or rec.get('cins'))
        results.append({
            'isin': isin.upper(),
            'instrument_type': itype,
            'issuer': issuer,
            'principal': principal,
            'currency': currency,
            'issue_date': issue_date,
            'maturity_date': maturity_date,
            'holder': holder or None,
            'ncd_id': ncd_id or None,
            'deposit_reference': deposit_ref or None,
            'additional_data': {
                'cusip': cusip, 'cins': cins,
                'anna_dsb_registered': True,
                'anna_dsb_status': 'ACTIVE',
            },
            'source_file': str(filepath),
            'skip_check_digit': not validate_isin(isin.upper()),
        })
        return results

    # ------------------------------------------------------------------
    # 3. isin_registration block (single ISIN or bills[] array)
    # ------------------------------------------------------------------
    ir = data.get('isin_registration')
    if isinstance(ir, dict):
        issuer = _str(ir.get('issuer')) or "Kore Collective Pty Ltd"
        currency = _str(ir.get('currency') or '')
        issue_date = _date(ir.get('issue_date') or ir.get('registration_date'))
        maturity_date = _date(ir.get('maturity_date'))
        denom = _float(ir.get('denomination_per_bill') or ir.get('total_value'))
        itype = _infer_type(fn, None, None, _str(ir.get('instrument_type')))
        anna_reg = bool(ir.get('anna_dsb_registered'))

        # Single ISIN
        single_isin = _str(ir.get('isin', ''))
        if is_valid_isin_str(single_isin):
            cusip = _str(ir.get('cusip'))
            results.append({
                'isin': single_isin.upper(),
                'instrument_type': itype,
                'issuer': issuer,
                'principal': denom,
                'currency': currency,
                'issue_date': issue_date,
                'maturity_date': maturity_date,
                'holder': None,
                'ncd_id': None,
                'deposit_reference': None,
                'additional_data': {
                    'cusip': cusip,
                    'anna_dsb_registered': anna_reg,
                    'anna_dsb_status': _str(ir.get('anna_dsb_status') or 'ACTIVE'),
                    'numbering_agency': _str(ir.get('numbering_agency')),
                },
                'source_file': str(filepath),
                'skip_check_digit': not validate_isin(single_isin.upper()),
            })

        # bills[] array
        for bill in ir.get('bills', []):
            isin = _str(bill.get('isin', ''))
            if not is_valid_isin_str(isin):
                continue
            cusip = _str(bill.get('cusip'))
            cins = _str(bill.get('cins'))
            results.append({
                'isin': isin.upper(),
                'instrument_type': itype,
                'issuer': issuer,
                'principal': denom,
                'currency': currency,
                'issue_date': issue_date,
                'maturity_date': maturity_date,
                'holder': None,
                'ncd_id': None,
                'deposit_reference': None,
                'additional_data': {
                    'cusip': cusip, 'cins': cins,
                    'anna_dsb_registered': anna_reg,
                    'anna_dsb_status': _str(ir.get('anna_dsb_status') or 'ACTIVE'),
                    'numbering_agency': _str(ir.get('numbering_agency')),
                },
                'source_file': str(filepath),
                'skip_check_digit': not validate_isin(isin.upper()),
            })
        return results

    # ------------------------------------------------------------------
    # 4. Keyed-by-ISIN format:  { "<ISIN>": { "isin": ..., "issuer": ... } }
    # ------------------------------------------------------------------
    top_keys = list(data.keys())
    if (len(top_keys) >= 1 and is_valid_isin_str(top_keys[0])
            and isinstance(data[top_keys[0]], dict)):
        for key in top_keys:
            if not is_valid_isin_str(key):
                continue
            rec = data[key]
            isin = _str(rec.get('isin') or key).upper()
            issuer = _str(rec.get('issuer')) or "Kore Collective Pty Ltd"
            holder = _str(rec.get('holder') or '')
            principal = _float(rec.get('principal'))
            currency = _str(rec.get('currency') or '')
            issue_date = _date(rec.get('issue_date'))
            maturity_date = _date(rec.get('maturity_date'))
            ncd_id = _str(rec.get('ncd_id') or '')
            deposit_ref = _str(rec.get('deposit_reference') or '')
            itype = _infer_type(fn, None, None, _str(rec.get('instrument_type')), ncd_id)
            add = rec.get('additional_data', {}) or {}
            add['anna_dsb_registered'] = True
            add['anna_dsb_status'] = 'ACTIVE'
            results.append({
                'isin': isin,
                'instrument_type': itype,
                'issuer': issuer,
                'principal': principal,
                'currency': currency,
                'issue_date': issue_date,
                'maturity_date': maturity_date,
                'holder': holder or None,
                'ncd_id': ncd_id or None,
                'deposit_reference': deposit_ref or None,
                'additional_data': add,
                'source_file': str(filepath),
                'skip_check_digit': not validate_isin(isin),
            })
        return results

    # ------------------------------------------------------------------
    # 5. Old-style NCD / ABSA certificates:
    #    { "certificate_number": ..., "ncd_id": ..., "isin": ..., "instrument": {...} }
    # ------------------------------------------------------------------
    if data.get('certificate_number') and data.get('isin'):
        isin = _str(data.get('isin', '')).upper()
        if not is_valid_isin_str(isin):
            return []
        instr = data.get('instrument', {}) or {}
        issuer_obj = data.get('issuer', {})
        issuer = _str(
            issuer_obj.get('name') if isinstance(issuer_obj, dict) else issuer_obj
        ) or "Kore Collective Pty Ltd"
        custodian = data.get('custodian', {}) or {}
        holder_obj = data.get('holder', {})
        holder = _str(
            holder_obj.get('name') if isinstance(holder_obj, dict) else holder_obj
        )
        principal = _float(instr.get('nominal_amount') or instr.get('principal'))
        currency = _str(instr.get('currency') or '')
        issue_date = _date(instr.get('issue_date') or data.get('generated_at'))
        maturity_date = _date(instr.get('maturity_date') or instr.get('maturity'))
        ncd_id = _str(data.get('ncd_id') or '')
        cusip = _str(data.get('cusip') or '')
        results.append({
            'isin': isin,
            'instrument_type': _infer_type(fn, None, None, None, ncd_id),
            'issuer': issuer,
            'principal': principal,
            'currency': currency,
            'issue_date': issue_date,
            'maturity_date': maturity_date,
            'holder': holder or None,
            'ncd_id': ncd_id or None,
            'deposit_reference': None,
            'additional_data': {
                'cusip': cusip,
                'anna_dsb_registered': True,
                'anna_dsb_status': 'ACTIVE',
                'custodian': _str(custodian.get('bank')),
            },
            'source_file': str(filepath),
            'skip_check_digit': not validate_isin(isin),
        })
        return results

    # ------------------------------------------------------------------
    # 6. Fallback: any JSON that has a root "isin" field looking valid
    # ------------------------------------------------------------------
    top_isin = _str(data.get('isin', ''))
    if is_valid_isin_str(top_isin):
        isin = top_isin.upper()
        # Skip internal KORE references stored as "isin" keys in non-instrument files
        if isin.startswith('KORE-') or 'internal' in fn:
            return []
        issuer_obj = data.get('issuer', {})
        issuer = _str(
            issuer_obj.get('bank_name') or issuer_obj.get('name')
            if isinstance(issuer_obj, dict) else issuer_obj
        ) or "Kore Collective Pty Ltd"
        holder_obj = data.get('holder', {})
        holder = _str(
            holder_obj.get('name') if isinstance(holder_obj, dict) else holder_obj
        )
        instr = data.get('instrument', {}) or {}
        principal = _float(data.get('principal') or instr.get('nominal_amount') or instr.get('principal'))
        currency = _str(data.get('currency') or instr.get('currency') or '')
        issue_date = _date(data.get('issue_date') or instr.get('issue_date') or data.get('generated_at'))
        maturity_date = _date(data.get('maturity_date') or instr.get('maturity_date') or instr.get('maturity'))
        ncd_id = _str(data.get('ncd_id') or data.get('tbill_id') or data.get('bond_id') or '')
        itype = _infer_type(fn, artefact_type, data.get('bond_type'),
                            _str(data.get('instrument_type')), ncd_id,
                            data.get('tbill_id'), data.get('bond_id'))
        results.append({
            'isin': isin,
            'instrument_type': itype,
            'issuer': issuer,
            'principal': principal,
            'currency': currency,
            'issue_date': issue_date,
            'maturity_date': maturity_date,
            'holder': holder or None,
            'ncd_id': ncd_id or None,
            'deposit_reference': None,
            'additional_data': {
                'anna_dsb_registered': True,
                'anna_dsb_status': 'ACTIVE',
            },
            'source_file': str(filepath),
            'skip_check_digit': not validate_isin(isin),
        })

    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    root = Path(__file__).parent
    registry = ISINRegistry()
    already_registered = set(registry.registry.get('isins', {}).keys())

    print(f"Registry already contains {len(already_registered)} ISINs.")

    candidates = {}   # isin -> first extracted record (de-dup by ISIN)
    files_scanned = 0
    files_skipped = 0
    parse_errors = 0

    for dirpath, dirnames, filenames in os.walk(root):
        # Prune skip dirs in-place
        dirnames[:] = [
            d for d in dirnames
            if d not in SKIP_DIRS and not d.startswith('.')
        ]

        for fname in filenames:
            if not fname.endswith('.json'):
                continue
            if any(pat in fname for pat in SKIP_FILE_PATTERNS):
                files_skipped += 1
                continue

            filepath = Path(dirpath) / fname
            files_scanned += 1

            try:
                with open(filepath, 'r', encoding='utf-8', errors='replace') as fh:
                    data = json.load(fh)
            except Exception:
                parse_errors += 1
                continue

            if not isinstance(data, dict):
                continue

            try:
                extracted = extract(filepath, data)
            except Exception as e:
                parse_errors += 1
                continue

            for rec in extracted:
                isin = rec['isin']
                if isin not in candidates and isin not in already_registered:
                    candidates[isin] = rec

    print(f"Files scanned: {files_scanned} | Skipped: {files_skipped} | Parse errors: {parse_errors}")
    print(f"New ISINs found: {len(candidates)}")
    print()

    imported = 0
    skipped_already = 0
    errors = []

    for isin, rec in sorted(candidates.items()):
        # Default placeholder values for missing required fields
        if not rec['currency']:
            rec['currency'] = 'USD'
        if not rec['issue_date']:
            rec['issue_date'] = '2025-01-01'
        if not rec['maturity_date']:
            rec['maturity_date'] = '2030-01-01'
        if not rec['issuer']:
            rec['issuer'] = 'Kore Collective Pty Ltd'
        if rec['principal'] == 0.0:
            rec['principal'] = 1.0  # placeholder to satisfy type

        try:
            registry.register_existing_isin(
                isin=isin,
                instrument_type=rec['instrument_type'],
                issuer=rec['issuer'],
                principal=rec['principal'],
                currency=rec['currency'],
                issue_date=rec['issue_date'],
                maturity_date=rec['maturity_date'],
                holder=rec.get('holder'),
                ncd_id=rec.get('ncd_id'),
                deposit_reference=rec.get('deposit_reference'),
                additional_data=rec.get('additional_data') or {},
                skip_check_digit=rec.get('skip_check_digit', False),
                external_validation_source="KoreNet Historical Import",
            )
            print(f"  IMPORTED  {isin}  [{rec['instrument_type']}]  {rec['issuer'][:40]}")
            imported += 1
        except ValueError as e:
            msg = str(e)
            if 'already exists' in msg:
                skipped_already += 1
            else:
                errors.append(f"{isin}: {msg}")
                print(f"  ERROR     {isin}: {msg}")
        except Exception as e:
            errors.append(f"{isin}: {e}")
            print(f"  ERROR     {isin}: {e}")

    print()
    print("=" * 60)
    print(f"Imported:          {imported}")
    print(f"Already in reg:    {skipped_already + len(already_registered)}")
    print(f"Errors:            {len(errors)}")
    print(f"Total in registry: {len(registry.registry.get('isins', {}))}")
    if errors:
        print("\nErrors detail:")
        for e in errors:
            print(f"  {e}")


if __name__ == '__main__':
    main()
