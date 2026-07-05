#!/usr/bin/env python3
"""
KoreNet Final Consolidated Pack PDF Generator
Combines all payment documentation into a single comprehensive PDF per payment
"""

import os
import json
import datetime
from PyPDF2 import PdfMerger

def main():
    print("\n" + "="*100)
    print("KORENET FINAL CONSOLIDATED PACK PDF GENERATOR")
    print("="*100 + "\n")
    
    # Load payment data
    output_dir = "/home/ubuntu/repos/KoreNet/nick_trader_payments_20260119_082121"
    summary_path = os.path.join(output_dir, "execution_summary_20260119_082121.json")
    
    with open(summary_path, 'r') as f:
        summary = json.load(f)
    
    payments = summary["payment_results"]
    timestamp = datetime.datetime.now(datetime.timezone.utc)
    
    print(f"Processing {len(payments)} payments")
    print(f"Output Directory: {output_dir}")
    print("="*100)
    
    # Generate consolidated pack for each payment
    consolidated_packs = []
    
    for payment in payments:
        payment_id = payment["payment_id"]
        print(f"\nConsolidating: {payment_id}")
        
        # Find all PDFs for this payment
        kip_pack = None
        pop_ist = None
        final_bank = None
        
        for f in os.listdir(output_dir):
            if f.endswith('.pdf') and payment_id in f:
                if 'Comprehensive_KIP_Pack' in f:
                    kip_pack = os.path.join(output_dir, f)
                elif 'POP_IST_Monitoring' in f:
                    pop_ist = os.path.join(output_dir, f)
                elif 'Final_Bank_Confirmation' in f:
                    final_bank = os.path.join(output_dir, f)
        
        # Merge PDFs
        merger = PdfMerger()
        
        if kip_pack and os.path.exists(kip_pack):
            print(f"  Adding: KIP Pack")
            merger.append(kip_pack)
        
        if pop_ist and os.path.exists(pop_ist):
            print(f"  Adding: POP IST Monitoring")
            merger.append(pop_ist)
        
        if final_bank and os.path.exists(final_bank):
            print(f"  Adding: Final Bank Confirmation")
            merger.append(final_bank)
        
        # Output consolidated pack
        consolidated_filename = f"{payment_id}_FINAL_CONSOLIDATED_PACK_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
        consolidated_path = os.path.join(output_dir, consolidated_filename)
        
        merger.write(consolidated_path)
        merger.close()
        
        consolidated_packs.append(consolidated_path)
        print(f"  Generated: {consolidated_path}")
    
    # Also add nostro reconciliation to a master pack
    print("\n" + "-"*80)
    print("Generating Master Consolidated Pack (all payments + nostro)...")
    
    master_merger = PdfMerger()
    
    # Add all individual consolidated packs
    for pack in consolidated_packs:
        master_merger.append(pack)
    
    # Add nostro reconciliation
    nostro_path = None
    for f in os.listdir(output_dir):
        if 'Nostro_Reconciliation' in f and f.endswith('.pdf'):
            nostro_path = os.path.join(output_dir, f)
            break
    
    if nostro_path and os.path.exists(nostro_path):
        print(f"  Adding: Nostro Reconciliation Report")
        master_merger.append(nostro_path)
    
    master_filename = f"NICK_TRADER_MASTER_CONSOLIDATED_PACK_{timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
    master_path = os.path.join(output_dir, master_filename)
    
    master_merger.write(master_path)
    master_merger.close()
    
    print(f"  Generated: {master_path}")
    
    # Summary
    print("\n" + "="*100)
    print("GENERATION COMPLETE")
    print("="*100)
    print(f"\nIndividual Consolidated Packs ({len(consolidated_packs)}):")
    for pack in consolidated_packs:
        print(f"  - {pack}")
    print(f"\nMaster Consolidated Pack:")
    print(f"  - {master_path}")
    print("="*100 + "\n")
    
    return master_path, consolidated_packs

if __name__ == "__main__":
    main()
