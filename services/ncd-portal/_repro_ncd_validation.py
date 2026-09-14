import sys
sys.path.insert(0, '.')
import app
from identifier_registry import generate_cins_default
from ncd_update_guard import _identifier_validation

# Mirrors the app's create path: CINS is generated with the same country used for the ISIN.
cases = [('ZA', 'FIRNZAJJ'), ('FR', 'BNPAFRPP'), ('GB', 'BKENGB2L'), ('DE', 'DEUTDEFF'),
         ('US', 'CHASUS33'), ('CA', 'ROYCCAT2'), ('JP', 'BOTKJPJT'), ('AU', 'ANZBAU3M')]
print('country swift    isin          cusip     cins       cinsMatch cusipMatch RESULT')
blocked = []
for country, swift in cases:
    cusip = app.generate_cusip(swift[:6])
    # cusip is ignored for non-US/CA; US/CA ISINs must embed it.
    isin = app.generate_isin(country, cusip=cusip)
    cins = generate_cins_default(swift, country_code=country) if app._cins_applicable(country, isin) else ''
    r = _identifier_validation({'isin': isin, 'cusip': cusip, 'cins': cins})
    ok = all((r['isinValid'], r['cusipValid'], r['cusipMatchesIsin'], r['cinsValid'], r['cinsMatchesIsinCountry']))
    if not ok:
        blocked.append(country)
    print('{:7} {:8} {:13} {:9} {:10} {!s:9} {!s:10} {}'.format(
        country, swift, isin, cusip, cins or '-', r['cinsMatchesIsinCountry'], r['cusipMatchesIsin'],
        'PASS' if ok else 'BLOCKED'))
print('\nblocked countries:', blocked or 'none')
