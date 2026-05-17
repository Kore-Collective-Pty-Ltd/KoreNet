import importlib.util, glob
all_files = sorted(glob.glob('_bank_accounts_*.py'))
for fpath in all_files:
    spec = importlib.util.spec_from_file_location('m', fpath)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    if hasattr(m, 'TREASURY_ACCOUNTS') and m.TREASURY_ACCOUNTS:
        for a in m.TREASURY_ACCOUNTS:
            print(fpath, '|', a.get('account_number','-'), '|', a.get('account_type','MISSING'))
