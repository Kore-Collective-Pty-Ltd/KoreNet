#!/usr/bin/env python3
"""
Reorganize ZIP files:
- Africa ZIP: Account summary + Universal Bank Instruction + all Africa docs
- Infinity ZIP: Authorization Letter + drawdown/clearance docs
"""

import os
import zipfile
from datetime import datetime

OUTPUT_DIR = '/tmp/final_zips'
ts = datetime.now().strftime('%Y%m%d_%H%M%S')

def main():
    print("Reorganizing ZIP files...")
    
    # Create new Africa ZIP
    africa_zip = f"{OUTPUT_DIR}/africa_final_{ts}.zip"
    print(f"\nCreating Africa ZIP: {africa_zip}")
    
    with zipfile.ZipFile(africa_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        # Add account summary
        summary_pdf = f"{OUTPUT_DIR}/africa_accounts_summary.pdf"
        if os.path.exists(summary_pdf):
            z.write(summary_pdf, "africa_accounts_summary.pdf")
            print("  Added: africa_accounts_summary.pdf")
        
        # Add Universal Bank Instruction (instruction to post)
        ubi_pdf = '/tmp/Universal_Bank_Instruction_Signed.pdf'
        if os.path.exists(ubi_pdf):
            z.write(ubi_pdf, "Universal_Bank_Instruction_Signed.pdf")
            print("  Added: Universal_Bank_Instruction_Signed.pdf")
        
        # Add all Africa account confirmations
        africa_conf_dir = '/tmp/africa_comprehensive_update/confirmations'
        if os.path.exists(africa_conf_dir):
            for f in os.listdir(africa_conf_dir):
                fp = os.path.join(africa_conf_dir, f)
                z.write(fp, f"account_confirmations/{f}")
            print(f"  Added: {len(os.listdir(africa_conf_dir))} account confirmations")
        
        # Add all Africa NCD certificates
        africa_ncd_dir = '/tmp/africa_comprehensive_update/ncd_certificates'
        if os.path.exists(africa_ncd_dir):
            for f in os.listdir(africa_ncd_dir):
                fp = os.path.join(africa_ncd_dir, f)
                z.write(fp, f"ncd_certificates/{f}")
            print(f"  Added: {len(os.listdir(africa_ncd_dir))} NCD certificates")
        
        # Add kingdom treasury PDFs
        kingdom_dir = '/tmp/africa_kingdoms_infinity/kingdom_treasuries'
        if os.path.exists(kingdom_dir):
            for f in os.listdir(kingdom_dir):
                fp = os.path.join(kingdom_dir, f)
                z.write(fp, f"kingdom_treasuries/{f}")
            print(f"  Added: {len(os.listdir(kingdom_dir))} kingdom treasury PDFs")
        
        # Add central bank treasury PDFs
        cb_dir = '/tmp/africa_kingdoms_infinity/central_bank_treasuries'
        if os.path.exists(cb_dir):
            for f in os.listdir(cb_dir):
                fp = os.path.join(cb_dir, f)
                z.write(fp, f"central_bank_treasuries/{f}")
            print(f"  Added: {len(os.listdir(cb_dir))} central bank treasury PDFs")
        
        # Add JSON results
        json1 = '/tmp/africa_comprehensive_update/africa_comprehensive_results_20251213_010132.json'
        if os.path.exists(json1):
            z.write(json1, "africa_comprehensive_results.json")
            print("  Added: africa_comprehensive_results.json")
        
        json2 = '/tmp/africa_kingdoms_infinity/africa_kingdoms_infinity_results_20251213_012811.json'
        if os.path.exists(json2):
            z.write(json2, "africa_kingdoms_infinity_results.json")
            print("  Added: africa_kingdoms_infinity_results.json")
    
    # Create new Infinity ZIP
    infinity_zip = f"{OUTPUT_DIR}/infinity_final_{ts}.zip"
    print(f"\nCreating Infinity ZIP: {infinity_zip}")
    
    with zipfile.ZipFile(infinity_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        # Add Authorization Letter
        auth_letter = '/tmp/Infinity_Global_Accounts_Letter.pdf'
        if os.path.exists(auth_letter):
            z.write(auth_letter, "Infinity_Global_Accounts_Authorization_Letter.pdf")
            print("  Added: Infinity_Global_Accounts_Authorization_Letter.pdf")
        
        # Add all infinity docs from the infinity directory
        infinity_dir = f"{OUTPUT_DIR}/infinity"
        
        # Drawdown summary
        ds = f"{infinity_dir}/drawdown_summary.pdf"
        if os.path.exists(ds):
            z.write(ds, "drawdown_summary.pdf")
            print("  Added: drawdown_summary.pdf")
        
        # Certificate of completion
        cc = f"{infinity_dir}/certificate_of_completion.pdf"
        if os.path.exists(cc):
            z.write(cc, "certificate_of_completion.pdf")
            print("  Added: certificate_of_completion.pdf")
        
        # Accounts summary
        acs = f"{infinity_dir}/accounts_summary.pdf"
        if os.path.exists(acs):
            z.write(acs, "accounts_summary.pdf")
            print("  Added: accounts_summary.pdf")
        
        # Authorization certificates
        auth_dir = f"{infinity_dir}/authorization_certificates"
        if os.path.exists(auth_dir):
            for f in os.listdir(auth_dir):
                fp = os.path.join(auth_dir, f)
                z.write(fp, f"authorization_certificates/{f}")
            print(f"  Added: {len(os.listdir(auth_dir))} authorization certificates")
        
        # Clearance certificates
        clr_dir = f"{infinity_dir}/clearance_certificates"
        if os.path.exists(clr_dir):
            for f in os.listdir(clr_dir):
                fp = os.path.join(clr_dir, f)
                z.write(fp, f"clearance_certificates/{f}")
            print(f"  Added: {len(os.listdir(clr_dir))} clearance certificates")
        
        # Account confirmations
        acc_dir = f"{infinity_dir}/account_confirmations"
        if os.path.exists(acc_dir):
            for f in os.listdir(acc_dir):
                fp = os.path.join(acc_dir, f)
                z.write(fp, f"account_confirmations/{f}")
            print(f"  Added: {len(os.listdir(acc_dir))} account confirmations")
        
        # NCD certificates
        ncd_dir = f"{infinity_dir}/ncd_certificates"
        if os.path.exists(ncd_dir):
            for f in os.listdir(ncd_dir):
                fp = os.path.join(ncd_dir, f)
                z.write(fp, f"ncd_certificates/{f}")
            print(f"  Added: {len(os.listdir(ncd_dir))} NCD certificates")
    
    print(f"\n{'='*60}")
    print("ZIP FILES REORGANIZED SUCCESSFULLY!")
    print(f"{'='*60}")
    print(f"\n1. AFRICA ZIP: {africa_zip}")
    print(f"2. INFINITY ZIP: {infinity_zip}")
    
    return africa_zip, infinity_zip

if __name__ == "__main__":
    main()
