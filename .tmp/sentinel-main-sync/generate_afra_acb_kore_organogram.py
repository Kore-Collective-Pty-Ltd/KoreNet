#!/usr/bin/env python3
"""
Generate AFRA/ACB/Kore/Kore Nation/Ambient & Morrison/Kingdom of Philippines Organogram
Based on AuthorityModel from KoreNet.AccountsOrchestrator.Module
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, ConnectionPatch
import numpy as np
from datetime import datetime, timezone

def create_organogram():
    # Create figure with larger size for detailed organogram
    fig, ax = plt.subplots(1, 1, figsize=(24, 18))
    ax.set_xlim(0, 24)
    ax.set_ylim(0, 18)
    ax.axis('off')
    
    # Color scheme
    colors = {
        'sovereign': '#1a237e',      # Dark blue - Sovereign entities
        'regulatory': '#b71c1c',     # Dark red - Regulatory bodies
        'operating': '#1b5e20',      # Dark green - Operating entities
        'ownership': '#e65100',      # Orange - Ownership entities
        'governance': '#4a148c',     # Purple - Governance entities
        'beneficiary': '#006064',    # Teal - Beneficiaries
        'signatory': '#37474f',      # Dark gray - Signatories
        'text_light': '#ffffff',
        'text_dark': '#000000',
        'connector': '#455a64'
    }
    
    def draw_box(x, y, width, height, color, text, fontsize=10, text_color='white'):
        box = FancyBboxPatch((x - width/2, y - height/2), width, height,
                             boxstyle="round,pad=0.02,rounding_size=0.1",
                             facecolor=color, edgecolor='black', linewidth=2)
        ax.add_patch(box)
        ax.text(x, y, text, ha='center', va='center', fontsize=fontsize,
                color=text_color, fontweight='bold', wrap=True,
                bbox=dict(boxstyle='round', facecolor=color, edgecolor='none', alpha=0.8))
    
    def draw_connector(x1, y1, x2, y2, style='-', color='#455a64'):
        ax.plot([x1, x2], [y1, y2], style, color=color, linewidth=2)
    
    # Title
    ax.text(12, 17.5, 'AFRA/ACB/KORE/KORE NATION/AMBIENT & MORRISON/KINGDOM OF PHILIPPINES',
            ha='center', va='center', fontsize=16, fontweight='bold', color='#1a237e')
    ax.text(12, 17, 'Organizational Structure Based on AuthorityModel',
            ha='center', va='center', fontsize=12, color='#455a64')
    
    # ============ LEVEL 1: SOVEREIGN PRINCIPAL ============
    # Kingdom of the Philippine Islands - Top level sovereign
    draw_box(12, 15.5, 6, 1.2, colors['sovereign'],
             'KINGDOM OF THE PHILIPPINE ISLANDS\nSovereign Principal', fontsize=11)
    
    # Sovereign Head
    draw_box(12, 14, 4, 0.8, colors['sovereign'],
             'Julius Divinagracia\nSovereign Head', fontsize=9)
    draw_connector(12, 14.9, 12, 14.4)
    
    # ============ LEVEL 2: REGULATORY VEHICLE ============
    # Mudzimrema Group
    draw_box(6, 12, 5, 1.2, colors['regulatory'],
             'MUDZIMREMA GROUP\nRegulatory Vehicle', fontsize=11)
    draw_connector(12, 13.6, 6, 12.6)
    
    # AFRA - Trading As
    draw_box(3, 10, 5, 1, colors['regulatory'],
             'AFRICAN FINANCE REGULATORY\nAUTHORITY (AFRA)\nTrading As', fontsize=9)
    draw_connector(6, 11.4, 3, 10.5)
    
    # ACB - Trading As
    draw_box(9, 10, 5, 1, colors['regulatory'],
             'AFRICAN CENTRAL BANK\n(ACB)\nTrading As', fontsize=9)
    draw_connector(6, 11.4, 9, 10.5)
    
    # ============ LEVEL 2: SOVEREIGN GOVERNANCE ============
    # Kore Nation Sovereign DAO Cooperative
    draw_box(18, 12, 5.5, 1.2, colors['governance'],
             'KORE NATION SOVEREIGN\nDAO COOPERATIVE\nSovereign Governance', fontsize=10)
    draw_connector(12, 13.6, 18, 12.6)
    
    # Functions
    draw_box(18, 10.2, 4, 0.7, colors['governance'],
             'Functions: Governance,\nMandate Issuance', fontsize=8)
    draw_connector(18, 11.4, 18, 10.55)
    
    # Note: No Bank Accounts, Trading Prohibited
    ax.text(18, 9.4, 'No Bank Accounts | Trading Prohibited',
            ha='center', va='center', fontsize=7, color='#b71c1c', style='italic')
    
    # ============ LEVEL 3: OWNERSHIP ENTITY ============
    # Kore Holdings
    draw_box(12, 7.5, 4.5, 1, colors['ownership'],
             'KORE HOLDINGS\nOwnership Entity', fontsize=10)
    draw_connector(6, 9.5, 12, 8)
    draw_connector(18, 9.5, 12, 8)
    
    # Functions
    draw_box(12, 6.3, 3.5, 0.6, colors['ownership'],
             'Functions: Ownership,\nCapital Governance', fontsize=8)
    draw_connector(12, 7, 12, 6.6)
    
    # ============ LEVEL 4: OPERATING ENTITY ============
    # Kore Collective Pty Ltd
    draw_box(12, 4.5, 5, 1.2, colors['operating'],
             'KORE COLLECTIVE PTY LTD\nOperating Entity\n(Holds Bank Accounts)', fontsize=10)
    draw_connector(12, 6, 12, 5.1)
    
    # ============ LEVEL 5: BENEFICIARIES ============
    # Ambient & Morrison Connect
    draw_box(6, 2.5, 4.5, 1, colors['beneficiary'],
             'AMBIENT MORRISON\nCONNECT\nBeneficiary', fontsize=9)
    draw_connector(12, 3.9, 6, 3)
    
    # Other beneficiaries placeholder
    draw_box(18, 2.5, 4.5, 1, colors['beneficiary'],
             'OTHER BENEFICIARIES\n(Strategic Five, Nordic Trust,\nEquity Holdings, etc.)', fontsize=8)
    draw_connector(12, 3.9, 18, 3)
    
    # ============ SIGNATORIES SECTION ============
    # Signatories box on the right
    sig_x = 22
    ax.text(sig_x, 8, 'AUTHORIZED SIGNATORIES', ha='center', va='center',
            fontsize=10, fontweight='bold', color='#37474f')
    
    # Mudzimrema Group / AFRA / ACB Signatories
    draw_box(sig_x, 7, 3.5, 1.2, colors['signatory'],
             'Mudzimrema/AFRA/ACB:\nBW Maiden\nDr Agrippa Damba\n(Quorum: Dual, 2 Required)', fontsize=7)
    
    # Kingdom of Philippines Signatories
    draw_box(sig_x, 5.2, 3.5, 1.4, colors['signatory'],
             'Kingdom of Philippines:\nManny Portes\nBW Maiden\nTM Mokoena\n(Quorum: Any 2 with Anchor)', fontsize=7)
    
    # Anchor requirement note
    ax.text(sig_x, 4.2, 'Anchor: BW Maiden or TM Mokoena',
            ha='center', va='center', fontsize=6, color='#b71c1c', style='italic')
    
    # ============ LEGEND ============
    legend_y = 1.2
    legend_items = [
        (colors['sovereign'], 'Sovereign Principal'),
        (colors['regulatory'], 'Regulatory Vehicle'),
        (colors['governance'], 'Sovereign Governance'),
        (colors['ownership'], 'Ownership Entity'),
        (colors['operating'], 'Operating Entity'),
        (colors['beneficiary'], 'Beneficiaries'),
        (colors['signatory'], 'Signatories')
    ]
    
    ax.text(2, legend_y + 0.5, 'LEGEND:', ha='left', va='center',
            fontsize=9, fontweight='bold', color='#37474f')
    
    for i, (color, label) in enumerate(legend_items):
        x = 2 + (i % 4) * 5
        y = legend_y if i < 4 else legend_y - 0.5
        rect = mpatches.Rectangle((x, y - 0.15), 0.4, 0.3, facecolor=color, edgecolor='black')
        ax.add_patch(rect)
        ax.text(x + 0.5, y, label, ha='left', va='center', fontsize=8, color='#37474f')
    
    # ============ FOOTER ============
    timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    ax.text(12, 0.3, f'Generated: {timestamp} | Source: KoreNet.AccountsOrchestrator.Module.Models.AuthorityModel',
            ha='center', va='center', fontsize=8, color='#757575')
    
    # Save the figure
    output_path = '/home/ubuntu/repos/KoreNet/AFRA_ACB_Kore_Organogram_20251227.png'
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white', edgecolor='none')
    plt.close()
    
    print(f"Organogram saved to: {output_path}")
    return output_path

if __name__ == "__main__":
    output_path = create_organogram()
    print(f"SUCCESS: {output_path}")
